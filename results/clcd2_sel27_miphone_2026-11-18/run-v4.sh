#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEVICE="<DEVICE_UDID_14_6>"
BUNDLE="com.example.clcd2-sel27.miphone.20261118.v4"
IDENTITY="7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC"
PROFILE="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles/12e441c0-f9ad-4e0f-9740-448afc3eb1b5.mobileprovision"
OUT="$HERE/run-v4-$(date +%Y%m%d-%H%M%S)"
APP="$OUT/Payload/CLCD2Replay.app"
mkdir -p "$OUT" "$APP"
exec > >(tee -a "$OUT/stages.log") 2>&1

echo "run_id=$(basename "$OUT")"
echo "target=MiPhone device=$DEVICE bundle=$BUNDLE"
echo "started=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
xcrun devicectl device info details --device "$DEVICE" > "$OUT/device-before.txt"
grep -E 'Product Type:|OS Build Update:|OS Version:|Device Name:|Boot State:' "$OUT/device-before.txt" || true
xcrun devicectl device info files --device "$DEVICE" --domain-type systemCrashLogs \
  --filter "Name CONTAINS 'panic-full'" > "$OUT/panics-before.txt"

SRC_SHA="$(shasum -a 256 "$HERE/main.v4.m" | awk '{print $1}')"
echo "source_sha256=$SRC_SHA"
xcrun -sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -fobjc-arc \
  "$HERE/main.v4.m" -o "$APP/CLCD2Replay" -framework UIKit -framework Foundation -framework IOKit
cp "$HERE/Info.v4.plist" "$APP/Info.plist"
cp "$PROFILE" "$APP/embedded.mobileprovision"
echo "binary_sha256=$(shasum -a 256 "$APP/CLCD2Replay" | awk '{print $1}')"
codesign --force --sign "$IDENTITY" --entitlements "$HERE/entitlements.v4.plist" \
  --generate-entitlement-der "$APP"
codesign --verify --strict --verbose=2 "$APP"
xcrun devicectl device install app --device "$DEVICE" "$APP"

echo "== ONE_SHOT_LAUNCH (confirmed sel27 panic expected)"
set +e
xcrun devicectl device process launch --device "$DEVICE" --console --terminate-existing "$BUNDLE"
LAUNCH_RC=$?
set -e
echo "launch_rc=$LAUNCH_RC"

RECOVERED=0
for attempt in $(seq 1 45); do
  sleep 4
  if xcrun devicectl device info details --device "$DEVICE" > "$OUT/device-after.txt" 2> "$OUT/device-after.err" \
    && grep -q 'Boot State: booted' "$OUT/device-after.txt"; then
    RECOVERED=1
    break
  fi
done
echo "device_recovered=$RECOVERED"
if [[ "$RECOVERED" -eq 1 ]]; then
  grep -E 'Product Type:|OS Build Update:|OS Version:|Device Name:|Boot State:' "$OUT/device-after.txt" || true
  xcrun devicectl device info files --device "$DEVICE" --domain-type systemCrashLogs \
    --filter "Name CONTAINS 'panic-full'" > "$OUT/panics-after.txt"
  xcrun devicectl device info files --device "$DEVICE" --domain-type systemCrashLogs \
    --filter "Name BEGINSWITH 'CLCD2Replay-'" > "$OUT/app-crashes.txt"
  python3 - "$OUT/panics-before.txt" "$OUT/panics-after.txt" <<'PY'
import re, sys
b, a = (open(p, encoding="utf-8").read() for p in sys.argv[1:])
names = lambda s: set(re.findall(r"panic-full-[^\s]+?\.ips", s))
new = sorted(names(a)-names(b))
print("new_panic_full=", new)
open(sys.argv[1].rsplit("/", 1)[0]+"/new-panics.txt", "w").write("\n".join(new)+("\n" if new else ""))
PY
  while IFS= read -r panic; do
    [[ -n "$panic" ]] || continue
    xcrun devicectl device copy from --device "$DEVICE" --domain-type systemCrashLogs \
      --source "$panic" --destination "$OUT/$panic" || true
  done < "$OUT/new-panics.txt"
  xcrun devicectl device copy from --device "$DEVICE" --domain-type systemCrashLogs \
    --source "CLCD2Replay-$(date +%Y-%m-%d)-" --destination "$OUT/" || true
  xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE" --source "Documents/clcd2-trigger.log" \
    --destination "$OUT/clcd2-trigger.log" || true
fi
echo "finished=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "result_dir=$OUT"
