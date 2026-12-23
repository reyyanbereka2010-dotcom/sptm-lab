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
#   4. byte-parser + string-reader regressions
#      (lab/test_parser_robustness.py, lab/test_sptm_strings.py) —
#      DeviceTree paths, Mach-O segment/section split, IM4P + LZFSE gates,
#      DAPF slice layout, zerofill string reads;
#   5. tooling FP/FN pins (lab/test_tooling_fp_fn.py) — sgx target, dart
#      count, dt_verify cwd, kext short-name resolution, method_table
#      short==full when a local kernelcache is present;
#   6. DAPF filter parity against pinned dart-pmp aggregates
#      (test_dapf_parity.py);
#   7. the synthetic race model (lab/sptm_toctou_sim.py), writing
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

echo "== [1/7] verify hash-pinned inputs (lab/verify_inputs.sh) =="
if [ -f "sptm_27.0.1 (1).bin" ] || [ -f "sptm_27.0.1.bin" ]; then
    ./lab/verify_inputs.sh
else
    echo "[skip] sptm_27.* firmware binaries not present on this branch"
fi

echo "== [2/7] deterministic model tests (lab/test_sptm_toctou_sim.py) =="
python3 -m unittest lab.test_sptm_toctou_sim -v

echo "== [3/7] deterministic parser tests (lab/test_kc_offsets.py) =="
python3 lab/test_kc_offsets.py

echo "== [4/7] byte-parser + string-reader regressions =="
python3 -m unittest lab.test_parser_robustness lab.test_sptm_strings

echo "== [5/7] tooling FP/FN pins (lab/test_tooling_fp_fn.py) =="
python3 -m unittest lab.test_tooling_fp_fn

echo "== [6/7] DAPF filter parity (test_dapf_parity.py) =="
if [ -f "test_dapf_parity.py" ]; then
    python3 test_dapf_parity.py
else
    echo "[skip] test_dapf_parity.py not present on this branch"
fi

echo "== [7/7] synthetic race model -> $OUTPUT =="
python3 lab/sptm_toctou_sim.py \
    --mode both \
    --iterations "$ITERATIONS" \
    --rounds "$ROUNDS" \
    --seed "$SEED" \
    --output "$OUTPUT"

echo "[+] wrote $OUTPUT"
echo "[+] run complete: model-derived (synthetic) results only; no hardware claim"