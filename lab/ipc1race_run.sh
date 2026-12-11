#!/usr/bin/env bash
# ipc1race_run.sh — install the pinned-churn ipc1race build on the 16e and run
# the K-IPC1 oracle, capturing device output.
#
#   bash lab/ipc1race_run.sh [APP] [SECONDS] [THREADS]
#
# Requires the phone reachable two ways, one of which is enough:
#   * devicectl path: connected + unlocked  -> install + launch
#   * helper path:    helper already live    -> run over SSH (skip install)
# The oracle is a PANIC, not a userspace return code. If the phone reboots,
# the run "hit": pull the panic from the device console and the helper app is
# gone (no in-process state left).
set -uo pipefail

UDID="${UDID:-<DEVICE_UDID_16E>}"
BUNDLE="${BUNDLE:-com.sptm-lab.SPBYHelper2}"
APP="${1:-/tmp/ipc1race_build_out/dd/Build/Products/Release-iphoneos/VTDraw.app}"
SECS="${2:-60}"
TH="${3:-6}"
HOST="${HOST:-127.0.0.1}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$ROOT/results/ipc1race_16e_pinned_${STAMP}.txt"

echo "== device state"
xcrun devicectl list devices 2>/dev/null | grep -i "$UDID" || true

echo "== install (skipped if devicectl unavailable; helper path still works)"
if xcrun devicectl device install app --device "$UDID" "$APP"; then
  echo "== launch"
  xcrun devicectl device process launch --device "$UDID" "$BUNDLE" || true
  sleep 4
fi

echo "== wait for helper SSH (:2224)"
~/pwnenv/bin/python "$ROOT/lab/spby_remote.py" wait --timeout 6 || {
  echo "helper not reachable; connect+unlock the 16e and rerun"; exit 2; }

echo "== portcount (pre-run table state)"
~/pwnenv/bin/python "$ROOT/lab/spby_remote.py" --host "$HOST" run "portcount" | tee "$OUT"

echo "== ipc1race $SECS $TH  (K-IPC1 pinned oracle)"
~/pwnenv/bin/python "$ROOT/lab/spby_remote.py" --host "$HOST" run "ipc1race $SECS $TH" | tee -a "$OUT"

echo "== if no output above and the phone rebooted: PANIC HIT. Pull the ips."
echo "== output saved: $OUT"
