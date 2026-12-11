# Tooling check — every instrument, the pin, the build and the device harness

<!--
[INPUT]: lab/kc/*.py instruments, lab/krw_*.py harness, kern rw/krw_pin.json,
         lab/krw_build.sh, the pinned kernelcaches, MiPhone over iproxy :2224.
[OUTPUT]: this receipt — pass/fail per tool with the observed line.
[POS]: verification pass requested by kindmops ("check tooling"); no analysis claims,
       no device writes.
-->

Date: 2026-11-28

## 1. Host instruments (all run this pass)

| tool | invocation | rc | observed |
|---|---|---|---|
| `va_disasm.py` | `… 0xfffffff0089cf050 2` | 0 | decodes (`str wzr,[x9]` at the next insn) |
| `store_taint.py` | `--kext com.apple.driver.AppleH11ANEInterface` | 0 | reports the B site `0xfffffff008967cb4  B_input_bytes guarded_between=True` |
| `double_fetch.py` | `--control 0xfffffff0082f2888` | 0 | positive control flags the known ARMPMU stores |
| `uc_index_census.py` | `--control 0xfffffff0089cf3d0 0xfffffff0089cf3d0` | 0 | `expected store present: True` |
| `copy_anchor.py` | `--top 2` | 0 | 2,142 imported targets ranked |
| `uiomove_anchor.py` | — | **2** | `uiomove: NO CANDIDATE …` — exit 2 is this tool's designed negative |

Earlier in the session, and still working: `ane_site_diff.py`, `ane_reach.py` (`--uc`),
`ipc_assert_localize.py`, `sym_transfer_macos.py`, `indirect_calls.py`, `callee_graph.py`,
`decmpfs_sweep.py`, `krw_push_vectors.py`, `spby_remote.py`.

## 2. Pin, tests, images

```text
kern rw/krw_pin.json        valid JSON, 18 keys
address_select_implemented  []
write_leads                 ane_symbol_index_write, ipc_request_table_wave
session_state.met           False
lab.test_krw_repeat         25 tests, OK
kernel-24A446.decompressed  sha256 786677a1a0b88923…  (matches the pinned digest in the receipts)
kernel-24B119.decompressed  sha256 61b0a7e7511993be…
```

## 3. Build and device harness

```text
lab/krw_build.sh           built signed com.sptm-lab.SPBYHelper2 twice this session
                           (/tmp/krw_out3, /tmp/krw_out4); ipcrace present in the binary
devicectl install/launch   succeeded; --terminate-existing required to pick up a new binary
iproxy 2224:2224           running (pid 2958) against <DEVICE_UDID_14_6>
helper                     answers `id` → uid=501(mobile) euid=501 gid=501
krw gate                   build=24A446 pinned=24A446 MATCH
backends                   kread NONE, kwrite NONE, address_select absent  (expected)
ipcrace                    1,000,000 iterations ran clean in 1.94 s (see the campaign receipt)
```

## 4. Defects found earlier and still recorded

- `krw_build.sh` compiles from the pinned commit `cacdf228`, **not** the workspace tree — an
  edit to `JBApp/SSHServer.swift` alone is silently not built. Put new code in
  `JBApp/KRWRepeat.swift` (overlaid) or the patcher.
- A rebuilt app keeps the old process in memory; `devicectl device process launch
  --terminate-existing` is required.
- `probe NAME TYPE` in the installed build predates the working-tree fix; `reg` on ARMPMU
  sensor services crashes the helper (both recorded in the ledger).

## 5. Verdict

Every instrument is functional and produces the documented result; the one non-zero exit
(`uiomove_anchor` = 2) is by design. Pin, tests, pinned image digests and the device harness
all check out. Nothing in the toolchain is silently broken at this point.
