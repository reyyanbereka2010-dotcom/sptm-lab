#!/bin/sh
# One-command local model + verification run (README section 5).
#
# This script reads bytes only.  It never executes a firmware input,
# never patches an image, and never communicates with a device.
#
# Steps, in order (set -e: any failure aborts):
#   1. hash + file-type verification (lab/verify_inputs.sh);
#   2. deterministic model tests (lab/test_sptm_toctou_sim.py);
#   3. deterministic kernelcache-parser tests (lab/test_kc_offsets.py);
#   4. byte-parser regression tests (lab/test_parser_robustness.py) —
#      DeviceTree paths, Mach-O segment/section split, IM4P + LZFSE gates,
#      DAPF slice layout;
#   5. the synthetic race model (lab/sptm_toctou_sim.py), writing
#      results/sptm-toctou-results.json (default parameters) or
#      results/sptm-toctou-results.bounded.json (any override).
#
# The model results are synthetic detector signatures (e.g.
# SPTM_PROTECTED_CANARY_d34db33f), NOT observed Apple panic strings,
# and must never be reported as a hardware hit rate.
#
# Bounded smoke run without editing this file (example):
#   SPTM_SIM_ITERATIONS=2000 SPTM_SIM_ROUNDS=5 ./lab/run_lab.sh
set -eu

cd "$(dirname "$0")/.."

ITERATIONS="${SPTM_SIM_ITERATIONS:-20000}"
ROUNDS="${SPTM_SIM_ROUNDS:-20}"
SEED="${SPTM_SIM_SEED:-0x20261022}"

# A bounded run must not overwrite the canonical 20000/20/0x20261022 report.
if [ "$ITERATIONS" = "20000" ] && [ "$ROUNDS" = "20" ] && [ "$SEED" = "0x20261022" ]; then
    OUTPUT="results/sptm-toctou-results.json"
else
    OUTPUT="results/sptm-toctou-results.bounded.json"
fi

echo "== [1/5] verify hash-pinned inputs (lab/verify_inputs.sh) =="
./lab/verify_inputs.sh

echo "== [2/5] deterministic model tests (lab/test_sptm_toctou_sim.py) =="
python3 -m unittest lab.test_sptm_toctou_sim -v

echo "== [3/5] deterministic parser tests (lab/test_kc_offsets.py) =="
python3 lab/test_kc_offsets.py

echo "== [4/5] byte-parser regression tests (lab/test_parser_robustness.py) =="
python3 -m unittest lab.test_parser_robustness

echo "== [5/5] synthetic race model -> $OUTPUT =="
python3 lab/sptm_toctou_sim.py \
    --mode both \
    --iterations "$ITERATIONS" \
    --rounds "$ROUNDS" \
    --seed "$SEED" \
    --output "$OUTPUT"

echo "[+] wrote $OUTPUT"
echo "[+] run complete: model-derived (synthetic) results only; no hardware claim"