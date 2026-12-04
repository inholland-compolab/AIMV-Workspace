# scripts/ - environment repair tools

Everything here is idempotent: run it as often as you like, it only changes what
is broken, and none of it touches the experiment scripts in the project.

| script | run where | fixes |
|---|---|---|
| `env_fix.sh` | inside the container / WSL | all three problems below (recommended entry point) |
| `env-fix.ps1` | Windows PowerShell | calls `env_fix.sh` through Docker or WSL, plus `wsl --shutdown` fallback |
| `fix_tf_keras_indexing.sh` | inside the container | problem 1 only |
| `xfix_stuck_keys.py` | inside the container (GUI session) | problem 2 only |

## 1 - `Import "tensorflow.keras.datasets" could not be resolved`

TensorFlow >= 2.16 has no `site-packages/tensorflow/keras` directory: `tf.keras`
is created at runtime by a lazy loader, so Pylance/Pyright cannot see it even
though the code runs fine. The fix recreates that path as a symlink to
`keras/_tf_keras/keras` - the exact tree Python loads - which changes nothing at
runtime (verified: identical `sys.modules`).

Run after every fresh container, rebuilt venv or `pip install -U tensorflow`,
then `Ctrl+Shift+P` -> **Python: Restart Language Server**.

## 2 - GUI windows close themselves (`imshow` / matplotlib)

WSLg sometimes loses a `KeyRelease`, so the X server thinks a key is still held
and sends ~25 auto-repeat presses per second to the focused window. With `q`
stuck, `cv2.waitKey(0)` returns `113` instantly and OpenCV tears the window down
before it paints; matplotlib quits too (`q` is its quit shortcut). The script
reads `XQueryKeymap` and synthesises the missing releases via XTEST. Stdlib only.

Symptom check: `python scripts/xfix_stuck_keys.py --check` -> prints the stuck
keycodes, exit code 1 if any are down. If X itself is unreachable from Windows,
`env-fix.ps1 -RestartWsl` (i.e. `wsl --shutdown`) clears the state.

## 3 - `plt.show()` aborts when the script also imports cv2 (`xcb` plugin error)

`import cv2` runs `cv2/config-3.py`, which exports
`QT_QPA_PLATFORM_PLUGIN_PATH=<site-packages>/cv2/qt/plugins`. matplotlib ships `qtagg` as its
default backend, so PyQt5's *other* Qt build starts up and goes looking for its `xcb` platform
plugin inside OpenCV's bundled Qt (patched sonames, e.g. `libQt5Core-9088e21b.so.5.15.19`).
The plugin is found but rejected, and the process dies:

```
QObject::moveToThread: Current thread (0x..) is not the object's thread (0x..).
qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in
  ".../site-packages/cv2/qt/plugins" even though it was found.
This application failed to start because no Qt platform plugin could be initialized.
```

Fix: give matplotlib a **non-Qt** backend so OpenCV keeps Qt to itself - then a plot window and
`cv2.imshow()` coexist in one process. `env_fix.sh --tk` installs `python3-tk` when an older or
rebuilt image lacks it and pins `backend : TkAgg` in `~/.config/matplotlib/matplotlibrc`, so no
source file has to change. The per-script form is:

```python
import matplotlib
matplotlib.use("TkAgg")          # must come before 'import matplotlib.pyplot'
import matplotlib.pyplot as plt
```

Two things this is *not*: it is not a missing-library problem (`ldd` on `libqxcb.so` is clean and
the `libxcb-*` packages are already in the Dockerfile, so reinstalling Qt cannot help), and it is
not fixable by setting `QT_QPA_*` before `import cv2` - `config-3.py` overwrites those. Headless
runs still work because `MPLBACKEND=Agg` overrides the rc pin.

Closing a Tk plot window from a script/agent differs from a Qt one (injected `q` is ignored);
see `skills.md` section 13.

## Quick commands

```bash
# inside the container
scripts/env_fix.sh                 # apply both fixes
scripts/env_fix.sh --check         # report only, exit 1 if something is broken
scripts/env_fix.sh --wait 900      # wait for the first-run venv build, then fix
scripts/env_fix.sh --keras         # problem 1 only
scripts/env_fix.sh --keys          # problem 2 only
scripts/env_fix.sh --tk            # problem 3 only (matplotlib Tk backend)
```

```powershell
# Windows host (works in Windows PowerShell 5.1 and pwsh 7)
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Wait 900
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Check
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -Container <name> -Keras
powershell -ExecutionPolicy Bypass -File .\scripts\env-fix.ps1 -RestartWsl -Force
```

## Automatic on every container start

Add this as the last line of `entrypoint.sh`, just before its `exec "$@"`:

```bash
bash /workspace/PythonProject/scripts/env_fix.sh --wait || true
```
