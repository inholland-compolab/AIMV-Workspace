"""Run INSIDE the container. Binds tcp://*:5555 and shows the remote camera + latency/FPS.

    python viewer_demo.py                      # bind (default; Windows publisher connects to localhost:5555)
    python viewer_demo.py --host 172.28.0.1    # connect to a publisher started with --listen on Windows
    python viewer_demo.py --no-gui
"""
import argparse
import time

import cv2

from camcast import RemoteCamera


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--no-gui", action="store_true")
    a = ap.parse_args()

    cam = RemoteCamera(a.host, a.port)
    print(("Connected to " if a.host else "Waiting for publisher on ") + cam.endpoint)
    n, lat_sum, t0 = 0, 0.0, time.time()
    while True:
        # # all you need
        # ok, frame = cam.read()

        # extra info
        ok, frame, meta = cam.read_meta()

        if not ok:
            print("No frame yet (is the Windows publisher running? is port 5555 published in compose?)")
            continue

        n += 1; lat_sum += meta.latency_ms
        if time.time() - t0 >= 2:
            print(f"{n / (time.time() - t0):5.1f} fps   avg one-way latency {lat_sum / n:5.1f} ms   "
                  f"{meta.width}x{meta.height}   {'MJPEG/JPEG' if meta.codec else 'raw'}")
            n, lat_sum, t0 = 0, 0.0, time.time()
            
        if not a.no_gui:
            cv2.imshow("remote camera", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break


if __name__ == "__main__":
    main()
