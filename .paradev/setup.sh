#!/usr/bin/env bash
# Workspace setup for the SPTM/DART lab.
#
# The repo is pure Python: firmware blobs are committed, nothing is downloaded,
# and no service or container is started. The only per-workspace provisioning
# needed is a virtualenv with the analysis wheels, because `venv/` is gitignored
# and therefore absent from every fresh worktree.
#
# Runs in the workspace directory on each workspace creation.
set -euo pipefail

cd "$(dirname "$0")/.."

# The documented interpreter is 3.9 (STATUS.md records regressions under
# ./venv/bin/python 3.9). Prefer it so findings stay comparable to the recorded
# baseline; accept any python3 >= 3.9 as a fallback.
pick_python() {
  for cand in python3.9 /usr/bin/python3 python3; do
    command -v "$cand" >/dev/null 2>&1 || continue
    if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}

PY="$(pick_python)" || {
  echo "setup: no python3 >= 3.9 on PATH" >&2
  exit 1
}

if [ ! -x venv/bin/python ]; then
  echo "setup: creating venv with $("$PY" -V 2>&1)"
  "$PY" -m venv venv
else
  echo "setup: reusing existing venv ($(venv/bin/python -V 2>&1))"
fi

# uv installs far faster when it is available; plain pip otherwise.
if command -v uv >/dev/null 2>&1; then
  uv pip install --python venv/bin/python --quiet -r .paradev/requirements.txt
else
  venv/bin/python -m pip install --quiet --upgrade pip
  venv/bin/python -m pip install --quiet -r .paradev/requirements.txt
fi

# Smoke test: the wheels must import from the venv, not from the system python.
venv/bin/python - <<'PY'
import capstone
import numpy
import PIL
import fontTools

print(
    "setup: capstone {}, numpy {}, Pillow {}, fontTools {}".format(
        capstone.__version__, numpy.__version__, PIL.__version__, fontTools.version
    )
)
PY

# Compile sweep over the analysis code. Cheap, and it catches an interpreter or
# dependency problem before the first real run instead of mid-analysis.
venv/bin/python - <<'PY'
import compileall
import sys

targets = ["sptm_core.py", "sptm_jb.py", "sptm_payload.py", "sptm_tweak.py", "lab"]
ok = all(compileall.compile_dir(t, quiet=2) if t == "lab" else compileall.compile_file(t, quiet=2)
         for t in targets)
sys.exit(0 if ok else 1)
PY

# Decompressed kernelcaches and symbol dumps are gitignored (67 MB each), so a
# fresh worktree has none of them and eight scanner regressions cannot run. The
# main checkout normally already has them — often as symlinks into an external
# resources directory — so link rather than copy: one 67 MB file per workspace
# would be pure waste.
if [ -n "${SUPERSET_ROOT_PATH:-}" ]; then
  ROOT="$SUPERSET_ROOT_PATH"
else
  common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  ROOT="${common%/.git}"
  [ -n "$ROOT" ] && [ "$ROOT" != "$common" ] || ROOT="$PWD"
fi

if [ -d "$ROOT/lab/kc" ] && [ "$(cd "$ROOT" 2>/dev/null && pwd -P)" != "$(pwd -P)" ]; then
  linked=0
  for src in "$ROOT"/lab/kc/kernel*; do
    [ -e "$src" ] || continue
    [ -d "$src" ] && continue
    case "$(basename "$src")" in
      *.py|*.pyc) continue ;;
    esac
    dst="lab/kc/$(basename "$src")"
    [ -e "$dst" ] || [ -L "$dst" ] && continue
    ln -s "$src" "$dst"
    linked=$((linked + 1))
  done
  if [ "$linked" -gt 0 ]; then
    echo "setup: linked $linked kernelcache artifact(s) from $ROOT/lab/kc"
  fi
fi

echo "setup: ready — use ./venv/bin/python (regressions: ./venv/bin/python test_scanner_tooling.py)"

# Still missing? Say which ones, and how to produce them.
missing=""
for f in lab/kc/kernel-24A446.decompressed lab/kc/kernel-24B119.decompressed; do
  [ -f "$f" ] || missing="$missing $f"
done
if [ -n "$missing" ]; then
  echo "setup: note — missing derived kernelcache(s):$missing"
  echo "setup:       8 scanner regressions need lab/kc/kernel-24A446.decompressed;"
  echo "setup:       extract it from the IPSW with: ipsw extract --device iPhone14,6 --kernel <ipsw>"
fi
