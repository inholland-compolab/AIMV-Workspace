# Student Quick-Start Manual — AI Docker Containers (Linux)

> This is the **Linux** version of [`MANUAL_Windows11.md`](MANUAL_Windows11.md).
> 📁 All paths are written **relative to the course folder `AIMV-Workspace`**, wherever you keep it — see “How to read the command boxes”.
> Same containers, same ports, same logins, same folder layout — **different installation steps.**
> If you are on Windows 11, use the Windows manual instead.

**Main differences from Windows (read once, then relax):**

| | Windows 11 | Linux |
|---|---|---|
| Layer under Docker | WSL2 + Docker Desktop | **Docker Engine directly** — no WSL, no Docker Desktop |
| GPU bridge | built into Docker Desktop | **NVIDIA Container Toolkit** (you install it); AMD ROCm works here, unlike under WSL2 |
| GUI windows (`cv2.imshow`) | automatic via WSLg | needs a small **compose override** (Step 2.1) |
| Helper scripts | `.ps1` wrappers around the `.sh` scripts | call the **`.sh` scripts directly** — `build_container.sh` / `run_container.sh`; the `.ps1` files do not run here |
| Your course folder | `AIMV-Workspace` (recommended: `C:\AIMV-Workspace`) | `AIMV-Workspace` (on a native Linux filesystem) |

**Goal:** a GPU-accelerated Python AI environment in Docker, editable from VS Code, plus Label Studio and a local llama.cpp server. About 40 minutes.

---

## Table of Contents

| # | Section | Time |
|---|---------|------|
| [0](#0-check-your-own-computer-first-do-this-before-anything) | **Check your own computer first** | 5 min |
| [1](#1-one-time-installation-linux) | One-time installation | 20 min |
| [2](#2-run-the-python-ai-container) | Run the Python AI container (**2.1** GUI override · **2.6** one-shot repairs) | 15 min |
| [3](#3-use-vs-code-with-the-container-your-main-workflow) | **Use VS Code with the container** (main workflow) | 10 min |
| [4](#4-label-studio--label-your-images) | Label Studio — label your images | 5 min |
| [5](#5-llamacpp--run-a-local-language-model) | llama.cpp — run a local language model | 5 min |
| [6](#6-your-every-day-routine) | Your every-day routine | 2 min |
| [7](#7-troubleshooting) | Troubleshooting | — |
| [A](#appendix-a--useful-commands-linux) | **Appendix A — Useful commands** | — |
| [B](#appendix-b--how-the-setup-works-on-linux) | Appendix B — How it works on Linux | — |
| [C](#appendix-c--ports-and-logins) | Appendix C — Ports and logins | — |
| [D](#appendix-d--folder-map-where-everything-lives) | Appendix D — Folder map | — |

### How to read the command boxes

| Prompt shown | Where you type it |
|---|---|
| `$ **command**` | **Your normal Linux terminal** (not root — use `sudo` where shown) |
| `root@student-cpu:/workspace# **command**` | **Inside the container** (VS Code terminal after Step 3, or `docker compose exec student bash` from `AI_Python_Container`) |

> 🐳 **Your container is named after the backend you built**: `student-cpu`, `student-nvidia` or `student-amd`. Whenever a command names one of them, you can instead write `docker compose exec student …` / `docker compose logs student` while you are inside `AI_Python_Container` — Compose already knows which backend is active.

> 📁 **The course folder is named `AIMV-Workspace`.** Every step here is written **relative to that folder**, so it does not matter where you keep it — just keep it on a native Linux filesystem, e.g. `~/AIMV-Workspace` or `/srv/AIMV-Workspace`.
>
> 💻 **Convention:** open your terminal *inside* `AIMV-Workspace`; commands then read `cd AI_Python_Container` / `cd Label_Studio`, and `cd ..` steps back out. No absolute paths are used, so nothing breaks if you move the folder — if your prompt is somewhere else, `cd ..` (or a fresh terminal) brings you back.
>
> ⚠️ **Keep the path free of spaces.** Do not place `AIMV-Workspace` inside folders whose names contain spaces or other non-ASCII characters (`/home/jane doe/My Projects/AIMV-Workspace`): several scripts and Docker commands do not quote paths correctly and will break. Keep it close to the root of a disk.

---

## 0. Check your own computer first (do this before anything!)

Everything fails silently if the machine is too small or the driver is missing, so spend 5 minutes here.

### 0.1 Open a terminal and run these checks

```bash
# 1) Which Linux and which kernel?  (need a 64-bit x86_64 distro, kernel >= 5.4)
uname -m && uname -r && (cat /etc/os-release | grep -E '^(NAME|VERSION)=')

# 2) RAM
free -h | head -2

# 3) Free disk on the partition that holds your home folder (need 60 GB+)
df -h ~

# 4) NVIDIA GPU + driver, and the highest CUDA version it supports
nvidia-smi

# 5) AMD GPU instead? (native Linux is the ONLY place this course can use one)
lspci -nn | grep -iE 'vga|3d|display' ; ls /dev/kfd /dev/dri 2>/dev/null

# 6) Is virtualisation available? (needed by Docker; ignore if Docker already works)
egrep -c '(vmx|svm)' /proc/cpuinfo
```

### 0.2 Compare with the requirements

| Item | Minimum (works, slow) | Recommended | Required for CUDA training |
|------|----------------------|-------------|----------------------------|
| **OS** | Ubuntu 22.04 / Debian 12 (x86_64) | **Ubuntu 24.04 LTS** | — |
| **Kernel** | ≥ 5.4 | ≥ 6.5 | — |
| **RAM** | 8 GB | 16 GB+ | 16 GB+ |
| **Free disk (home)** | 60 GB | 120 GB SSD/ NVMe | — |
| **GPU** | none (CPU-only works) | NVIDIA RTX, 8 GB VRAM | NVIDIA GTX 1650 / RTX 2060+, 6 GB+ — or an AMD GPU on **native Linux** |
| **`nvidia-smi` "CUDA Version"** | any | — | **13.2 or higher** → driver ≥ 580 |

### 0.3 What your result means

- ✅ **`nvidia-smi` prints a table with `CUDA Version: 13.2` (or higher)** → full GPU acceleration. Continue.
- 🟡 **Table printed but CUDA Version below 13.2** → install a newer NVIDIA driver, then reboot:
  ```bash
  sudo ubuntu-drivers list --gpgpu        # Ubuntu: see what is offered
  sudo ubuntu-drivers install             # install the recommended one
  ```
  (Debian/other: use your distro's driver package or <https://www.nvidia.com/Download/index.aspx>.)
- 🟡 **`nvidia-smi: command not found`** → no NVIDIA GPU, or the proprietary driver is not installed. You can still do the whole course on CPU; llama.cpp automatically falls back to its CPU image. Training will be slow — small models, small images.
  > ⚠️ Do **not** mix the open-source `nouveau` driver with CUDA. For CUDA you need NVIDIA's proprietary driver.
- 🟡 **AMD GPU instead** (`lspci` shows `ATI Technologies` / `Radeon`, and `/dev/kfd` exists) → you are in the one place where AMD works for this course: build with `--backend amd` (Step 2.2). You need the `amdgpu` driver loaded (`lsmod | grep amdgpu`) and your user in the `render`/`video` groups (`sudo usermod -aG render,video $USER`). PyTorch then uses ROCm; TensorFlow runs on CPU because PyPI publishes no ROCm wheel. If `/dev/kfd` is missing, use `--backend cpu`.
- 🔴 **`uname -m` is not `x86_64`** (e.g. `aarch64` on a Raspberry Pi / Arm laptop) → the CUDA images in this course are x86_64 only. Ask your teacher before continuing.
- 🔴 **Less than 60 GB free** → free space first: the CUDA image is ~7 GB and Python packages add ~12 GB.

> 📌 **Write down your answers** for when you ask for help:
> Distro `______` · Kernel `______` · RAM `______` GB · Free disk `______` GB · GPU `______` · CUDA Version `______`

---

## 1. One-time installation (Linux)

### Step 1.1 — Put the course folder on a Linux filesystem

Your project must live on a **native Linux partition** (ext4/btrfs), not on a mounted Windows/NTFS drive — otherwise file permissions and execution bits break.

```bash
# Pick ONE location for the course folder - your home folder is a safe choice:
mkdir -p ~/AIMV-Workspace
# ...then copy/clone the course contents into it, e.g.:
# git clone <your-course-url> AIMV-Workspace
cd ~/AIMV-Workspace && ls      # from here on, every block starts inside AIMV-Workspace
```

You should see `AI_Python_Container`, `Label_Studio`, `llama_container` and `PythonProjects` — your code **and** your data (`PythonProjects/datasets`) both live in that last one.

> 💾 Dual-boot with Windows? Copy the folder into your Linux home; do **not** run the containers straight from the `C:` drive mount.

### Step 1.2 — Install Docker Engine (no Docker Desktop needed)

```bash
# Official convenience installer (Ubuntu / Debian / Fedora / RHEL)
curl -fsSL https://get.docker.com | sudo sh

# Start on every boot
sudo systemctl enable --now docker

# Let your own user run docker without sudo  (log out & back in afterwards!)
sudo usermod -aG docker $USER
newgrp docker

# Verify
docker --version && docker compose version && docker run --rm hello-world
```

| Result | Meaning / fix |
|---|---|
| `permission denied ... /var/run/docker.sock` | Group not applied yet — close **all** terminals, log out and back in (or run `newgrp docker`). |
| `docker compose: 'compose' is not a docker command` | Install the plugin: `sudo apt-get update && sudo apt-get install -y docker-compose-plugin` |
| `hello-world` fails with a DNS/proxy error | Corporate network — ask IT to allow `registry-1.docker.io` and `ghcr.io`. |

> ⚠️ Check your Compose version: `docker compose version`. Step 2.1 uses the `!override` YAML tag, which only recent Compose versions understand (anything from 2024 onward). If yours rejects it with *unknown tag*, install the plugin from Docker's own apt repository (see Appendix A.3) — or use the "edit the file directly" fallback in Step 2.1.

### Step 1.3 — Install the NVIDIA Container Toolkit  *(only for GPU machines)*

On Windows this is built into Docker Desktop; on Linux you add it yourself. **Do not install CUDA or cuDNN on your host** — the container already has them; the host only needs the driver plus this toolkit.

```bash
# 1) Add NVIDIA's package repository
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
  | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg

curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
  | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
  | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

# 2) Install and wire it into Docker
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker

# 3) Prove a container can see the GPU
docker run --rm --gpus all ubuntu nvidia-smi
```

✅ The last command prints your GPU table → GPU support is ready.
❌ `could not select device driver "nvidia"` or `unset DISPLAY; LD_LIBRARY_PATH ...` → Step 1.3 was skipped or incomplete; re-run it and restart Docker. (If you have **no** NVIDIA GPU, skip this step — everything still runs on CPU.)

### Step 1.4 — Note your desktop session values (needed in Step 2.1)

```bash
echo "DISPLAY=$DISPLAY"
echo "XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR"
echo "WAYLAND_DISPLAY=$WAYLAND_DISPLAY"
ls -d /tmp/.X11-unix
```

Typical results:

| Session | Typical values |
|---|---|
| X11 (classic) | `DISPLAY=:0`, `XDG_RUNTIME_DIR=/run/user/1000` |
| Wayland (default on modern GNOME/KDE) | `DISPLAY=:1` or empty, `WAYLAND_DISPLAY=wayland-0`, `XDG_RUNTIME_DIR=/run/user/1000` |

Write your `DISPLAY` value down — Step 2.1 uses it. No graphical desktop at all (pure SSH/server)? Skip Step 2.1 and use `cv2.imwrite()` instead of `cv2.imshow()`; everything else works.

### Step 1.5 — Install VS Code (properly, on Linux)

**Use Microsoft's `.deb` repository, not the Snap package.** The Snap build is sandboxed and often cannot reach the Docker socket or files outside your home folder, which breaks Dev Containers.

```bash
wget -qO- https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > microsoft-keys.gpg
sudo install -D -o root -g root -m 644 microsoft-keys.gpg /etc/apt/keyrings/microsoft-keys.gpg
echo "deb [arch=amd64,arm64,armhf signed-by=/etc/apt/keyrings/microsoft-keys.gpg] https://packages.microsoft.com/repos/code stable main" \
  | sudo tee /etc/apt/sources.list.d/vscode.list
sudo apt-get update && sudo apt-get install -y code
rm microsoft-keys.gpg
```

(On Fedora/RHEL: `sudo dnf install "code-*.rpm"`. Or download the `.deb`/`.rpm` from <https://code.visualstudio.com/>.)

You will add three extensions in Step 3.1.

✅ **Checkpoint:** `docker run --rm hello-world` works **and** `docker run --rm --gpus all ubuntu nvidia-smi` shows your GPU (or you knowingly have no NVIDIA GPU). Installation finished.

---

## 2. Run the Python AI container

> ⚠️ **The `.ps1` files in this repository are PowerShell and will not run on Linux** (unless you install `pwsh`).
> The same logic already exists as shell scripts sitting next to them — use those:

| Windows script | Linux equivalent (type this) |
|---|---|
| `.\build_container.ps1` | `bash ./build_container.sh --backend auto` (picks a backend, builds, starts, waits) |
| `.\run_container.ps1` | `bash ./run_container.sh` |
| `.\run_container.ps1 -t` | `bash ./run_container.sh -t` — start **and** open a shell inside |
| `.\run_container.ps1 -c` | `bash ./run_container.sh -c` — start and run the `check-gpu` self-test |
| `cd .\AI_Python_Container` | `cd AI_Python_Container` — no path conversion needed; Linux paths work as-is |

Both scripts are run **from inside `AI_Python_Container`** and do four things for you:

1. choose a backend — the default `auto` takes NVIDIA if `nvidia-smi -L` works, else AMD if `/dev/kfd` exists, else CPU; force one with `--backend nvidia|amd|cpu`;
2. remember it by writing `COMPOSE_FILE=compose.yaml[:compose.<backend>.yaml]` into `.env`, so every later plain `docker compose …` command uses the same backend;
3. build the image and `docker compose up -d`;
4. **wait until the container reports `healthy`** — that flag means the Python environment finished installing — while tailing the log, then print *“Container is ready.”*.

| Backend | Container name | Image base | Host port for Jupyter | Needs |
|---|---|---|---|---|
| `cpu` | `student-cpu` | `ubuntu:24.04` | **8888** | nothing |
| `nvidia` | `student-nvidia` | `nvidia/cuda:13.2.1-cudnn-devel-ubuntu24.04` | **8889** | driver ≥ 580 + NVIDIA Container Toolkit (Step 1.3) |
| `amd` | `student-amd` | ROCm base, `/dev/kfd` + `/dev/dri` passed through | **8890** | native Linux + `amdgpu` driver (impossible under WSL2) |

> 💡 What do I actually have? `docker compose ps` shows the name and the health status; `docker compose port student 8888` prints the host port your backend published.

### Step 2.1 — Add the GUI override  *(Linux-only, do this BEFORE the first start)*

The shipped `AI_Python_Container/compose.yaml` points the display at **`/mnt/wslg`** and sets `XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir`, paths that only exist inside WSL. On Linux we replace those lines with your real ones.

Create a new file `AIMV-Workspace/AI_Python_Container/compose.override.yaml`:

```bash
cd AI_Python_Container
nano compose.override.yaml      # paste the block below, then Ctrl+O Enter, Ctrl+X
```

```yaml
# compose.override.yaml  --  Linux GUI/audio bridge (replaces the WSL /mnt/wslg lines)
services:
  student:
    environment: !override          # replaces the whole block -> also drops WSL's XDG_RUNTIME_DIR
      DISPLAY: ":0"                                  # <- use YOUR value from Step 1.4
      XDG_RUNTIME_DIR: "/tmp/ai-runtime"
      PULSE_SERVER: "unix:/tmp/pulse/native"
      # WAYLAND_DISPLAY: "wayland-0"                 # <- uncomment only for a native Wayland app
    volumes: !override              # replaces the /mnt/wslg lines from compose.yaml
      - python-packages:/opt/venv
      - ./workspace:/workspace
      - ${PROJECT_DIR:-../PythonProjects}:/workspace/PythonProjects
      - /tmp/.X11-unix:/tmp/.X11-unix                # X11 display socket
      - ${XDG_RUNTIME_DIR:-/run/user/1000}/pulse:/tmp/pulse:ro   # sound (optional)
```

> ℹ️ `!override` means "throw the base list/block away and use mine" — that is exactly what we need here,
> because plain merging would *add* to the `/mnt/wslg` lines instead of removing them.

**⚠️ One extra step people miss:** Compose only merges `compose.override.yaml` automatically while it discovers the files itself. As soon as `.env` contains a `COMPOSE_FILE=` line — which `build_container.sh` writes for you — the auto-merge stops, so add the override to that line yourself, keeping it **last**:

```bash
cd AI_Python_Container
grep COMPOSE_FILE .env      # e.g. COMPOSE_FILE=compose.yaml:compose.nvidia.yaml
# append ":compose.override.yaml" to the end of that line with your editor, or:
sed -i 's#$#:compose.override.yaml#' .env        # only if the line does not already end with it
```

(No `.env` yet because you have not built? Then Compose still auto-merges your override and you can skip this — but expect to do it after the first `build_container.sh` run.)

Validate the result — **no** `/mnt/wslg` line may survive the merge:

```bash
grep COMPOSE_FILE .env               # should end with :compose.override.yaml
docker compose config | grep -E "DISPLAY|X11|wslg|python-packages"
```

**Allow local apps to open windows on your session** (needed on most desktops; lasts until logout — `run_container.sh` also tries `xhost +SI:localuser:root` for you):

```bash
xhost +local:
```

> 🔒 `xhost +local:` lets *any* local user's program draw on your screen. Fine in a classroom or on your own laptop; on a shared machine run `xhost -local:` afterwards, or skip GUI windows and save images with `cv2.imwrite()`.

**Fallback if Compose rejects `!override` with *unknown tag***: delete `compose.override.yaml`, open `compose.yaml` and edit four lines directly —
change `DISPLAY: "${DISPLAY:-:0}"` to your value, change `XDG_RUNTIME_DIR` to `/tmp/ai-runtime`, delete the `- /mnt/wslg:/mnt/wslg` volume line, and keep `- /tmp/.X11-unix:/tmp/.X11-unix`.

> 🖥️ **Wayland-only session with no X11?** Set `DISPLAY` to whatever `echo $DISPLAY` shows on the host (often `:1`) — XWayland usually makes this work. If nothing appears, run headless and use `cv2.imwrite("out.png", img)`.

### Step 2.2 — Build it (once, ~15–30 min)

```bash
cd AI_Python_Container
bash ./build_container.sh --backend auto     # or: --backend nvidia | amd | cpu
```

⏳ The first build pulls the base image (~7 GB for NVIDIA, ~1 GB for CPU) and installs nothing yet — it just waits. **This is normal.** If the network drops, run the same command again; Docker resumes where it stopped.

The script ends by starting the container and waiting for the package install (Step 2.4). Prefer to do it in two steps? `docker compose build`, then `bash ./run_container.sh`.

### Step 2.3 — Start it (every session)

```bash
cd AI_Python_Container
bash ./run_container.sh     # = docker compose up -d, then wait until the environment is ready
docker compose ps           # STATUS should end in "(healthy)"
```

Want a shell inside it right away?

```bash
bash ./run_container.sh -t                     # or:  docker compose exec student bash
```

### Step 2.4 — First start only: wait for the package install

On the **very first start** the container installs all Python packages into `/opt/venv`. That takes **10–25 minutes** and happens by itself; you will see `pip install …` lines in the log. `run_container.sh` already waits for you, but you can watch or check by hand:

```bash
docker compose logs -f student                 # watch progress, stop watching with Ctrl+C
docker inspect -f '{{.State.Health.Status}}' student-cpu    # starting -> healthy  (use your own name)
```

Two marker files tell the story: `/opt/venv/.initialized` (packages installed — it never installs again) and `/tmp/.container-ready` (the flag the healthcheck polls, which is what “healthy” means).

> ⚠️ Until this finishes, `import torch` fails. Be patient — and do not confuse a slow install with a dead container: `docker compose ps` only says `healthy` once the install succeeded.

### Step 2.5 — Verify Python, GPU and GUI

```bash
docker compose exec student bash
cd /workspace/PythonProjects
python test_env/test.py
```

Expected:

```
PyTorch version : 2.x.x+cu13x        (an AMD build prints +rocm…, a CPU build +cpu)
CUDA available  : True               (False on a CPU build is correct)
GPU             : NVIDIA GeForce RTX 4060
OpenCV GUI test completed successfully.
```

- A window **"OpenCV GUI Test"** appears on your desktop → press any key to close it ✅ (if it doesn't, see Step 2.1 and troubleshooting **V1**).
- `CUDA available : False` on an NVIDIA machine → troubleshooting **G1**.

Full checker script, installed in the image: `check-gpu` (same as `bash /workspace/check_python_gpu_and_gui.sh`).

Run the rest of the ladder from the same folder — each script proves one more layer. **Stay in `/workspace/PythonProjects`**: several of them read files relative to it.

| # | Command | What it proves | You should see |
|---|---------|----------------|----------------|
| 1 | `python test_env/test.py` | PyTorch imports, GPU flag, OpenCV GUI | the version lines above + window **“OpenCV GUI Test”** → press a key |
| 2 | `python test_env/imshow_test.py` | X11 window + keyboard: shows `test_env/region_result_non_blur.png` | A window titled **test** that stays open until you press a key |
| 3 | `python test_env/opencv_matplotlib_show.py` | OpenCV **and** matplotlib in one process (Tk backend) | First a plot window, then an OpenCV window — close both |
| 4 | `python test_env/training_test.py` | TensorFlow + Keras really train: small CNN on the bundled CIFAR-10 archive, no download | `Model saved as cifar10_model.keras`, then a loss/accuracy plot |
| 5 | `python test_env/inference_test.py` | The saved model runs inference and matplotlib renders it | A grid of ten predictions, green = correct, red = wrong |

> 📦 **Why the folder matters:** `training_test.py` looks for `datasets/cifar-10-python.tar.gz` **relative to the folder you run from**. From `/workspace/PythonProjects` it finds the bundled 170 MB archive; from anywhere else Keras downloads it again.

> `test_env/broken_opencv_matplotlib_example.py` is the deliberately broken twin of step 3 — run it only to see what the Qt/`xcb` clash looks like.

### Step 2.6 — Repairs for a fresh environment (`scripts/env_fix.sh`)

Three things misbehave whenever a container or venv is brand new. One script fixes all of them — in the **container** terminal, from the project root:

```bash
cd /workspace/PythonProjects
bash scripts/env_fix.sh            # apply every fix
bash scripts/env_fix.sh --check    # report only, change nothing
bash scripts/env_fix.sh --wait 900 # first wait up to 900 s for the first-run install, then fix
```

| Flag | Problem it repairs |
|---|---|
| `--keras` | VS Code/Pylance says *“Import `tensorflow.keras.datasets` could not be resolved”* although the code runs. TF ≥ 2.16 creates `tf.keras` only at runtime, so there is no folder for the analyser; the script re-creates it as a symlink to `keras/_tf_keras/keras`. |
| `--keys` | The `cv2.imshow` window vanishes instantly / `waitKey(0)` returns `113`: X lost a *KeyRelease*, so it believes a key is held down and floods the window with auto-repeat. The script releases the stuck keys (`python scripts/xfix_stuck_keys.py --check` lists them). |
| `--tk` | A script that imports `cv2` **and** calls `plt.show()` aborts with *qt.qpa.plugin: Could not load the Qt platform plugin "xcb"*. The script installs `python3-tk` if needed and pins `backend : TkAgg` in `~/.config/matplotlib/matplotlibrc`, so OpenCV keeps Qt to itself. |

After `--keras`: in VS Code press `Ctrl+Shift+P` → **Python: Restart Language Server** (or *Reload Window*) so Pylance re-reads the tensorflow layout. Re-run the script after every rebuilt image or `pip install -U tensorflow`.

> 🔑 **Linux ownership gotcha:** the container runs as *root*, so files it creates in `/workspace` show up owned by `root` in your home folder. To take them back after a training run:
> ```bash
> docker compose exec student chown -R $(id -u):$(id -g) /workspace/PythonProjects
> ```

---

## 3. Use VS Code with the container (your main workflow)

Your **main project lives in `PythonProjects`**, which the container mounts automatically. You edit in VS Code, the code runs inside the container — same experience as on Windows, and simpler because there is no path conversion.

### Step 3.1 — Add three extensions

Open VS Code → **Extensions** icon on the left (or `Ctrl+Shift+X`) → install:

- **Dev Containers** (Microsoft) ← *required*
- **Python** (Microsoft)
- **Jupyter** (Microsoft)

> ⚠️ Always start VS Code as **yourself**, never with `sudo`. If Dev Containers says it cannot reach Docker, your user is not in the `docker` group yet — Step 1.2, then log out and back in.
> If you installed VS Code via **Snap** by mistake and attaching fails: remove it (`sudo snap remove code`) and install the `.deb` from Step 1.5.

### Step 3.2 — Start the container first, then attach

```bash
cd AI_Python_Container
bash ./run_container.sh          # or plain: docker compose up -d
```

Now in VS Code:

1. Press `Ctrl+Shift+P` → type **`Dev Containers: Attach to Running Container`** → Enter
2. Pick your container — the name follows the backend you built: **`student-cpu`**, `student-nvidia` or `student-amd`

   > 💡 The container name follows the backend you built: `student-nvidia`, `student-amd` or `student-cpu`. Inside a folder where Compose knows the backend, `docker compose exec student bash` always works, whatever the name is.

3. A **new window opens with a coloured badge in the bottom-left corner** — that means *this window is inside Linux/the container*
4. **File → Open Folder** → type `/workspace/PythonProjects` → OK
5. `Ctrl+Shift+P` → **`Python: Select Interpreter`** → choose **`/opt/venv/bin/python`**

✅ Press **▶ Run Python File** (top right), or open a terminal with `` Ctrl+` `` — that terminal is already inside the container at `/workspace/PythonProjects`.

**Prove the environment works** before writing any code: `python test_env/test.py`, then the rest of the ladder in [Step 2.5](#step-25--verify-python-gpu-and-gui). If VS Code underlines `tensorflow.keras` imports or a GUI window misbehaves, run the repairs of [Step 2.6](#step-26--repairs-for-a-fresh-environment-scriptsenv_fixsh):

```bash
bash scripts/env_fix.sh
```

### Step 3.3 — The golden rule: where your files really live

| What | You edit it here (Linux host) | The container sees it as |
|---|---|---|
| **Your project code** ⭐ | `AIMV-Workspace/PythonProjects` | `/workspace/PythonProjects` |
| Your datasets, Label Studio images and exports | `AIMV-Workspace/PythonProjects/datasets` | `/workspace/PythonProjects/datasets` |
| Shared workspace (image examples from the image) | `AIMV-Workspace/AI_Python_Container/workspace` | `/workspace` |
| Python packages (venv) | *invisible — Docker volume* | `/opt/venv` |
| Label Studio images | `AIMV-Workspace/PythonProjects/datasets/label-studio/data/files` | `/label-studio/data/files` (Label Studio container) |
| LLM model files (`.gguf`) | `AIMV-Workspace/llama_container/models` | `/models` |

**Save normally with `Ctrl+S`** — the files are on your disk, so they survive reboots and container removal. Never keep work inside `/opt/venv`; it can be wiped.

- **Write generated files into a mounted folder.** Anything a notebook or script creates belongs in `/workspace/PythonProjects` (= `AIMV-Workspace/PythonProjects`) — datasets included, under `/workspace/PythonProjects/datasets`. Files written anywhere else inside the container (`/tmp`, `/opt/venv`, your Linux home) disappear when the container or volume is removed.

> ⚠️ **Note:** there is only **one** project folder — `AIMV-Workspace/PythonProjects`, mounted at `/workspace/PythonProjects`. Older copies of this course kept a second copy inside `AI_Python_Container/workspace`; that content now lives in `PythonProjects`. **Always edit `AIMV-Workspace/PythonProjects`** — if your code "disappears", you saved it outside the mounted folder.

### Step 3.4 — Jupyter notebooks (optional)

Click any `.ipynb` file in VS Code and pick kernel **`/opt/venv/bin/python`**. That is all you need for notebooks.

Prefer the browser interface? Inside the container terminal:

```bash
jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.token='' --ServerApp.password=''
```

Then open **http://localhost:8888** — or **8889** on an NVIDIA build, **8890** on AMD (the published port comes from the backend overlay you built). Stop with `Ctrl+C`.

### Step 3.5 — Debugging with F5

`PythonProjects/.vscode/settings.json` already pins the interpreter to `/opt/venv/bin/python`, so once you are attached you can set a breakpoint and press **F5** → choose **Python Debugger: Current File**.

Want fixed arguments or `justMyCode: false`? Press `Ctrl+Shift+P` → **Debug: Open launch.json**; VS Code creates `.vscode/launch.json` next to those settings, inside `/workspace/PythonProjects`.

---

## 4. Label Studio — label your images

### Step 4.1 — Start it

```bash
cd Label_Studio
mkdir -p ../PythonProjects/datasets/label-studio/data/files
docker compose up -d

# wait until the web UI answers (up to ~2 minutes on first start)
until curl -sf http://localhost:9089/user/login/ >/dev/null; do sleep 2; done
echo "Label Studio is up"
```

| | |
|---|---|
| **Address** | **http://localhost:9089** ← note **9089**, not 8080 |
| **Login** | `admin@local.test` |
| **Password** | `admin1234` |

> 📝 **Ports:** `compose.yaml` publishes Label Studio as `"9089:8080"`, so in your browser use **http://localhost:9089**. Port 8080 exists only *inside* the container — that is the address ML backends use on `ai-network`.
> On Linux the Windows helper script `start-label-studio.ps1` does not run, so grab the API token once by hand (Step 4.2) instead of automatically.

### Step 4.2 — Get your API token (once)

1. In the browser: click your avatar (top-right) → **Account & Settings** → **Access Token** → copy the token.
2. If no legacy token is shown: **Organization → API Tokens Settings → enable Legacy tokens**, then copy it again.
3. Save it:

```bash
cd Label_Studio
echo "LABEL_STUDIO_API_KEY=PASTE_TOKEN_HERE" > .env
```

### Step 4.3 — Put your images where Label Studio can see them

```bash
cp /path/to/your/photos/* AIMV-Workspace/PythonProjects/datasets/label-studio/data/files/
```

In Label Studio: **Create Project** → choose a template (e.g. *Object Detection with bounding boxes* for YOLO) → in the import area use **URL / Local storage** with path `/label-studio/data/files` → **Sync**.

### Step 4.4 — Export as a YOLO training dataset

The Windows script has no Linux twin, so create this one once (it needs two small tools):

```bash
sudo apt-get install -y curl unzip     # safe to skip if already installed
cd Label_Studio
nano export-yolo-dataset.sh     # paste the block below, Ctrl+O Enter, Ctrl+X
chmod +x export-yolo-dataset.sh
```

> ⚠️ The file must use **Unix (LF) line endings**. If you copied the text with a Windows editor and bash
> later complains `$'\r': command not found`, fix it once: `sed -i 's/\r$//' export-yolo-dataset.sh`
> (in VS Code: click **CRLF** in the status bar → **LF** → save).

```bash
#!/usr/bin/env bash
# Usage: ./export-yolo-dataset.sh <ProjectId> [dataset-name] [train-split]
set -euo pipefail
PROJECT_ID="${1:?usage: ./export-yolo-dataset.sh <ProjectId> [name] [split]}"
NAME="${2:-dataset}"; SPLIT="${3:-0.8}"
URL="http://localhost:9089"
TOKEN="$(sed -n 's/^LABEL_STUDIO_API_KEY=//p' .env)"
[ -n "$TOKEN" ] || { echo "No LABEL_STUDIO_API_KEY in .env - see Step 4.2"; exit 1; }

mkdir -p ../PythonProjects/datasets/label-studio/data/datasets
RAW="../PythonProjects/datasets/label-studio/data/datasets/_raw"; ROOT="../PythonProjects/datasets/label-studio/data/datasets/$NAME"
rm -rf "$RAW" "$ROOT"; mkdir -p "$RAW"

echo "Exporting project $PROJECT_ID ..."
curl -fsSL -H "Authorization: Token $TOKEN" \
  "$URL/api/projects/$PROJECT_ID/export?exportType=YOLO_WITH_IMAGES&download_all_tasks=true" \
  -o ../PythonProjects/datasets/label-studio/data/datasets/_raw_export.zip
unzip -q ../PythonProjects/datasets/label-studio/data/datasets/_raw_export.zip -d "$RAW"

mapfile -t CLASSES < "$RAW/classes.txt"
mapfile -t IMAGES < <(find "$RAW/images" -maxdepth 1 -type f | shuf)
TOTAL=${#IMAGES[@]}; NTRAIN=$(awk "BEGIN{printf \"%d\", $TOTAL*$SPLIT}")

i=0
for img in "${IMAGES[@]}"; do
  s=$([ "$i" -lt "$NTRAIN" ] && echo train || echo val)
  mkdir -p "$ROOT/images/$s" "$ROOT/labels/$s"
  cp "$img" "$ROOT/images/$s/"
  lbl="$RAW/labels/$(basename "${img%.*}").txt"
  [ -f "$lbl" ] && cp "$lbl" "$ROOT/labels/$s/"
  i=$((i+1))
done

{ echo "path: /workspace/PythonProjects/datasets/$NAME"; echo "train: images/train"; echo "val: images/val"; echo "names:"
  for idx in "${!CLASSES[@]}"; do echo "  $idx: ${CLASSES[$idx]}"; done; } > "$ROOT/data.yaml"

rm -rf "$RAW" ../PythonProjects/datasets/label-studio/data/datasets/_raw_export.zip
echo "Done: $ROOT ($NTRAIN train / $((TOTAL-NTRAIN)) val)"
```

Run it (`1` is your first project):

```bash
./export-yolo-dataset.sh 1 mydataset 0.8
```

Output in `AIMV-Workspace/PythonProjects/datasets/label-studio/data/datasets/mydataset/`: `data.yaml`, `images/train|val`, `labels/train|val`. Label Studio also runs as *root*, so hand the files back to yourself:

```bash
sudo chown -R $USER:$USER AIMV-Workspace/PythonProjects/datasets/label-studio/data/datasets
```

### Step 4.5 — Train on that dataset inside the AI container

`data.yaml` already points at `/workspace/PythonProjects/datasets/<name>` — the same folder you just exported into, so nothing needs copying:

```bash
cd AI_Python_Container
docker compose exec -w /workspace/PythonProjects student \
  yolo detect train data=datasets/mydataset/data.yaml model=yolov8n.pt epochs=3 imgsz=320
```

In VS Code the same command runs straight from the attached terminal, which already starts in `/workspace/PythonProjects`:

```bash
yolo detect train data=datasets/mydataset/data.yaml model=yolov8n.pt epochs=3 imgsz=320
```

(`epochs=3` is a quick smoke test — raise it once it works. Results land in `runs/detect/train…` inside the project folder; afterwards `docker compose exec student chown -R $(id -u):$(id -g) /workspace/PythonProjects/runs`.)

### Step 4.6 — Stop it

```bash
cd Label_Studio && docker compose down
```

Labels live in `AIMV-Workspace/PythonProjects/datasets/label-studio/data`. Fully offline — analytics are disabled, nothing leaves your machine.

---

## 5. llama.cpp — run a local language model

### Step 5.1 — Download a model file (once)

Download a `.gguf` model, e.g. *Qwen3-8B-Q6_K.gguf*, into `AIMV-Workspace/llama_container/models`:

```bash
mkdir -p AIMV-Workspace/llama_container/models
cp /path/to/Qwen3-8B-Q6_K.gguf AIMV-Workspace/llama_container/models/
ls AIMV-Workspace/llama_container/models
```

### Step 5.2 — Start it with the Linux command

`create_llama_container.ps1` is PowerShell **and** uses a Windows path (`${PWD}\models`) plus an unconditional `--gpus all`, so run this instead:

```bash
cd llama_container

MODEL="/models/Qwen3-8B-Q6_K.gguf"     # must be a FILE inside ./models, not the folder
HOST_PORT=9100

if nvidia-smi >/dev/null 2>&1; then
  IMAGE="ghcr.io/ggml-org/llama.cpp:server-cuda"; GPU="--gpus all"; NGPU=999; echo "NVIDIA GPU detected"
else
  IMAGE="ghcr.io/ggml-org/llama.cpp:server";      GPU="";           NGPU=0;   echo "No NVIDIA GPU - using CPU (slower)"
fi

docker network create ai-network 2>/dev/null || true   # exists already if Label Studio ran once

docker run -d -it --name llama-server --network ai-network $GPU \
  -p ${HOST_PORT}:8080 \
  -v "$PWD/models:/models" \
  "$IMAGE" \
  --host 0.0.0.0 --port 8080 --n-gpu-layers $NGPU --model "$MODEL"
```

- Server: **http://localhost:9100** (OpenAI-compatible API — `POST /v1/chat/completions`)
- Built-in chat page: **http://localhost:9100/**
- Logs / stop: `docker logs -f llama-server` · `docker rm -f llama-server`

> 🧠 No GPU? The command already picks the CPU image and `--n-gpu-layers 0` for you. Use a small model
> such as *Qwen2.5-1.5B-Instruct-Q4_K_M.gguf* so it stays responsive.
> 💡 Save the block above as `AIMV-Workspace/llama_container/start-llama.sh` and `chmod +x` it, then re-use it with `./start-llama.sh`.

---

## 6. Your every-day routine

```bash
# Start every block inside AIMV-Workspace (cd .. gets you back from a subfolder)

# 1. Make sure Docker is running (usually automatic on Linux)
sudo systemctl status docker --no-pager | head -3     # "active (running)"

# 2. Start your Python AI container
cd AI_Python_Container && bash ./run_container.sh
docker compose ps                                     # STATUS: Up ... (healthy)

# 3. VS Code: Ctrl+Shift+P -> "Dev Containers: Attach to Running Container" -> student-<backend>
#    then open /workspace/PythonProjects   (files live on your disk, edits are live)

# 4. Only when labelling images:
cd ../Label_Studio && mkdir -p ../PythonProjects/datasets/label-studio/data/files && docker compose up -d

# 5. Done for the day  (you are in Label_Studio)
docker compose down                                   # stop Label Studio
cd ../AI_Python_Container && docker compose stop      # park the AI box
```

Nothing is lost: your code, datasets and labels are ordinary folders under `AIMV-Workspace`.

> 🔑 After a training run, reclaim file ownership so VS Code can edit everything as you:
> `docker compose exec student chown -R $(id -u):$(id -g) /workspace/PythonProjects`

---

## 7. Troubleshooting

### General / startup

| # | Symptom | Fix |
|---|---------|-----|
| S1 | `docker: command not found` | Docker not installed — Step 1.2. |
| S2 | `permission denied while trying to connect to the Docker daemon socket` | You are not in the `docker` group yet: `sudo usermod -aG docker $USER`, then **log out and back in** (or `newgrp docker`). |
| S3 | `Cannot connect to the Docker daemon` | `sudo systemctl start docker`; make it boot automatically with `sudo systemctl enable docker`. Check with `systemctl status docker`. |
| S4 | `docker: 'compose' is not a docker command` | `sudo apt-get install -y docker-compose-plugin`. |
| S5 | `yaml: unknown tag !<!override>` when starting | Your Compose is too old for merge tags — use the "edit the file directly" fallback in Step 2.1, or update the plugin (Appendix A.3). |
| S6 | Build fails with *pull access denied / timeout* | Network hiccup pulling the ~7 GB CUDA image. Run `docker compose build` again — it resumes. Behind a proxy? Configure `/etc/docker/daemon.json` (`"proxies": {...}`) and restart Docker. |
| S7 | `Bind for 0.0.0.0:9089 failed: port is already allocated` | Find the owner: `ss -ltnp \| grep 9089` → stop that program, **or** change the left-hand number in that folder's `compose.yaml`. |
| S8 | `no space left on device` | `docker system prune -a` (unused images; your files are safe). Check `df -h ~` — you need 60 GB+. |
| S9 | On Fedora/RHEL: container starts but cannot read `/workspace` | SELinux is blocking the bind mount. Add `:z` to the volume lines in your override (e.g. `- ./workspace:/workspace:z`) and recreate, or test with `sudo setenforce 0`. |
| S10 | Everything worked, then stopped after a kernel update | The NVIDIA driver module was rebuilt/lost → reboot first; if still broken see **G3**. |

### GPU / CUDA

| # | Symptom | Fix |
|---|---------|-----|
| G1 | `CUDA available : False` inside the container | Run `docker compose exec student nvidia-smi`. **(a)** Works there but PyTorch says False → host driver too old for CUDA 13.2 (needs **≥ 580**): update, reboot, `docker compose up -d --force-recreate`. **(b)** Fails there too → Step 1.3: install the NVIDIA Container Toolkit, run `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`. **(c)** You have an AMD card → you must build with `--backend amd` (works on Linux only), and check `docker compose exec student rocminfo`. |
| G2 | `could not select device driver "" with capabilities: [[gpu]]` | The NVIDIA Container Toolkit is not installed or Docker was not restarted — Step 1.3. |
| G3 | `NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver` | Classic **Secure Boot** problem: the kernel module is unsigned. Reboot → BIOS → disable *Secure Boot*, or re-install the driver and enrol the MOK key when the blue screen appears (`sudo mokutil --disable-validation` also works). |
| G4 | `nouveau` is loaded / CUDA refuses to start | Blacklist the open-source driver: `echo -e "blacklist nouveau\noptions nouveau modeset=0" \| sudo tee /etc/modprobe.d/blacklist-nouveau.conf && sudo update-initramfs -u && reboot`. |
| G5 | Training runs but GPU utilisation is 0 % | Your code forces CPU — look for `device="cpu"` / `.to("cpu")`. Watch with `watch -n1 nvidia-smi` inside the container. |
| G6 | `CUDA out of memory` | Lower batch size / `imgsz=320`, use `yolov8n.pt`, fewer epochs, close Label Studio and llama-server while training. |

### GUI (OpenCV windows) & Jupyter

| # | Symptom | Fix |
|---|---------|-----|
| V1 | `cv2.imshow` → *"can't open display"* | Three things in order: **(1)** you created `compose.override.yaml` **and** added it to `COMPOSE_FILE` in `.env`, then ran `docker compose up -d --force-recreate`; **(2)** the container can see the socket — `docker compose exec student ls /tmp/.X11-unix` must list `X0`; **(3)** on the host run `xhost +local:`. |
| V2 | *"Authorization required, but no authorization protocol specified"* | Exactly the `xhost` step: run `xhost +local:` in a host terminal, then retry. |
| V3 | On Wayland the window never appears | Force Qt over X11 inside the container: `export QT_QPA_PLATFORM=xcb` (add it to the override's `environment:` to make it permanent). Or work headless with `cv2.imwrite("out.png", img)`. |
| V4 | `docker compose exec student ls /mnt/wslg` → *No such file* | Correct and expected — `/mnt/wslg` is WSL-only, which is why Step 2.1 exists on Linux. The socket you need is `/tmp/.X11-unix/X0`. |
| V5 | http://localhost:8888 does not open | You must start Jupyter yourself (Step 3.4) — the container boots into a shell, not Jupyter. Make sure you passed `--ip=0.0.0.0`, and use the port of **your** backend: 8888 CPU / 8889 NVIDIA / 8890 AMD. |
| V6 | The OpenCV window appears and closes at once; `waitKey(0)` returns `113` instantly | X lost a *KeyRelease*, so the window is flooded with auto-repeat: `cd /workspace/PythonProjects && bash scripts/env_fix.sh --keys`. |
| V7 | A script that uses `cv2` **and** `plt.show()` dies with *qt.qpa.plugin: Could not load the Qt platform plugin "xcb"* | matplotlib grabbed Qt before OpenCV did: `bash scripts/env_fix.sh --tk`, then run it again (details in Step 2.6). |
| V6 | Jupyter asks for a token | Use the Step 3.4 command with `--ServerApp.token='' --ServerApp.password=''`, or copy the full URL including `?token=` that Jupyter printed. |

### VS Code

| # | Symptom | Fix |
|---|---------|-----|
| C1 | "Attach to Running Container" list is empty | Container not running (`docker ps`) or the **Dev Containers** extension is missing. Start VS Code from your desktop, not with `sudo`. |
| C2 | Dev Containers says it cannot find Docker / snaps about permissions | You installed VS Code as a **Snap**. Remove it (`sudo snap remove code`) and install the `.deb` from Step 1.5; make sure your user is in the `docker` group (S2). |
| C3 | The VS Code terminal is your host shell, not the container | You attached to the wrong window — the attached one has a coloured badge bottom-left. Re-run **Attach to Running Container**. |
| C4 | `import torch` fails / red squiggles under imports | Wrong interpreter: `Ctrl+Shift+P` → **Python: Select Interpreter** → `/opt/venv/bin/python`. |
| C5 | VS Code says *"permission denied"* saving a file the container created | Root-owned files — run `docker compose exec student chown -R $(id -u):$(id -g) /workspace/PythonProjects`, or from host `sudo chown -R $USER:$USER AIMV-Workspace/PythonProjects`. |
| C6 | My saved code is not visible inside the container | You edited the wrong folder — see the gotcha in Step 3.3. Correct path: `AIMV-Workspace/PythonProjects`. |

### Label Studio / llama.cpp

| # | Symptom | Fix |
|---|---------|-----|
| L1 | Export returns **401 Unauthorized** | Enable **Legacy API token**: Account & Settings → Access Token, plus *Organization → API Tokens Settings* → enable legacy tokens; put that token in `.env`. |
| L2 | Export: `curl: (7) Failed to connect` | Label Studio is not running (`docker ps`), or you changed the port — the script uses `http://localhost:9089`. |
| L3 | Images don't appear in the project | Files must be in `AIMV-Workspace/PythonProjects/datasets/label-studio/data/files`, Local storage path must be `/label-studio/data/files`, then click **Sync**. |
| L4 | llama-server exits immediately; log says model not found | `$MODEL` still points at `/models/` or the filename does not match exactly — check with `ls AIMV-Workspace/llama_container/models` and `docker logs llama-server`. |
| L5 | `Network ai-network not found` | `docker network create ai-network`, then start again (Step 5.2 already does this). |
| L6 | On a CPU-only PC: `could not select device driver "nvidia"` | The old PowerShell script always passes `--gpus all`. Use the Step 5.2 command — it only adds `--gpus all` when `nvidia-smi` succeeds. |

> 🆘 Still stuck? Send your teacher: output of `docker compose ps -a`, `docker compose logs student`, `nvidia-smi` (or `rocminfo`), `grep COMPOSE_FILE .env`, plus the spec notes from Step 0.3.

---

## Appendix A — Useful commands (Linux)

### A.1 Docker, on your Linux host

| Command | What it does |
|---|---|
| `cd AI_Python_Container && bash ./build_container.sh --backend auto` | Build the image for your GPU (`nvidia` / `amd` / `cpu` also work) |
| `bash ./run_container.sh` | Start the container and wait until the environment is ready |
| `docker compose up -d` | Plain start of the containers in this folder |
| `docker compose up -d --force-recreate` | Recreate them (needed after editing any `compose*.yaml`) |
| `docker compose exec student bash` | Shell inside the running container (works for every backend) |
| `docker compose logs -f student` | Live logs — watch the first pip install here |
| `docker compose ps` / `docker ps` / `docker ps -a` | Container status (all / running / incl. stopped) |
| `docker compose exec student nvidia-smi` | Prove the GPU is visible inside the container (`rocminfo` on AMD) |
| `docker compose config` | Show the merged YAML — verifies your `compose.override.yaml` |
| `docker compose stop` / `down` | Stop (keeps data) / remove containers (volumes & files survive) |
| `docker compose down -v` | ⚠️ Also deletes the `python-packages` volume → full pip reinstall next start |
| `docker compose build --no-cache` | Full rebuild (slow, last resort) |
| `docker stats` / `docker system df` / `docker system prune -a` | Live usage / disk used by Docker / free space |
| `docker network ls` · `docker network create ai-network` | List / create the shared network |
| `docker rm -f llama-server` | Stop & remove the llama.cpp server |
| `sudo systemctl start\|stop\|enable\|status docker` | Control the Docker service itself |

### A.2 Inside the container (Linux shell)

| Command | What it does |
|---|---|
| `which python` → `/opt/venv/bin/python` | Confirm you are on the venv |
| `python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA available:', torch.cuda.is_available())"` | Quick GPU test (from `Usefull commands.txt`) |
| `python -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"` | TensorFlow GPU check |
| `check-gpu` | Full CUDA + OpenCV GUI verification (installed in the image; = `bash /workspace/check_python_gpu_and_gui.sh`) |
| `cd /workspace/PythonProjects && python test_env/test.py` | The class smoke test — always work from the project root |
| `python test_env/training_test.py` · `python test_env/inference_test.py` | Train a tiny CNN, then run inference on it (Step 2.5) |
| `bash scripts/env_fix.sh [--keras\|--keys\|--tk\|--check]` | Repair Keras import warnings, stuck X keys, matplotlib backend (Step 2.6) |
| `pip list` · `pip install <package>` | List / add packages (stored in the volume, survives restarts) |
| `watch -n1 nvidia-smi` | Live GPU usage while training |
| `jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.token=''` | Browser notebook — host URL follows the backend: 8888 CPU / 8889 NVIDIA / 8890 AMD |
| `yolo detect train data=datasets/mydataset/data.yaml model=yolov8n.pt epochs=3` | Train YOLO on an exported set (from `/workspace/PythonProjects`) |
| `echo $DISPLAY` · `ls /tmp/.X11-unix` | GUI bridge sanity check |
| `df -h /workspace` · `du -sh /workspace/*` | Space used by your workspace |
| `chown -R $(id -u):$(id -g) /workspace` | Give host-side ownership of generated files back to you |
| `exit` | Leave the shell — does **not** stop the container |

### A.3 Linux host checks & maintenance

| Command | What it does |
|---|---|
| `docker compose version` | Should be a 2024-or-newer build so `!override` works |
| `sudo apt-get update && sudo apt-get install -y docker-compose-plugin` | Update Compose from Docker's repo |
| `nvidia-smi` (host) | Driver + highest supported CUDA version (need ≥ 13.2 → driver ≥ 580) |
| `sudo ubuntu-drivers list --gpgpu` / `sudo ubuntu-drivers install` | Ubuntu: see/install recommended drivers |
| `cat /etc/docker/daemon.json` | Should contain an `nvidia` runtime after Step 1.3 |
| `groups` | Your groups — must include `docker` |
| `ss -ltnp \| grep -E '8888\|9089\|9100'` | Which process holds a port |
| `df -h ~ && docker system df` | Free space, host side and Docker side |
| `uname -r` · `cat /etc/os-release` | Kernel / distro version |
| `ls -l /tmp/.X11-unix` | X11 sockets available (`X0`, `X1`, …) |
| `xhost +local:` / `xhost -local:` | Allow / disallow local apps (incl. containers) to open windows |

### A.4 Reset / start over (safe order — your files are never touched)

```bash
cd AI_Python_Container
docker compose down              # containers gone; files + packages kept
docker compose down -v           # ALSO wipes installed pip packages -> next start reinstalls (~20 min)
docker compose build --no-cache  # full rebuild (slow, last resort)
docker compose up -d             # bring it back
```

> ✅ `PythonProjects` (including `PythonProjects/datasets/label-studio/data`), `AI_Python_Container/workspace` and `llama_container/models` are ordinary folders under `AIMV-Workspace`. None of these commands delete them.

## Appendix B — How the setup works on Linux

### B.1 The layers, top to bottom

```
Your Python code  (AIMV-Workspace/PythonProjects)
      |  bind mount -> /workspace/PythonProjects
Container "student-cpu" | "student-nvidia" | "student-amd"   Ubuntu 24.04 + PyTorch/TensorFlow + Jupyter + OpenCV
      |  named volume "python-packages" keeps your pip installs
Docker Engine (dockerd)    installed natively on YOUR kernel - no VM, no WSL
Linux kernel + GPU driver (NVIDIA >= 580, or ROCm for AMD)
```

On Windows the container runs inside a lightweight VM managed by Docker Desktop/WSL2.
On Linux there is **no extra layer**: containers are ordinary processes of your own OS
that share its kernel, which is why they start faster and lose almost no GPU performance.

### B.2 The scripts in this folder — what to use on Linux

| Script | What it does | On Linux |
|---|---|---|
| `verify_docker_settings.ps1` | Checks Docker + NVIDIA runtime, writes a `compose.override.yaml` with `/mnt/wslg` paths | **Do not run.** It is PowerShell-only and its WSLg paths do not exist here. Step 2.1 does the same job. |
| `AI_Python_Container/build_container.sh` | Picks a backend (`auto`/`nvidia`/`amd`/`cpu`), builds it, records it in `.env`, starts and waits for it | **Use this one** (Step 2.2) |
| `AI_Python_Container/run_container.sh` | Starts the recorded backend and waits for “environment ready”; `-t` opens a shell | **Use this one** (Step 2.3) |
| `AI_Python_Container/build_container.ps1` | `docker compose build` + a CUDA test | Use the `.sh` twin above |
| `AI_Python_Container/run_container.ps1` | `docker compose up -d` + prints how to get in | Use the `.sh` twin above |
| `Label_Studio/start-label-studio.ps1` | Creates `../PythonProjects/datasets/label-studio/data/files`, starts Label Studio, waits for the port, opens the browser | `mkdir -p ../PythonProjects/datasets/label-studio/data/files && docker compose up -d` (Step 4.1) |
| `Label_Studio/stop-label-studio.ps1` | `docker compose down` | Same command |
| `Label_Studio/export-yolo-dataset.ps1` | Downloads annotations from the API, zips images + YOLO labels | Use the bash script in Step 4.4 - same output format |
| `llama_container/create_llama_container.ps1` | Starts `llama-server` on port 9100 in `ai-network` | Use the bash command in Step 5.2 (fixes the Windows path and CPU-only case) |

**Bottom line:** everything these scripts do is a few plain `docker` commands, and
`compose.yaml` files are identical on both systems. The `.ps1` files are convenience wrappers only.

### B.3 How the GPU reaches your code (Linux way)

1. Your host has an **NVIDIA kernel driver** (`nvidia-smi` works).
2. `--gpus all` in `compose.yaml` is only a request; the **NVIDIA Container Toolkit**
   (`nvidia-ctk runtime configure --runtime=docker`) registers a hook in `/etc/docker/daemon.json`.
3. At start-up that hook mounts the driver libraries and the `/dev/nvidia*` devices into the container.
4. The CUDA toolkit inside the image compiles and runs kernels against those libraries, so
   PyTorch reports `torch.cuda.is_available() == True`.

Rule: **the host driver decides the maximum CUDA version.** Image = CUDA 13.2 -> driver >= 580.
You never install a CUDA SDK on the host for this to work - only the driver plus the toolkit.

### B.4 How GUI windows reach your desktop

The image ships OpenCV built **with** GUI support, but a container has no screen of its own.

| | Windows 11 (WSL2) | Linux (this manual) |
|---|---|---|
| Display server inside | WSLg: Wayland + XWayland under `/mnt/wslg` | Your real session: X11 socket `/tmp/.X11-unix` |
| How it gets in | Docker Desktop forwards it automatically; `compose.yaml` already has the paths | You pass `DISPLAY`, `XDG_RUNTIME_DIR` and mount the sockets yourself - `compose.override.yaml` (Step 2.1) |
| Permission | Free | `xhost +local:` (or a Wayland/XWayland setup) |

That is the **only** functional difference between the two manuals: the same `cv2.imshow()` call,
different plumbing. If you would rather not open windows at all, save images with
`cv2.imwrite("out.png", img)` or view pictures inside Jupyter - no display needed.

### B.5 Where your data and packages live

| Kind | Defined in | Shows up as | Deleted by |
|---|---|---|---|
| **Bind mount** (your code) | `volumes: - ./workspace:/workspace` | A real folder on your disk | Only you, with `rm` |
| **Named volume** (`/opt/venv`) | top-level `volumes:` + a mount line | Managed by Docker, invisible in your folder | `docker compose down -v` |
| **Port publish** (`"8888:8888"`) | `ports:` | `localhost:8888` on your host | Nothing |

Two consequences to remember:

1. **Two mounts, two folders.** `/workspace` is the shared scratch space that comes with the
   image (`AI_Python_Container/workspace`), while `/workspace/PythonProjects` is your own project
   folder (`AIMV-Workspace/PythonProjects`). They are separate mounts — keep your code in `AIMV-Workspace/PythonProjects`.
2. **Ownership.** On Linux the container writes files as **root**, so a file it creates inside
   your home folder can be read-only for you. Fix:
   `docker compose exec student chown -R $(id -u):$(id -g) /workspace/PythonProjects`

### B.6 Networking

Each compose project has its own private network, so containers reach each other by name.
Label Studio, llama.cpp and your `student-<backend>` container are joined to one shared network **`ai-network`**
(created automatically by Label Studio's compose file; create it once with
`docker network create ai-network` if you start llama.cpp or the AI container first).
Published ports (`8888`, `9089`, `9100`) are what your browser on the host can reach.

### B.7 Known quirks in this repository (same as Windows unless noted)

| Thing | Reality | What to do |
|---|---|---|
| Label Studio listens on 8080 *inside* the container | `compose.yaml` publishes it as **9089** (`"9089:8080"`) | Use http://localhost:9089 from your browser |
| Export scripts default to `http://localhost:9089` | Matches the published port in `compose.yaml` | Only pass another URL if you changed `"9089:8080"` |
| `.ps1` scripts everywhere | PowerShell-only, and some use Windows paths (`${PWD}\models`) | Use the bash equivalents in this manual |
| `create_llama_container.ps1` sets `$model = "/models/"` | llama.cpp needs a **file** path | Set `MODEL=/models/<name>.gguf` (Step 5.2) |
| Same script always passes `--gpus all` | Fails on CPU-only machines | Step 5.2 detects `nvidia-smi` first |
| Jupyter is not started by the container | Image default command is a shell | Start it yourself (Step 3.4) |
| `verify_docker_settings.ps1` writes `/mnt/wslg` paths | WSL-only, breaks on Linux | Never run it here; Step 2.1 replaces it |

---

## Appendix C — Ports and logins

| Service | Open in your browser | Container → host port | Login | Started by |
|---|---|---|---|---|
| JupyterLab (AI container) | http://localhost:8888 · **:8889** NVIDIA · **:8890** AMD | 8888 → 8888 / **8889** / **8890** | none, with the Step 3.4 command | you, inside the container |
| Label Studio | **http://localhost:9089** | 8080 → **9089** | `admin@local.test` / `admin1234` | `docker compose up -d` in `Label_Studio/` |
| llama.cpp server | http://localhost:9100 (API `/v1/chat/completions`) | 8080 → **9100** | none | the bash command in Step 5.2 |
| ML backends (SAM / Grounding DINO / EasyOCR / Tesseract) | commented out in `Label_Studio/compose.yaml` | 9091–9094 → 9090 | — | uncomment when the teacher asks |

Container names: **`student-cpu`** / **`student-nvidia`** / **`student-amd`** (one at a time), **`label-studio`**, **`llama-server`** · Network: **`ai-network`** · Python venv in container: **`/opt/venv`** (Python 3.12).
The Jupyter port and the container name both follow the backend recorded in `AI_Python_Container/.env`.
Identical on Windows and Linux — only the installation steps differ.

> 🔒 **Linux-specific warning:** the compose files publish plain `"9089:8080"` / `"8888:8888"` (plus `8889`/`8890` on GPU builds), which on
> Linux means **every interface of your machine**, not just `localhost` like Docker Desktop does on Windows.
> On campus Wi-Fi a classmate could reach `http://<your-ip>:9089`. Keep the default password only in the
> classroom, or bind to your own machine by editing the mapping to `"127.0.0.1:9089:8080"` (same for 8888/8889/8890/9100).

---

## Appendix D — Folder map (where everything lives)

```
AIMV-Workspace/                      <- this course folder (keep it on a Linux filesystem)
├── MANUAL_Linux.md                  <- you are here
├── MANUAL_Windows11.md              <- the Windows twin of this manual
├── verify_docker_settings.ps1       <- PowerShell only, do not run on Linux
│
├── PythonProjects/                  ⭐ YOUR MAIN PROJECT   -> /workspace/PythonProjects
│   ├── main.py
│   ├── test_env/                    <- smoke tests: test.py, imshow_test.py, training_test.py,
│   │                                   opencv_matplotlib_show.py, inference_test.py (+ CIFAR-10 zip)
│   ├── scripts/                     <- env_fix.sh, xfix_stuck_keys.py (+ .ps1 twins)
│   ├── datasets/                    <- your data lives with your code
│   │   └── label-studio/data/       <- all Label Studio data (database + uploads)
│   │       ├── files/               <- put images to label HERE
│   │       └── datasets/<name>/     <- exported YOLO datasets land here
│   ├── .vscode/settings.json        <- pins /opt/venv/bin/python
│   └── CourseContent/               <- course examples (Vision, MNIST, YoloPAPI, tools)
│
├── AI_Python_Container/             <- the AI workstation container
│   ├── Dockerfile                   <- CPU base; backend overlays add CUDA / ROCm
│   ├── compose.yaml                 <- project name "student", port 8888, mounts, WSLg env (replaced!)
│   ├── compose.nvidia.yaml          <- GPU overlay: student-nvidia, host port 8889
│   ├── compose.amd.yaml             <- ROCm overlay: student-amd, host port 8890 (Linux only)
│   │                                   (a `cpu` build needs no overlay - the base file is CPU)
│   ├── .env                         <- written by build_container.sh: COMPOSE_FILE=… (Step 2.1 edits it too)
│   ├── compose.override.yaml        ← YOU create this in Step 2.1 (real X11 paths)
│   ├── requirements/                <- common.txt + pytorch-<backend>.txt + tensorflow-<backend>.txt
│   ├── entrypoint.sh                <- first-run venv + pip install, then writes /tmp/.container-ready
│   ├── build_container.sh           <- use this (Step 2.2)
│   ├── run_container.sh             <- use this (Step 2.3)
│   ├── *.ps1                        <- Windows helpers - ignore them here
│   └── workspace/                   -> /workspace  (shared scratch space)
│       └── check_python_gpu_and_gui.sh   <- installed in the image as `check-gpu`
│
├── Label_Studio/                    <- image annotation
│   ├── compose.yaml                 <- 9089:8080, ai-network, offline flags
│   ├── .env                         <- LABEL_STUDIO_API_KEY=... (you paste it, Step 4.2)
│   └── export-yolo-dataset.sh       ← YOU create this in Step 4.4 (bash port of the .ps1)
│
└── llama_container/                 <- local LLM server
    ├── create_llama_container.ps1   <- Windows helper, and $model is wrong - see Step 5.2
    ├── start-llama.sh               ← optional: save the Step 5.2 block here
    ├── Dockerfile.llama             <- builds llama.cpp with CUDA from source
    └── models/                      <- put .gguf model files here -> /models
```

> 💡 Keep the folder on an **ext4/btrfs** filesystem (your home directory is fine).
> Avoid `/mnt/...`, NTFS partitions and Dropbox-style sync folders: bind mounts there are slow
> and lose the permission bits that GUI and `chown` depend on.

---

### You made it 🎉

**The commands you will use most:**

```bash
# each line below is run from AIMV-Workspace
cd AI_Python_Container && bash ./run_container.sh       # start the AI box (build it first: --backend auto)
# VS Code: Ctrl+Shift+P -> "Dev Containers: Attach to Running Container" -> student-<backend>
#          then open /workspace/PythonProjects
xhost +local:                                           # allow GUI windows (new login)
cd Label_Studio && docker compose up -d                 # label images  -> :9089
cd Label_Studio && docker compose down                  # finished labelling
cd AI_Python_Container && docker compose stop           # end of the day
```

```bash
# inside the container / VS Code terminal, always from the project root
cd /workspace/PythonProjects
python test_env/test.py                                 # does the environment work?
bash scripts/env_fix.sh                                 # repair Keras / stuck keys / matplotlib
```

> On Windows 11? Everything above maps to [`MANUAL_Windows11.md`](MANUAL_Windows11.md) — same container names,
> same Jupyter ports per backend; only AMD works here and not there.
