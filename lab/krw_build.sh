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
