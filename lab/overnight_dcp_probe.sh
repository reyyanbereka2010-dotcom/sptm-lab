#!/bin/bash
# Overnight DCP IOKit probe harness
# Tests AppleCLCD2 selectors 96-111 to pinpoint the panic trigger,
# then runs wider shape exploration on adjacent selectors.
# Safe: strsweep_va mode only (no zero-struct which panics).
#
# Usage:
#   SPBY_SKIP_INSTALL=1 ./lab/overnight_dcp_probe.sh [UDID]
#
# Output: results/overnight_dcp_probe_TIMESTAMP.log

set -uo pipefail

UDID="${1:-<DEVICE_UDID_14_6>}"
TIMESTAMP=$(date +%Y-%m-%d_%H%M%S)
LOG="results/overnight_dcp_probe_${TIMESTAMP}.log"
SSH_PORT=2224
SSH_HOST=127.0.0.1
SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10"
IPROXY_PID=""

mkdir -p results

log() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }
die() { log "FATAL: $*"; exit 1; }

cleanup() {
    [[ -n "$IPROXY_PID" ]] && kill "$IPROXY_PID" 2>/dev/null || true
}
trap cleanup EXIT

# ── Helpers ──────────────────────────────────────────────────────────────────

start_iproxy() {
    log "Starting iproxy $SSH_PORT:$SSH_PORT -u $UDID"
    kill "$IPROXY_PID" 2>/dev/null || true
    iproxy "$SSH_PORT" "$SSH_PORT" -u "$UDID" &
    IPROXY_PID=$!
    sleep 2
}

wait_for_ssh() {
    local retries=30
    while ! ssh $SSH_OPTS -p "$SSH_PORT" "user@$SSH_HOST" "echo ok" &>/dev/null; do
        retries=$((retries-1))
        [[ $retries -le 0 ]] && return 1
        sleep 2
    done
    return 0
}

run_cmd() {
    local cmd="$1"
    ssh $SSH_OPTS -p "$SSH_PORT" "user@$SSH_HOST" "$cmd" 2>&1
}

# ── Phase 0: install if needed ────────────────────────────────────────────────

if [[ "${SPBY_SKIP_INSTALL:-}" != "1" ]]; then
    log "Installing SPBY Helper..."
    ./lab/install_spby.sh 2>&1 | tee -a "$LOG" || die "install failed"
    sleep 3
fi

# ── Phase 1: start iproxy, verify SSH ─────────────────────────────────────────

start_iproxy
wait_for_ssh || die "SSH unreachable after iproxy start"
log "SSH connected"

# Launch helper (in case it's not running)
xcrun devicectl device process launch --device "$UDID" \
    com.sptm-lab.SPBYHelper2 -- -startHelper 2>&1 | tail -1 | tee -a "$LOG" || true
sleep 3
wait_for_ssh || die "SSH lost after launch"

# ── Phase 2: Bisect selector 96–111 to find panic trigger ────────────────────
# Strategy: test sub-ranges using strsweep_va (no zero struct = no panic)
# to find error codes, then carefully approach with standard strsweep
# to confirm which selector causes the panic. We stay in strsweep_va only
# to avoid crashing the overnight session.

log "=== Phase 2: strsweep_va sel 96–127 (full safe sweep) ==="
for START in 96 112; do
    END=$((START + 15))
    log "--- strsweep_va sel $START..$END ---"
    result=$(run_cmd "clcd2 strsweep_va $END min=$START" 2>&1) || true
    echo "$result" | tee -a "$LOG"
    echo "---" | tee -a "$LOG"

    # Check if device is still alive
    if ! wait_for_ssh; then
        log "Device unreachable after sel $START-$END sweep — possible panic"
        log "Waiting 60s for reboot..."
        sleep 60
        # Clear known_hosts and reconnect
        ssh-keygen -R "[$SSH_HOST]:$SSH_PORT" 2>/dev/null || true
        start_iproxy
        wait_for_ssh || die "Device did not come back after panic"
        # Re-launch app
        xcrun devicectl device process launch --device "$UDID" \
            com.sptm-lab.SPBYHelper2 -- -startHelper 2>&1 | tail -1 | tee -a "$LOG" || true
        sleep 5
        wait_for_ssh || die "SSH unreachable after relaunch"
    fi
done

# ── Phase 3: Run detailed strsweep_va on the full 0–127 range ────────────────
# Record ALL non-zero error codes per selector for static analysis

log "=== Phase 3: Full 0-127 strsweep_va for error-code inventory ==="
result=$(run_cmd "clcd2 strsweep_va 127" 2>&1) || true
echo "$result" | tee -a "$LOG"
echo "Full sweep done at $(date)" | tee -a "$LOG"

if ! wait_for_ssh; then
    log "Device lost after full sweep (unexpected panic!)"
    sleep 60
    ssh-keygen -R "[$SSH_HOST]:$SSH_PORT" 2>/dev/null || true
    start_iproxy
    wait_for_ssh || die "Device did not come back"
fi

# ── Phase 4: Bring-up sequence repeat with extended output capture ────────────

log "=== Phase 4: Bring-up sequence ==="
result=$(run_cmd "clcd2 bringup" 2>&1) || true
echo "$result" | tee -a "$LOG"

# ── Phase 5: Extended probe on sel 15, 20 post bring-up ──────────────────────

log "=== Phase 5: Extended sel 15/20 probe ==="
for SEL in 15 20 23 26 28 29 30 31 32 33; do
    log "--- sel $SEL ---"
    result=$(run_cmd "clcd2 strsweep_va $SEL min=$SEL" 2>&1) || true
    echo "$result" | tee -a "$LOG"
done

# ── Phase 6: Race baseline (VideoToolbox, classic mode, 36 trials) ───────────

log "=== Phase 6: Race baseline (12 iters × 3 rounds, classic) ==="
result=$(run_cmd "race 12 3 classic" 2>&1) || true
echo "$result" | tee -a "$LOG"

log "=== Overnight probe complete: $LOG ==="
