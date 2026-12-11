#!/usr/bin/env bash
# ipc1race_build.sh — signed SPBY harness carrying the K-IPC1 pinned-churn
# `ipc1race`. Same recipe as lab/krw_build.sh: take the last buildable commit
# (`cacdf228`), apply the documented c_proc_pidinfo fix, and overlay the
# working-tree JBApp/IpcRace1.swift (which is base + the pinned worker). The
# full working tree does not compile (SSHServer.swift references uncommitted
# races), so the overlay is the only buildable path to the new probe.
#
#   bash lab/ipc1race_build.sh [outdir]
# Output: <outdir>/dd/Build/Products/Release-iphoneos/VTDraw.app
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE_COMMIT="${KRW_BASE_COMMIT:-cacdf228}"
OUT="${1:-/tmp/ipc1race_build_out}"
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

echo "== overlay patched IpcRace1.swift (pinned churn worker)"
cp "$ROOT/JBApp/IpcRace1.swift" "$SRC/JBApp/IpcRace1.swift"
CLANG_MODULE_CACHE_PATH="$MC" TMPDIR="$OUT/tmp" xcrun --sdk iphoneos swiftc -parse \
  "$SRC/JBApp/IpcRace1.swift" || { echo "IpcRace1.swift does not parse"; exit 1; }

echo "== regenerate project (xcodegen)"
XCODEGEN="$(command -v xcodegen || true)"
[ -n "$XCODEGEN" ] || XCODEGEN=/opt/homebrew/bin/xcodegen
[ -x "$XCODEGEN" ] || { echo "xcodegen not found"; exit 1; }
( cd "$SRC" && "$XCODEGEN" generate --spec project.yml >/dev/null )

BUILD_NUM="$(date +%s)"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $BUILD_NUM" "$SRC/JBApp/Info.plist"
echo "== CFBundleVersion=$BUILD_NUM"

echo "== build (signed Release, generic/platform=iOS)"
cd "$SRC"
CLANG_MODULE_CACHE_PATH="$MC" SWIFT_MODULECACHE_PATH="$MC" TMPDIR="$OUT/tmp" \
  xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
    -configuration Release -destination 'generic/platform=iOS' \
    -allowProvisioningUpdates -derivedDataPath "$DD" \
    OTHER_SWIFT_FLAGS=-disable-sandbox build > "$OUT/xcodebuild.log" 2>&1 || true
tail -3 "$OUT/xcodebuild.log"
if ! grep -q "BUILD SUCCEEDED" "$OUT/xcodebuild.log"; then
  echo "BUILD FAILED — see $OUT/xcodebuild.log"
  grep -E "error:" "$OUT/xcodebuild.log" | sort -u | head -20
  exit 1
fi

APP="$DD/Build/Products/Release-iphoneos/VTDraw.app"
test -d "$APP" || { echo "BUILD OK but app missing at $APP"; exit 1; }
echo "== app: $APP"
codesign -dv "$APP" 2>&1 | head -4 || true
