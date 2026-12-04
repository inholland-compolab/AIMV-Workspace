#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Fresh-environment bootstrap: repairs the three things that break every time a
# new container / venv is created, so nothing has to be debugged by hand again.
#
#   1) KERAS INDEXING - "Import tensorflow.keras.datasets could not be resolved"
#      TF >= 2.16 builds tf.keras at runtime (lazy loader), so there is no
#      site-packages/tensorflow/keras folder for Pylance/Pyright to read.
#      -> recreated as a symlink to keras/_tf_keras/keras, i.e. exactly what
#         Python itself loads; the interpreter import graph does not change.
#
#   2) STUCK X11 KEYS - cv2.imshow window disappears instantly, waitKey(0)
#      returns 113 ('q'), matplotlib windows close themselves.
#      WSLg can lose a KeyRelease, leaving the X server convinced a key is
#      held down; it then floods the focused window with ~25 auto-repeat
#      presses per second and OpenCV highgui reads 'q' as "quit".
#      -> synthesised KeyReleases via XTEST (scripts/xfix_stuck_keys.py).
#
#   3) QT/XCB CRASH - a script that imports cv2 AND shows a plot dies at
#      plt.show() with:
#        QObject::moveToThread: Current thread (0x..) is not the object's thread
#        qt.qpa.plugin: Could not load the Qt platform plugin "xcb" in
#          ".../site-packages/cv2/qt/plugins" even though it was found.
#        ... This application failed to start ...   (SIGABRT, exit code 134)
#      Cause: 'import cv2' makes cv2/config-3.py export
#      QT_QPA_PLATFORM_PLUGIN_PATH=<site-packages>/cv2/qt/plugins. matplotlib's
#      shipped default backend 'qtagg' then loads PyQt5's *other* Qt build, and
#      that Qt goes looking for its xcb plugin inside OpenCV's bundled Qt
#      (patched sonames, e.g. libQt5Core-9088e21b.so.5.15.19) -> the plugin is
#      found but rejected -> abort. Two Qt copies cannot share a process.
#      Fix: give matplotlib a non-Qt backend - TkAgg - so OpenCV keeps Qt to
#      itself; plot window and cv2.imshow() then coexist.  TkAgg needs tkinter,
#      which comes from the Debian package python3-tk (in the Dockerfile now;
#      installed here when a rebuilt/older image is missing it).
#      -> installs python3-tk if needed and pins 'backend : TkAgg' in the user
#         matplotlibrc so no source file has to be edited. Per-script form:
#             import matplotlib
#             matplotlib.use("TkAgg")     # before 'import matplotlib.pyplot'
#         Headless runs keep working via 'MPLBACKEND=Agg', which overrides rc.
#
# USAGE
#   scripts/env_fix.sh                 # apply all three fixes
#   scripts/env_fix.sh --check         # report only, change nothing
#   scripts/env_fix.sh --wait          # first wait for tensorflow to appear
#   scripts/env_fix.sh --wait 900      # ... up to 900 s (entrypoint may still install)
#   scripts/env_fix.sh --keras         # only fix 1)
#   scripts/env_fix.sh --keys          # only fix 2)
#   scripts/env_fix.sh --tk            # only fix 3)
#
# AUTOMATIC - add as the last line of entrypoint.sh before its "exec" line:
#   bash /workspace/PythonProject/scripts/env_fix.sh --wait || true
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
KERAS_SCRIPT="$SCRIPT_DIR/fix_tf_keras_indexing.sh"
KEYS_SCRIPT="$SCRIPT_DIR/xfix_stuck_keys.py"
MPL_RC="${MATPLOTLIB_RC:-${HOME:-/root}/.config/matplotlib/matplotlibrc}"

MODE=apply          # apply | check
WAIT_SECONDS=0
DO_KERAS=1
DO_KEYS=1
DO_TK=1
KERAS_RESULT=SKIP
KEYS_RESULT=SKIP
TK_RESULT=SKIP

die() { echo "env_fix: $*" >&2; exit 2; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check)   MODE=check ;;
    --wait)    WAIT_SECONDS=600
               if [[ ${2:-} =~ ^[0-9]+$ ]]; then WAIT_SECONDS="$2"; shift; fi ;;
    --keras)   DO_KEYS=0; DO_TK=0 ;;
    --keys)    DO_KERAS=0; DO_TK=0 ;;
    --tk)      DO_KERAS=0; DO_KEYS=0 ;;
    -h|--help) sed -n '3,/^set -euo/p' "$0" | sed '$d'; exit 0 ;;
    *)         die "unknown option: $1 (try --help)" ;;
  esac
  shift
done

find_python() {   # interpreter of the environment we are supposed to fix
  local cand
  for cand in "${PYTHON:-}" "${VIRTUAL_ENV:+$VIRTUAL_ENV/bin/python}" \
              /opt/venv/bin/python "$(command -v python3 || true)" "$(command -v python || true)"; do
    [[ -n "$cand" && -x "$cand" ]] && { echo "$cand"; return 0; }
  done
  return 1
}

site_of() { "$1" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])' 2>/dev/null || true; }

PY="$(find_python || true)"
SITE=""
[[ -n "$PY" ]] && SITE="$(site_of "$PY")"

echo "== env_fix ($MODE) ===================================================="
if [[ -n "$PY" ]]; then echo "python : $PY"; echo "site-packages: ${SITE:-unknown}"; else echo "python : none found"; fi

# optionally wait for the image's first-run venv build to finish
if [[ "$WAIT_SECONDS" -gt 0 && ! -d "${SITE:-/nonexistent}/tensorflow" ]]; then
  echo "waiting up to ${WAIT_SECONDS}s for tensorflow to appear ..."
  deadline=$(( $(date +%s) + WAIT_SECONDS ))
  while (( $(date +%s) < deadline )); do
    PY="$(find_python || true)"
    SITE=""; [[ -n "$PY" ]] && SITE="$(site_of "$PY")"
    [[ -n "$SITE" && -d "$SITE/tensorflow" ]] && break
    sleep 5
  done
fi

# ---------------------------------------------------------------------------
# 1) tensorflow.keras static resolution
if [[ "$DO_KERAS" == "1" ]]; then
  echo ""
  echo "-- [1/3] tensorflow.keras for Pylance/Pyright ----------------------"
  if [[ -z "$SITE" || ! -d "$SITE/tensorflow" ]]; then
    echo "RESULT: SKIP - no interpreter with tensorflow found (re-run later or use --wait)"
  elif [[ ! -f "$KERAS_SCRIPT" ]]; then
    echo "RESULT: FAIL - missing helper $KERAS_SCRIPT"; KERAS_RESULT=FAIL
  elif [[ "$MODE" == "check" ]]; then
    if [[ -e "$SITE/tensorflow/keras" ]]; then
      echo "OK     : $SITE/tensorflow/keras -> $(readlink -f "$SITE/tensorflow/keras")"; KERAS_RESULT=PASS
    else
      echo "BROKEN : $SITE/tensorflow/keras missing -> 'import tensorflow.keras' unresolved"; KERAS_RESULT=FAIL
    fi
  elif "$KERAS_SCRIPT" >/dev/null 2>&1; then
    echo "OK     : $(readlink -f "$SITE/tensorflow/keras" 2>/dev/null || echo present)"; KERAS_RESULT=PASS
  else
    echo "FAIL   : $(bash "$KERAS_SCRIPT" 2>&1 | tail -2)"; KERAS_RESULT=FAIL
  fi
fi

# ---------------------------------------------------------------------------
# 2) stuck X11 keys (WSLg / XWayland)
if [[ "$DO_KEYS" == "1" ]]; then
  echo ""
  echo "-- [2/3] stuck X11 keys (auto-repeat 'q' kills GUI windows) ---------"
  if [[ -z "${DISPLAY:-}" ]]; then
    echo "RESULT: SKIP - DISPLAY not set in this shell (only matters for a GUI session)"
  elif [[ ! -f "$KEYS_SCRIPT" ]]; then
    echo "RESULT: FAIL - missing helper $KEYS_SCRIPT"; KEYS_RESULT=FAIL
  else
    key_args=( "$KEYS_SCRIPT" )
    [[ "$MODE" == "check" ]] && key_args+=( --check )
    if out="$("${PY:-python3}" "${key_args[@]}" 2>&1)"; then
      printf '%s\n' "$out"; KEYS_RESULT=PASS
    else
      rc=$?
      printf '%s\n' "$out" | tail -4
      if grep -qiE 'cannot open X display|no DISPLAY|X libraries' <<<"$out"; then
        echo "RESULT: SKIP - X display not reachable from here"
      else
        echo "RESULT: FAIL (rc=$rc) - keys still reported down"; KEYS_RESULT=FAIL
      fi
    fi
  fi
fi

# ---------------------------------------------------------------------------
# 3) matplotlib on Tk, so cv2's bundled Qt has no rival
if [[ "$DO_TK" == "1" ]]; then
  echo ""
  echo "-- [3/3] matplotlib Tk backend (xcb plugin / moveToThread crash) ----"
  if [[ -z "$PY" ]]; then
    echo "RESULT: SKIP - no interpreter found"
  elif ! "$PY" -c 'import matplotlib' >/dev/null 2>&1; then
    echo "RESULT: SKIP - matplotlib not installed for $PY"
  else
    cur_backend="$("$PY" -c 'import matplotlib; print(matplotlib.get_backend())' 2>/dev/null || echo unknown)"
    echo "backend now: $cur_backend   (qtagg/Qt5Agg = the crashing combination)"

    # 3a) tkinter must exist, otherwise TkAgg cannot be used at all
    if "$PY" -c 'import tkinter' >/dev/null 2>&1; then
      echo "OK     : tkinter available (Tk $("$PY" -c 'import tkinter; print(tkinter.TkVersion)' 2>/dev/null || echo '?'))"
      TK_RESULT=PASS
    elif [[ "$MODE" == "check" ]]; then
      echo "BROKEN : no tkinter -> TkAgg unusable. Fix: apt-get install -y python3-tk"
      TK_RESULT=FAIL
    elif [[ $EUID -ne 0 ]]; then
      echo "RESULT: FAIL - installing python3-tk needs root (sudo apt-get install -y python3-tk)"
      TK_RESULT=FAIL
    elif ! command -v apt-get >/dev/null 2>&1; then
      echo "RESULT: FAIL - no apt-get on this image, install python3-tk by hand"
      TK_RESULT=FAIL
    else
      echo "installing python3-tk ..."
      if apt-get update -qq >/dev/null 2>&1 \
         && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-tk >/dev/null 2>&1 \
         && "$PY" -c 'import tkinter' >/dev/null 2>&1; then
        echo "OK     : python3-tk installed, tkinter now importable"
        TK_RESULT=PASS
      else
        echo "RESULT: FAIL - could not install python3-tk (check network / apt sources)"
        TK_RESULT=FAIL
      fi
    fi

    # 3b) pin the backend in the user rc so scripts need no code change
    if [[ "$TK_RESULT" == "PASS" ]]; then
      active_rc="$(grep -E '^[[:space:]]*backend[[:space:]]*:' "$MPL_RC" 2>/dev/null | tail -1 || true)"
      case "$active_rc" in
        *TkAgg*)
          echo "OK     : $MPL_RC already pins TkAgg" ;;
        '')
          if [[ "$MODE" == "check" ]]; then
            echo "BROKEN : $MPL_RC sets no backend, so matplotlib stays on $cur_backend"
            TK_RESULT=FAIL
          elif mkdir -p "$(dirname "$MPL_RC")" 2>/dev/null \
               && printf '%s\n' \
                    '# added by env_fix.sh: OpenCV bundles its own Qt; Tk keeps them apart' \
                    'backend : TkAgg' >> "$MPL_RC" 2>/dev/null; then
            echo "OK     : pinned 'backend : TkAgg' in $MPL_RC"
          else
            echo "RESULT: FAIL - cannot write $MPL_RC (set MATPLOTLIB_RC to another path)"
            TK_RESULT=FAIL
          fi ;;
        *)
          echo "NOTE   : $MPL_RC pins '${active_rc##*:}' - left untouched; delete that line to let env_fix pin TkAgg" ;;
      esac
    fi

    # 3c) the pin must reach a FRESH interpreter - otherwise nothing changed
    if [[ "$TK_RESULT" == "PASS" ]]; then
      new_backend="$("$PY" -c 'import matplotlib; print(matplotlib.get_backend())' 2>/dev/null || echo unknown)"
      if printf '%s' "$new_backend" | grep -qi 'qt'; then
        echo "RESULT: FAIL - a fresh interpreter still defaults to '$new_backend' (Qt) -> still aborts"
        TK_RESULT=FAIL
      else
        echo "OK     : fresh interpreter now defaults to $new_backend"
      fi
    fi

    # 3d) prove it: one plot window and one imshow window in the same process
    if [[ "$MODE" == "apply" && "$TK_RESULT" != "FAIL" && -n "${DISPLAY:-}" ]] \
       && "$PY" -c 'import cv2' >/dev/null 2>&1; then
      smoke="/tmp/env_fix_smoke_$$.py"
      cat > "$smoke" <<'PYSMOKE'
import time
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import numpy as np
import cv2
plt.figure()
plt.plot([0, 1], [0, 1])
plt.title("env_fix smoke")
plt.show(block=False)
cv2.namedWindow("env_fix smoke")
cv2.imshow("env_fix smoke", np.zeros((120, 160, 3), dtype=np.uint8))
cv2.waitKey(1)
time.sleep(1)
print("backend=%s; plot window + cv2.imshow coexist" % matplotlib.get_backend())
PYSMOKE
      if out="$("$PY" "$smoke" 2>&1)"; then
        echo "OK     : $out"
      else
        printf '%s\n' "$out" | tail -3
        echo "RESULT: FAIL - TkAgg plot and cv2.imshow still cannot coexist"
        TK_RESULT=FAIL
      fi
      rm -f "$smoke"
    fi
  fi
fi

echo ""
echo "== summary ==============================================================="
printf '  tensorflow.keras resolution : %s\n' "$KERAS_RESULT"
printf '  X11 keyboard state          : %s\n' "$KEYS_RESULT"
printf '  matplotlib Tk backend       : %s\n' "$TK_RESULT"

if [[ "$MODE" == "apply" && "$KERAS_RESULT" == PASS ]]; then
  echo ""
  echo "Next: VS Code -> Ctrl+Shift+P -> 'Python: Restart Language Server' (or Reload"
  echo "      Window) so Pylance re-reads the tensorflow package layout."
fi
if [[ "$TK_RESULT" == PASS && "$DO_TK" == "1" ]]; then
  echo ""
  echo "Headless runs: MPLBACKEND=Agg overrides the rc pin (no DISPLAY needed)."
fi

[[ "$KERAS_RESULT" == FAIL* || "$KEYS_RESULT" == FAIL* || "$TK_RESULT" == FAIL* ]] && exit 1
exit 0
