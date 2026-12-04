# Project Information: Cross-Platform Docker Container Configuration

## Overview

This project provides pre-configured Docker containers for students to work with AI/ML tools, label annotation, and LLM inference — on Windows with WSL2 (distro **`Ubuntu-24.04`**) or on native Linux. One base image definition is layered per GPU backend (`cpu`, `nvidia`, `amd`), so the same compose files serve every machine. All configurations handle the Windows/WSL/Linux triad with automatic path conversion, backend detection, and environment normalization.

Student work lives in one folder next to the container folders: `PythonProjects/` — code **and** data. It is mounted into the AI container at `/workspace/PythonProjects`, and Label Studio mounts its subfolder `PythonProjects/datasets/label-studio/data` at `/label-studio/data`, so an image can be rebuilt or removed without touching student work. (There used to be a separate top-level `Datasets/` folder; it now lives inside `PythonProjects/datasets`.)

All paths in this document are relative to the course folder **`AIMV-Workspace`**, which is the production name for this workspace. It can live anywhere, but keep it close to the root of a disk (`C:\AIMV-Workspace`, `~/AIMV-Workspace`) and free of spaces and non-ASCII characters: several scripts and Docker commands do not quote paths correctly and break on them.

## Directory Structure

### 1. `AI_Python_Container/` - Primary AI/ML Student Environment

| File | Description |
|------|-------------|
| `compose.yaml` | **Base (CPU-only)** student service: image/container `student-cpu`, port `8888:8888`, `ipc: host`, X11/Wayland env (`DISPLAY`, `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR`) plus `/tmp/.X11-unix` and `/mnt/wslg` mounts, volumes for the venv (`python-packages`), `./workspace:/workspace` and `${PROJECT_DIR:-../PythonProjects}:/workspace/PythonProjects`, and a healthcheck on `/tmp/.container-ready` (healthy = Python environment installed) |
| `compose.nvidia.yaml` | Overlay merged by `build_container.sh`: `BASE_IMAGE=nvidia/cuda:13.2.1-cudnn-devel-ubuntu24.04`, `gpus: all`, `!override` ports `8889:8888`, container `student-nvidia` |
| `compose.amd.yaml` | Overlay for native Linux AMD GPUs: `/dev/kfd` + `/dev/dri`, `seccomp=unconfined`, optional `HSA_OVERRIDE_GFX_VERSION`, `!override` ports `8890:8888`, container `student-amd` (WSL2 exposes no `/dev/kfd`, so Windows falls back to `cpu`) |
| `.env` | Written by `build_container.sh`: `COMPOSE_PATH_SEPARATOR=:` + `COMPOSE_FILE=compose.yaml[:compose.<backend>.yaml]` (no overlay for `cpu`), which is how every later `docker compose` command finds the right backend. Side effect: an explicit `COMPOSE_FILE` disables Compose's auto-merge of `compose.override.yaml`, so on native Linux that file has to be appended to the list by hand (`MANUAL_Linux.md` Step 2.1) |
| `Dockerfile` | Base image comes from the `BASE_IMAGE` build arg (ubuntu24.04 / CUDA / ROCm), installs Python, pip, build essentials, OpenCV, GTK, FFmpeg, etc., and installs `check_python_gpu_and_gui.sh` as `check-gpu` |
| `requirements/` | Package lists consumed by `entrypoint.sh`, split per backend: `common.txt` (opencv, ultralytics, jupyterlab, pandas, scikit-learn, tensorboard, ...), `pytorch-cpu.txt` / `pytorch-nvidia.txt` (`--index-url .../whl/cu132`) / `pytorch-amd.txt` (`.../whl/rocm7.2`), plus `tensorflow-nvidia.txt` (`tensorflow[and-cuda]==2.20.0`) and `tensorflow-cpu.txt` (used for the cpu **and** amd backends - PyPI has no ROCm build) |
| `build_container.ps1` | PowerShell front-end: asks for a backend (`auto`/`nvidia`/`amd`/`cpu`), converts its own folder with `wslpath`, and runs `bash ./build_container.sh --backend <x>` inside WSL (`-Distro`, default **`Ubuntu`**) |
| `run_container.ps1` | PowerShell front-end: same hand-over to `bash ./run_container.sh` inside WSL (`-Distro`, default **`Ubuntu-24.04`**), then waits for the healthcheck; `-t` opens a shell, `-c` runs `check-gpu` |
| `build_container.sh` / `run_container.sh` | The real logic (usable on any Linux/WSL shell): record the backend in `.env`, create `workspace` + project folder, build, `docker compose up -d`, wait until `/tmp/.container-ready` exists while tailing the log |
| `check_python_gpu_and_gui.sh` | Verification: PyTorch GPU availability (CUDA/ROCm) + device name + OpenCV GUI test (creates window "OpenCV GUI Test"); installed in the image as `check-gpu` |
| `entrypoint.sh` | Automatic venv creation at `$VIRTUAL_ENV`, pip install of the backend's `requirements/pytorch-<backend>.txt` first, then `common.txt` + `tensorflow-<backend>.txt`; stamps `/opt/venv/.initialized` and rebuilds the venv when the backend changes; DejaVu Sans fonts copy for OpenCV Qt; finally writes `/tmp/.container-ready`, the flag the healthcheck waits for |

### 2. `Label_Studio/` - Annotation Tool Configuration

| File | Description |
|------|-------------|
| `compose.yaml` | Label Studio service (`heartexlabs/label-studio:latest`), port `9089:8080`, data volume `../PythonProjects/datasets/label-studio/data:/label-studio/data`, custom `ai-network`, commented-out ML backends (SAM, Grounding DINO, EasyOCR, Tesseract) |
| `.env` | Contains `LABEL_STUDIO_API_KEY=` (to be filled after startup) |
| `start-label-studio.ps1` | Starts containers, waits for readiness, auto-logs in as `admin@local.test`/`admin1234`, configures API token, opens browser; creates `..\PythonProjects\datasets\label-studio\data\files` |
| `stop-label-studio.ps1` | `docker compose down` |
| `export-yolo-dataset.ps1` | Exports project as `YOLO_WITH_IMAGES`, splits train/val (default 80/20), writes `data.yaml` with path/train/val/names, cleans up temp files; writes under `..\PythonProjects\datasets\label-studio\data\datasets`. `-ContainerMountPath` (default `/workspace/datasets`) is written into `data.yaml` as `path:` — pass `/workspace/PythonProjects/datasets/label-studio/data/datasets` so the AI container can read it |
| `README.txt` | Setup: ensure Docker Desktop running, run `start-label-studio.ps1` (may need `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`). Use: browser at localhost:9089, login `admin@local.test`/`admin1234`, put images in `..\PythonProjects\datasets\label-studio\data\files`. Stop: run `stop-label-studio.ps1` |

### 3. `llama_container/` - LLM Inference Environment

| File | Description |
|------|-------------|
| `create_llama_container.ps1` | Checks `nvidia-smi`; if GPU found uses `ghcr.io/ggml-org/llama.cpp:server-cuda`, else `ghcr.io/ggml-org/llama.cpp:server`. Runs with `--gpus all`, port mapping, mounts `PWD/models:/models` |
| `Dockerfile.llama` | FROM `nvidia/cuda:13.0.0-cudnn-devel-ubuntu24.04`, installs git/cmake/curl, clones `ggml-org/llama.cpp`, builds with `-DGGML_CUDA=ON`, EXPOSE 8080 |
| `models/` | Directory for model files (gguf format, e.g., `Qwen3-8B-Q6_K.gguf`) |

### 4. `PythonProjects/` - Student Project Workspace (the folder students edit)

| Path | Description |
|------|-------------|
| `test_env/` | The smoke tests run in class, always invoked from the project root: `test.py` (PyTorch + GPU flag + OpenCV window), `imshow_test.py` (X11 window + keyboard), `opencv_matplotlib_show.py` (OpenCV + matplotlib through Tk), `training_test.py` (Keras CNN on the bundled CIFAR-10 archive → `cifar10_model.keras`), `inference_test.py` (predictions grid), plus `broken_opencv_matplotlib_example.py` that demonstrates the Qt/`xcb` clash |
| `scripts/` | Maintenance helpers: `env_fix.sh` (+ PowerShell wrapper `env-fix.ps1`) for the tf.keras import index, stuck X11 keys and the matplotlib Tk backend; `xfix_stuck_keys.py`, `fix_tf_keras_indexing.sh`, `auto_install_python_extension.sh` |
| `datasets/` | All data: `label-studio/data/` (Label Studio database + uploads) and e.g. `cifar-10-python_extracted/` used by the tests |
| `CourseContent/` | Course examples moved here from `AI_Python_Container/workspace`: `MNIST/`, `Vision/` (SpeedDial, Aruco markers), `YoloPAPI/`, `tools/` |
| `.vscode/settings.json` | Points the interpreter at `/opt/venv/bin/python` so an attached Dev Containers window is configured out of the box |
| compose mount | `${PROJECT_DIR:-../PythonProjects}:/workspace/PythonProjects` - the single project folder seen by the container; set `PROJECT_DIR` in `AI_Python_Container/.env` to use another code folder |

### 5. `PythonProjects/datasets/label-studio/` - Annotation Data (moved from top-level `Datasets/`)

| Path | Description |
|------|-------------|
| `data/` | Whole Label Studio data folder (database + uploads); host side of `/label-studio/data`. It lives inside the project folder so code and data travel together, and it survives a rebuild of the compose folder |
| `data/files/` | Images to label - Local storage path inside Label Studio is `/label-studio/data/files` |
| `data/datasets/<name>/` | Exported YOLO datasets (`data.yaml`, `images/train|val`, `labels/train|val`) written by `export-yolo-dataset.ps1`; already visible to the AI container at `/workspace/PythonProjects/datasets/label-studio/data/datasets/<name>` |

### 6. Utility Scripts

| File | Description |
|------|-------------|
| `Usefull commands.txt` | Copy-paste one-liners for students (torch/CUDA check, the `test_env/` scripts, `env_fix.sh`, Jupyter, YOLO training) |
| `verify_docker_settings.ps1` | Windows health check: finds a WSL distro (`Ubuntu-24.04`), verifies Docker Desktop WSL integration for it, then runs `docker info` inside the distro; starts Docker Desktop if needed and exits with a distinct code per failure type |
| `linux_verify_docker_settings.sh` | The same check for native Linux: Docker daemon, compose plugin, `docker` group membership, NVIDIA Container Toolkit, X11/Wayland variables |

## Where Student Files Should Be Created

Everything a student creates must land in a folder that is mounted from the host, otherwise it disappears when the container or its volume is removed.

| What | Host path (relative to `AIMV-Workspace`) | Container path |
|------|------------------------------------------|----------------|
| Code, notebooks, trained weights, downloads | `PythonProjects/` | `/workspace/PythonProjects` |
| Images to label / exported YOLO datasets | `PythonProjects/datasets/label-studio/data/files` / `PythonProjects/datasets/label-studio/data/datasets/<name>/` | `/label-studio/data/files` / `/label-studio/data/datasets/<name>/` (Label Studio) and `/workspace/PythonProjects/datasets/...` (AI container) |
| Scratch data shared with the AI container | `AI_Python_Container/workspace/` | `/workspace` |
| LLM model files (`.gguf`) | `llama_container/models/` | `/models` |
| Python packages | *named Docker volume* | `/opt/venv` - never store work here |

Rule of thumb: notebooks and scripts write into `/workspace/PythonProjects`, and so do datasets (`/workspace/PythonProjects/datasets`). Files written to `/tmp`, `/root` or `/opt/venv` inside a container are lost when it is removed (`docker compose down -v` wipes the venv volume).

## Backend-Dependent Python Environments (`cpu` / `nvidia` / `amd`)

There is **no single Python environment**. `build_container.sh` selects a backend (auto-detect: NVIDIA, then AMD, else CPU; or force it with `--backend <name>`) and the installed packages, base image and container name all follow from that choice.

| Backend | Compose files combined (`COMPOSE_FILE` in `AI_Python_Container/.env`) | Image / container name | PyTorch source (`requirements/pytorch-<backend>.txt`) | TensorFlow | GPU devices passed to the container |
|---------|------------------------------------------------------------------------|------------------------|--------------------------------------------------------|------------|--------------------------------------|
| `cpu` | `compose.yaml` | `student-cpu` | `https://download.pytorch.org/whl/cpu` | `tensorflow-cpu==2.20.0` | none |
| `nvidia` | `compose.yaml:compose.nvidia.yaml` | `student-nvidia` | `https://download.pytorch.org/whl/cu132` | `tensorflow[and-cuda]==2.20.0` | `gpus: all`; base image `nvidia/cuda:13.2.1-cudnn-devel-ubuntu24.04` |
| `amd` | `compose.yaml:compose.amd.yaml` | `student-amd` | `https://download.pytorch.org/whl/rocm7.2` | CPU build (PyPI has no ROCm wheel, so TensorFlow runs on the CPU while PyTorch uses the GPU) | `/dev/kfd`, `/dev/dri`, `seccomp=unconfined`, optional `HSA_OVERRIDE_GFX_VERSION` |

- `.env` records the choice (`COMPOSE_PATH_SEPARATOR=:` plus `COMPOSE_FILE=compose.yaml:compose.<backend>.yaml`), so a plain `docker compose up -d` reuses the same backend until `build_container.sh` is run again.
- `entrypoint.sh` fingerprints "backend + requirement files" into `/opt/venv/.initialized`. Changing backend wipes and rebuilds that venv, so hand-installed packages are lost - keep them in `requirements/common.txt`.
- Windows + AMD: WSL2 does not expose `/dev/kfd`, so `build_container.sh` refuses `amd` there and tells the user to use `--backend cpu`; AMD GPU support needs native Linux.
- Because the container name follows the backend, VS Code's *Attach to Running Container* list shows `student-cpu`, `student-nvidia` or `student-amd` - never a fixed `student-cuda`.

## Cross-Platform Compatibility Patterns

| Pattern | Implementation |
|---------|---------------|
| **WSL Path Bridging** | `build_container.ps1` / `run_container.ps1` convert their own Windows folder to a Linux path via `wsl.exe -d <Distro> -- wslpath -u "$winPath"` (`-Distro`: `Ubuntu` for build, `Ubuntu-24.04` for run) and then call the matching `.sh` script inside WSL |
| **GPU Detection & Fallback** | AI container: backend chosen once by `build_container.sh --backend auto\|nvidia\|amd\|cpu`, recorded in `.env` (`COMPOSE_FILE`), applied by the matching overlay (`gpus: all` + CUDA base, or `/dev/kfd`+`/dev/dri`); Llama container: `nvidia-smi` check → CUDA vs. CPU image selection |
| **Environment Variable Normalization** | `compose.yaml` sets `DISPLAY`, `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR` (with `${VAR:-default}` fallbacks) and mounts `/tmp/.X11-unix` + `/mnt/wslg` for GUI access under WSLg; on native Linux those mounts need an override (see `MANUAL_Linux.md` Step 2.1) |
| **Persistent Data Volumes** | Volume mounts (`./workspace`, `${PROJECT_DIR:-../PythonProjects}`, `python-packages` for `/opt/venv`, Label Studio's `../PythonProjects/datasets/label-studio/data`, model mounts) ensure data survives container restarts |
| **Network Isolation** | Custom `ai-network` enables container-to-container communication (Label Studio + ML backends) |
| **Execution Policy Workarounds** | PowerShell scripts handle `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| **Portable Configuration** | `.env` files and environment variables in `compose.yaml` allow configuration without code changes |
| **Path Conversion in PS1 scripts** | Both `run_container.ps1` and `start-label-studio.ps1` use `$PWD.Path -replace '\\\\', '/'` then `wslpath -u` for WSL conversion |

## Student-Facing Workflows

1. **AI/ML Workstation**: `build_container.ps1` (once — picks the backend) → `run_container.ps1` every day; it waits until the healthcheck reports *healthy*, then VS Code attaches to `student-cpu` / `student-nvidia` / `student-amd` and opens `/workspace/PythonProjects`. Jupyter is started by hand and listens on host port 8888 / 8889 / 8890 depending on the backend.

2. **Environment check & repair**: from `/workspace/PythonProjects` run `python test_env/test.py` (and `training_test.py` → `inference_test.py`), then `bash scripts/env_fix.sh` once per fresh environment to fix the tf.keras import index, stuck X11 keys and the matplotlib Tk backend.

3. **Label Annotation**: Run `start-label-studio.ps1` → brings up Label Studio UI at localhost:9089, auto-configures login, enables YOLO dataset export via script or UI (images in/out of `PythonProjects/datasets/label-studio/data`)

4. **LLM Playground**: Run `create_llama_container.ps1` → starts llama.cpp server with automatic GPU/CPU selection based on host hardware

5. **Verification**: Run `verify_docker_settings.ps1` → checks WSL2, the Docker Desktop integration for `Ubuntu-24.04`, and that the daemon answers inside the distro

## Key Design Decisions

- **Windows-first, Linux-aware**: the `.ps1` scripts assume Windows + WSL2 + Docker Desktop and only convert paths; all real logic lives in the `.sh` scripts, so native Linux uses the same compose files (with a GUI override — see `MANUAL_Linux.md`)
- **Automatic GPU handling**: No manual image selection needed — `build_container.sh --backend auto` detects hardware, records the choice in `.env`, and every later Compose command reuses it; unsupported hardware (AMD under WSL2) falls back to `cpu`
- **Persistent data**: Volumes ensure student work survives container restarts/reboots, and because Label Studio's data sits inside `PythonProjects/datasets`, code + data move as one folder
- **GUI over WSL2**: Explicit X11/Wayland configuration for OpenCV and other graphical applications; matplotlib is pinned to Tk so it can share a process with OpenCV's Qt (`scripts/env_fix.sh --tk`)
- **Offline-first**: Label Studio configured with `COLLECT_ANALYTICS=false` and local file storage only

