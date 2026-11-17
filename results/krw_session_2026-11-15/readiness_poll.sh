#!/bin/sh
# Launch + SSH-readiness poll for the 2026-11-15 kern-rw session.
UDID=<DEVICE_UDID_14_6>
APP=com.sptm-lab.SPBYHelper2
LOG=results/krw_session_2026-11-15/readiness.log
log() { echo "$(date '+%H:%M:%S') $*" >> "$LOG"; }
probe_ok() { [ -n "$1" ] && ! printf '%s' "$1" | grep -qiE "reset by peer|kex_exchange|Connection refused|no route|timed out|Connection closed|Operation timed out|Host is down|Permission denied|command timed out"; }
deadline=$(( $(date +%s) + 3600 ))
log "poll start"
while [ "$(date +%s)" -lt "$deadline" ]; do
  xcrun devicectl device process launch --device "$UDID" --terminate-existing "$APP" -- -startHelper >> "$LOG" 2>&1
  j=0
  while [ "$j" -lt 6 ]; do
    o="$(timeout 20 python3 lab/spby_remote.py --host 127.0.0.1 run id 2>&1)"
    if probe_ok "$o"; then log "SSH READY: $(printf '%s' "$o" | head -1)"; exit 0; fi
    j=$(( j + 1 )); sleep 5
  done
  sleep 15
done
log "never ready within 60m"
exit 2
