#!/bin/bash
# Creates / updates the Python virtualenv (stored in the /opt/venv volume) and
# then runs the container command. Backend comes from the BACKEND env var that
# is baked into the image (nvidia | amd | cpu).
set -euo pipefail

VENV="${VIRTUAL_ENV:-/opt/venv}"
BACKEND="${BACKEND:-cpu}"
REQ_DIR="${REQUIREMENTS_DIR:-/opt/requirements}"
READY_FILE=/tmp/.container-ready
STAMP_FILE="$VENV/.initialized"
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf

log() { echo "[entrypoint] $*"; }

rm -f "$READY_FILE"

case "$BACKEND" in
    nvidia)  TF_REQ="$REQ_DIR/tensorflow-nvidia.txt" ;;
    amd|cpu) TF_REQ="$REQ_DIR/tensorflow-cpu.txt" ;;
    *) log "ERROR: unknown BACKEND '$BACKEND' (expected nvidia, amd or cpu)"; exit 1 ;;
esac
TORCH_REQ="$REQ_DIR/pytorch-$BACKEND.txt"
COMMON_REQ="$REQ_DIR/common.txt"

# Fingerprint of "which backend + which requirement files" the venv was built from.
STAMP="$BACKEND:$(cat "$TORCH_REQ" "$COMMON_REQ" "$TF_REQ" | sha256sum | cut -c1-16)"

if [ "$(cat "$STAMP_FILE" 2>/dev/null || true)" != "$STAMP" ]; then
    # A venv built for another backend has the wrong torch/tensorflow flavour: start clean.
    if [ -f "$STAMP_FILE" ] && [ "$(cut -d: -f1 "$STAMP_FILE")" != "$BACKEND" ]; then
        log "Backend changed ($(cut -d: -f1 "$STAMP_FILE") -> $BACKEND): rebuilding the Python environment."
        find "$VENV" -mindepth 1 -delete
    fi

    log "Installing Python packages for backend '$BACKEND' (first run: several minutes and several GB)..."
    export PIP_PROGRESS_BAR=off PIP_DISABLE_PIP_VERSION_CHECK=1
    python3 -m venv "$VENV"
    python -m pip install --upgrade pip
    # PyTorch goes first and in its own call: its --index-url would otherwise apply to every package.
    python -m pip install -r "$TORCH_REQ"
    python -m pip install -r "$COMMON_REQ" -r "$TF_REQ"

    # OpenCV's bundled Qt needs a font, or highgui windows print warnings.
    SITE_PACKAGES="$(python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
    mkdir -p "$SITE_PACKAGES/cv2/qt/fonts"
    cp "$FONT" "$SITE_PACKAGES/cv2/qt/fonts/" || log "WARNING: could not copy $FONT (OpenCV GUI text may look wrong)"

    echo "$STAMP" > "$STAMP_FILE"
    log "Python environment ready."
fi

# Quick, cheap hint about GPU pass-through (the real test is: check-gpu).
case "$BACKEND" in
    nvidia)
        if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L 2>/dev/null; then :; else
            log "WARNING: no NVIDIA GPU visible inside the container - PyTorch/TensorFlow will fall back to the CPU."
        fi ;;
    amd)
        if [ -e /dev/kfd ]; then log "AMD GPU device /dev/kfd is present."; else
            log "WARNING: /dev/kfd is missing inside the container - PyTorch will fall back to the CPU."
        fi ;;
    cpu) log "CPU backend: no GPU is used." ;;
esac

touch "$READY_FILE"
exec "$@"
