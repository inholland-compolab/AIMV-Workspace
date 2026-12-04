# Student CUDA / ROCm / CPU container

One project, one set of scripts, for **Windows or Linux** with an **NVIDIA GPU, an AMD GPU, or no GPU**.

| Host | NVIDIA | AMD | CPU only |
|---|---|---|---|
| **Windows** (Docker inside WSL2) | GPU | **CPU fallback** (see below) | yes |
| **Linux** (native) | GPU | GPU (ROCm) | yes |

TensorFlow uses the GPU on NVIDIA only. On AMD and CPU it runs on the CPU (PyTorch still uses the AMD GPU).

**Why AMD on Windows is CPU-only:** the ROCm wheels for PyTorch are Linux-only and talk to `/dev/kfd`, which
WSL2 does not provide. AMD's ROCm-on-WSL needs card-specific host setup that this project does not attempt.
For an AMD GPU, run the project on native Linux.

## Quick start

**Linux (or a WSL shell)**

```bash
bash ./build_container.sh          # detects NVIDIA -> AMD -> CPU, builds, starts
bash ./run_container.sh -t         # start (if needed) and open a shell
bash ./run_container.sh --check    # GPU + GUI self-test
```

**Windows (PowerShell)** - same thing, the scripts call the ones above inside WSL:

```powershell
.\build_container.ps1              # add -Backend cpu|nvidia|amd to force one
.\run_container.ps1 -t             # -t opens a shell, -c runs the self-test
```

Both accept `-Distro <name>` if your WSL distro is not `Ubuntu-24.04`.

> Use `bash ./script.sh` (as above) rather than `./script.sh` - downloaded files often lose their executable bit.

The **first start** installs PyTorch, TensorFlow and the rest into a Docker volume (several GB, several minutes).
`run_container` shows the progress and returns when the environment is ready.

## Prerequisites

- **Windows:** WSL2 with Ubuntu-24.04 and Docker (Engine in WSL, or Docker Desktop with WSL integration).
  For NVIDIA: current Windows NVIDIA driver; the NVIDIA Container Toolkit if you run Docker Engine in WSL.
- **Linux + NVIDIA:** NVIDIA driver and the NVIDIA Container Toolkit.
- **Linux + AMD:** the `amdgpu` kernel driver so that `/dev/kfd` exists. Only officially supported Radeon/Instinct
  GPUs are guaranteed; for others try `HSA_OVERRIDE_GFX_VERSION` (see Troubleshooting).
- **Linux GUI windows:** `xhost` (package `x11-xserver-utils`). WSLg needs nothing extra.

## How it works

```
compose.yaml          base = CPU. Ports, volumes, X11, healthcheck.
compose.nvidia.yaml   + nvidia/cuda base image, gpus: all
compose.amd.yaml      + /dev/kfd, /dev/dri, seccomp=unconfined
.env                  written by build_container.sh:  COMPOSE_FILE=compose.yaml:compose.<backend>.yaml
requirements/         common.txt + pytorch-<backend>.txt + tensorflow-<nvidia|cpu>.txt
entrypoint.sh         installs the venv into the volume on first start
```

Because `.env` selects the compose files, plain `docker compose exec student bash` etc. also work.

PyTorch indexes: NVIDIA `cu132`, AMD `rocm7.2`, CPU `cpu` (edit `requirements/pytorch-*.txt` to change).

## Everyday tasks

- **Switch backend:** `bash ./build_container.sh --backend cpu` (or `nvidia` / `amd`). The Python environment is
  rebuilt for the new backend; packages you installed by hand are lost, so add them to `requirements/common.txt`.
- **Add a package:** put it in `requirements/common.txt`, then `bash ./build_container.sh`. It is installed on the next start.
- **Reset the environment:** `docker compose down -v` (deletes the venv volume; the next start reinstalls).
- **Different code folder:** set `PROJECT_DIR=/path/to/code` in `.env` (default `../PythonProjects`).

## Troubleshooting

- **No GPU inside the container** - run `bash ./run_container.sh --check`. NVIDIA: `nvidia-smi` must work on the host
  (on Linux also `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`).
  AMD: `ls /dev/kfd` must exist on the host.
- **AMD GPU not supported by ROCm** - add `HSA_OVERRIDE_GFX_VERSION=10.3.0` (RDNA2, e.g. RX 6600) or `11.0.0`
  (RDNA3) to `.env`, then `docker compose up -d --force-recreate`.
- **GUI window does not open (Linux)** - run `xhost +SI:localuser:root` on the host (`run_container.sh` does this for you)
  and make sure `echo $DISPLAY` is set. Plain SSH sessions have no display.
- **`bad interpreter: /bin/bash^M`** - a script has Windows line endings. `.gitattributes` prevents this in git;
  otherwise fix with `sed -i 's/\r$//' *.sh`.
- **Files created in the container are owned by root (Linux)** - the container runs as root. Fix with
  `sudo chown -R "$USER": workspace ../PythonProjects`.
- **Container name/logs** - `docker compose logs -f student`; the container is `student-cpu`, `student-nvidia` or `student-amd`.

## Requirements layout

`requirements/` holds the package lists: `common.txt` for everything backend-independent, `pytorch-cpu|nvidia|amd.txt` for PyTorch and `tensorflow-nvidia.txt` / `tensorflow-cpu.txt` for TensorFlow. `build_container.sh` decides the backend, `entrypoint.sh` installs it into the `/opt/venv` volume and remembers what it installed - when the backend or a requirements file changes, the venv is rebuilt automatically on the next start. Put extra packages in `requirements/common.txt` rather than installing them by hand inside the container, otherwise they are lost on that rebuild.
