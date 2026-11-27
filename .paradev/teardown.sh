#!/usr/bin/env bash
# Workspace teardown for the SPTM/DART lab.
#
# setup.sh starts no service, container, or background process, so there is
# nothing to stop. The only state it creates is the local virtualenv; remove it
# so an archived workspace does not keep a few hundred MB of wheels around.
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
  echo "teardown: nothing to remove"
fi
