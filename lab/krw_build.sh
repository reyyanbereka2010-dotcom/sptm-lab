#!/usr/bin/env bash
# krw_build.sh — reproduce the signed SPBY harness that carries `krw`.
#
# Why this exists: the working tree's JBApp/SSHServer.swift is a newer WIP that
# references sources never committed (DnnotifyRace, PtmxKqueueRace, ...), so the
# tree does not compile. The last buildable state is commit `cacdf228` plus the
# documented one-line c_proc_pidinfo fix. This script rebuilds exactly that
# state and overlays the `krw` command, so the installed binary is reproducible
# from a named commit + the files in this repo.
#
# Stale-build guard: because the build uses `cacdf228` and not the tree, an edit
# to any JBApp file other than the two documented overlays would be silently
# dropped. The script now diffs the compiled set against the workspace and exits
# 3 on any drift; set KRW_ALLOW_WORKSPACE_DRIFT=1 to build `cacdf228` anyway.
#
#   bash lab/krw_build.sh [outdir]
#
# Output: <outdir>/Build/Products/Release-iphoneos/VTDraw.app (signed, iOS).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE_COMMIT="${KRW_BASE_COMMIT:-cacdf228}"
OUT="${1:-/tmp/krw_build_out}"
SRC="$OUT/src"
DD="$OUT/dd"
MC="$HOME/Library/Caches/krw-mc"

mkdir -p "$MC" "$OUT/tmp"
rm -rf "$SRC" "$DD"
mkdir -p "$SRC"

echo "== extract $BASE_COMMIT (JBApp, project.yml, xcodeproj)"
git -C "$ROOT" archive "$BASE_COMMIT" JBApp project.yml SPBYHelper.xcodeproj | tar -x -C "$SRC"

echo "== apply documented build fix (c_proc_pidinfo file-private -> internal)"
sed -i '' 's/^private func c_proc_pidinfo/func c_proc_pidinfo/' "$SRC/JBApp/SSHServer.swift"

echo "== overlay krw command"
cp "$ROOT/JBApp/KRWRepeat.swift" "$SRC/JBApp/KRWRepeat.swift"
# Fast syntax gate: a broken string escape in one JSON line otherwise surfaces as
# a mislocated error deep in the xcodebuild log.
CLANG_MODULE_CACHE_PATH="$MC" TMPDIR="$OUT/tmp" xcrun --sdk iphoneos swiftc -parse \
  "$SRC/JBApp/KRWRepeat.swift" || { echo "KRWRepeat.swift does not parse"; exit 1; }
python3 "$ROOT/lab/krw_patch_sshserver.py" "$SRC/JBApp/SSHServer.swift"

# This build compiles BASE_COMMIT plus the two documented overlays (KRWRepeat.swift
# and the SSHServer patch), NOT the working tree. An edit to any other JBApp file
# -- most dangerously JBApp/SSHServer.swift -- would therefore be built as the
# OLD code with no error. `$SRC` already holds the exact bytes that will be
# compiled (BASE_COMMIT, the krw overlay, the SSHServer patch), so diff `$SRC`
# against the workspace and refuse unless the caller acknowledges the drift.
# Overlaying the whole workspace tree instead is not taken: this script's contract
# is to reproduce a named commit exactly for a byte-reproducible harness, and the
# tree carries unrelated WIP (the separate tree builder is lab/sbx_build.sh).
echo "== workspace drift check (build = $BASE_COMMIT + overlays, not the tree)"
DRIFT="$(python3 - "$SRC" "$ROOT" <<'PY'
import filecmp, os, sys
built, work = sys.argv[1], sys.argv[2]
# Files the build takes from BASE_COMMIT: the whole JBApp/ dir and project.yml.
pairs = []
for sub in ("JBApp",):
    for root, _d, files in os.walk(os.path.join(built, sub)):
        for f in files:
            b = os.path.join(root, f)
            pairs.append((os.path.relpath(b, built), os.path.join(work, os.path.relpath(b, built))))
for nm in ("project.yml",):
    pairs.append((nm, os.path.join(work, nm)))
drift = []
for rel, w in pairs:
    b = os.path.join(built, rel)
    if not os.path.exists(w):
        drift.append("DRIFT   %s (in build, absent in workspace)" % rel)
    elif not filecmp.cmp(b, w, shallow=False):
        drift.append("DRIFT   %s (workspace differs from what is built)" % rel)
# Workspace sources that will NOT be compiled at all (a new file is silently dropped).
for root, _d, files in os.walk(os.path.join(work, "JBApp")):
    for f in files:
        w = os.path.join(root, f)
        rel = os.path.relpath(w, work)
        if not os.path.exists(os.path.join(built, rel)):
            drift.append("IGNORED %s (workspace file not in the build)" % rel)
for line in sorted(drift):
    print(line)
PY
)"

if [ -n "$DRIFT" ]; then
  echo "!! WORKSPACE DRIFT — the compiled code is NOT the workspace tree:"
  printf '%s\n' "$DRIFT"
  if [ "${KRW_ALLOW_WORKSPACE_DRIFT:-0}" != "1" ]; then
    echo "   Refusing to build stale code. Either set KRW_ALLOW_WORKSPACE_DRIFT=1"
    echo "   to build $BASE_COMMIT + overlays anyway, or move the change into the"
    echo "   overlaid JBApp/KRWRepeat.swift / the krw_patch_sshserver.py patcher."
    exit 3
  fi
  echo "   KRW_ALLOW_WORKSPACE_DRIFT=1 set — building $BASE_COMMIT + overlays."
fi

# The archived project.pbxproj lists files explicitly, so a new source file
# needs a regenerated project. project.yml sources the whole JBApp/ directory.
echo "== regenerate project (xcodegen)"
XCODEGEN="$(command -v xcodegen || true)"
[ -n "$XCODEGEN" ] || XCODEGEN=/opt/homebrew/bin/xcodegen
[ -x "$XCODEGEN" ] || { echo "xcodegen not found (needed to add KRWRepeat.swift)"; exit 1; }
( cd "$SRC" && "$XCODEGEN" generate --spec project.yml >/dev/null )

# MobileInstallation skips a reinstall whose CFBundleVersion already matches,
# leaving the previous binary in place. A unique build number per build makes
# the install a real update.
BUILD_NUM="$(date +%s)"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $BUILD_NUM" "$SRC/JBApp/Info.plist"
echo "== CFBundleVersion=$BUILD_NUM"

echo "== build (signed Release, generic/platform=iOS)"
# -disable-sandbox: this host's outer sandbox denies the compiler's nested
# sandbox-exec, which otherwise makes swift-plugin-server return a malformed
# response and every SwiftUI macro fail to expand.
cd "$SRC"
CLANG_MODULE_CACHE_PATH="$MC" SWIFT_MODULECACHE_PATH="$MC" TMPDIR="$OUT/tmp" \
  xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
    -configuration Release -destination 'generic/platform=iOS' \
    -allowProvisioningUpdates -derivedDataPath "$DD" \
    OTHER_SWIFT_FLAGS=-disable-sandbox build > "$OUT/xcodebuild.log" 2>&1 || true
tail -3 "$OUT/xcodebuild.log"
if ! grep -q "BUILD SUCCEEDED" "$OUT/xcodebuild.log"; then
  echo "BUILD FAILED — see $OUT/xcodebuild.log"
  grep -E "error:" "$OUT/xcodebuild.log" | sort -u | head -10
  exit 1
fi

APP="$DD/Build/Products/Release-iphoneos/VTDraw.app"
test -d "$APP" || { echo "BUILD OK but app missing at $APP"; exit 1; }
echo "== app: $APP"
codesign -dv "$APP" 2>&1 | head -4 || true
