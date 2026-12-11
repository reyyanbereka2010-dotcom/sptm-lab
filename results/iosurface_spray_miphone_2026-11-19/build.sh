#!/bin/bash
# build.sh — build + sign the SECOND-process sprayer app (NEW bundle id).
#
# Purpose: a separate PROCESS that holds ~1000 IOSurfaceRootUserClients, so the reclaim-vs-
# cap(starvation) confound of main.reclaim.v4.m --hold can be separated. The victim stays in
# ReclaimA15 (com.example.iosurface-reclaim.miphone, --post-spray none); this app only sprays
# (--mode spray-ios --hold) and stays alive holding its clients.
#
# This never touches the trusted DoS harness
# (results/iosurface_flight_miphone_2026-11-18, bundle com.example.iosurface-flight.miphone).
#
#   ./build.sh                 # build + sign only (no device contact)
#   ./build.sh --install       # also install onto the device
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${SRC:-$HERE/main.spray.v2.m}"      # R1: source of record; never edit main.m in place
APP="$HERE/Payload/SprayA15.app"
DEVICE="${DEVICE:-<DEVICE_UDID_14_6>}"
BUNDLE="com.example.iosurface-spray.miphone"
IDENTITY="${IDENTITY:-7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC}"
PROFILE="${PROFILE:-$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles/12e441c0-f9ad-4e0f-9740-448afc3eb1b5.mobileprovision}"

mkdir -p "$APP"

echo "== BUILD"
SRC_SHA="$(shasum -a 256 "$SRC" | awk '{print $1}')"
echo "source_sha256=$SRC_SHA"
xcrun -sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -fobjc-arc \
  -DISRACE_BUILD_ID=\"$SRC_SHA\" \
  "$SRC" -o "$APP/SprayA15" \
  -framework UIKit -framework Foundation -framework IOKit \
  -framework CoreFoundation -framework CoreGraphics -framework Metal
BRC=$?
if [ $BRC -ne 0 ] || [ ! -s "$APP/SprayA15" ]; then echo "!! build failed rc=$BRC"; exit 1; fi

cp "$HERE/Info.plist" "$APP/Info.plist"
cp "$PROFILE" "$APP/embedded.mobileprovision"
shasum -a 256 "$APP/SprayA15" | awk '{print "pre_sign_binary_sha256="$1}'

echo "== SIGN"
codesign --force --sign "$IDENTITY" --entitlements "$HERE/entitlements.plist" \
  --generate-entitlement-der "$APP"
codesign --verify --strict --verbose=2 "$APP" || { echo "!! verify failed"; exit 1; }
codesign -dvvv "$APP" 2>&1 | grep -E "CDHash|Identifier|TeamIdentifier" | sed 's/^/  /'

if [ "${1:-}" = "--install" ]; then
  echo "== INSTALL"
  xcrun devicectl device install app --device "$DEVICE" "$APP" || { echo "!! install failed"; exit 1; }
  echo "installed $BUNDLE"
else
  echo "(built + signed only; re-run with --install to put it on the device)"
fi
