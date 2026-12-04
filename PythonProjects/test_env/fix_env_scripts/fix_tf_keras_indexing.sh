#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Fix "Import 'tensorflow.keras.datasets' could not be resolved" in Pylance /
# Pyright / Jedi / mypy without touching any project source file.
#
# WHY IT IS NEEDED
#   Since TensorFlow 2.16 the pip wheel no longer ships a `tensorflow/keras`
#   directory. `tf.keras` is created at *runtime*:
#     tensorflow/__init__.py -> setattr(module, "keras", KerasLazyLoader(...))
#     ... and it prepends keras/_tf_keras (the parent of keras._tf_keras.keras)
#     to tensorflow.__path__.
#   Static analysers never execute that code, so they look for a physical
#   `site-packages/tensorflow/keras/` directory, do not find one, and report
#   the import as missing (reportMissingImports / reportMissingModuleSource).
#
# WHAT THIS DOES
#   Creates one symlink inside site-packages that mirrors exactly what Python
#   already loads at runtime:
#       site-packages/tensorflow/keras -> ../keras/_tf_keras/keras
#   The interpreter import graph is byte-for-byte identical with and without it
#   (verified: same sys.modules keys, same module count, same file for tf.keras)
#   because that directory is already reachable through tensorflow.__path__.
#   Your scripts are never modified.
#
# USAGE
#   ./scripts/fix_tf_keras_indexing.sh            # create / repair the symlink
#   ./scripts/fix_tf_keras_indexing.sh --check    # also import-check at runtime
#   ./scripts/fix_tf_keras_indexing.sh --lint     # also re-run pyright, if present
#   ./scripts/fix_tf_keras_indexing.sh --remove   # undo (delete the symlink)
#
# Re-run it after `pip install -U tensorflow` / rebuilding the image: pip
# replaces the tensorflow package directory and drops the symlink. Adding this
# line to entrypoint.sh makes it permanent:
#   bash /workspace/PythonProject/scripts/fix_tf_keras_indexing.sh || true
# ---------------------------------------------------------------------------
set -euo pipefail

CHECK=0
LINT=0
REMOVE=0
for arg in "$@"; do
  case "$arg" in
    --check)  CHECK=1 ;;
    --lint)   LINT=1 ;;
    --remove) REMOVE=1 ;;
    -h|--help) sed -n '2,32p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

PY="${PYTHON:-}"
if [[ -z "$PY" ]]; then
  PY="$(command -v python3 || command -v python || true)"
fi
[[ -n "$PY" ]] || { echo "ERROR: no python interpreter found (set PYTHON=/path/to/python)." >&2; exit 1; }

SITE="$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
TF_DIR="$SITE/tensorflow"
LINK="$TF_DIR/keras"

echo "interpreter : $PY"
echo "site-packages: $SITE"

if [[ ! -d "$TF_DIR" ]]; then
  echo "ERROR: tensorflow is not installed in $SITE" >&2
  exit 1
fi

if [[ "$REMOVE" == "1" ]]; then
  if [[ -L "$LINK" ]]; then rm "$LINK"; echo "removed $LINK"; else echo "nothing to remove ($LINK)"; fi
  exit 0
fi

# Locate the keras API tree that tensorflow itself loads as `tf.keras`.
CANDIDATES=(
  "$SITE/keras/_tf_keras/keras"     # Keras 3.x (TF >= 2.16, default)
  "$SITE/keras/api/_v2/keras"       # alternate layout of some keras wheels
  "$SITE/tf_keras/api/_v2/keras"    # TF_USE_LEGACY_KERAS=1 (tf_keras 2.x)
)
TARGET=""
for c in "${CANDIDATES[@]}"; do
  if [[ -f "$c/__init__.py" ]]; then TARGET="$c"; break; fi
done
[[ -n "$TARGET" ]] || { echo "ERROR: no keras API tree found under $SITE" >&2; exit 1; }

if [[ -e "$LINK" && ! -L "$LINK" ]]; then
  echo "OK: $LINK is a real directory - this tensorflow build already exposes tf.keras statically. Nothing to do."
elif [[ -L "$LINK" && "$(readlink -f "$LINK")" == "$(readlink -f "$TARGET")" ]]; then
  echo "OK: $LINK -> $(readlink "$LINK") already in place."
else
  [[ -L "$LINK" ]] && rm "$LINK"          # stale / broken link from an older venv
  ln -sfn --relative "$TARGET" "$LINK"   # relative so the venv stays relocatable
  echo "created: $LINK -> $(readlink "$LINK")"
fi

if [[ "$CHECK" == "1" ]]; then
  echo "--- runtime import check ---"
  PYTHONWARNINGS=ignore "$PY" - <<'PYEOF'
import importlib
import tensorflow as tf
from tensorflow.keras.datasets import cifar10
from tensorflow.keras.utils import get_file            # noqa: F401
from tensorflow.keras import datasets, layers, models   # noqa: F401
print("tensorflow", tf.__version__, "| tf.keras ->", tf.keras.__file__)
print("cifar10.load_data:", cifar10.load_data.__module__)
print("runtime OK")
PYEOF
fi

if [[ "$LINT" == "1" ]]; then
  if command -v pyright >/dev/null 2>&1; then
    echo "--- pyright (import diagnostics only) ---"
    pyright --pythonpath "$PY" --outputjson 2>/dev/null \
      | "$PY" -c 'import json,sys;d=json.load(sys.stdin);i=[x for x in d.get("generalDiagnostics",[]) if "could not be resolved" in x.get("message","")];print("unresolved imports:",len(i));[print(" ",x["file"],x["range"]["start"]["line"],x["message"]) for x in i]' \
      || echo "pyright run failed (non-fatal)"
  else
    echo "--- pyright not installed; skipping lint (pip install pyright) ---"
  fi
fi

echo "Done. In VS Code run 'Python: Restart Language Server' (or Reload Window) so Pylance re-indexes."
