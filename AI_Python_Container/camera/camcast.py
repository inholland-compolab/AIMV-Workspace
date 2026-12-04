"""Shared protocol + consumer-side camera for the Windows -> WSL/Docker camera bridge.

Copy this file to BOTH sides (Windows publisher folder and the container project).

Wire format: ONE ZeroMQ message per frame (needed so ZMQ_CONFLATE can drop stale frames):
    [22-byte header][payload]
    header = <double ts, u32 frame_id, u32 w, u32 h, u8 channels, u8 codec>
    codec 0 = raw BGR pixels (HxWx3)      codec 1 = a JPEG image (= one MJPEG packet straight from the camera)
    codec 2 = YUYV 4:2:2 (HxWx2)          codec 3 = NV12 ((H*3/2)xW)          codec 4 = UYVY 4:2:2 (HxWx2)
    Codecs 2-4 are the camera's native raw formats: no conversion on Windows, converted with
    cv2.cvtColor in the container (the same conversion OpenCV's own V4L2 backend uses).

Connection direction (default): the CONSUMER BINDS, the Windows PUBLISHER CONNECTS OUT to
localhost. No inbound Windows firewall rule / admin rights needed.
"""
from __future__ import annotations

import os
import struct
import time
from dataclasses import dataclass

import cv2
import numpy as np
import zmq

HEADER = struct.Struct("<dIIIBB")
CODEC_RAW = 0
CODEC_JPEG = 1
CODEC_YUYV = 2
CODEC_NV12 = 3
CODEC_UYVY = 4

_AV_CTX = None


@dataclass
class FrameMeta:
    timestamp: float
    frame_id: int
    width: int
    height: int
    channels: int
    codec: int

    @property
    def latency_ms(self) -> float:
        """Approx. one-way latency (Windows and WSL wall clocks are synced, but not perfectly)."""
        return (time.time() - self.timestamp) * 1000.0


def pack_raw(frame: np.ndarray, frame_id: int, ts: float) -> bytes:
    h, w = frame.shape[:2]
    c = 1 if frame.ndim == 2 else frame.shape[2]
    return HEADER.pack(ts, frame_id & 0xFFFFFFFF, w, h, c, CODEC_RAW) + np.ascontiguousarray(frame).tobytes()


def pack_native(codec: int, payload, frame_id: int, ts: float, w: int, h: int, channels: int = 3) -> bytes:
    """Header + payload for any codec (payload = bytes/bytearray/memoryview)."""
    return HEADER.pack(ts, frame_id & 0xFFFFFFFF, w, h, channels, codec) + bytes(payload)


def pack_jpeg_bytes(jpeg: bytes, frame_id: int, ts: float, w: int = 0, h: int = 0) -> bytes:
    """Wrap an already-encoded JPEG / MJPEG packet WITHOUT touching its bytes."""
    return HEADER.pack(ts, frame_id & 0xFFFFFFFF, w, h, 3, CODEC_JPEG) + jpeg


def pack_frame(frame: np.ndarray, frame_id: int, ts: float, jpeg_quality: int | None = None) -> bytes:
    """Encode a decoded frame (re-encode as JPEG if jpeg_quality is given, else send raw)."""
    if not jpeg_quality:
        return pack_raw(frame, frame_id, ts)
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)])
    if not ok:
        raise RuntimeError("JPEG encode failed")
    h, w = frame.shape[:2]
    return pack_jpeg_bytes(buf.tobytes(), frame_id, ts, w, h)


def _decode_with_av(data: bytes) -> np.ndarray | None:
    """Fallback decoder. Many UVC cameras emit MJPEG frames without Huffman tables, which some
    libjpeg builds reject; FFmpeg's MJPEG decoder (via PyAV) handles those."""
    global _AV_CTX
    try:
        import av
    except ImportError:
        return None
    if _AV_CTX is None:
        _AV_CTX = av.CodecContext.create("mjpeg", "r")
        _AV_CTX.thread_count = 1  # no frame-threading => no added frame delay
    try:
        frames = _AV_CTX.decode(av.Packet(data))
    except Exception:
        return None
    return frames[0].to_ndarray(format="bgr24") if frames else None


def decode_jpeg(data: np.ndarray | bytes) -> np.ndarray | None:
    buf = np.frombuffer(data, dtype=np.uint8) if isinstance(data, (bytes, bytearray, memoryview)) else data
    frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if frame is None:
        frame = _decode_with_av(bytes(buf))
    return frame


def unpack_frame(msg: bytes) -> tuple[np.ndarray | None, FrameMeta]:
    ts, fid, w, h, c, codec = HEADER.unpack_from(msg, 0)
    buf = np.frombuffer(msg, dtype=np.uint8, offset=HEADER.size)
    if codec == CODEC_JPEG:
        frame = decode_jpeg(buf)
        if frame is not None:
            h, w = frame.shape[:2]
            c = 1 if frame.ndim == 2 else frame.shape[2]
    elif codec == CODEC_YUYV:
        frame, c = cv2.cvtColor(buf.reshape(h, w, 2), cv2.COLOR_YUV2BGR_YUY2), 3
    elif codec == CODEC_UYVY:
        frame, c = cv2.cvtColor(buf.reshape(h, w, 2), cv2.COLOR_YUV2BGR_UYVY), 3
    elif codec == CODEC_NV12:
        frame, c = cv2.cvtColor(buf.reshape(h * 3 // 2, w), cv2.COLOR_YUV2BGR_NV12), 3
    else:
        frame = buf.reshape((h, w) if c == 1 else (h, w, c)).copy()
    return frame, FrameMeta(ts, fid, w, h, c, codec)


class RemoteCamera:
    """Drop-in-ish replacement for cv2.VideoCapture:  ok, frame = cam.read()

    RemoteCamera()                      -> BIND on tcp://*:5555 (default, use with the Windows publisher
                                           connecting to localhost:5555 through the published container port)
    RemoteCamera(host="172.x.x.1")      -> CONNECT to a publisher that is bound on the Windows side
    $CAMERA_HOST set                    -> same as passing host=
    """

    def __init__(self, host: str | None = None, port: int | None = None, timeout_ms: int = 2000):
        host = host or os.environ.get("CAMERA_HOST") or None
        port = port or int(os.environ.get("CAMERA_PORT", "5555"))
        self._sock = zmq.Context.instance().socket(zmq.SUB)
        self._sock.setsockopt(zmq.CONFLATE, 1)      # keep only the newest frame (set BEFORE bind/connect)
        self._sock.setsockopt(zmq.RCVTIMEO, timeout_ms)
        self._sock.setsockopt(zmq.LINGER, 0)
        self._sock.setsockopt(zmq.SUBSCRIBE, b"")
        if host:
            self.endpoint = f"tcp://{host}:{port}"
            self._sock.connect(self.endpoint)
        else:
            self.endpoint = f"tcp://*:{port}"
            self._sock.bind(self.endpoint)

    def read_meta(self) -> tuple[bool, np.ndarray | None, FrameMeta | None]:
        try:
            msg = self._sock.recv()
        except zmq.Again:
            return False, None, None
        frame, meta = unpack_frame(msg)
        return frame is not None, frame, meta

    def read(self) -> tuple[bool, np.ndarray | None]:
        ok, frame, _ = self.read_meta()
        return ok, frame

    def isOpened(self) -> bool:
        return not self._sock.closed

    def release(self) -> None:
        self._sock.close(0)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()
