#!/bin/sh
# Wait for the MiPhone to be unlocked, then launch the helper and run the
# on-device oracle battery (CVE-2026-112507 request-table campaign;
# CVE-2026-112477 IOSurface UAF).
#
# The lock blocks the helper's SSH server: TCP connects but the KEX is reset
# (`kex_exchange_identification: read: Connection reset by peer`).  devicectl's
# error text is *not* a reliable lock signal -- a locked attempt can report the
# 4016 usage-assertion error instead of `Locked` (seen 2026-11-11), and a
# successful launch prints that same 4016 warning.  So the watcher keys on the
# only real signal: the helper answering `id` over SSH.  Every outer round it
# (re)launches the app, then probes SSH for ~45s; on the first successful answer
# it runs the battery and exits.
#
# A previous version launched once, slept a fixed 8s, and fired the battery --
# it lost the 02:03:54 unlock window to a not-yet-listening SSH server.  This
# version does not depend on launch success strings or on a fixed delay.
#
# Usage: lab/watch_unlock_oracle.sh [max_minutes]   (default 120)
set -u
UDID="${SPBY_UDID:-<DEVICE_UDID_14_6>}"
APP="${SPBY_APP:-com.sptm-lab.SPBYHelper2}"
MIN="${1:-120}"
OUT_DIR="results/krw_probe_2026-11-10e"
LOG="$OUT_DIR/unlock_oracle.log"
mkdir -p "$OUT_DIR"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }
run_cmd() { python3 lab/spby_remote.py --host 127.0.0.1 run "$1" 2>&1; }
probe_ok() {
  # Any non-empty answer that is not one of these transport failures counts as
  # "helper answered".  A hung forwarder surfaces as a *timeout* (not a reset),
  # so the timeout/closed forms must be rejected too -- otherwise a dead link
  # fires the battery and the log records a bogus "oracle complete".
  [ -n "$1" ] && ! printf '%s' "$1" | grep -qiE \
      "reset by peer|kex_exchange|Connection refused|no route|timed out|Connection closed|Operation timed out|Host is down|Permission denied"
}

deadline=$(( $(date +%s) + MIN * 60 ))
log "watcher start (max ${MIN}m; SSH-readiness poll)"

round=1
ready=0
while [ "$(date +%s)" -lt "$deadline" ]; do
  xcrun devicectl device process launch --device "$UDID" --terminate-existing \
      "$APP" -- -startHelper >/dev/null 2>&1
  j=0
  while [ "$j" -lt 15 ]; do
    o="$(run_cmd id)"
    if probe_ok "$o"; then ready=1; break 2; fi
    j=$(( j + 1 ))
    sleep 3
  done
  if [ $(( round % 3 )) -eq 1 ]; then
    log "round $round: not ready ($(printf '%s' "$o" | head -1))"
  fi
  round=$(( round + 1 ))
  sleep 10
done

if [ "$ready" -ne 1 ]; then
  log "watcher exit: helper never answered after ${MIN}m"
  exit 2
fi
log "helper SSH ready: $(printf '%s' "$o" | head -1)"

# The previously installed build predates the ipc1race burst-cap fix
# (0c3fb03, 00:31 vs build 00:28): on a grown table its `min(..., 32768)`
# clamp kept the burst below headroom, so no round crossed capacity and the
# rescan window the race targets never opened.  Install the freshly built
# bundle before running the battery so the campaign tests current sources.
APP_PATH="${SPBY_APP_PATH:-$HOME/Library/Developer/Xcode/DerivedData/SPBYHelper-hicmplwwalufklayjisriiulvuvu/Build/Products/Debug-iphoneos/VTDraw.app}"
# "Installs current sources" is only true if the bundle was actually rebuilt
# after the last edit.  Seen 2026-11-11: the DerivedData bundle was from 03:32
# while JBApp/ShadingProbe.c had been fixed at 04:39, so the battery would have
# exercised the stale verifier and its false positive.  Compare mtimes and scream.
APP_EXE="$APP_PATH/VTDraw.debug.dylib"
[ -f "$APP_EXE" ] || APP_EXE="$APP_PATH/VTDraw"
if [ -f "$APP_EXE" ]; then
  stale="$(find JBApp -type f \( -name '*.swift' -o -name '*.c' -o -name '*.h' \) \
            -newer "$APP_EXE" 2>/dev/null | head -5)"
  if [ -n "$stale" ]; then
    log "WARNING: bundle is STALE vs sources (battery would test old code):"
    printf '%s\n' "$stale" | while IFS= read -r f; do log "  stale-source: $f"; done
  else
    log "bundle is newer than every JBApp source (current)"
  fi
else
  log "WARNING: no app executable at $APP_EXE; stale-check skipped"
fi
log "installing $APP_PATH"
if xcrun devicectl device install app --device "$UDID" "$APP_PATH" >> "$LOG" 2>&1; then
  log "install ok"
else
  log "install FAILED (battery will run against the installed build)"
fi
xcrun devicectl device process launch --device "$UDID" --terminate-existing \
    "$APP" -- -startHelper >> "$LOG" 2>&1
i=0
ready2=0
while [ "$i" -lt 20 ]; do
  o="$(run_cmd id)"
  if probe_ok "$o"; then ready2=1; break; fi
  i=$(( i + 1 ))
  sleep 3
done
log "post-install SSH ready=$ready2"

{
  echo "==== oracle run $(date '+%Y-%m-%d %H:%M:%S') ===="
  echo "--- id ---"
  run_cmd "id"
  echo "--- uname ---"
  run_cmd "uname"
  echo "--- portcount ---"
  run_cmd "portcount"
  # uid0 is instantaneous and is the standing-verdict check, so it runs before
  # any panic-prone race arm — a panic later in the battery must not cost it.
  echo "--- uid0 (stage-C/D, expected errNoKernelPrimitive) ---"
  run_cmd "uid0"
  echo "--- ipc1race 20 4 (CVE-2026-112507 request-table campaign) ---"
  run_cmd "ipc1race 20 4"
  echo "--- iosclirace secs=12 churn=2 storm=4 sel17=24 (CVE-2026-112477 IOSurface UAF) ---"
  run_cmd "iosclirace secs=12 churn=2 storm=4 sel17=24"
  # The sel17 branch's stormers only create/lookup surfaces; they never drive the
  # notify path the teardown finding names as the stale-node consumer
  # (notify-all-walk -> consume-B -> worker 0x9c66018). Run the private notify
  # probe immediately after the churn so any registration node that survived the
  # close is walked while it is still in the shared ctx list. Bounded
  # (rounds<=256, workers<=4), self-contained, public IOSurface API only. A clean
  # result is NOT a negative: nothing proves this reaches the exact stale node.
  echo "--- iosnotify rounds=64 spray=48 workers=2 (drive notify walk over surviving stale nodes) ---"
  run_cmd "iosnotify rounds=64 spray=48 workers=2"
  # New tooling arm: `ave ntl-exact` (`ntlExactSetterReadback`) is the untested
  # standalone command — it is `ave ntl` plus a VTSessionCopyProperty readback
  # of NumberOfTemporalLayers, over the same session-per-rung lifecycle and the
  # same below-threshold values [1,7,13,15] that the safe `ave ntl` ladder
  # already ran on-device without panic. Kept last so the two CVE arms above
  # are recorded first. (`tsync` already has a 2026-11-08 live result;
  # `sbxread` needs a caller-supplied sandbox-extension token, so neither is
  # runnable standalone here.)
  echo "--- iosclirace double (both teardowns pass the late [+0xf0] gate; 112477 marker) ---"
  run_cmd "iosclirace secs=8 churn=2 storm=2 double"
  echo "--- ave ntl-exact (AVE NTL exact bridged-Int setter + CopyProperty readback; no panic-band value) ---"
  run_cmd "ave ntl-exact"
  # New tooling arm: the two CVE-2026-84495 lifetime probes target the only two
  # 24A446 functions that survived the static candidate matrix as `plausible`
  # (H1 `_ipc_port_dnnotify` [0xfffffff00a215e24,0xfffffff00a215f18),
  #  H2 `IOSKMapper::free`   [0xfffffff00aa064c4,0xfffffff00aa065fc)).
  # Their oracle is a *kernel panic*, not a return code: a hit reboots the phone
  # and drops a `.ips` that `lab/classify_84495_crash.py` maps into a candidate
  # range. Run them LAST so the deterministic CVE arms above are already logged
  # if a hit panics the device mid-battery. A clean `survived=yes` is a negative,
  # not proof the bug is absent. Durations bounded well below the code defaults.
  echo "--- dnnotify 20 4 (CVE-2026-84495 H1 ipc_port_dnnotify request-table walk) ---"
  run_cmd "dnnotify 20 4"
  echo "--- iokmap 20 4 (CVE-2026-84495 H2 IOSKMapper::free teardown race) ---"
  run_cmd "iokmap 20 4"
  # The 112611 arm runs the CoreGraphics Type-5 OOB-write chain end to end and is
  # the in-situ test for the fake-page verifier fix (commit 4bf69e1): it must now
  # report bytes_changed=0 unless CG actually wrote the page. It is single-shot
  # and can fault the helper process, so it is LAST — after the panic-prone 84495
  # probes — and a missing result here costs nothing already logged above.
  echo "--- 112611 (CG Type-5 OOB write -> fake-page callback; verifier-FP fix in situ) ---"
  run_cmd "112611"
} >> "$LOG" 2>&1

# Reduce the run to per-arm labels. Only a HIT line may be cited as a primitive;
# a missing arm means the battery was truncated (panic or dead link). Reading the
# log happens before the appended output, so this is safe with the same path.
echo "==== battery verdict $(date '+%Y-%m-%d %H:%M:%S') ====" >> "$LOG"
python3 lab/battery_verdict.py "$LOG" >> "$LOG" 2>&1 || true

log "oracle complete; see $LOG"
exit 0
