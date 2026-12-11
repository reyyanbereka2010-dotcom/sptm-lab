#!/bin/bash
# Build + sign the PoC for iPhone A15 (arm64e)
#
# Usage: ./build.sh [udid]
# Requires: Xcode, a valid signing identity and team in IDENTITY/TEAM below.
#
# Same signing setup as the existing ReclaimA15 harness; see
# results/iosurface_reclaim_miphone_2026-11-18/build.sh for the provisioning workflow.

set -e

IDENTITY="${IDENTITY:-7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC}"
TEAM="${TEAM:-D74384M94C}"
BUNDLE="${BUNDLE:-com.example.iosurface-uaf-poc}"
OUT="poc_bin"

xcrun -sdk iphoneos clang \
    -arch arm64e \
    -O0 \
    -framework Foundation \
    -framework Metal \
    -framework IOSurface \
    -framework IOKit \
    -lc++ \
    -miphoneos-version-min=16.0 \
    -o "$OUT" poc.m

# minimal entitlements
cat > _ent.xml << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>com.apple.security.iokit-user-client-class</key>
  <array><string>IOSurfaceRootUserClient</string></array>
  <key>com.apple.iokit.IOSurfaceFamily</key><true/>
</dict></plist>
EOF

codesign -f -s "$IDENTITY" --entitlements _ent.xml "$OUT"
rm -f _ent.xml

echo "built: $OUT"
codesign -d --verbose "$OUT" 2>&1 | grep CDHash

if [ -n "$1" ]; then
    echo "installing to $1 ..."
    xcrun devicectl device install app --device "$1" .
fi
