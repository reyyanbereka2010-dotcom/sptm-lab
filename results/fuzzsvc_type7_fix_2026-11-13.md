# `fuzzsvc` open-type false-negative fix and live validation — 2026-11-13

Target: iPhone14,6 / A15 / iOS 27.0.1 build `24A446`, sandboxed helper.

## Tooling correction [O]

`/path/to/sptm-resources/JBApp/SSHServer.swift` previously stopped
the `cmdFuzzSvc` `IOServiceOpen` loop at type 3. The loop now tries
`UInt32 in 0...7`, and the failure receipt says `t0..t7`. This removes a
concrete reachability false negative for user clients available only through
the higher numeric open types; it does not create a kernel read or write.

Regression coverage was added to
`/path/to/sptm-resources/test_fuzzscan_tooling.py`. The existing KRW
boundary fixture was also updated to mark its test provider as already
independently verified; the production gate remains fail-closed for an
unverified provider.

## Host validation [O]

- `python3 -m unittest -q test_kernel_rw_boundary.py lab/test_krw_validate.py test_fuzzscan_tooling.py`: **32/32 pass**.
- `/path/to/sptm-lab/venv/bin/python -m unittest -q test_scanner_tooling.py`: **153/153 pass**. System Python was not used for this suite because it lacks the required `capstone` and `numpy` modules.
- Xcode build of the modified helper, signed for the target device, using derived data `build/fuzzsvc_type7`: **BUILD SUCCEEDED**.

## Device receipts [O]

The fresh bundle was installed and launched on `MiPhone` (`<UDID>`).

`svcscan` walked 1,081 nodes and found 20 openable classes. It reported
type-4–7 reachability for `AppleCLCD2`, `AppleJPEGDriver`, `AppleKeyStore`, and
`AppleM2ScalerCSCDriver`, and type 4 for `H1xANELoadBalancer`.

The corrected helper completed:

- Default `fuzzsvc coverage`: 3,840 calls, expected 3,840, `untested=none`.
- Targeted `fuzzsvc scan` over `AppleCLCD2`, `AppleJPEGDriver`,
  `AppleKeyStore`, `AppleM2ScalerCSCDriver`, and `H1xANELoadBalancer`: 4,800
  calls; `output-pointer candidates=0`; receipt remains explicitly
  `candidate-only; no dereference, address validation, or write`.
- Decmpfs repeat leak check: 3 samples, 8 kernel-shaped qwords,
  `stable-same-offset=0`; verdict unstable/absent and kread gate closed.
- IPC request-table stress: 20,000 requested operations, 21,488 calls,
  21,487 `KERN_SUCCESS`, one `KERN_INVALID_NAME`, survived; its own verdict
  says survival/status is not kread/kwrite.
- SPTM/DART `noCopyDrain`: all three delay bands reported `0/8` hits,
  `pte_structured=0`, and no faults.
- SPTM/DART `pressureios` and `maphold`: each delay band reported `0/6`
  hits, `pte_structured=0`, and no faults.
- Independent pre/post and final identity checks remained
  `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.

Raw receipts are retained in
`/path/to/sptm-resources/results/`:

- `fuzzsvc_type7_default_20261113_0028.log`
- `fuzzsvc_type7_targeted_20261113_0028.log`
- `krwprep_leak_20261113_0030.log`
- `krwprep_race_ipc_20261113_0030.log`
- `race_noCopyDrain_20261113_0032.log`
- `race_pressureios_20261113_0035.log`
- `race_maphold_20261113_0035.log`
- `final_id_20261113_0038.log`
- `final_krwprep_status_20261113_0038.log`

The independent validator was run against the live SPTM port with the
24A446-specific offsets. It returned:

```json
{
  "verdict": "NO_BACKEND",
  "checks": [
    {"name": "self_info", "ok": true, "detail": "pid=1112 uid=501"},
    {"name": "kernproc", "ok": false,
     "detail": "peer reports no kernel primitive"}
  ]
}
```

Exit status was 3 (`EXIT_NO_BACKEND`). No kwrite validation was attempted.

## Static frontier and verdict [O/I]

The corrected 426-row A446→B119 final triage still has only two plausible
rows: `IOSKMapper::free` and `_ipc_port_dnnotify`. Their existing binary and
device reviews do not establish an attacker-controlled kernel destination and
value pair. The newly corrected fuzzer adds reachable selector coverage but
produced no pointer candidate and no KRW evidence.

**Standing verdict:**

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
uid 0: not observed
jailbreak: not observed
```
