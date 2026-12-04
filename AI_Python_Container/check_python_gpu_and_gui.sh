#!/usr/bin/env bash
# Verifies the GPU stack (PyTorch, TensorFlow) and the OpenCV GUI.
# Inside the container:  check-gpu [--no-gui]
# From the host:         ./run_container.sh --check

# No "set -e": every section should run, then we print a summary.
set -uo pipefail

RUN_GUI=1
[ "${1:-}" = "--no-gui" ] && RUN_GUI=0
FAILED=0

section() {
    echo
    echo "========================================="
    echo " $1"
    echo "========================================="
}

section "PYTORCH  (backend: ${BACKEND:-unknown})"
python - <<'PY' || FAILED=1
import os, sys
import torch

backend = os.environ.get("BACKEND", "unknown")

print(f"PyTorch version : {torch.__version__}")
print(f"CUDA build      : {torch.version.cuda}")   # set on NVIDIA builds
print(f"ROCm/HIP build  : {torch.version.hip}")    # set on AMD builds
print(f"GPU available   : {torch.cuda.is_available()}")  # True for ROCm as well

if torch.cuda.is_available():
    print(f"GPU             : {torch.cuda.get_device_name(0)}")
    try:
        x = torch.randn(1024, 1024, device="cuda")
        (x @ x).sum().item()
        print("GPU compute     : OK (1024x1024 matmul)")
    except Exception as e:
        print(f"GPU compute     : FAILED - {e}")
        sys.exit(2)
else:
    print("No GPU visible to PyTorch - it will run on the CPU.")
    if backend in ("nvidia", "amd"):
        print(f"WARNING: this is the '{backend}' image, so a GPU was expected.")
        print("         See README > Troubleshooting.")
        sys.exit(2)
PY

section "TENSORFLOW"
TF_CPP_MIN_LOG_LEVEL=3 python - <<'PY' || FAILED=1
import os, sys
import tensorflow as tf

backend = os.environ.get("BACKEND", "unknown")
gpus = tf.config.list_physical_devices("GPU")

print(f"TensorFlow version : {tf.__version__}")
print(f"GPUs               : {[g.name for g in gpus] or 'none (CPU)'}")

if backend == "nvidia" and not gpus:
    print("WARNING: NVIDIA image, but TensorFlow sees no GPU.")
    sys.exit(2)
if backend in ("amd", "cpu"):
    print("(TensorFlow is CPU-only on this backend - expected.)")
PY

section "OpenCV GUI"
if [ "$RUN_GUI" -eq 0 ]; then
    echo "Skipped (--no-gui)."
elif [ -z "${DISPLAY:-}" ]; then
    echo "Skipped: DISPLAY is not set in the container."
else
    echo "A window should appear. Close it or press a key to continue."
    echo
    python - <<'PY' || { echo "GUI test FAILED - see README > Troubleshooting."; FAILED=1; }
import cv2
import numpy as np

img = np.zeros((600, 600, 3), dtype=np.uint8)

cv2.putText(
    img,
    "OpenCV GUI Works",
    (50, 300),
    cv2.FONT_HERSHEY_SIMPLEX,
    1,
    (0, 255, 0),
    2
)

cv2.imshow("OpenCV GUI Test", img)
cv2.waitKey(0)
cv2.destroyAllWindows()

print("OpenCV GUI test completed successfully.")
PY
fi

echo
echo "========================================="
if [ "$FAILED" -eq 0 ]; then
    echo " ALL TESTS PASSED"
else
    echo " SOME TESTS FAILED (see above)"
fi
echo "========================================="
exit "$FAILED"
