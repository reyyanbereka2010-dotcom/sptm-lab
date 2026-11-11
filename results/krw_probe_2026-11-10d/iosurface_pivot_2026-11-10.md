# IOSurface pivot — never-tested oracles on-device + gate re-check (2026-11-10d)

Per the audit step: `ipc1race` already exercised the request-table grow/rescan race repeatedly
(§288 `20 4` → 44 grows; §289 `45 6` → 44 grows, both survived), so this pass does **not** repeat
it. It pivots to the other strongest frontier write-shape — IOSurface — and runs the two
**never-tested** IOSurface oracles, then re-checks the kread/kwrite gates.

Null result. Standing verdict unchanged.

## Target

MiPhone over USB; app `com.sptm-lab.SPBYHelper2`, uid `501(mobile)`, `RELEASE_ARM64_T8110`,
27.0.1 / 24A446.

## 1. `ios34` — IOSurfaceRoot selector 34 (kernel-read oracle, never run before)

Selector 34 handler `0xfffffff009c60130` is called with the surface ID as the only scalar and a
3176-byte struct output; the harness counts kernel-range (`>= 0xfffffff000000000`) qwords in the
reply — a kernel-disclosure oracle.

```text
ios34 — IOSurfaceRoot sel 34 [O fn 0xfffffff009c60130]
  official surface ID (IOSurfaceGetID)=16
  prime(sel6 create)=0x00000000
  scalar=0x0000000000000010  kr=0xe00002bf  outSz=3176 scalarOut=0(as u32: 0x00000000)
```

- `prime(sel6 create)=0x0`: the create-selector priming succeeded.
- `kr=0xe00002bf` on the actual call: the handler returned before any ID lookup. The source comment
  records this exact code as the `UC+0xF8` (parent/attached-surface) precondition failure
  (`0xe00002bf` from `0xfffffff009c7017c`). **The kernel-read path is blocked at the handler
  precondition; no output was produced and no kernel pointer was exposed.**

## 2. `surfoext` — external-memory IOSurface backing (never run before)

Tests whether an IOSurface created with `kIOSurfaceMemoryRegion` = an anon-mmap VA keeps the pages
non-wired (the §4B "external backing + scaler shadow cache" formation premise).

```text
probe -surfoext: mmapSentinel=0xbeefcafe surfSentinel=0x00000000 madv_rc=0
  mmapReadBack=0xbeefcafe surfReadBack=0x00000000 wiring=WIRED(madvise-noop) mmapSz=65536
```

- `surfSentinel=0x00000000` ≠ our `0xbeefcafe` sentinel, and `surfReadBack=0x0`: the surface's
  base address is **not** our external region — `kIOSurfaceMemoryRegion` did not map the supplied
  anon pages into the surface.
- `madv_rc=0` with `mmapReadBack` still the sentinel (`wiring=WIRED(madvise-noop)`): the pages
  remained resident, i.e. `MADV_FREE_REUSABLE` did not free them.

**The external-memory backing path does not engage on this build**, so the §4B external-backing
formation route is not available through `kIOSurfaceMemoryRegion`. (Consistent with the earlier
§4B `bytesNoCopy` result, which was closed for a different reason — the freed frame was never
recycled.)

## 3. Why 112477 itself was not re-run

The 112477 device phase is already complete and concluded DoS-only
(`results/device_test_112477_2026-11-10.md`): `iosnotify` 256-round spray with stale-client
`set-success=256`/`remove-success=256`, `ioscall 17 pin async` `kr=0x0`, and `iosclirace` 2.41 M
sel-17 inserts / 135 k churn cycles — all `survived: no panic`, 0 panic `.ips`. Re-running it would
add no new information. The two oracles above are the *unrun* IOSurface coverage, and both are
null.

## 4. Gate re-check (post-IOSurface tests)

| gate | result |
|---|---|
| `id` | `uid=501(mobile)` |
| `krwprep status` | target proof **CLOSED**, kread **NONE**, kwrite **NONE** |
| `krwprep leak 3` | 3 samples, `kernel-shaped-qwords=4`, **`stable-same-offset=0`** → kread gate **CLOSED** |
| SPTM `kread_probe.py` :5350 | handoff gate **`0xe0000002`** (not a kernel stub) |

`idevicecrashreport -k` has no `panic*`/`socd*`; process alive. (The decmpfs leak offsets shuffled
again between runs — `+0x2898`, `+0x28c8`, `+0x40d8` — which is exactly why
`stable-same-offset=0`: the "kernel-shaped qwords" are noise, not a stable read.)

## Verdict

No kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout. The two never-tested
IOSurface oracles are null: selector 34 is blocked at its handler precondition (no disclosure), and
the `kIOSurfaceMemoryRegion` external backing does not engage (no §4B formation route). Combined
with the already-concluded 112477 DoS-only device phase and the repeated `ipc1race` survivals, the
two strongest frontier write-shapes remain **reachable but not usable** — each still needs a
separate corruption / lifetime primitive that no reachable path provides.
