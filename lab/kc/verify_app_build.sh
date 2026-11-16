#!/usr/bin/env bash
# Verify the SPBYHelper device harness compiles, from a committed state, in an
# isolated scratch tree -- never touching the working tree (which is
# deliberately dirty: the JBApp sources are partly deleted and the tracked
# SSHServer.swift is a mid-refactor work-in-progress).
#
# Why this exists.  Objective part 2 is "prep all surfaces/primitives for
# device side testing".  The first thing a device pass needs is an app that
# builds.  The harness at HEAD does NOT build as-committed:
#
#     JBApp/WqPtrRace.swift:137,161,243  error: 'c_proc_pidinfo' is
#         inaccessible due to 'private' protection level
#
#   because JBApp/SSHServer.swift declares `private func c_proc_pidinfo`
#   (file-private) while WqPtrRace.swift calls it.  WqPtrRace.swift was added
#   in 620a9b11 (2026-11-11), after the last successful build (2026-11-09), so
#   the regression was never caught.  De-privatising the function is the whole
#   fix; the working tree already carries it (plus a larger, unbuildable WIP).
#
# Usage:
#   verify_app_build.sh [REF] [SCRATCH_DIR]
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
REF="${1:-HEAD}"
SCRATCH="${2:-$(mktemp -d /private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/spby-verify.XXXXXX)}"

echo "repo    : $REPO"
echo "ref     : $REF ($(git -C "$REPO" rev-parse --short "$REF"))"
echo "scratch : $SCRATCH"

mkdir -p "$SCRATCH/src"
git -C "$REPO" archive "$REF" JBApp project.yml SPBYHelper.xcodeproj \
  | tar -x -C "$SCRATCH/src"

# the one-line visibility fix (scratch copy only)
sed -i '' 's/^private func c_proc_pidinfo/func c_proc_pidinfo/' \
  "$SCRATCH/src/JBApp/SSHServer.swift"

( cd "$SCRATCH/src" && xcodegen generate --spec project.yml >/dev/null )

set +e
( cd "$SCRATCH/src" && xcodebuild -project SPBYHelper.xcodeproj \
    -scheme SPBYHelper -sdk iphoneos -configuration Release \
    -derivedDataPath "$SCRATCH/dd" \
    CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build \
    > "$SCRATCH/build.log" 2>&1 )
rc=$?
set -e

errors=$(grep -c ' error:' "$SCRATCH/build.log" || true)
verdict=$(grep -E '\*\* BUILD (SUCCEEDED|FAILED) \*\*' "$SCRATCH/build.log" | tail -1 || true)
echo "xcodebuild rc : $rc"
echo "errors        : $errors"
echo "verdict       : $verdict"
APP="$SCRATCH/dd/Build/Products/Release-iphoneos/VTDraw.app"
if [ -d "$APP" ]; then
  echo "product       : $APP"
  file "$APP/VTDraw"
fi
exit $rc
