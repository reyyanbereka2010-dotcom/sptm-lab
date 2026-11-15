# Offline tooling audit — 2026-11-09

Scope: offline analysis tooling under `lab/` (byte parsers, DeviceTree
verifier, string reader, test battery). Host-only; nothing touched a device.

**Excluded on purpose:** device-side code (`sptm_jb.py` stages, `JBApp/`,
`sptm_core.py` campaign driver, `ExploitCore`, the JPEG entitlement patches,
`race`/`bgrace`/`jpeg` shell commands, and the `run_autonomous_*`,
`run_kern_hunt_*`, `chain_run.py`, `core_device_spawn.py` drivers). Those
drive kernel read/write and privilege escalation on a live device, so their
bugs are not fixed or reviewed here.

## Evidence labels
- [O] observed: reproduced by running the tool on a file on disk.
- [I] inferred from reading the code, not reproduced.

## Defects fixed

1. **`lab/sptm_strings.py` — zerofill sections decoded as strings [O]**
   Zerofill sections (`S_ZEROFILL`, `S_GB_ZEROFILL`, `S_THREAD_LOCAL_ZEROFILL`)
   have no file bytes and a file offset of 0. The tool read the Mach-O header
   as a string. Reproduced with a synthetic `__bss` image: the tool crashed with
   `UnicodeDecodeError`. Fix: zerofill sections are reported as
   `zerofill (no file bytes)`.

2. **`lab/sptm_strings.py` — unbounded search and strict decode [O]**
   `buf.index(b"\x00", ...)` raised `ValueError` when no NUL existed before EOF,
   and `.decode()` crashed on non-UTF-8 bytes. Fix: `find` with explicit
   "unterminated" / "past EOF" messages, and `backslashreplace` decoding.

3. **`lab/parse_devicetree.py` — target filter missed the GPU node in some builds [O]**
   `decode_value` turns 4/8/16+-byte values into an int or a list, so
   `str(props["name"])` became `"{'u32': ...}"` for the 4-byte node name `sgx`.
   The name test therefore failed, and the node was caught only when a
   knob-named property matched. Measured: the old logic missed
   `/device-tree/arm-io/sgx` in 27.0.1 and 27.3; in 27.2 it matched through
   `verify-gmmu-tlbis-at-sync`. No DART node changed status. Fix: each node
   carries a raw `__name`, and `is_target` uses it. `props["name"]` keeps its
   decoded shape, which `test_parser_robustness` depends on.
   (An earlier draft of this report called the node `xgs`. That was a misreading
   of the integer value; the raw bytes are `sgx`.)

4. **`lab/dt_verify.py` — cwd dependence [O]; other items were overstated**
   - Used relative `lab/dt/...` paths, so it only worked from the repo root. [O]
     (read from the pre-edit source; fixed by resolving from `__file__`)
   - An 8-byte `reg` decodes to a dict, so `reg0` would print `None`. [I] No
     DART node in these trees has an 8-byte `reg`, so this did not occur here.
     The `reg0()` helper handles the case anyway.
   - Name matching used the same decoded `props["name"]` as item 3. [I] Checked
     against the data: the DART count is 19 under both the old and new logic,
     so no DART node was missed. Names now come from `__name`.

5. **Regenerated DT evidence [O]**
   `lab/dt/{27.0.1,27.2,27.3}/dtree.dtree.json` were regenerated from their
   `dtree.raw` with the fixed parser, so they carry `__name`. Re-verified
   after regeneration: 19 `dart-*` nodes per build; `verify-gmmu-tlbis-at-sync`
   appears only on `sgx` in 27.2 and nowhere in 27.0.1 or 27.3, matching the
   documented claim.
   Note: `lab/dt/27.2/dtree.dtree.json` already showed as modified in git
   before this audit.

## Regression tests added
- `lab/test_sptm_strings.py` (2 tests): builds a synthetic Mach-O with a
  zerofill `__bss` section and checks that it is not decoded as header bytes,
  and that out-of-section addresses are reported. Passes.

## Observed, not fixed (not audited in depth)
- `lab/dart_inventory.py:10` falls back to `compatible` when `name` is a
  non-string. It uses the same decoded-name pattern as item 3, but no effect
  was observed on these trees. [I]
- `lab/dt_debug.py:36` prints `props["name"]` for display only. Cosmetic. [I]

## Verification
- `lab/run_lab.sh` full battery: exit 0 before the fixes and exit 0 after them.
- `python3 -m unittest lab.test_parser_robustness` — 17 tests OK after the fixes.
- `python3 -m unittest lab.test_sptm_strings` — 2 tests OK.

## Corrections made in the 2026-11-09 recheck
This file is the first pass. The running list of fixes and open items is
`TOOLING_FIXES_2026-11-09.txt`. Corrections to this file:
- The GPU node is `sgx`, not `xgs` (item 3). The same wrong name was in
  `reports/DT_knob_state_24A446_vs_24B5099f.md`, and it is fixed there.
- Item 4's name and `reg` impacts are downgraded from observed to inferred, as
  described above.
- The "kext name" tools were not covered by this first pass. The recheck found
  them failing with a section-shape mismatch in `lab/kc/kext_func_diff.py`
  (see the fixes file, F7).
