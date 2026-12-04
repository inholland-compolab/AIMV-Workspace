"""Run on WINDOWS (native Python, no admin needed). Publishes the webcam to the container.

    pip install av pyzmq numpy opencv-python
    python publisher_windows.py                 # first run: arrow-key menus for camera + mode, then streams
    python publisher_windows.py                 # next runs: re-uses the saved camera + mode automatically
    python publisher_windows.py --select        # choose again (menus start on your saved choice)

How frames travel (best first):
  * MJPEG mode  -> the camera's own MJPEG packets are forwarded UNTOUCHED (no decode, no re-encode).
  * RAW mode    -> the camera's native pixel format (YUYV / NV12 / UYVY) is forwarded as-is and converted in
                   the container, exactly like OpenCV's V4L2 backend would do over usbipd. Other raw formats are
                   converted to BGR here.
Many modern laptop cameras (Windows Frame Server) expose ONLY raw modes through DirectShow; that is fine.

If a chosen mode does not work the script never just exits: it shows the available modes again.

Direction: this script CONNECTS OUT to tcp://127.0.0.1:5555 (default); the container binds that port
(compose `ports: "5555:5555"`). Use --listen to bind here instead (needs a firewall rule).
Fallbacks: --mode raw / --mode jpeg use OpenCV capture instead of PyAV (decoded BGR / re-encoded JPEG).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import zmq

from camcast import (CODEC_JPEG, CODEC_NV12, CODEC_RAW, CODEC_UYVY, CODEC_YUYV, pack_frame, pack_native)

DEBUG = False
STD_SIZES = [(320, 240), (640, 360), (640, 480), (800, 600), (1280, 720), (1600, 900), (1920, 1080)]
NATIVE = {"yuyv422": CODEC_YUYV, "uyvy422": CODEC_UYVY, "nv12": CODEC_NV12}
BYTES_PER_PIXEL = {"yuyv422": 2, "uyvy422": 2, "nv12": 1.5, "yuv420p": 1.5}


# ======================================================================================= modes
@dataclass(frozen=True)
class Mode:
    kind: str            # "mjpeg" (pass-through) or "raw"
    w: int
    h: int
    fps: float = 30.0
    pix: str = ""        # raw only: DirectShow pixel_format (yuyv422, nv12, ...)

    def label(self):
        fps = f"{self.fps:g}"
        if self.kind == "mjpeg":
            return f"MJPEG  {self.w}x{self.h} @ {fps} fps   (pass-through, no conversion)"
        mbs = self.w * self.h * BYTES_PER_PIXEL.get(self.pix, 3) * self.fps / 1e6
        return f"RAW {self.pix:<8} {self.w}x{self.h} @ {fps} fps   (~{mbs:.0f} MB/s)"

    def dshow_options(self):
        o = {"video_size": f"{self.w}x{self.h}", "framerate": f"{self.fps:g}"}
        if self.kind == "mjpeg":
            o["vcodec"] = "mjpeg"
        else:
            o["pixel_format"] = self.pix
        return o


_MODE = re.compile(r"(pixel_format|vcodec)=(\S+)\s+min s=(\d+)x(\d+) fps=([\d.]+)\s+max s=(\d+)x(\d+) fps=([\d.]+)")


def parse_dshow_modes(text):
    """Modes from FFmpeg's `-list_options true` text (ranges are expanded to the usual sizes)."""
    modes = set()
    for line in text.splitlines():
        m = _MODE.search(line)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        if key == "vcodec":
            if val != "mjpeg":
                continue
            kind, pix = "mjpeg", ""
        else:
            kind, pix = "raw", val
        w1, h1, f1, w2, h2, f2 = int(m.group(3)), int(m.group(4)), float(m.group(5)), int(m.group(6)), int(m.group(7)), float(m.group(8))
        sizes = {(w1, h1), (w2, h2)}
        if (w1, h1) != (w2, h2):
            sizes |= {(w, h) for w, h in STD_SIZES if w1 <= w <= w2 and h1 <= h <= h2}
        lo, hi = sorted((f1, f2))
        fpss = {hi}
        if lo <= 30 < hi:
            fpss.add(30.0)
        for w, h in sizes:
            for f in fpss:
                modes.add(Mode(kind, w, h, f, pix))
    return sorted(modes, key=lambda m: (m.kind != "mjpeg", -(m.w * m.h), -m.fps, m.pix))


# ======================================================================================= saved settings
def _settings_paths():
    return [Path(__file__).resolve().parent / "camcast_settings.json", Path.home() / ".camcast_settings.json"]


def load_settings():
    for p in _settings_paths():
        try:
            d = json.loads(p.read_text("utf-8"))
            return d["camera"], Mode(**d["mode"])
        except Exception:
            continue
    return None, None


def save_settings(camera, mode):
    data = {"camera": camera, "mode": asdict(mode)}
    for p in _settings_paths():
        try:
            if p.exists() and json.loads(p.read_text("utf-8")) == data:
                return p
            p.write_text(json.dumps(data, indent=2), "utf-8")
            return p
        except Exception:
            continue
    return None


# ======================================================================================= FFmpeg device/mode discovery
_DEV_NEW = re.compile(r'"([^"]+)"\s+\((video|audio|none)\)')   # FFmpeg >= 5:   "Name" (video)
_DEV_OLD = re.compile(r'^\s*"([^"]+)"\s*$')                       # older FFmpeg:  "Name"  under a section header


def parse_dshow_devices(text):
    """Video device names from FFmpeg's `-list_devices true -f dshow` text (both output formats)."""
    names, section = [], None
    for line in text.splitlines():
        line = re.sub(r"^\[dshow @ [0-9a-fA-Fx]+\]\s?", "", line.rstrip())
        if "Alternative name" in line:
            continue
        low = line.lower()
        if "directshow video devices" in low:
            section = "video"
            continue
        if "directshow audio devices" in low:
            section = "audio"
            continue
        m = _DEV_NEW.search(line)
        if m:
            if m.group(2) in ("video", "none") and m.group(1) not in names:
                names.append(m.group(1))
            continue
        m = _DEV_OLD.match(line)
        if m and section == "video" and m.group(1) not in names:
            names.append(m.group(1))
    return names


def _capture_ffmpeg_log(open_fn):
    """Run open_fn() (FFmpeg answers by printing a list, then 'failing') and return the log text.
    FFmpeg prints each line in several fragments that carry their own newlines, so join with ''."""
    import av
    av.logging.set_level(av.logging.INFO)
    parts = []
    with av.logging.Capture() as logs:
        try:
            open_fn()
        except Exception:
            pass            # expected
    for item in logs:       # (level, name, message) tuples; be tolerant of other shapes
        parts.append(str(item[-1]) if isinstance(item, (tuple, list)) else str(getattr(item, "message", item)))
    text = "".join(parts)
    if DEBUG:
        print("---- raw FFmpeg log ----\n" + text + "\n------------------------")
    return text


def get_dshow_devices():
    """Video device names. 1) FFmpeg's own DirectShow listing (exact names)  2) PowerShell PnP names."""
    import av
    names = []
    try:
        names = parse_dshow_devices(_capture_ffmpeg_log(lambda: av.open("dummy", format="dshow", options={"list_devices": "true"})))
    except Exception:
        pass
    if names:
        return names, "DirectShow"
    try:   # fallback: Windows' own camera names (usually, but not always, identical to DirectShow's)
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-PnpDevice -Class Camera,Image -Status OK | Select-Object -ExpandProperty FriendlyName"],
                             capture_output=True, text=True, timeout=15).stdout
        names = [n.strip() for n in out.splitlines() if n.strip()]
    except Exception:
        names = []
    return names, "Windows PnP"


def probe_modes(camera):
    """Fallback when FFmpeg's mode list can't be read: open the camera with common modes and keep those that
    really deliver what was asked (kind, size and pixel format must all match)."""
    import av
    found = []
    cands = [("mjpeg", "")] + [("raw", p) for p in ("yuyv422", "nv12", "uyvy422", "bgr24")]
    for kind, pix in cands:
        for w, h in ((640, 480), (1280, 720), (1920, 1080)):
            m = Mode(kind, w, h, 30.0, pix)
            print(f"  trying {m.label().split('  (')[0]:<42}", end="", flush=True)
            try:
                c = av.open(f"video={camera}", format="dshow", options=m.dshow_options())
            except Exception:
                print("no")
                continue
            try:
                problem = _verify(c.streams.video[0].codec_context, m)
            finally:
                c.close()
            print("yes" if not problem else f"no ({problem})")
            if not problem:
                found.append(m)
    return found


def discover_modes(camera, cache):
    if camera in cache:
        return cache[camera]
    import av
    text = _capture_ffmpeg_log(lambda: av.open(f"video={camera}", format="dshow", options={"list_options": "true"}))
    modes = parse_dshow_modes(text)
    if not modes:
        print(f"FFmpeg's mode list for '{camera}' was empty or unreadable; probing common modes (a few seconds)...")
        modes = probe_modes(camera)
    cache[camera] = modes
    return modes


# ======================================================================================= arrow-key menu (ASCII only)
def _read_key():
    if os.name == "nt":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):                                   # special key prefix
            return {"H": "up", "P": "down", "G": "home", "O": "end", "I": "pgup", "Q": "pgdn"}.get(msvcrt.getwch(), "")
        return {"\r": "enter", "\x1b": "esc"}.get(ch, ch)
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        data = os.read(fd, 8)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    return {b"\x1b[A": "up", b"\x1b[B": "down", b"\x1b[H": "home", b"\x1b[F": "end", b"\x1bOA": "up", b"\x1bOB": "down",
            b"\x1b[5~": "pgup", b"\x1b[6~": "pgdn", b"\r": "enter", b"\n": "enter", b"\x1b": "esc"}.get(data, data.decode(errors="ignore"))


def select_menu(title, items, index=0):
    """Arrow-key menu with scrolling. Returns the chosen index, or None if cancelled (Esc / q)."""
    if not items:
        return None
    index = max(0, min(index, len(items) - 1))
    if not (sys.stdin.isatty() and sys.stdout.isatty()):             # piped / IDE console: numbered prompt
        print(title)
        for i, it in enumerate(items, 1):
            print(f"  {i}) {it}")
        try:
            k = int(input(f"Number [1-{len(items)}]: ").strip())
            return k - 1 if 1 <= k <= len(items) else None
        except (ValueError, EOFError):
            return None
    if os.name == "nt":
        os.system("")                                                 # enable ANSI escapes in the Windows console
    cols, lines = shutil.get_terminal_size((100, 30))
    rows = max(3, min(len(items), lines - 5))
    width = max(20, cols - 8)
    scroll = len(items) > rows
    top = max(0, min(index - rows // 2, len(items) - rows))
    total = rows + (1 if scroll else 0)
    w = sys.stdout.write
    keys = "Up/Down" + ("/PgUp/PgDn" if scroll else "") + (" or number" if len(items) <= 9 else "")
    w(f"{title}\n({keys} = move, Enter = select, Esc/q = cancel)\n\x1b[?25l")
    first = True
    try:
        while True:
            if not first:
                w(f"\x1b[{total}A")
            first = False
            for r in range(rows):
                i = top + r
                text = items[i][:width]
                w("\x1b[2K\r" + (f"\x1b[7m > {text} \x1b[0m" if i == index else f"   {text}") + "\n")
            if scroll:
                more = ("  ^ more above" if top > 0 else "") + ("  v more below" if top + rows < len(items) else "")
                w(f"\x1b[2K\r   [{index + 1}/{len(items)}]{more}\n")
            sys.stdout.flush()
            key = _read_key()
            if key == "up":
                index = (index - 1) % len(items)
            elif key == "down":
                index = (index + 1) % len(items)
            elif key == "home":
                index = 0
            elif key == "end":
                index = len(items) - 1
            elif key == "pgup":
                index = max(0, index - rows)
            elif key == "pgdn":
                index = min(len(items) - 1, index + rows)
            elif key == "enter":
                return index
            elif key in ("esc", "q", "Q"):
                return None
            elif key == "\x03":
                raise KeyboardInterrupt
            elif len(items) <= 9 and key.isdigit() and 1 <= int(key) <= len(items):
                index = int(key) - 1
            if index < top:
                top = index
            elif index >= top + rows:
                top = index - rows + 1
    finally:
        w("\x1b[?25h")
        sys.stdout.flush()


def pick_camera(default_name=None):
    """Let the user choose a camera with the arrow keys. Returns (name, index_in_list)."""
    names, source = get_dshow_devices()
    if source != "DirectShow":
        print("(FFmpeg's DirectShow device list was unreadable; showing Windows camera names. Run with --debug to see why.)")
    if not names:
        print("No cameras found automatically.")
        name = input("Type the camera name exactly as DirectShow lists it: ").strip()
        if not name:
            raise SystemExit("No camera selected.")
        return name, 0
    start = names.index(default_name) if default_name in names else 0
    i = select_menu(f"Select camera ({source} names):", names, start)
    if i is None:
        raise SystemExit("Cancelled.")
    print(f"Selected camera: {names[i]}")
    return names[i], i


BACK = "<- choose another camera"


def choose_mode(camera, a, preselect=None):
    """Mode menu. Returns a Mode, or None for 'choose another camera'. Esc exits."""
    modes = [m for m in discover_modes(camera, a.mode_cache) if (camera, m) not in a.rejected]
    if not modes:
        print(f"No usable modes found for '{camera}' (wrong name, camera busy, or blocked by privacy settings / IT policy).")
        return None
    labels = [m.label() for m in modes] + [BACK]
    start = modes.index(preselect) if preselect in modes else 0
    i = select_menu(f"Select mode for '{camera}':", labels, start)
    if i is None:
        raise SystemExit("Cancelled.")
    return None if i == len(modes) else modes[i]


# ======================================================================================= opening + streaming
class ModeError(Exception):
    pass


def _pix_name(cc):
    v = getattr(cc, "pix_fmt", None)
    return str(getattr(v, "name", v)) if v else ""


def _verify(cc, mode):
    """Return a problem description if the opened stream is not what `mode` asked for, else ''."""
    name = cc.name
    if mode.kind == "mjpeg" and name != "mjpeg":
        return f"camera returned {name} ({_pix_name(cc) or '?'}) instead of MJPEG"
    if mode.kind == "raw" and name == "mjpeg":
        return "camera returned MJPEG instead of raw"
    if (cc.width, cc.height) != (mode.w, mode.h):
        return f"camera returned {cc.width}x{cc.height} instead of {mode.w}x{mode.h}"
    if mode.kind == "raw" and mode.pix and _pix_name(cc) and _pix_name(cc) != mode.pix:
        return f"camera returned pixel format {_pix_name(cc)} instead of {mode.pix}"
    return ""


def open_camera(camera, mode):
    import av
    import av.logging as avlog
    avlog.set_level(avlog.WARNING)
    last = None
    for extra in ({"fflags": "nobuffer"}, {}):
        try:
            c = av.open(f"video={camera}", format="dshow", options={**mode.dshow_options(), **extra})
            break
        except Exception as e:
            last = e
    else:
        raise ModeError(f"the camera did not open with this mode ({last})")
    s = c.streams.video[0]
    problem = _verify(s.codec_context, mode)
    if problem:
        c.close()
        raise ModeError(problem)
    return c, s


def camera_frames(c, s, mode):
    """Yield (codec, payload_bytes, w, h, channels) from an opened camera."""
    if mode.kind == "mjpeg":
        for pkt in c.demux(s):
            if pkt.size:
                yield CODEC_JPEG, bytes(pkt), mode.w, mode.h, 3
        return
    bad_native = set()
    for frame in c.decode(s):
        name = frame.format.name
        if name in NATIVE and name not in bad_native:
            try:
                yield NATIVE[name], frame.to_ndarray().tobytes(), frame.width, frame.height, 2 if name != "nv12" else 1
                continue
            except Exception as e:
                print(f"native {name} export not supported here ({e}); converting to BGR instead")
                bad_native.add(name)
        yield CODEC_RAW, frame.to_ndarray(format="bgr24").tobytes(), frame.width, frame.height, 3


class Publisher:
    def __init__(self, sock):
        self.sock, self.fid, self.n, self.nbytes, self.t0 = sock, 0, 0, 0, time.time()

    def _sent(self, msg):
        self.sock.send(msg, copy=False)
        self.fid += 1
        self.n += 1
        self.nbytes += len(msg)
        if time.time() - self.t0 >= 5:
            dt = time.time() - self.t0
            print(f"{self.n / dt:.1f} fps   {self.nbytes / dt / 1e6:.2f} MB/s")
            self.n, self.nbytes, self.t0 = 0, 0, time.time()

    def send(self, codec, payload, w, h, ch=3):
        self._sent(pack_native(codec, payload, self.fid, time.time(), w, h, ch))

    def send_frame(self, frame, quality):
        self._sent(pack_frame(frame, self.fid, time.time(), quality))


def run_camera(a, pub):
    """PyAV/DirectShow path with menus, mode verification, retry and remembered settings."""
    saved_cam, saved_mode = load_settings()
    camera, mode = a.camera, None
    if any(v is not None for v in (a.width, a.height, a.fps)):
        mode = Mode("mjpeg", a.width or 1280, a.height or 720, float(a.fps or 30))
    if not a.select:
        camera = camera or saved_cam
        if mode is None and camera == saved_cam:
            mode = saved_mode
        if camera and mode and camera == saved_cam and mode == saved_mode:
            print(f"Using saved settings: {camera} | {mode.label()}\n  (run camera/publisher_windows.py with --select to choose again)")
    worked, retries = False, 0
    while True:
        if camera is None:
            camera = pick_camera(saved_cam)[0]
            mode = None
        if mode is None:
            mode = choose_mode(camera, a, saved_mode if camera == saved_cam else None)
            if mode is None:                       # "choose another camera"
                camera = None
                continue
        try:
            c, s = open_camera(camera, mode)
        except ModeError as e:
            if worked and retries < 20:            # it worked before: probably a temporary drop
                retries += 1
                print(f"camera not available ({e}); retry {retries}/20")
                time.sleep(1.0)
                continue
            print(f"\nMode not usable: {e}")
            a.rejected.add((camera, mode))
            mode = None
            continue
        print(f"Streaming '{camera}': {mode.label()}")
        try:
            with c:
                for codec, payload, w, h, ch in camera_frames(c, s, mode):
                    pub.send(codec, payload, w, h, ch)
                    if not worked:
                        worked, retries = True, 0
                        p = save_settings(camera, mode)
                        print(f"Working. Saved camera + mode to {p}" if p else "Working. (could not write the settings file)")
        except KeyboardInterrupt:
            raise
        except Exception as e:
            print(f"camera error: {e}")
        if worked and retries < 20:
            retries += 1
            print(f"camera stream ended; reopening ({retries}/20)")
            time.sleep(1.0)
        else:
            print("Could not get frames with this mode.")
            a.rejected.add((camera, mode))
            mode = None


def run_file(a, pub):
    """TEST ONLY: stream an MJPEG file instead of a camera."""
    import av
    n, t0 = 0, time.time()
    while True:
        with av.open(a.input) as c:
            s = c.streams.video[0]
            print(f"Streaming file {a.input}: {s.codec_context.width}x{s.codec_context.height} {s.codec_context.name}")
            for pkt in c.demux(s):
                if not pkt.size:
                    continue
                if a.pace:
                    delay = t0 + n / (a.fps or 30) - time.time()
                    if delay > 0:
                        time.sleep(delay)
                n += 1
                pub.send(CODEC_JPEG, bytes(pkt), s.codec_context.width, s.codec_context.height, 3)
        if not a.loop:
            return
        n, t0 = 0, time.time()


def run_opencv(a, pub):
    import cv2
    cap = cv2.VideoCapture(a.cv_index, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, a.width or 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, a.height or 720)
    cap.set(cv2.CAP_PROP_FPS, a.fps or 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open OpenCV camera index {a.cv_index}")
    q = a.quality if a.mode == "jpeg" else None
    try:
        while True:
            ok, frame = cap.read()
            if ok:
                pub.send_frame(frame, q)
    finally:
        cap.release()


# ======================================================================================= CLI
def list_devices(name=None):
    if name is None:
        names, source = get_dshow_devices()
        print(f"Cameras ({source}):")
        for i, n in enumerate(names):
            print(f"  [{i}] {n}")
        return
    import av
    text = _capture_ffmpeg_log(lambda: av.open(f"video={name}", format="dshow", options={"list_options": "true"}))
    modes = parse_dshow_modes(text)
    if modes:
        print(f"Modes for '{name}':")
        for m in modes:
            print("  " + m.label())
    else:
        print(text or f"No mode information returned for '{name}' (wrong name, or camera busy).")


def main():
    global DEBUG
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="list DirectShow cameras and exit")
    ap.add_argument("--list-options", metavar="CAMERA", help="list modes of a camera and exit")
    ap.add_argument("--select", action="store_true", help="ignore saved camera/mode and show the menus")
    ap.add_argument("--debug", action="store_true", help="print raw FFmpeg device/mode listings")
    ap.add_argument("--mode", choices=["passthrough", "raw", "jpeg"], default="passthrough",
                    help="passthrough = PyAV (default). raw/jpeg = OpenCV capture fallbacks")
    ap.add_argument("--camera", default=None, help="DirectShow device name; omit to use saved / choose from a menu")
    ap.add_argument("--cv-index", type=int, default=0, help="OpenCV index (raw/jpeg modes)")
    ap.add_argument("--width", type=int, default=None, help="request an MJPEG mode of this size (skips saved mode)")
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--fps", type=int, default=None)
    ap.add_argument("--quality", type=int, default=95, help="jpeg mode only")
    ap.add_argument("--endpoint", default="tcp://127.0.0.1:5555", help="where to connect (default) / bind (--listen)")
    ap.add_argument("--listen", action="store_true", help="bind instead of connect (needs inbound firewall rule)")
    ap.add_argument("--input", help="TEST ONLY: MJPEG file for PyAV instead of a camera")
    ap.add_argument("--pace", action="store_true", help="TEST ONLY: pace a file source at --fps")
    ap.add_argument("--loop", action="store_true", help="TEST ONLY: loop the file source")
    a = ap.parse_args()
    DEBUG = a.debug
    a.rejected, a.mode_cache = set(), {}

    if a.list:
        return list_devices()
    if a.list_options:
        return list_devices(a.list_options)

    if a.mode != "passthrough" and not a.input and a.camera is None:
        _, idx = pick_camera()
        a.cv_index = idx
        print(f"OpenCV camera index set to {idx} (assumes OpenCV and DirectShow list cameras in the same order)")

    sock = zmq.Context.instance().socket(zmq.PUB)
    sock.setsockopt(zmq.SNDHWM, 2)      # never queue more than 2 frames: drop instead of lagging
    sock.setsockopt(zmq.LINGER, 0)
    ep = a.endpoint.replace("127.0.0.1", "0.0.0.0") if a.listen and "127.0.0.1" in a.endpoint else a.endpoint
    (sock.bind if a.listen else sock.connect)(ep)
    print(f"{'Listening on' if a.listen else 'Publishing to'} {ep}   Ctrl+C to stop")
    pub = Publisher(sock)
    try:
        if a.input:
            run_file(a, pub)
        elif a.mode == "passthrough":
            run_camera(a, pub)
        else:
            run_opencv(a, pub)
    except KeyboardInterrupt:
        pass
    finally:
        sock.close(0)


if __name__ == "__main__":
    main()