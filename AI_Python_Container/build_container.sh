#!/usr/bin/env bash
# Builds the image for one backend and starts the container.
#   ./build_container.sh                  auto-detect: NVIDIA, then AMD, else CPU
#   ./build_container.sh --backend cpu    force a backend (nvidia | amd | cpu)
# Works on native Linux and inside WSL2 (the .ps1 wrappers call it there).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

usage() {
    cat <<'USAGE'
Usage: ./build_container.sh [--backend auto|nvidia|amd|cpu]

  auto    (default) NVIDIA if nvidia-smi works, else AMD if /dev/kfd exists, else CPU
  nvidia  NVIDIA GPU  (needs NVIDIA driver + NVIDIA Container Toolkit, or WSL2 GPU support)
  amd     AMD GPU     (needs native Linux with the amdgpu driver; not available in WSL2)
  cpu     no GPU
USAGE
}

die()  { echo "ERROR: $*" >&2; exit 1; }
warn() { echo "WARNING: $*" >&2; }
is_wsl() { grep -qi microsoft /proc/version 2>/dev/null; }

backend=auto
while [ $# -gt 0 ]; do
    case "$1" in
        -b|--backend) [ $# -ge 2 ] || die "--backend needs a value"; backend="$2"; shift 2 ;;
        -h|--help)    usage; exit 0 ;;
        *)            usage >&2; exit 2 ;;
    esac
done

command -v docker >/dev/null 2>&1 \
    || die "docker not found. Install Docker Engine (or Docker Desktop with WSL integration)."
docker compose version >/dev/null 2>&1 \
    || die "'docker compose' (Compose v2 plugin) not found."

detect_backend() {
    if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
        echo nvidia
    elif [ -e /dev/kfd ] && [ -e /dev/dri ]; then
        echo amd
    else
        echo cpu
    fi
}

if [ "$backend" = auto ]; then
    backend="$(detect_backend)"
    echo "Auto-detected backend: $backend"
else
    echo "Using backend: $backend"
fi

case "$backend" in
    nvidia)
        command -v nvidia-smi >/dev/null 2>&1 \
            || warn "nvidia-smi not found on this host; the GPU may not be visible to Docker." ;;
    amd)
        if [ ! -e /dev/kfd ]; then
            if is_wsl; then
                die "AMD GPUs are not exposed to Docker inside WSL2 (no /dev/kfd). Use '--backend cpu' here, or run the project on native Linux for AMD GPU support."
            fi
            die "/dev/kfd not found: the amdgpu driver is not loaded or no supported AMD GPU is present. Use '--backend cpu' to continue without a GPU."
        fi ;;
    cpu) ;;
    *) die "Unknown backend '$backend' (use auto, nvidia, amd or cpu)." ;;
esac

# --- .env: tells "docker compose" which files to combine -------------------------
set_env() {   # set_env KEY VALUE  - update or append one line, keep the rest
    local key="$1" value="$2"
    { [ -f .env ] && grep -v "^${key}=" .env || true; echo "${key}=${value}"; } > .env.tmp
    mv .env.tmp .env
}

if [ ! -f .env ]; then
    cat > .env <<'ENVFILE'
# Local settings for "docker compose". The COMPOSE_* lines are managed by build_container.sh.
# Optional overrides (uncomment and edit):
#PROJECT_DIR=../PythonProjects      # host folder mounted at /workspace/PythonProjects
#HSA_OVERRIDE_GFX_VERSION=10.3.0    # AMD only: for GPUs ROCm does not officially support
ENVFILE
fi

files="compose.yaml"
[ "$backend" = cpu ] || files="$files:compose.$backend.yaml"
set_env COMPOSE_PATH_SEPARATOR ":"
set_env COMPOSE_FILE "$files"

# Create bind-mount folders as the current user (Docker would create them as root).
project_dir="$(sed -n 's/^PROJECT_DIR=//p' .env | tail -n 1)"
mkdir -p workspace "${project_dir:-../PythonProjects}"

echo "Building image for backend '$backend' ..."
docker compose build

exec bash ./run_container.sh
