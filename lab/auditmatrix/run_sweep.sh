#!/bin/sh
# [INPUT]: needs the AuditMatrix app installed on the target UDID, a booted
#          device, and xcrun devicectl.
# [OUTPUT]: per-class sweep streams under results/app_surface_16e_2026-12-09/sweep,
#           plus a boot/panic ledger. Restarts a class after a device reboot.
# [POS]: driver for lab/auditmatrix. It is deliberately dumb: one class per
#        console launch so a panic costs one class, never the whole matrix.
set -u
UDID=<DEVICE_UDID_16E>
BUNDLE=com.sptm-lab.AuditMatrix
OUT=results/app_surface_16e_2026-12-09/sweep
BUDGET=${BUDGET:-240}
LANES=${LANES:-6}
mkdir -p "$OUT"

CLASSES="AppleCLCD2 AppleKeyStore AppleM2ScalerCSCDriver AppleJPEGDriver IOSurfaceRoot H1xANELoadBalancer AGXAcceleratorG17P IOHIDEventDriver AOPTouchHIDDriver AppleProxHIDEventDriver AppleSPUHIDDriver AppleSPUVD6287 AppleM68Buttons AHSTemperatureReporter AppleARMPMUPowerSensor AppleARMPMUTempSensor AppleEmbeddedNVMeTemperatureSensor"

booted() {
  xcrun devicectl device info details --device "$UDID" 2>/dev/null \
    | grep -q "Boot State: booted"
}

wait_boot() {
  i=0
  while [ "$i" -lt 60 ]; do
    booted && return 0
    sleep 5
    i=$((i + 1))
  done
  return 1
}

for c in $CLASSES; do
  f="$OUT/$c.txt"
  if [ -s "$f" ] && grep -q "PAIR-DONE" "$f"; then
    echo "SKIP-DONE $c" >> "$OUT/ledger.txt"
    continue
  fi
  : > "$f"
  ok=0
  for attempt in 1 2; do
    if ! wait_boot; then
      echo "$(date -u +%FT%TZ) DEVICE-DOWN before $c" >> "$OUT/ledger.txt"
      break
    fi
    echo "$(date -u +%FT%TZ) LAUNCH $c attempt=$attempt budget=$BUDGET lanes=$LANES" \
      >> "$OUT/ledger.txt"
    timeout 400 xcrun devicectl device process launch --device "$UDID" --console \
      --terminate-existing "$BUNDLE" -- class="$c" budget="$BUDGET" lanes="$LANES" \
      >> "$f" 2>&1
    if grep -q "PAIR-DONE" "$f"; then
      ok=1
      break
    fi
    echo "$(date -u +%FT%TZ) RETRY $c attempt=$attempt (no PAIR-DONE)" >> "$OUT/ledger.txt"
    wait_boot
  done
  if [ "$ok" -eq 1 ]; then
    echo "$(date -u +%FT%TZ) DONE $c" >> "$OUT/ledger.txt"
  else
    echo "$(date -u +%FT%TZ) FAILED $c" >> "$OUT/ledger.txt"
  fi
done
echo "$(date -u +%FT%TZ) SWEEP-COMPLETE" >> "$OUT/ledger.txt"
