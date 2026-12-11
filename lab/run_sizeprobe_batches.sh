#!/bin/bash
# Run sizeprobe in small batches; after each, read the journal.  If a batch kills
# the connection, the journal's last BEFORE line names the culprit syscall.
cd /path/to/sptm-lab
UDID=<DEVICE_UDID_14_6>
APP=/Users/USER/.hermes/cache/scratch/spby_verify/src_heap/dd_heap/Build/Products/Release-iphoneos/VTDraw.app
C=/private/var/mobile/Containers/Data/Application                          # container root
J="/tmp/sizeprobe_journal.txt"

relaunch() {
  timeout 240 ideviceinstaller -u "$UDID" install "$APP" >/dev/null 2>&1
  timeout 90 xcrun devicectl device process launch --device "$UDID" --terminate-existing \
      com.sptm-lab.SPBYHelper2 -- -startHelper >/dev/null 2>&1
  sleep 10
}

find_container() {
  timeout 25 ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "env" 2>/dev/null \
    | grep -o '/var/mobile/Containers/Data/Application/[A-Z0-9-]*' | head -1
}

relaunch
for start in 0 8 16 24 32; do
  echo "════ batch start=$start ════"
  OUT=$(timeout 300 ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "sizeprobe $start 8" 2>&1)
  echo "$OUT" | grep -E '!!!|control|sizeprobe:' | head -8
  if echo "$OUT" | grep -qi "closed by remote host\|Connection refused\|timed out"; then
    echo ">>> CONNECTION LOST during batch $start — reading journal to name the culprit"
    CONT=$(find_container); CONT=${CONT:-$C}
    timeout 30 ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "cat $CONT/Documents/sizeprobe_journal.txt" 2>&1 | tail -6
    echo ">>> relaunching for the next batch"
    relaunch
  fi
done
echo "════ final journal tail ════"
CONT=$(find_container); CONT=${CONT:-$C}
timeout 30 ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "cat $CONT/Documents/sizeprobe_journal.txt" 2>&1 | tail -12
