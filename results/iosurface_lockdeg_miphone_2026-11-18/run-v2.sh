#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEVICE="<DEVICE_UDID_14_6>"
BUNDLE="com.example.iosurface-lockdeg.miphone.v2"
IDENTITY="7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC"
PROFILE="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles/12e441c0-f9ad-4e0f-9740-448afc3eb1b5.mobileprovision"
OUT="$HERE/run-v2-$(date +%Y%m%d-%H%M%S)"
APP="$OUT/Payload/IOSurfaceLockdeg.app"
mkdir -p "$OUT" "$APP" "$OUT/panics_post"
exec > >(tee -a "$OUT/stages.log") 2>&1

echo "run_id=$(basename "$OUT")"
echo "device=$DEVICE bundle=$BUNDLE"
echo "started=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
xcrun devicectl device info details --device "$DEVICE" > "$OUT/device-before.txt"
grep -E 'Product Type:|OS Build Update:|OS Version:|Device Name:' "$OUT/device-before.txt" || true
xcrun devicectl device info files --device "$DEVICE" --domain-type systemCrashLogs \
  --filter "Name CONTAINS 'panic-full'" > "$OUT/panics-before.txt"

SRC="$HERE/main.v2.m"
SRC_SHA="$(shasum -a 256 "$SRC" | awk '{print $1}')"
echo "source_sha256=$SRC_SHA"
echo "== BUILD"
xcrun -sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -fobjc-arc \
  -DLOCKDEG_BUILD_ID=\"$SRC_SHA\" \
  "$SRC" -o "$APP/IOSurfaceLockdeg" \
  -framework UIKit -framework Foundation -framework IOKit \
  -framework CoreFoundation -framework CoreGraphics -framework Metal
cp "$HERE/Info.v2.plist" "$APP/Info.plist"
cp "$PROFILE" "$APP/embedded.mobileprovision"
echo "binary_sha256=$(shasum -a 256 "$APP/IOSurfaceLockdeg" | awk '{print $1}')"

echo "== SIGN"
codesign --force --sign "$IDENTITY" --entitlements "$HERE/entitlements.v2.plist" \
  --generate-entitlement-der "$APP"
codesign --verify --strict --verbose=2 "$APP"
codesign -d --entitlements :- "$APP" > "$OUT/signed-entitlements.plist" 2> "$OUT/codesign-details.txt"

echo "== INSTALL"
xcrun devicectl device install app --device "$DEVICE" "$APP"
echo "== LAUNCH"
xcrun devicectl device process launch --device "$DEVICE" --terminate-existing "$BUNDLE"
echo "== COLLECT_APP_DATA"
for attempt in 1 2 3 4 5; do
  if xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE" --source "tmp/israce.ndjson" --destination "$OUT/israce.ndjson"; then
    break
  fi
  sleep 2
done
xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
  --domain-identifier "$BUNDLE" --source "tmp/israce.log" --destination "$OUT/israce.log" || true

echo "== PANIC_SNAPSHOT_AFTER"
xcrun devicectl device info files --device "$DEVICE" --domain-type systemCrashLogs \
  --filter "Name CONTAINS 'panic-full'" > "$OUT/panics-after.txt"
python3 - "$OUT/panics-before.txt" "$OUT/panics-after.txt" <<'PY'
import re, sys
before, after = (open(p, encoding='utf-8').read() for p in sys.argv[1:])
names = lambda s: set(re.findall(r'panic-full-[^\s]+?\.ips', s))
new = sorted(names(after) - names(before))
print('new_panic_full=', new)
open(sys.argv[1].rsplit('/', 1)[0] + '/new-panics.txt', 'w').write('\n'.join(new) + ('\n' if new else ''))
PY
while IFS= read -r panic; do
  [[ -n "$panic" ]] || continue
  xcrun devicectl device copy from --device "$DEVICE" --domain-type systemCrashLogs \
    --source "$panic" --destination "$OUT/panics_post/$panic" || true
done < "$OUT/new-panics.txt"

if [[ -f "$OUT/israce.ndjson" ]]; then
  shasum -a 256 "$OUT/israce.ndjson" > "$OUT/israce.ndjson.sha256"
  python3 - "$OUT/israce.ndjson" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding='utf-8') if line.strip()]
for row in rows:
    print(json.dumps(row, sort_keys=True))
PY
fi
echo "finished=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "result_dir=$OUT"
