#!/usr/bin/env bash
# Workspace teardown for the SPTM/DART lab.
#
# setup.sh starts no service, container, or background process, so there is
# nothing to stop. It creates two things: the local virtualenv and symlinks to
# the gitignored kernelcache artifacts. Remove both.
# Deleting the workspace removes the worktree anyway; this is a safety net for
# the force-delete path.
set -euo pipefail

cd "$(dirname "$0")/.."

# Never follow a symlink out of the worktree: if `venv` is not a real directory
# inside this workspace, leave it alone.
if [ -d venv ] && [ ! -L venv ]; then
  rm -rf venv
  echo "teardown: removed local venv"
else
  echo "teardown: no local venv"
fi

# Only unlink symlinks. A real file under lab/kc is never touched, so an
# extracted kernelcache in a workspace that predates this config survives.
removed=0
for f in lab/kc/kernel*; do
  [ -L "$f" ] || continue
  rm -f "$f"
  removed=$((removed + 1))
done
if [ "$removed" -gt 0 ]; then
  echo "teardown: unlinked $removed kernelcache artifact(s)"
fi
