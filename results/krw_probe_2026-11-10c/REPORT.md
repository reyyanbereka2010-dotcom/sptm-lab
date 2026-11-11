# IPC request-table index-producer — scanner audit + `ipc1race` device run (2026-11-10c)

Focused pass on the one lead the frontier named strongest and whose *index producer* is still
unpinned: the `ipc_port` request-table family (CVE-2026-112507). Two parts — an audit of the
static index-consumer scanner for false negatives, and a bounded on-device producer race. Null
result; standing verdict unchanged.

## Target

MiPhone over USB (`iproxy 2224 2224` → `127.0.0.1:2224`; `iproxy 5350 5350` → SPTM agent). App
`com.sptm-lab.SPBYHelper2`, uid `501(mobile)`, kernel `… RELEASE_ARM64_T8110`, 27.0.1 / 24A446.

## 1. Static scanner audit — real false negative

**Tool:** `lab/kc/ipc_port_request_table_scan.py` → `ipc_index_scanner_stdout.txt`,
detail in `ipc_index_scanner_fn_audit.md`.

The scanner scores each core-kernel function with `movk #0xb9dc` (+2), `ubfiz #4,#0x20` (+1), and
a "Site-2" `csel`→`ldr/str x12` predicate (+4); candidates are `score >= 3`. Measured against the
four known sibling sites:

| site | VA | score | candidate |
|---|---|---|---|
| Site-2 free `..._cancel` | `0xfffffff00a215050` | 7 | yes |
| Site-4 alloc `..._alloc` | `0xfffffff00a21475c` | 6 | yes |
| Site-2b | `0xfffffff00a21482c` | 6 | yes |
| **Site-3 send/arm `..._sparm`** | `0xfffffff00a214eac` | **2** | **no — missed** |

Site-3 is the site STATUS §143 calls the *strongest* write-shape (unconditional OOB read +
conditional OOB bit-set write):

```text
0xfffffff00a214f04  add  x8, x8, w2, uxtw #4   ; stride-16 index, via add+uxtw
0xfffffff00a214f08  ldr  x9, [x8]               ; OOB read
0xfffffff00a214f14  str  x9, [x8]               ; OOB write
```

It has no `ubfiz`. Both the stride predicate (`ubfiz …, #4, #0x20`) and the Site-2 predicate
(first line `if "ubfiz" not in text … return False`) are hard-coded to the `ubfiz` encoding, so
the `add Xd, Xn, Wm, uxtw #4` scale is invisible. Only `movk #0xb9dc` fires (2 < 3) → Site-3 is
never emitted; `grep 0xa214eac` on the tool's own stdout returns 0.

**Impact.** The scanner cannot be used to *exclude* an attacker-indexed `base + idx*16` consumer
of the `add+uxtw` form. Any "no other candidates" conclusion from this tool is unsound for that
encoding class. (Host-side tool defect only; not itself a primitive.)

## 2. `ipc1race` device oracle

`ipc1race` runs four worker classes and treats a kernel abort as the only hit:
(1) entry-table grow ratchet, (2) notify register/cancel churn, (3) **SEND_POSSIBLE arm +
`MACH_SEND_NOTIFY` send → `ipc_port_request_sparm` (Site 3)**, (4) alloc/destroy churn.

### First run — the rescan window was silently skipped

`ipc1race 20 4` on the long-lived process: `table_size=34133 in_use=453 headroom=33680`, and
**`entry-table grows completed=0`**. The harness caps the burst at `min(available+32, 32768)`;
with headroom 33680 the capped burst (32768) can never cross capacity, so `ipc_entry_grow_table`
— the rescan race that is the point of the oracle — never ran. This is an oracle limitation, not
a negative result: the notify/sparm/alloc workload fired (2.17 M notify calls, 17,841 sparm arms,
4.11 M allocs) but without the grow window.

### Relaunch → real grow window → clean survival

`devicectl device process launch --terminate-existing com.sptm-lab.SPBYHelper2` reset the
per-process table to `table_size=170` (`portcount_after_relaunch.txt`). Re-run `ipc1race 20 4`:

```text
table_size=256 in_use=228 headroom=28 → start burst=156 (ratcheted per round)
entry-table grows completed=44 rounds=413 final_size=34133
alloc: ok=3934192 fail=0
notify: register_ok=1882892 cancel_ok=1879031
sparm: arm_rounds=17832 {0x10000004:17832}
kern_return histogram (1901152 notify calls): kr=0 1900724, kr=0xf 428
survived=yes  (no kernel abort observed this run)
```

**44 `ipc_entry_grow_table` rescan windows** were crossed concurrently with 1.88 M notify
register/cancel pairs and 17,832 Site-3 sparm arms, and the process survived with no kernel
abort (oracle band `0xfffffff00a214000`–`0xfffffff00a216000`). No panic `.ips`
(`idevicecrashreport -k` empty of `panic*`/`socd*`).

## 3. Gate re-check (post-relaunch)

| gate | result |
|---|---|
| `id` | `uid=501(mobile)` |
| `uid0` | `setuid(0)` EPERM (errno 1) |
| `krwprep status` | target proof **CLOSED**, kread **NONE**, kwrite **NONE** |
| `krwprep leak 3` | 3 samples, `stable-same-offset=0` → kread gate **CLOSED** |
| SPTM `kread_probe.py` :5350 | handoff gate **`0xe0000002`** (not a kernel stub) |

## Verdict

No kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout. The static index
scanner has a real false negative on the `add+uxtw #4` index form (Site-3), which means the
"index producer unpinned" question is *not* settled by that tool — but the on-device producer
race that does reach Site-3, run with a genuine 44-window grow rescan, survived cleanly. The
request-table family remains reachable-but-not-usable.
