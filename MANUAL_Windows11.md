# Student Quick-Start Manual — AI Docker Containers (Windows 11)

> ⚠️ **This manual is written for Windows 11 only.**
> Every step was written and checked against Windows 11 + WSL2 + Docker Desktop.
> If you are on **Linux**, use [`MANUAL_Linux.md`](MANUAL_Linux.md) instead — the steps are different.
> Windows 10 is **not** covered (some required WSLg features are missing or unreliable there).
> 📁 All paths are written **relative to the course folder `AIMV-Workspace`**, wherever you keep it — see “How to read the command boxes”.

**Goal of this manual:** in about 45 minutes you will have a GPU-accelerated Python AI
environment running in Docker, editable from VS Code, plus an image-labelling tool
(Label Studio) and a local chat-model server (llama.cpp).

**You do not need to understand Docker to finish this manual.** Follow the steps top to bottom.
The "why" is in the Appendix at the end.

---

## Table of Contents

| # | Section | Time |
|---|---------|------|
| [0](#0-check-your-own-computer-first-do-this-before-anything) | **Check your own computer first** | 5 min |
| [1](#1-one-time-installation) | One-time installation | 25 min |
| [2](#2-run-the-python-ai-container) | Run the Python AI container | 10 min |
| [3](#3-use-vs-code-with-the-container-your-main-workflow) | **Use VS Code with the container** (main workflow) | 10 min |
| [4](#4-label-studio--label-your-images) | Label Studio — label your images | 5 min |
| [5](#5-llamacpp--run-a-local-language-model) | llama.cpp — run a local language model | 5 min |
| [6](#6-your-every-day-routine) | Your every-day routine | 2 min |
| [7](#7-troubleshooting) | Troubleshooting | — |
| [A](#appendix-a--useful-commands) | **Appendix A — Useful commands** | — |
| [B](#appendix-b--how-it-actually-works) | Appendix B — How it actually works | — |
| [C](#appendix-c--ports-and-logins) | Appendix C — Ports and logins | — |
| [D](#appendix-d--folder-map-where-everything-lives) | Appendix D — Folder map | — |

### How to read the command boxes

| Prompt shown | Where you type it |
|---|---|
| `PS C:\...> **command**` | **PowerShell on Windows** (Start menu → type `powershell`) |
| `root@student-cpu:/workspace# **command**` | **Inside the container** (VS Code terminal after Step 3, or `run_container.ps1 -t`). The host name follows the backend: `student-cpu`, `student-nvidia`, `student-amd` |
| `[wsl] $ **command**` | **Ubuntu / WSL shell** — labelled *WSL step* |

> 💡 Copy-paste works in PowerShell: press **Enter** after pasting. A box with several lines can be pasted as one block.

> 📁 **The course folder is named `AIMV-Workspace`.** Every step in this manual is written **relative to that folder**, so it does not matter where you copy it to. Recommended location: the root of a disk — **`C:\AIMV-Workspace`.**
>
> ### Markdown preview in VS Code
> Open any `.md` file → press **Ctrl+Shift+V** for a rendered preview.
> Press **Ctrl+K then V** to open preview side-by-side (raw + rendered together).
> Renders tables, code blocks, TOC anchor links, etc. natively — no extension needed.
> Bonus: *Markdown All in One* or *Markdown Preview Enhanced* extensions add a clickable table of contents in the sidebar, handy for the manuals' long Table of Contents section.
>
> 💻 **Convention:** open PowerShell *inside* `AIMV-Workspace`; commands then read `cd .\AI_Python_Container` / `cd .\Label_Studio`, and `cd ..` steps back out. No absolute paths are used, so nothing breaks if you move the folder — if your prompt is somewhere else, `cd ..` (or a fresh terminal) brings you back.
>
> ⚠️ **Keep the path free of spaces.** Do not put `AIMV-Workspace` inside folders whose names contain spaces or other non-ASCII characters (`C:\Users\Jane Doe\My Projects\AIMV-Workspace`): several scripts and Docker commands do not quote paths correctly and will break. That is also why `C:\AIMV-Workspace` is recommended.

---

## 0. Check your own computer first (do this before anything!)

Everything fails silently if your machine is too small, so spend 5 minutes here.

### 0.1 Open PowerShell and run these four checks

```powershell
# 1) Am I on Windows 11?   -> must show Version 22H2 or newer / Build 22000+
systeminfo | Select-String "^OS Name","^OS Version"

# 2) How much RAM, and is the CPU 64-bit?
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory,SystemType

# 3) Do I have an NVIDIA GPU, and which CUDA version can its driver run?
nvidia-smi

# 4) How much free disk space on C:?
Get-PSDrive C | Select-Object @{n='FreeGB';e={[math]::Round($_.Free/1GB,0)}}
```

### 0.2 Compare with the requirements

| Item | Minimum (works, slow) | Recommended (comfortable) | You must be here for CUDA training |
|------|----------------------|---------------------------|-----------------------------------|
| **OS** | Windows 11 (build 22000+) | Windows 11 23H2 / 24H2 or newer | — |
| **CPU architecture** | 64-bit (x64 or ARM64) | x64 | x64 |
| **RAM** | 8 GB | 16 GB or more | 16 GB+ |
| **Free disk on C:** | 60 GB | 120 GB SSD | — |
| **GPU** | none (CPU-only works) | NVIDIA RTX with 8 GB VRAM | NVIDIA GTX 1650 / RTX 2060 or newer, 6 GB+ VRAM |
| **CUDA Version shown by `nvidia-smi`** | any | — | **13.2 or higher** |

### 0.3 What your result means

- ✅ **`nvidia-smi` printed a table with "CUDA Version: 13.2" (or higher)** → you have full GPU acceleration. Continue to Step 1.
- 🟡 **`nvidia-smi` printed a table but CUDA Version is lower than 13.2** → update your NVIDIA driver: <https://www.nvidia.com/Download/index.aspx> → then reboot and check again. PyTorch/TensorFlow will not use the GPU with an old driver.
- 🟡 **`nvidia-smi`: "command not found"** → you have no NVIDIA GPU (Intel/AMD graphics or a lab PC). **You can still do the whole course.** The container runs on CPU, and the llama.cpp script automatically picks the CPU image. Training will be slow — use small models and small images.
- 🔴 **Less than 60 GB free disk** → free space *before* installing; the CUDA image alone is ~7 GB and Python packages add ~12 GB.
- 🔴 **Windows 10** → ask your teacher before continuing; this manual does not support it.

> 📌 **Write down your answers**, you may need them when asking for help:
> Windows build `______` · RAM `______` GB · Free disk `______` GB · GPU `______` · CUDA Version `______`

---

## 1. One-time installation

Do these five steps once. Next time you start working, skip straight to Step 6.

### Step 1.1 — Enable WSL2 with **Ubuntu 24.04**  *(Windows-only step)*

The class scripts expect a WSL distro named **`Ubuntu-24.04`**. Open PowerShell **as Administrator** (Start → type `powershell` → right-click → *Run as administrator*) and check what is available:

```powershell
wsl --list --online | Select-String ubuntu     # names you can install
wsl --list --verbose                           # distros already installed on this PC
```

Install Ubuntu 24.04 (skip this if `wsl --list --verbose` already shows `Ubuntu-24.04`):

```powershell
wsl --install -d Ubuntu-24.04
```
**NOTE:** when typing in your password, it will not display any characters when typing. This is expected. It will hide you typed characters. Type your password and press enter.

On first start an Ubuntu window opens — create a Linux username and password (this is separate from your Windows login; you will need it later). Then exit the Ubuntu terminal by executing `exit`. Set Ubuntu-24.04 as the default WSL distro:
```powershell
wsl --setdefault Ubuntu-24.04
```

Now **reboot the computer**. Open PowerShell after reboot. Verify in PowerShell:

```powershell
wsl --version
```

You must see `WSL version: 2.x` **and** a line with `WSLg`. If `WSLg` is missing, run `wsl --update` and reboot.

> ❗ If you get *"Virtualization was disabled in BIOS"* → enable **Intel VT-x** or **AMD SVM** in your BIOS/UEFI. Ask your teacher or IT desk; this is a hardware switch, not a software setting.

Install GUI (Graphical User Interface) packages in the WSL Ubuntu distro (copy-paste following section):

```powershell
wsl -d Ubuntu-24.04 -- bash -c "
sudo apt update &&
sudo apt upgrade -y &&
sudo apt install -y x11-apps"
```

### Step 1.2 — Install Docker Desktop

Download and install **Docker Desktop for Windows**: <https://www.docker.com/products/docker-desktop/>
Use *"AMD64"* for normal Intel/AMD laptops. Keep the tick **"Use WSL 2 instead of Hyper-V"** enabled.

Start **Docker Desktop** after installing and wait until the whale icon in the taskbar stops animating (Engine is *running*).

### Step 1.3 — Turn on WSL integration  *(Windows-only step)*

This is the single most common reason students get stuck.

1. Docker Desktop → gear icon ⚙️ (**Settings**)
2. **Resources → WSL integration** → turn **ON** `Ubuntu-24.04` (and *Default distro*) → **Apply & restart**
3. **Resources → Advanced** → make sure **"Use the WSL 2 based engine"** and **GPU Support** are ON
4. **Resources → Network → Host network** → turn **ON** if available (helps containers talk to each other)
5. **Now RESTART your PC** — the WSL integration only applies to a fresh WSL start (`wsl --shutdown` works too).

> ❗ The integration must be enabled for the distro named **`Ubuntu-24.04`**, not for another Ubuntu you may have installed earlier. `wsl --list --verbose` shows the exact names; `verify_docker_settings.ps1` checks exactly this one.
### Step 1.4 — NVIDIA driver: read this carefully

- ✅ Install/keep the normal **Windows** NVIDIA driver (GeForce/Game Ready or Studio). That is all you need. https://www.nvidia.com/en-us/drivers/
- ❌ **Do NOT install CUDA, cuDNN, or a GPU driver inside Ubuntu/WSL.** The container already contains CUDA 13.2 and uses the Windows driver through Docker. Installing CUDA in WSL breaks GPU access.

### Step 1.5 — Let PowerShell run the class scripts  *(Windows-only step)*

PowerShell blocks downloaded scripts by default. Run once (normal PowerShell is enough):

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Answer `Y`. This affects only your own user account and is reversible with `Set-ExecutionPolicy -Scope CurrentUser Restricted`.

### Step 1.6 — Verify everything

Open **File Explorer** and navigate to the course folder — recommended location `C:\AIMV-Workspace` (short path, no spaces) → right-click `verify_docker_settings.ps1` → **Run with PowerShell**
(Or in PowerShell: `cd C:\AIMV-Workspace` then `.\verify_docker_settings.ps1`)

You want to see:

```
Checking WSL2...                        WSL2 enabled                          (green)
Checking Docker WSL Integration...      WSL integration: ENABLED (config.)    (green)
Verifying Docker access from Ubuntu-24.04...
Docker access: OK
Docker Desktop integration is working.
```

| Result | Fix |
|---|---|
| `WSL2 NOT enabled` (red) | Go back to Step 1.1, reboot |
| `WSL integration: DISABLED` (red) + “Ubuntu-24.04 is not enabled in Docker Desktop” | Go back to Step 1.3 and tick **Ubuntu-24.04**; if `wsl --list --verbose` shows a different name, install/tick that one instead |
| `Docker access: FAILED` + “Cannot connect to the Docker daemon” | Docker Desktop is not running — start it, wait for the whale to stop animating, run again |
| `Docker access: FAILED` + “docker could not be found” | Integration is configured but the CLI is missing inside Ubuntu-24.04 — reinstall Docker Desktop and re-enable the integration |
| `Docker Desktop settings file not found.` | Start Docker Desktop once so it can create its settings, then run again |

✅ **Checkpoint:** both lines green → installation finished.

---

## 2. Run the Python AI container

This is your Python + PyTorch + TensorFlow + OpenCV workstation with GPU access.

### Step 2.1 — Build it (once, ~10–30 min)

Make sure **Docker Desktop is running**, then in PowerShell go to the container folder and run the build script:

```powershell
cd .\AI_Python_Container
.\build_container.ps1 -Backend auto -Distro Ubuntu-24.04
```

The script asks which **backend** to build (it prompts if you leave `-Backend` out):

| `-Backend` | What you get | When |
|---|---|---|
| `auto` *(default)* | NVIDIA if `nvidia-smi` works inside WSL, else AMD if `/dev/kfd` exists, else CPU | you are not sure — **use this** |
| `nvidia` | CUDA image, container **`student-nvidia`**, host port **8889** | you have an NVIDIA GPU |
| `amd` | ROCm build of PyTorch, container **`student-amd`**, host port **8890** | native Linux only — refuses to run in WSL2, use `cpu` here |
| `cpu` | plain Ubuntu image, container **`student-cpu`**, host port **8888** | no GPU / lab PCs |

What happens:

* the choice is written to `AI_Python_Container\.env` as `COMPOSE_FILE=compose.yaml:compose.<backend>.yaml`, so every later plain `docker compose …` command uses the same backend;
* the image is built (`nvidia/cuda:13.2.1-cudnn-devel-ubuntu24.04` for `nvidia`, `ubuntu:24.04` for `cpu`/`amd`) and then the container is started;
* ⏳ an NVIDIA build downloads a **~7 GB** base image, a CPU build only ~30 MB plus the Python packages. **This is normal — do not close the window.** If it stops with a network error, run the same command again; Docker resumes where it stopped.

> 💡 `-Distro` names the WSL distro that hosts Docker (`Ubuntu-24.04`, see Step 1.1). `run_container.ps1` already defaults to `Ubuntu-24.04`; pass `-Distro <name>` to either script if your distro has a different name.

### Step 2.2 — Start it (every session)

In File Explorer, navigate to `AI_Python_Container`, right-click an empty spot and choose **Open in Terminal**, then:

```powershell
.\run_container.ps1          # start and wait until the environment is ready
.\run_container.ps1 -t       # ... and open a shell inside the container afterwards
.\run_container.ps1 -c       # ... and run the GPU + GUI self-test (check-gpu)
```

It prints `Workspace: /mnt/c/...` — your folder converted for Linux, nothing to worry about — then **waits** until the container reports *healthy* and prints `Container is ready.`

### Step 2.3 — First start only: the package install

On the **very first start** the container installs PyTorch, TensorFlow and the rest into `/opt/venv` (several GB, **10–25 minutes**). `run_container.ps1` shows the `pip install …` lines while it waits, so leave it running.

* Ready marker inside the container: `/tmp/.container-ready` (that is what the healthcheck looks for);
* install marker: `/opt/venv/.initialized`, so it never installs again;
* to watch the log from a second PowerShell window: `docker logs -f student-cpu` (or `student-nvidia`) — stop watching with `Ctrl+C`.

> ⚠️ Until this finishes, `import torch` fails. Be patient.

### Step 2.4 — Verify the environment with the test scripts

Open a terminal inside the container (`.\run_container.ps1 -t`, or `` Ctrl+` `` in the attached VS Code window) and **stay in the project root** — several test scripts read files relative to it:

```bash
cd /workspace/PythonProjects
```

Run the scripts in `test_env/` in this order; each one proves one layer of the container.

| # | Command | What it proves | You should see |
|---|---------|----------------|----------------|
| 1 | `python test_env/test.py` | PyTorch imports, GPU flag, OpenCV GUI | `PyTorch version : 2.x.x+cu…`, `CUDA available : True/False`, window **“OpenCV GUI Test”** with green text → press a key to close it |
| 2 | `python test_env/imshow_test.py` | X11 window + keyboard: reads `test_env/region_result_non_blur.png` and shows it | A window titled **test** that stays open until you press a key |
| 3 | `python test_env/opencv_matplotlib_show.py` | OpenCV **and** matplotlib windows in the same process (Tk backend), CIFAR-10 images from the local cache | First a plot window, then an OpenCV window — close both |
| 4 | `python test_env/training_test.py` | TensorFlow + Keras really train: small CNN, 5 epochs on the bundled CIFAR-10 archive (no download) | `Model saved as cifar10_model.keras`, then a loss/accuracy plot |
| 5 | `python test_env/inference_test.py` | The saved model runs inference and matplotlib renders it | A grid of ten predictions, green = correct, red = wrong |

Notes:

* ✅ Steps 1–3 are quick; step 4 is the slow one on CPU (several minutes) — that is expected.
* 📦 **Why the folder matters:** `training_test.py` looks for `datasets/cifar-10-python.tar.gz` **relative to the folder you run from**. From `/workspace/PythonProjects` it finds the bundled 170 MB archive; from anywhere else Keras starts downloading it again.
* `CUDA available : False` on an NVIDIA machine → [Troubleshooting](#7-troubleshooting), item **G1**. On a CPU build `False` is **correct**.
* `test_env/broken_opencv_matplotlib_example.py` is the deliberately broken twin of step 3 — it shows what the Qt/`xcb` clash looks like. Run it only to see the error message.
* There is also a one-shot checker installed in the image: `check-gpu` (same script as `bash /workspace/check_python_gpu_and_gui.sh`).

### Step 2.5 — Repairs for a fresh environment (`scripts/env_fix.sh`)

Three things break whenever a container or venv is brand new. One script fixes all of them — run it in the **container** terminal, from the project root:

```bash
cd /workspace/PythonProjects
bash scripts/env_fix.sh            # apply every fix
bash scripts/env_fix.sh --check    # report only, change nothing
bash scripts/env_fix.sh --wait 900 # first wait up to 900 s for the first-run install, then fix
```

| Flag | Problem it repairs |
|---|---|
| `--keras` | VS Code/Pylance says *“Import `tensorflow.keras.datasets` could not be resolved”* although the code runs. TF ≥ 2.16 creates `tf.keras` only at runtime, so there is no folder for the analyser to read; the script re-creates it as a symlink to `keras/_tf_keras/keras`. |
| `--keys` | `cv2.imshow` window vanishes instantly / `waitKey(0)` returns `113`: WSLg sometimes loses a *KeyRelease*, so X thinks a key is held down and floods the window with auto-repeat. The script releases the stuck keys. |
| `--tk` | A script that imports `cv2` **and** calls `plt.show()` aborts with *qt.qpa.plugin: Could not load the Qt platform plugin "xcb"*. The script installs `python3-tk` if needed and pins `backend : TkAgg` in `~/.config/matplotlib/matplotlibrc`, so OpenCV keeps Qt to itself. |

After `--keras`: in VS Code press `Ctrl+Shift+P` → **Python: Restart Language Server** (or *Reload Window*) so Pylance re-reads the tensorflow layout.

From Windows PowerShell you can call the same repair through the wrapper (note the explicit container name and project path):

```powershell
cd .\PythonProjects
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Container student-cpu -Wait 900
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Container student-cpu -Check
```

> 💡 Replace `student-cpu` with `student-nvidia` / `student-amd` if that is the backend you built. The wrapper defaults to `/workspace/PythonProject`; add `-RemotePath /workspace/PythonProjects` if your project is mounted anywhere else.

### Step 2.6 — Attach a USB camera to WSL2 *(Windows-only step, optional)*

Use this step for a built-in or external USB webcam that a Python/OpenCV program must access from the container. It forwards the physical Windows USB device through WSL2; it only creates a local network camera stream when selecting the 'cast' mode. You can choose to launch the camera from the run_container.ps1 script (Automated) or use the minimal setup and launch.


#### `*` Automated Install and Launch from run_container.ps1
--- 
Open a terminal in AI_Python_Container folder and launch the container using one of the desired options:

  1. Default, last known configuration is used. Tries USB attached/itegrated camera first.
  ```powershell
  .\run_container.ps1
  ```
  2. USB, tries USB attached/integrated camera first.
  ```powershell
  .\run_container.ps1 -Usb
  ```
  3. Cast, tries casting the camera over a local network stream. Instead of using cv2.VideoCapture() to request camera feed, use the camera casting python script located at `AIMV-Workspace\PythonProjects\CourseContent\tools\camcast.py`. The same folder contains `viewer_demo.py` to showcase example usage.
  ```powershell
  .\run_container.ps1 -Cast
  ```
  &emsp;&emsp;&emsp;Obtain casting feed
  ```python
  from camcast import RemoteCamera
  cam = RemoteCamera()
  ok, cam_capture = cam.read()
  ```
---

#### `*` Minimal Install and Launch 
--- 
1. Install `usbipd-win` once in an elevated PowerShell window:

```powershell
winget install --interactive --exact dorssel.usbipd-win
```

If `winget` is unavailable, download and run the installer from the `usbipd-win` project release page, then open a **new** elevated PowerShell window.

2. Connect or enable the camera, then go to the container folder:

```powershell
cd C:\AIMV_Workspace\AI_Python_Container
.\attach_wsl_usb_devices.ps1
```

The script uses `usbipd.exe` to find devices whose `usbipd` description contains **camera, webcam, imaging, or video**. It then:

- shares, or **binds**, each matching bus ID;
- attaches the device to WSL2;
- skips devices already attached;
- asks for administrator approval if needed;
- prints the final `usbipd list` state.

You can inspect the state directly at any time:

```powershell
usbipd list
```

> ⚠️ Run the script **after** connecting or waking the camera. Repeat it if you reconnect the camera or reboot Windows. A camera may show as `Not shared` or `Shared`, then `Attached` after a successful attach.
---

## 3. Use VS Code with the container (your main workflow)

Your **main project lives in `PythonProjects`**, which the container mounts automatically. You edit on Windows, you run inside Linux — VS Code glues the two together.

### Step 3.1 — Install VS Code + 3 extensions  *(Windows-only step)*

1. Install **Visual Studio Code**: <https://code.visualstudio.com/>
2. Open VS Code → click the **Extensions** icon on the left (or `Ctrl+Shift+X`) → install:
   - **Dev Containers** (Microsoft) ← *required*
   - **Python** (Microsoft)
   - **Jupyter** (Microsoft)

### Step 3.2 — Start the container first, then attach

The AI Python container must be running before VS Code can join it:

```powershell
# cd to your AI_Python_Container
.\run_container.ps1
```

Now in VS Code:

1. Press `Ctrl+Shift+P` → type **`Dev Containers: Attach to Running Container`** → Enter
2. Pick your container from the list — the name follows the backend you built, e.g. **`student-cpu`**, `student-nvidia` or `student-amd`

   > 💡 Inside a folder where Compose knows the backend (`AI_Python_Container`), `docker compose exec student bash` always works, whatever the name is.
3. A **new VS Code window opens with a green/teal corner label** (bottom-left). That label means: *this window is inside Linux.*
4. In that window: **File → Open Folder** → type `/workspace/PythonProjects` → **OK**
5. `Ctrl+Shift+P` → **`Python: Select Interpreter`** → choose **`/opt/venv/bin/python`** (`PythonProjects\.vscode\settings.json` already points at it, so this is usually pre-selected)
6. Right bottom corner should show ![img_1.png](img_1.png)

✅ Done. Press **▶ Run Python File** (top-right) or open a terminal with `` Ctrl+` `` — that terminal is already inside the container, in `/workspace/PythonProjects`.

**Now check the container works:** run the test scripts from [Step 2.4](#step-24--verify-the-environment-with-the-test-scripts) (`python test_env/test.py`, …). If VS Code underlines `tensorflow.keras` imports or a GUI window misbehaves, apply the repairs of [Step 2.5](#step-25--repairs-for-a-fresh-environment-scriptsenv_fixsh):

```bash
bash scripts/env_fix.sh
```

### Step 3.3 — The golden rule: where your files really live

| What | Where you edit it (Windows) | Where the container sees it |
|---|---|---|
| **Your project code** ⭐ | `AIMV-Workspace\PythonProjects` | `/workspace/PythonProjects` |
| Your datasets, Label Studio images and exports | `AIMV-Workspace\PythonProjects\datasets` | `/workspace/PythonProjects/datasets` |
| Shared scratch space (image examples) | `AIMV-Workspace\AI_Python_Container\workspace` | `/workspace` |
| Python packages (venv) | *invisible — Docker volume* | `/opt/venv` |
| Label Studio database + uploads | `AIMV-Workspace\PythonProjects\datasets\label-studio\data` | `/label-studio/data` (Label Studio container) |
| LLM model files (`.gguf`) | `AIMV-Workspace\llama_container\models` | `/models` |

**Save normally with `Ctrl+S`.** Files are on your Windows disk, so they survive reboots and container deletions. Never store work inside `/opt/venv` or your Linux home folder — those can be thrown away.

- **Write generated files into the project folder.** Anything a notebook or script creates belongs under `/workspace/PythonProjects` (= `AIMV-Workspace\PythonProjects`) — including datasets and Label Studio images, which live in `PythonProjects\datasets`. Files written anywhere else inside the container (`/tmp`, `/root`, `/opt/venv`) disappear when the container or volume is removed.

> ⚠️ **Note:** there is only **one** project folder — `AIMV-Workspace\PythonProjects`, mounted at `/workspace/PythonProjects`. Older copies of this course kept a second copy inside `AI_Python_Container\workspace` and a separate top-level `Datasets` folder; both now live in `PythonProjects`. **Always edit `AIMV-Workspace\PythonProjects`** — if your code "disappears", you saved it outside the mounted folder.

### Step 3.4 — Jupyter notebooks (optional)

Notebooks open directly in VS Code: click a `.ipynb` file and pick kernel **`/opt/venv/bin/python`**.

Prefer the classic browser interface? Inside the container terminal:

```bash
jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.token='' --ServerApp.password='' --allow-root
```

**Which URL do you open on Windows?** Jupyter always listens on **8888 inside** the container, but the published host port follows the backend:

| Backend you built | Open in your browser |
|---|---|
| `cpu` → `student-cpu` | **http://localhost:8888** |
| `nvidia` → `student-nvidia` | **http://localhost:8889** |
| `amd` → `student-amd` | **http://localhost:8890** |

Not sure which one you have? From `AI_Python_Container` run `docker compose port student 8888` — it prints `0.0.0.0:<your host port>`. Stop Jupyter with `Ctrl+C`.

### Step 3.5 — Debugging with F5

A ready debug config exists at `/workspace/.vscode/launch.json` (*Python Debugger: Current File*).
It only loads if you open **`/workspace`** as the folder. If you opened `/workspace/PythonProjects`, copy it in once:

```bash
mkdir -p /workspace/PythonProjects/.vscode && cp /workspace/.vscode/launch.json /workspace/PythonProjects/.vscode/
```

Then set a breakpoint and press **F5**.

---

## 4. Label Studio — label your images

### Step 4.1 — Start it

```powershell
cd .\Label_Studio
.\start-label-studio.ps1
```

The script waits until the server is ready, configures an API token automatically, and opens your browser.

| | |
|---|---|
| **Address** | **http://localhost:9089** ← note **9089**, not 8080 |
| **Login** | `admin@local.test` |
| **Password** | `admin1234` |

> 📝 **Ports:** `compose.yaml` publishes Label Studio as `"9089:8080"`, so from Windows use **http://localhost:9089**. Port 8080 exists only *inside* the container — that is the address ML backends use on `ai-network`.

### Step 4.2 — Put your images where Label Studio can see them

Copy image files into:

```
AIMV-Workspace\PythonProjects\datasets\label-studio\data\files
```

(`start-label-studio.ps1` creates that folder for you on the first run.) It is part of `PythonProjects`, so the AI container sees the same images at `/workspace/PythonProjects/datasets/label-studio/data/files`.

Inside Label Studio: **Create Project** → in the data import area choose **URL / Local storage** and set the path to `/label-studio/data/files`. Pick your labeling template (e.g. *Object Detection with bounding boxes* for YOLO).

### Step 4.3 — Export as a YOLO training dataset

The API token was saved for you in `Label_Studio\.env` (`LABEL_STUDIO_API_KEY=...`). Open that file, copy the long token, then:

```powershell
cd .\Label_Studio
.\export-yolo-dataset.ps1 -ProjectId 1 -ApiToken "PASTE_TOKEN_HERE" `
    -ContainerMountPath /workspace/PythonProjects/datasets/label-studio/data/datasets
```

> ℹ️ The script defaults to `http://localhost:9089`, which matches `ports: "9089:8080"` in `Label_Studio\compose.yaml`. Pass `-LabelStudioUrl` only if you changed the published port.
> `-ContainerMountPath` is written into `data.yaml` as `path:`; the default `/workspace/datasets` does **not** exist in the AI container, so pass the value above once per dataset — otherwise YOLO cannot find the images when you train.

Result in `AIMV-Workspace\PythonProjects\datasets\label-studio\data\datasets\<name>\`:

```
data.yaml            ← ready for Ultralytics YOLO
images\train\  images\val\
labels\train\  labels\val\
```

`-ProjectId 1` is your first project. `-DatasetName "myset"` and `-TrainSplit 0.8` are optional (default 80/20).

### Step 4.4 — Train on that dataset inside the AI container

Nothing to copy: the export already lives inside `PythonProjects`, which the AI container mounts. In the container terminal (`.\run_container.ps1 -t`):

```bash
cd /workspace/PythonProjects
yolo detect train data=datasets/label-studio/data/datasets/dataset/data.yaml model=yolov8n.pt epochs=3 imgsz=320
```

(`epochs=3` is a quick test — raise it once you know it works. If YOLO reports *Dataset not found*, `data.yaml` still has the old `path:` line — re-run Step 4.3 with `-ContainerMountPath`, or edit that one line to `/workspace/PythonProjects/datasets/label-studio/data/datasets/<name>`.)

### Step 4.5 — Stop it

```powershell
cd .\Label_Studio
.\stop-label-studio.ps1
```

Your labels are kept in `PythonProjects\datasets\label-studio\data` — inside your project folder, so they survive a rebuild of every container. Everything runs offline — analytics are disabled, nothing leaves your PC.

---

## 5. llama.cpp — run a local language model

### Step 5.1 — Download a model file (once)

Download a `.gguf` model, e.g. *Qwen3-8B-Q6_K.gguf*, into:

```
AIMV-Workspace\llama_container\models
```

### Step 5.2 — Tell the script which file to use  ⚠️ required

Open `llama_container\create_llama_container.ps1` in a text editor and change line 2 from a folder to your actual file:

```powershell
$model = "/models/Qwen3-8B-Q6_K.gguf"   # was: "/models/"  <- a folder will NOT work
```

### Step 5.3 — Make sure the shared network exists (once)

The script joins `ai-network`, which is created by Label Studio. If you never started Label Studio, create it first:

```powershell
docker network create ai-network
```

### Step 5.4 — Start the server

```powershell
cd .\llama_container
.\create_llama_container.ps1
```

The script prints **"NVIDIA GPU detected"** or **"Using CPU image"** and picks the right image for you — nothing to configure.

- Server address: **http://localhost:9100** (OpenAI-compatible API, e.g. `POST http://localhost:9100/v1/chat/completions`)
- Built-in chat page: **http://localhost:9100/**
- Stop it: `docker rm -f llama-server`

> 🧠 No GPU? It still works but answers slowly. Use a small model (1–3 B parameters, e.g. *Qwen2.5-1.5B-Instruct-Q4_K_M.gguf*).

---

## 6. Your every-day routine

```powershell
# Start every block inside AIMV-Workspace (cd .. gets you back from a subfolder)

# 1. Start Docker Desktop and wait until the whale stops animating

# 2. Start your Python AI container (waits until the Python environment is ready)
cd .\AI_Python_Container
.\run_container.ps1              # -t = open a shell inside, -c = run the check-gpu self-test

# 3. VS Code: Ctrl+Shift+P -> "Dev Containers: Attach to Running Container"
#    -> pick student-cpu / student-nvidia / student-amd
#    then File -> Open Folder -> /workspace/PythonProjects
#      first run after a rebuild:  bash scripts/env_fix.sh   (keras index, stuck keys, matplotlib Tk)
#      prove it works:             python test_env/test.py

# 4. Only when labelling images:
cd ..\Label_Studio
.\start-label-studio.ps1

# 5. Done for the day  (you are in Label_Studio)
.\stop-label-studio.ps1
cd ..\AI_Python_Container ; docker compose stop
```

Nothing is lost: your code, datasets and labels are plain folders inside `AIMV-Workspace` (all of them under `PythonProjects`).

---

## 7. Troubleshooting

Find your symptom. Everything here is a **Windows 11 PowerShell** command unless marked otherwise.

### General / startup

| # | Symptom | Fix |
|---|---------|-----|
| S1 | `'docker' is not recognized as a name of a cmdlet` | Docker Desktop is not running. Start it, wait for the whale to stop animating. Still failing → reinstall Docker Desktop and reopen PowerShell. |
| S2 | *"File … cannot be loaded because running scripts is disabled on this system"* | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (Step 1.5), then re-run. Or right-click the `.ps1` → **Run with PowerShell**. |
| S3 | `Cannot connect to the Docker daemon at npipe:...` | Docker Desktop not started, or you closed it. Start it and wait ~60 s. |
| S4 | `wsl.exe : Windows Subsystem for Linux has no installed distributions` | Run `wsl --install -d Ubuntu-24.04` (Step 1.1) and reboot. |
| S5 | `run_container.ps1` / `build_container.ps1` say *“Could not reach WSL distro …”* | The script looks for a distro named **`Ubuntu-24.04`**. Check yours with `wsl --list --verbose`, then pass it explicitly: `.\run_container.ps1 -Distro <name>` / `.\build_container.ps1 -Backend auto -Distro <name>` — or rename your setup by installing Ubuntu-24.04 (Step 1.1). |
| S6 | Build fails with *pull access denied / timeout / net::ERR* | Network hiccup while pulling the base image (~7 GB for NVIDIA). Run `.\build_container.ps1 -Backend auto` again — it resumes. Corporate VPN/proxy often blocks `ghcr.io` / image registries. |
| S7 | `port is already allocated` / `address already in use` (8888, 9089, 9100) | Find the owner: `netstat -ano \| findstr :9089` → end that PID in Task Manager (Details tab), **or** change the left-hand number in that folder's `compose.yaml`. |
| S8 | `no space left on device` | `docker system prune -a` (unused images only — your files are safe). Also free `C:`; you need 60 GB+. |
| S9 | Everything worked, then a Windows update broke it | `wsl --shutdown`, start Docker Desktop, wait 1–2 min, run `.\verify_docker_settings.ps1`. |

### GPU / CUDA

| # | Symptom | Fix |
|---|---------|-----|
| G1 | `CUDA available : False` inside the container | Run `docker compose exec student nvidia-smi` from `AI_Python_Container` (or `docker exec student-nvidia nvidia-smi`). **(a)** It works there but PyTorch says False → your Windows driver is too old for CUDA 13.2: update it, reboot, then `cd AI_Python_Container ; docker compose up -d --force-recreate`. **(b)** It fails there too → Docker Desktop **Settings → Resources → Advanced → GPU Support** must be ON (and see Step 1.4: never install CUDA inside WSL). **(c)** You built with `-Backend cpu` — that is expected; rebuild with `-Backend nvidia`. |
| G2 | `nvidia-smi` works on Windows but not in the container | Update Docker Desktop — GPU support for WSL is built in; you must **not** install the NVIDIA Container Toolkit yourself on Windows. |
| G3 | Training runs but GPU utilisation stays 0 % | Your code forces CPU: look for `device="cpu"` / `.to("cpu")`. Confirm with `watch -n1 nvidia-smi` in the container terminal. |
| G4 | `CUDA out of memory` | Lower batch size / `imgsz=320`, use `yolov8n.pt`, fewer epochs, and close Label Studio + llama-server while training. |

### GUI (OpenCV windows) & Jupyter

| # | Symptom | Fix |
|---|---------|-----|
| V1 | `cv2.imshow` says *"can't open display"* / no window appears | WSLg is missing or stale: `wsl --update`, then `wsl --shutdown`, then start Docker Desktop again. Inside the container check `ls /mnt/wslg` — it must list `runtime-dir` and `.X11-unix`. If `/mnt/wslg` does not exist you are **not on Windows 11** (WSLg is a Windows 11 feature); use `cv2.imwrite("out.png", img)` instead of `imshow`. |
| V2 | OpenCV window opens behind other windows | It is a normal Windows window — look for **"OpenCV GUI Test"** on the taskbar. |
| V3 | http://localhost:8888 does not open | You must start Jupyter yourself (Step 3.4). The container boots into a shell, **not** into Jupyter. Make sure you passed `--ip=0.0.0.0`, and remember the host port follows the backend: **8888** cpu / **8889** nvidia / **8890** amd (`docker compose port student 8888` tells you). |
| V4 | Jupyter asks for a token | Use the Step 3.4 command with `--ServerApp.token='' --ServerApp.password=''`, or copy the whole URL including `?token=` that Jupyter printed. |
| V5 | The `imshow` window vanishes the moment it appears; `cv2.waitKey(0)` returns `113` without a key press | WSLg lost a *KeyRelease*, so X believes a key is held down and floods the window with auto-repeat. Run `bash scripts/env_fix.sh --keys` in the container (or `python scripts/xfix_stuck_keys.py --check` to see the stuck keycodes). If X itself is unreachable: `wsl --shutdown`, start the container again, then `.\run_container.ps1`. |
| V6 | A script that imports `cv2` **and** calls `plt.show()` dies with *qt.qpa.plugin: Could not load the Qt platform plugin "xcb"* / `SIGABRT` (exit 134) | OpenCV ships its own Qt and matplotlib defaults to a Qt backend; two Qt builds cannot share one process. Run `bash scripts/env_fix.sh --tk` — it pins `backend : TkAgg` in `~/.config/matplotlib/matplotlibrc`. Per script: `import matplotlib; matplotlib.use("TkAgg")` **before** `import matplotlib.pyplot`. Headless: `MPLBACKEND=Agg python yourscript.py`. |

### VS Code

| # | Symptom | Fix |
|---|---------|-----|
| C1 | "Attach to Running Container" list is empty | Container isn't running (`docker ps`) and/or the **Dev Containers** extension is missing. Run VS Code *on Windows* while Docker Desktop runs on Windows. |
| C2 | The VS Code terminal is Windows PowerShell, not Linux | You attached to the wrong window. The attached window shows a coloured badge in the bottom-left corner. Re-run **Attach to Running Container**. |
| C3 | `import torch` fails / red squiggles under imports | Wrong interpreter: `Ctrl+Shift+P` → **Python: Select Interpreter** → `/opt/venv/bin/python`. |
| C4 | My saved code is not visible inside the container | You edited the wrong folder — see the gotcha in Step 3.3. Correct path: `AIMV-Workspace\PythonProjects`. |
| C5 | Pylance underlines `from tensorflow.keras.datasets import cifar10` with *“Import … could not be resolved”* although the script runs fine | TF ≥ 2.16 builds `tf.keras` at runtime, so there is no folder for the analyser. In the container terminal: `bash scripts/env_fix.sh --keras`, then `Ctrl+Shift+P` → **Python: Restart Language Server**. Re-run it after every `pip install -U tensorflow` or rebuilt image. |
| C6 | The Python extension is missing in the attached window | Extensions are installed per window: in the **attached** window press `Ctrl+Shift+X` and install **Python** + **Jupyter** there (they do not carry over from the Windows window). |

### Label Studio / llama.cpp

| # | Symptom | Fix |
|---|---------|-----|
| L1 | Export script returns **401 Unauthorized** | Enable **Legacy API token**: Label Studio → Account & Settings → Access Token, plus *Organization → API Tokens Settings* → enable legacy tokens. Paste that token into `-ApiToken`. |
| L2 | Export script: connection refused / timeout | Label Studio isn't running (`.\start-label-studio.ps1`), or the published port in `compose.yaml` is no longer **9089**. |
| L3 | Images don't appear in the project | Files must be in `PythonProjects\datasets\label-studio\data\files`, Local storage path must be `/label-studio/data/files`, then click **Sync**. |
| L4 | llama-server exits at once; log says model not found | `$model` still points to `/models/` (a folder). Give it a real file — Step 5.2. Check with `docker logs llama-server`. |
| L5 | `Network ai-network not found` | `docker network create ai-network` (Step 5.3), then re-run the script. |

> 🆘 Still stuck? Send your teacher four things: the output of `.\verify_docker_settings.ps1`, of `docker ps -a`, of `docker logs <your container>` (`student-cpu` / `student-nvidia` / `student-amd`), and of `bash scripts/env_fix.sh --check` — plus the spec notes you wrote in Step 0.3.

---

## Appendix A — Useful commands

### A.1 Docker, from Windows PowerShell

| Command | What it does |
|---|---|
| `cd .\AI_Python_Container ; .\build_container.ps1 -Backend auto` | Choose backend, build the image + start it (first time only) |
| `.\build_container.ps1 -Backend cpu -Distro Ubuntu-24.04` | Force a backend / another WSL distro |
| `.\run_container.ps1` | Start the AI container and wait until the environment is ready (every session) |
| `.\run_container.ps1 -t` / `-c` | … and open a shell inside / run the `check-gpu` self-test |
| `docker compose ps` (in `AI_Python_Container`) | Is it up, and **healthy**? |
| `docker compose port student 8888` | Which host port your backend published for Jupyter (8888 / 8889 / 8890) |
| `docker ps` / `docker ps -a` | Running containers / all containers incl. stopped |
| `docker logs -f student-nvidia` | Live log — use **your** container name (`student-cpu` / `-nvidia` / `-amd`), or `docker compose logs -f student` inside `AI_Python_Container` |
| `docker exec -it student-nvidia bash` | Shell in the already-running container (same name rules as above) |
| `docker exec student-nvidia nvidia-smi` | Prove the GPU is visible inside the container |
| `docker compose stop` (in `AI_Python_Container`) | Stop AI container, keep everything |
| `docker compose down` (same folder) | Remove containers — volumes and your files survive |
| `docker compose down -v` | ⚠️ Also deletes the `python-packages` volume → full pip reinstall next start |
| `docker compose build --no-cache` | Rebuild from scratch (slow, last resort) |
| `docker stats` | Live CPU/RAM usage of containers |
| `docker system df` / `docker system prune -a` | Docker disk usage / free up space |
| `docker network ls` · `docker network create ai-network` | List / create the shared network |
| `docker rm -f llama-server` | Stop & remove the llama.cpp server |

### A.2 Inside the container (Linux shell)

| Command | What it does |
|---|---|
| `python --version` → `Python 3.12.x` | Confirm you are on the container's Python |
| `which python` → `/opt/venv/bin/python` | Same check, shows the venv is active |
| `python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA available:', torch.cuda.is_available())"` | Quick GPU test (from `Usefull commands.txt`) |
| `python -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"` | TensorFlow GPU check |
| `check-gpu` | Full CUDA/ROCm + OpenCV GUI verification (installed in the image; same as `bash /workspace/check_python_gpu_and_gui.sh`) |
| `cd /workspace/PythonProjects && python test_env/test.py` | The class smoke test (PyTorch + GPU flag + OpenCV window) |
| `python test_env/training_test.py` → `python test_env/inference_test.py` | Train the CIFAR-10 CNN, then run inference on the saved model |
| `bash scripts/env_fix.sh` (`--check`, `--keras`, `--keys`, `--tk`, `--wait 900`) | Repair a fresh environment: tf.keras index, stuck X11 keys, matplotlib Tk backend |
| `pip list` · `pip show ultralytics` | Installed packages |
| `pip install <package>` | Add a package — stored in the volume, survives restarts |
| `watch -n1 nvidia-smi` | Live GPU usage while training |
| `jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --ServerApp.token=''` | Browser notebook — open the host port of your backend (8888 cpu / 8889 nvidia / 8890 amd) |
| `cd /workspace/PythonProjects && yolo detect train data=datasets/label-studio/data/datasets/<name>/data.yaml model=yolov8n.pt epochs=3` | Train YOLO on an exported Label Studio set |
| `df -h /workspace` · `du -sh /workspace/*` | Space used by your workspace |
| `ls -la /mnt/wslg` | Confirm GUI bridge exists (Windows 11 WSLg) |
| `exit` | Leave the container shell — does **not** stop the container |

### A.3 WSL & Windows 11 checks  *(Windows-only commands)*

| Command | What it does |
|---|---|
| `wsl --version` | WSL2 + **WSLg** versions (WSLg is required for GUI windows) |
| `wsl --update` then `wsl --shutdown` | Fixes most WSL / GUI problems |
| `wsl --list --verbose` | Installed distros, WSL version each, which is default |
| `wsl --set-default Ubuntu-24.04` | Choose the default distro |
| `wsl --install -d Ubuntu-24.04` | Install the exact distro name the class scripts expect |
| `systeminfo \| Select-String "^OS Name","^OS Version"` | Confirm you are on Windows 11 |
| `nvidia-smi` (Windows side) | Driver version + highest CUDA version it supports |
| `Get-PSDrive C \| Select @{n='FreeGB';e={[math]::Round($_.Free/1GB,0)}}` | Free disk space in GB |
| `netstat -ano \| findstr :9089` | Which process holds a port (PID → Task Manager) |
| `explorer \\wsl$\Ubuntu-24.04\home\<you>` | Open the Linux filesystem from File Explorer |
| `wsl --shutdown` then reopen | Restart Linux without rebooting Windows |

### A.4 Reset / start over (safe order — your files are never touched)

```powershell
cd .\AI_Python_Container
docker compose down            # containers gone; files + packages kept
docker compose down -v         # ALSO wipes installed pip packages -> next start reinstalls (~20 min)
docker compose build --no-cache  # full rebuild (slow, last resort)
docker compose up -d           # bring it back
```

> ✅ `PythonProjects` (code **and** `PythonProjects\datasets\label-studio\data`) and `AI_Python_Container\workspace` are ordinary folders on `C:` — none of the commands above delete them. Only `docker compose down -v` throws away the pip packages installed inside the image.

---

## Appendix B — How it actually works

You do not need this to pass the course. Read it when you want to understand *why* the steps are ordered like this, or when a problem is unusual.

### B.1 The three layers on your Windows 11 PC

```
Windows 11  ──►  WSL2 (a real Linux kernel inside Windows)  ──►  Docker containers
driver here            Ubuntu + WSLg (GUI/audio bridge)         Python / CUDA / Label Studio
```

* **Windows** only supplies the NVIDIA **driver**. No CUDA and no Python are needed on Windows.
* **WSL2** is a lightweight Linux Microsoft ships with Windows 11. `wslpath -u C:\a\b` converts a Windows path into the Linux form `/mnt/c/a/b`.
* **Docker Desktop** runs *inside* WSL2 and adds GPU + GUI passthrough, so a container can use your RTX card and open windows on your Windows desktop.

### B.2 What each script actually does

| Script | In plain words |
|---|---|
| `verify_docker_settings.ps1` | Asks WSL whether a distro exists, then checks that Docker Desktop has WSL integration enabled **for `Ubuntu-24.04`**, and finally runs `docker info` inside that distro. Colours each answer; exits 1–6 for the different failure types. |
| `build_container.ps1` | Asks for a backend (`auto`/`nvidia`/`amd`/`cpu`), converts its own folder to a Linux path with `wslpath`, and runs `bash ./build_container.sh --backend <x>` inside WSL: it writes `COMPOSE_FILE` into `.env`, creates `workspace` + the project folder, builds the image and starts the container. `-Distro` selects the WSL distro (default `Ubuntu`). |
| `run_container.ps1` | Same hand-over to `run_container.sh` inside WSL: `docker compose up -d`, then **wait until the healthcheck reports healthy** (`/tmp/.container-ready`) while tailing the log. `-t` opens `docker compose exec student bash`, `-c` runs `check-gpu`. Default distro **`Ubuntu-24.04`**. |
| `build_container.sh` / `run_container.sh` | The real logic, usable from any WSL or Linux shell: `bash ./build_container.sh [--backend auto\|nvidia\|amd\|cpu]`, `bash ./run_container.sh [-t] [-c]`. |
| `start-label-studio.ps1` | Starts Label Studio, polls `http://localhost:9089/user/login/` up to 60 × 2 s, logs in as admin, enables legacy tokens, fetches an API token, writes it to `.env`, restarts so ML backends pick it up, then opens your browser. |
| `stop-label-studio.ps1` | `docker compose down`. |
| `export-yolo-dataset.ps1` | Calls the Label Studio API (`YOLO_WITH_IMAGES`), unzips, randomly splits images 80/20 into `images/train`, `images/val`, `labels/train`, `labels/val`, writes `data.yaml` with container-side paths, cleans up temp files. |
| `create_llama_container.ps1` | Runs `nvidia-smi`; exit code 0 → image `ghcr.io/ggml-org/llama.cpp:server-cuda`, otherwise `…:server`. Then `docker run -d --network ai-network --gpus all -p 9100:8080 -v .\models:/models … --n-gpu-layers 999 --model $model`. |
| `entrypoint.sh` (inside the image) | First start only: creates the venv at `/opt/venv`, installs `requirements/pytorch-<backend>.txt`, then `common.txt` and `tensorflow-<backend>.txt`, copies DejaVu Sans into OpenCV's Qt font folder, and drops a `.initialized` marker so it never repeats. |
| `check_python_gpu_and_gui.sh` | Prints PyTorch / CUDA / GPU name, then opens an OpenCV window to prove GUI works. |

### B.3 GPU: how CUDA reaches the container while you install nothing

The base `compose.yaml` is **CPU-only** (`ubuntu:24.04`). When you build with `-Backend nvidia`, `build_container.sh` writes `COMPOSE_FILE=compose.yaml:compose.nvidia.yaml` into `.env`, and `compose.nvidia.yaml` adds `gpus: all` plus `BASE_IMAGE=nvidia/cuda:13.2.1-cudnn-devel-ubuntu24.04`. Docker Desktop injects the NVIDIA runtime, which mounts the **Windows driver** libraries into the container. That is exactly why the driver's *"CUDA Version"* in `nvidia-smi` must read **≥ 13.2**: the container ships CUDA 13.2 but borrows your driver. AMD works differently — the PyTorch ROCm wheels carry their own ROCm libraries and need `/dev/kfd`, which WSL2 does not expose, so on Windows AMD falls back to `cpu`.

### B.4 GUI & sound: the WSLg bridge

These lines in `compose.yaml` are what make `cv2.imshow()` pop up a window on Windows 11:

```yaml
environment:
  DISPLAY: "${DISPLAY:-:0}"                    # X11 display provided by WSLg
  WAYLAND_DISPLAY: "${WAYLAND_DISPLAY:-wayland-0}"
  XDG_RUNTIME_DIR: "/mnt/wslg/runtime-dir"
volumes:
  - /tmp/.X11-unix:/tmp/.X11-unix              # the X11 socket directory
  - /mnt/wslg:/mnt/wslg                        # WSLg runtime (X11 + Wayland + PulseAudio)
```

⚠️ `/mnt/wslg` **only exists under WSL.** That is precisely why the Linux version needs an override file — see `MANUAL_Linux.md`, Step 2.1.

### B.5 Storage: named volume vs bind mount

| Kind | Example here | Lives where | Survives `docker compose down -v`? |
|---|---|---|---|
| **Named volume** | `python-packages:/opt/venv` | Docker's internal area (inside the WSL disk) | ❌ no — packages get reinstalled |
| **Bind mount** | `./workspace:/workspace`, `../PythonProjects:/workspace/PythonProjects` | Your real folder on `C:` | ✅ yes, always safe |

`/workspace` and `/workspace/PythonProjects` are two separate mounts: the first is the shared scratch folder `AI_Python_Container\workspace`, the second is your project folder `AIMV-Workspace\PythonProjects` — and that is where everything you create belongs, datasets included (`PythonProjects\datasets`). The exported Label Studio sets are therefore already visible to the training container; no copying between folders is needed.

### B.6 Networking

Label Studio's compose defines a Docker network named **`ai-network`**. Containers on it resolve each other by service name (`http://label-studio:8080`) — which is why ML-backend configs use the *internal* port 8080 while you, from Windows, use the *published* port 9089. llama.cpp joins the same network, so your Python code can reach it as `localhost:9100` (from Windows) or `llama-server:8080` (container → container).

### B.7 Known quirks in this repository (already handled in this manual)

| Quirk | Correct value / action |
|---|---|
| Label Studio listens on 8080 *inside* the container | Use **9089** from Windows — `compose.yaml` publishes `"9089:8080"` |
| `export-yolo-dataset.ps1` defaults to `-LabelStudioUrl http://localhost:9089` | Matches the published port; override only if you changed it |
| `export-yolo-dataset.ps1` defaults to `-ContainerMountPath /workspace/datasets` | That path does not exist in the AI container — pass `/workspace/PythonProjects/datasets/label-studio/data/datasets` (Step 4.3) so `data.yaml` is usable |
| `create_llama_container.ps1` line 2: `$model = "/models/"` | Must be a **file**: `/models/<your>.gguf` |
| `ai-network` is created by Label Studio, not by the llama script | Start Label Studio once, or `docker network create ai-network` |
| The container name depends on the backend you built | `student-cpu` / `student-nvidia` / `student-amd`; inside `AI_Python_Container`, `docker compose exec student …` works for all three |
| The published Jupyter port also depends on the backend | 8888 cpu · 8889 nvidia · 8890 amd — check with `docker compose port student 8888` |
| `build_container.ps1` defaults to `-Distro Ubuntu`, `run_container.ps1` to `Ubuntu-24.04` | Pass `-Distro Ubuntu-24.04` explicitly when building (Step 2.1) |
| Jupyter is **not** auto-started (`CMD ["bash"]`) | Start it yourself — Step 3.4 |
| VS Code cannot resolve `tensorflow.keras.*` on a fresh venv | Run `bash scripts/env_fix.sh --keras`, then *Python: Restart Language Server* — Step 2.5 |
| Label Studio's data lives inside the project folder | `PythonProjects\datasets\label-studio\data` (mounted at `/label-studio/data`) — it travels with `PythonProjects` |

---

## Appendix C — Ports and logins

| Service | Open in your browser | Container → host port | Login | Started by |
|---|---|---|---|---|
| JupyterLab (AI container) | http://localhost:**8888** (cpu) / **8889** (nvidia) / **8890** (amd) | 8888 → 8888 / 8889 / 8890 | none, with the Step 3.4 command | you, inside the container |
| Label Studio | **http://localhost:9089** | 8080 → **9089** | `admin@local.test` / `admin1234` | `start-label-studio.ps1` |
| llama.cpp server | http://localhost:9100 (API `/v1/chat/completions`) | 8080 → **9100** | none | `create_llama_container.ps1` |
| ML backends (SAM / Grounding DINO / EasyOCR / Tesseract) | commented out in `Label_Studio\compose.yaml` | 9091–9094 → 9090 | — | uncomment when the teacher asks |

Container names: **`student-cpu` / `student-nvidia` / `student-amd`** (exactly one of them — the backend you built; `docker compose ps` in `AI_Python_Container` shows which), **`label-studio`**, **`llama-server`** · Network: **`ai-network`** · Python venv in container: **`/opt/venv`** (Python 3.12).

---

## Appendix D — Folder map (where everything lives)

```
AIMV-Workspace\                          <- this course folder (e.g. C:\AIClassroom\AIMV-Workspace, no spaces)
├── MANUAL_Windows11.md                  <- you are here
├── MANUAL_Linux.md                      <- the Linux version of this manual
├── verify_docker_settings.ps1           <- health check on Windows (run first when confused)
├── linux_verify_docker_settings.sh      <- the same check from a WSL/Linux shell
│
├── PythonProjects\                   ⭐ YOUR MAIN PROJECT   -> /workspace/PythonProjects
│   ├── test_env\                        test.py · training_test.py · inference_test.py (+ model_data\)
│   ├── scripts\                         env_fix.sh, xfix_stuck_keys.py, install_pytorch*.sh, …
│   ├── datasets\label-studio\data\      ALL Label Studio data (database + uploads) -> /label-studio/data
│   │   ├── files\                       <- put images to label HERE
│   │   └── datasets\<name>\             <- exported YOLO datasets land here (…/data.yaml)
│   ├── CourseContent\                   <- course examples (Vision, MNIST, YoloPAPI, tools)
│   └── cifar10_model.keras              <- written by test_env/training_test.py
│
├── AI_Python_Container\                <- the AI workstation container
│   ├── Dockerfile                       <- BASE_IMAGE arg: ubuntu24.04 / nvidia-cuda / rocm
│   ├── compose.yaml                     <- base (CPU) service: port 8888, mounts, WSLg env
│   ├── compose.nvidia.yaml              <- gpus: all + CUDA base image + host port 8889
│   ├── compose.amd.yaml                 <- /dev/kfd + /dev/dri passthrough + host port 8890
│   ├── .env                             <- COMPOSE_FILE=… written by build_container.sh
│   ├── requirements\                    <- common.txt + pytorch-<backend>.txt + tensorflow-<backend>.txt
│   ├── entrypoint.sh                    <- first-run venv + pip install, then writes the ready flag
│   ├── check_python_gpu_and_gui.sh      <- also installed in the image as `check-gpu`
│   ├── build_container.ps1 / .sh        <- build once (asks for a backend)
│   ├── run_container.ps1  / .sh         <- start every day (-t shell · -c check-gpu)
│   └── workspace\                       -> /workspace  (shared scratch space)
│
├── Label_Studio\                       <- image annotation
│   ├── compose.yaml                     <- 9089:8080, ai-network, offline flags
│   ├── .env                             <- LABEL_STUDIO_API_KEY=... (auto-filled)
│   ├── start-label-studio.ps1 / stop-label-studio.ps1
│   └── export-yolo-dataset.ps1          <- YOLO export + train/val split + data.yaml
│
└── llama_container\                    <- local LLM server
    ├── create_llama_container.ps1       <- edit $model first! (port 9100)
    ├── Dockerfile.llama                 <- builds llama.cpp with CUDA from source
    └── models\                          <- put .gguf model files here -> /models
```

> There is **no** top-level `Datasets\` folder any more: everything Label Studio touches lives in `PythonProjects\datasets\label-studio\data`, so your code and your data travel together.

---

### You made it 🎉

**The commands you will use most:**

```powershell
# each line below is run from AIMV-Workspace
cd .\AI_Python_Container ; .\run_container.ps1     # start the AI box (waits until it is ready)
# VS Code: Ctrl+Shift+P -> "Dev Containers: Attach to Running Container"
#          -> student-cpu / student-nvidia / student-amd, then open /workspace/PythonProjects
python test_env/test.py                            # prove the environment works
cd .\Label_Studio ; .\start-label-studio.ps1       # label images
cd .\Label_Studio ; .\stop-label-studio.ps1        # finished
```

> On Linux? Everything above maps to [`MANUAL_Linux.md`](MANUAL_Linux.md) — same containers, same ports, different setup commands.










