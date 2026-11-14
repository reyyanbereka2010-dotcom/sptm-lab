# Existing crash-log correlation with the 24A446→24B119 delta

Inputs: `lab/tmp_work/candidate_triage.json`, `lab/kc/kernel-24A446.decompressed`, and all `results/**/*.ips` panic artifacts.

The scan found **9 panic artifacts** representing **3 unique signatures** after deduplication.

| Static PC | Owner | Changed-row match | Signature | Artifacts |
|---|---|---:|---|---|
| `0xfffffff00a24a014` | `com.apple.kernel` | none | panic: Kernel data abort. | `results/panic_pulls_2026-11-07/panic-full-2026-11-07-185735.ips`<br>`results/panic_pulls_2026-11-07/panic-base+socd-2026-11-07-185735.000.ips` |
| `0xfffffff0083c7d48` | `com.apple.driver.AppleAVE2` | none | panic: Kernel data abort. | `results/crash_pulls_2026-11-01/.panic-full-2026-11-01-134230.0002.ips`<br>`results/crash_pulls_2026-11-01/Retired/panic-base+socd-2026-11-01-134230.000.ips`<br>`results/crash_pulls_2026-11-01/Retired/panic-full-2026-11-01-134332.0002.ips` |
| `not present` | `unknown` | none | panic: btn_rst | `results/krw_probe_2026-11-11a/crash/forceReset-full-2026-11-11-081011.0002.ips`<br>`results/krw_probe_2026-11-11a/crash/forceReset-full-2026-11-11-085010.0002.ips`<br>`results/krw_probe_2026-11-11a/crash_site2/forceReset-full-2026-11-11-081011.0002.ips`<br>`results/krw_probe_2026-11-11a/crash_site2/forceReset-full-2026-11-11-085010.0002.ips` |

## Interpretation

- The 2026-11-07 IOSurface signature resolves to `lck_mtx_lock` at `0xfffffff00a24a014`, with the IOSurface stale-client notify path in the backtrace. It matches the previously documented CVE-2026-112477 DoS/UAF and does not match a changed core-kernel row.
- The 2026-11-01 AppleAVE2 signature resolves to static PC `0xfffffff0083c7d48`, a kext-local fixed/small-object store. It is not one of the 426 core-kernel rows; existing AVE analysis classifies it as a codec/DoS failure, not an arbitrary destination.
- The `btn_rst` artifacts are explicit button-reset panics in AppleM68Buttons, not evidence for a changed security function.
- No existing panic artifact supplies evidence of a kernel read primitive, kernel write primitive, credential mutation, or uid transition.
