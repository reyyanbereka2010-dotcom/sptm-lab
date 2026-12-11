#!/usr/bin/env bash
# sbx_build.sh — build the *working tree* SPBYHelper signed for the iPhone 16e,
# without touching tracked files.
#
# Why: JBApp/SPBYHelper.entitlements carries com.apple.ane.iokit-user-access,
# which a normal Development provisioning profile cannot carry, so a stock
# build stops at GatherProvisioningInputs ("could not be included in profile").
# The sandbox-escape probe does not need the ANE entitlement, so this build
# overrides CODE_SIGN_ENTITLEMENTS with a stripped copy and overrides
# INFOPLIST_FILE with a bumped CFBundleVersion (iOS skips an install whose
# version already matches). Nothing in the repo is modified.
#
#   bash lab/sbx_build.sh [outdir] [UDID]
#
# Output: <outdir>/dd/Build/Products/Release-iphoneos/VTDraw.app
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/build/sbx}"
UDID="${2:-${SPBY_UDID:-<DEVICE_UDID_16E>}}"
DD="$OUT/dd"
mkdir -p "$OUT"
rm -rf "$DD"

# App Group used by the worse_query (class-7) strategy. Override with
# SBX_APP_GROUP="" to build without it.
APP_GROUP="${SBX_APP_GROUP-group.com.sptm-lab.sbx}"
echo "== stripped entitlements (ANE dropped; app-sandbox=false kept; app group='$APP_GROUP')"
cat > "$OUT/SBYHelper.entitlements" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>com.apple.security.app-sandbox</key>
	<false/>
$( [ -n "$APP_GROUP" ] && cat <<AG
	<key>com.apple.security.application-groups</key>
	<array>
		<string>$APP_GROUP</string>
	</array>
AG
)
</dict>
</plist>
PLIST
cat "$OUT/SBYHelper.entitlements"

echo "== bumped Info.plist"
cp "$ROOT/JBApp/Info.plist" "$OUT/Info.plist"
BUILD_NUM="$(date +%s)"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $BUILD_NUM" "$OUT/Info.plist"
echo "   CFBundleVersion=$BUILD_NUM"

cd "$ROOT"
CLANG_MODULE_CACHE_PATH="$OUT/mc" SWIFT_MODULECACHE_PATH="$OUT/mc" \
  xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
    -configuration Release -destination 'generic/platform=iOS' \
    -allowProvisioningUpdates -derivedDataPath "$DD" \
    CODE_SIGN_ENTITLEMENTS="$OUT/SBYHelper.entitlements" \
    INFOPLIST_FILE="$OUT/Info.plist" \
    OTHER_SWIFT_FLAGS=-disable-sandbox \
    build > "$OUT/xcodebuild.log" 2>&1 || true

tail -3 "$OUT/xcodebuild.log"
if ! grep -q "BUILD SUCCEEDED" "$OUT/xcodebuild.log"; then
  echo "BUILD FAILED — see $OUT/xcodebuild.log"
  grep -E "error:" "$OUT/xcodebuild.log" | sort -u | head -20
  exit 1
fi

APP="$DD/Build/Products/Release-iphoneos/VTDraw.app"
test -d "$APP" || { echo "BUILD OK but app missing at $APP"; exit 1; }
echo "APP=$APP"
echo "UDID=$UDID"
