#!/bin/bash
# One-shot resume for the two transfer-shape experiments (content + coexistence/mismatch).
# Run this after the phone is back on USB. Safe test first; the second one can panic the phone.
set -u
UDID=<DEVICE_UDID_14_6>
APP=/Users/USER/.hermes/cache/scratch/spby_verify/src_heap/dd_heap/Build/Products/Release-iphoneos/VTDraw.app
cd /path/to/sptm-lab

echo "== 1/7 wait for device =="
for i in $(seq 1 30); do
  xcrun devicectl list devices 2>/dev/null | grep -q "$UDID .*available" && { echo "  device available"; break; }
  sleep 4
done
xcrun devicectl list devices 2>/dev/null | grep "$UDID" | tail -1

echo "== 2/7 tunnel =="
nc -z 127.0.0.1 2224 2>/dev/null || { pkill -f "iproxy 2224" 2>/dev/null; sleep 1
  nohup iproxy 2224 2224 -u $UDID >/dev/null 2>&1 & sleep 2; }
nc -z 127.0.0.1 2224 2>/dev/null && echo "  iproxy OK" || { echo "  iproxy FAILED - replug device"; exit 1; }

echo "== 3/7 install + launch =="
timeout 180 ideviceinstaller -u $UDID install "$APP" 2>&1 | tail -1
timeout 60 xcrun devicectl device process launch --device $UDID --terminate-existing com.sptm-lab.SPBYHelper2 -- -startHelper 2>&1 | tail -1
sleep 10

R() { timeout 120 ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "$1" 2>&1 | grep -v "^\[spby\]"; }

echo "== 4/7 SAFE: content battery (three contents, same call) =="
R "cowtest xfer content" | head -16

echo "== 5/7 THE decisive copy-on-read test: shadowed buffer vs clean buffer =="
R "cowtest ool4" | head -16

echo "== 6/7 AppleKeyStore reachability matrix (safe; the recommended next probe) =="
R "cowtest aksprobe" | head -40

echo "== 7/7 RISKY: inband + out-of-line at once (may panic the phone) =="
echo "  (journal survives a panic at the app TMPDIR/xfer_journal.txt; re-run 'cowtest xfer both' to retry)"
R "cowtest xfer both" | head -14
