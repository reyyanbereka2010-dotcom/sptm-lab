#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
APP="$HERE/Payload/IOSurfaceProbe.app"
DEVICE="<DEVICE_UDID_14_6>"
BUNDLE="com.example.iosurface112477.miphone"
IDENTITY="7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC"
PROFILE="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles/12e441c0-f9ad-4e0f-9740-448afc3eb1b5.mobileprovision"
OUT="$HERE/run-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" "$APP"
exec > >(tee -a "$OUT/stages.log") 2>&1

echo "run_id=$(basename "$OUT")"
echo "device=$DEVICE bundle=$BUNDLE"
echo "started=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
xcrun devicectl device info details --device "$DEVICE" > "$OUT/device-before.txt"
grep -E 'Product Type:|OS Build Update:|OS Version:|Device Name:' "$OUT/device-before.txt" || true

SRC_SHA="$(shasum -a 256 "$HERE/main.m" | awk '{print $1}')"
echo "source_sha256=$SRC_SHA"
echo "== BUILD"
xcrun -sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -fobjc-arc \
  -DISRACE_BUILD_ID=\"$SRC_SHA\" \
  "$HERE/main.m" -o "$APP/IOSurfaceProbe" \
  -framework UIKit -framework Foundation -framework IOKit \
  -framework CoreFoundation -framework CoreGraphics -framework Metal
cp "$HERE/Info.plist" "$APP/Info.plist"
cp "$PROFILE" "$APP/embedded.mobileprovision"
BIN_SHA="$(shasum -a 256 "$APP/IOSurfaceProbe" | awk '{print $1}')"
echo "binary_sha256=$BIN_SHA"

echo "== SIGN"
codesign --force --sign "$IDENTITY" --entitlements "$HERE/entitlements.plist" \
  --generate-entitlement-der "$APP"
codesign --verify --strict --verbose=2 "$APP"
codesign -d --entitlements :- "$APP" > "$OUT/signed-entitlements.plist" 2> "$OUT/codesign-details.txt"
SIGNED_BIN_SHA="$(shasum -a 256 "$APP/IOSurfaceProbe" | awk '{print $1}')"
echo "signed_binary_sha256=$SIGNED_BIN_SHA"

echo "== INSTALL"
xcrun devicectl device install app --device "$DEVICE" "$APP"
echo "== LAUNCH"
xcrun devicectl device process launch --device "$DEVICE" --terminate-existing "$BUNDLE"
echo "== WAIT_FOR_COMPLETION"
sleep 34

for f in israce.ndjson israce.log; do
  xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE" --source "tmp/$f" --destination "$OUT/$f" || true
done
if [[ -f "$OUT/israce.ndjson" ]]; then
  shasum -a 256 "$OUT/israce.ndjson" > "$OUT/israce.ndjson.sha256"
  python3 - "$OUT/israce.ndjson" <<'PY'
import json,sys,collections
rows=[]
for line in open(sys.argv[1],encoding='utf-8'):
    try: rows.append(json.loads(line))
    except Exception: pass
ph=collections.Counter(r.get('ph') for r in rows)
print('ndjson_rows=',len(rows),'phases=',dict(ph))
print('build=',[r for r in rows if r.get('k')=='@build'])
print('summary=',[r for r in rows if r.get('k')=='@summary'])
print('uaf_stages=',collections.Counter(r.get('stage') for r in rows if r.get('k')=='@uaf.stage'))
ends={r.get('k') for r in rows if r.get('ph')=='end'}
print('dangling=',[r.get('k') for r in rows if r.get('ph')=='begin' and r.get('k') not in ends])
PY
fi
echo "finished=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "result_dir=$OUT"
