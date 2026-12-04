#!/usr/bin/env python3
"""Detect and clear "stuck" keyboard keys on an X11 display (stdlib only).

WHY THIS EXISTS
---------------
Symptom seen in this container (WSL2 + WSLg / XWayland):

    cv2.imshow("test", img); cv2.waitKey(0)   # window vanishes instantly
    matplotlib windows close themselves a second after opening
    "the windows seem to have a very short timer"

That is not OpenCV and not your code. A KeyRelease can get lost (a GUI process
killed by `timeout`, an interrupted xdotool/XTEST automation, a WSLg focus
change), leaving the X server believing a key is still held down. From then on
the server sends auto-repeat KeyPress events (~25/s) to whichever window has
focus. OpenCV highgui treats 'q' (keysym 0x71, keycode 24) as "quit", so
cv2.waitKey(0) returns 113 immediately and the window is torn down before it
ever paints; matplotlib's keymap.quit does the same to plots.

Manual check:

    import ctypes
    l = ctypes.CDLL("libX11.so.6"); d = l.XOpenDisplay(b":0")
    keys = (ctypes.c_ubyte * 32)(); l.XQueryKeymap(d, keys)
    print([i for i in range(256) if keys[i//8] >> (i % 8) & 1])   # -> [24]

WHAT THIS DOES
--------------
Reads the logical keyboard state (XQueryKeymap) and synthesises the missing
KeyRelease for every key reported down that should not be, using XTEST. Nothing
on disk changes and no window is touched.

USAGE
-----
    scripts/xfix_stuck_keys.py               # report + release stuck keys
    scripts/xfix_stuck_keys.py --check       # report only (exit 1 if any stuck)
    scripts/xfix_stuck_keys.py --display :0  # explicit display
    scripts/xfix_stuck_keys.py --release 24  # force-release one keycode (debug)

Run it while you are NOT holding a key down: a genuine key held at that moment
is released too, and the next real press/release resynchronises it.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import os


class X11:
    """Minimal libX11 + libXtst binding (no third-party dependency)."""

    def __init__(self, display: str | None = None) -> None:
        x11_name = ctypes.util.find_library("X11") or "libX11.so.6"
        tst_name = ctypes.util.find_library("Xtst") or "libXtst.so.6"
        try:
            self.x11 = ctypes.CDLL(x11_name)
            self.tst = ctypes.CDLL(tst_name)
        except OSError as exc:
            raise SystemExit(f"cannot load X libraries ({exc}); is this an X session?")

        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.x11.XKeycodeToKeysym.restype = ctypes.c_ulong
        self.x11.XKeycodeToKeysym.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        self.x11.XKeysymToString.restype = ctypes.c_char_p
        self.x11.XKeysymToString.argtypes = [ctypes.c_ulong]
        self.x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.x11.XFlush.argtypes = [ctypes.c_void_p]
        self.x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]

        self.tst.XTestFakeKeyEvent.restype = ctypes.c_int
        self.tst.XTestFakeKeyEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong
        ]

        disp = display or os.environ.get("DISPLAY")
        if not disp:
            raise SystemExit("no DISPLAY set (pass --display :0)")
        self.display_name = disp
        self.dpy = self.x11.XOpenDisplay(disp.encode())
        if not self.dpy:
            raise SystemExit(f"cannot open X display {disp!r}")

    # -- state -------------------------------------------------------------
    def pressed_keycodes(self) -> list[int]:
        buf = ctypes.create_string_buffer(32)
        self.x11.XQueryKeymap(self.dpy, buf)
        raw = bytes(buf.raw)
        return [kc for kc in range(256) if raw[kc // 8] >> (kc % 8) & 1]

    def keysym_name(self, keycode: int) -> str:
        # index 0 = plain, 1 = shifted; letters live at index 0.
        keysym = 0
        for idx in (0, 1):
            keysym = self.x11.XKeycodeToKeysym(self.dpy, keycode, idx)
            if keysym:
                name = self.x11.XKeysymToString(keysym)
                if name:
                    return name.decode("ascii", "replace")
        return f"<keysym 0x{keysym:x}>" if keysym else "<unknown>"

    # -- action ------------------------------------------------------------
    def release(self, keycode: int) -> bool:
        ok = self.tst.XTestFakeKeyEvent(self.dpy, keycode, 0, 0)  # 0 == KeyRelease
        self.x11.XFlush(self.dpy)
        self.x11.XSync(self.dpy, 0)
        return ok != 0

    def close(self) -> None:
        try:
            self.x11.XSync(self.dpy, 0)
        except Exception:
            pass



def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="clear stuck X11 keys - see the module docstring for why")
    ap.add_argument("--display", default=None, help="X display to inspect (default: $DISPLAY)")
    ap.add_argument("--check", action="store_true", help="only report, release nothing")
    ap.add_argument("--release", type=int, action="append", metavar="KEYCODE",
                    help="also force-release this keycode (repeatable, debug)")
    args = ap.parse_args(argv)

    x = X11(args.display)
    try:
        stuck = x.pressed_keycodes()
        if not stuck:
            print(f"display {x.display_name}: no keys held down")
        else:
            print(f"display {x.display_name}: {len(stuck)} key(s) reported DOWN:")
            for kc in stuck:
                print(f"  keycode {kc:<3} = {x.keysym_name(kc)}")
        if args.check:
            return 1 if stuck else 0


        targets = list(dict.fromkeys(stuck + list(args.release or [])))
        for kc in targets:
            sent = x.release(kc)
            still = kc in x.pressed_keycodes()
            verdict = "cleared" if (sent and not still) else ("STILL DOWN" if still else "sent")
            print(f"release keycode {kc} ({x.keysym_name(kc)}): {verdict}")

        remaining = x.pressed_keycodes()
        print("final keyboard state:", "CLEAN" if not remaining else f"still down: {remaining}")
        return 1 if remaining else 0
    finally:
        x.close()


if __name__ == "__main__":
    raise SystemExit(main())

