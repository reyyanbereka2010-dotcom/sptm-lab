<!--
[INPUT]: device-run traces and panic reports from the bounded reclaimer-ring build on MiPhone.
[OUTPUT]: records clean-negative results for same-type and filtered off-type replacement attempts.
[POS]: continuation report for the IOSurface UAF-to-kernel-R/W investigation; it does not claim a
       kernel read, kernel write, or arbitrary address primitive.
-->

# IOSurface bounded reclaimer-ring matrix — iOS 27.0.1 / 24A446

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), A15  
OS: iOS 27.0.1, build 24A446  
OS operation: no flash, restore, update, or firmware change

## Change under test

The prior `--hold` mode accumulated every reclaimer client until the IOSurface
client table or the harness cap. A no-panic run under that mode was therefore
inconclusive.

The source-of-record build was extended with `--reclaim-ring N`.

- At the start of each staged round, the prior held set is closed.
- The victim is then opened and closed in the normal in-flight UAF schedule.
- A fresh reclaimer set is opened immediately after the victim close.
- The fresh set remains live through the controlled walk.
- The active set is bounded by the per-round `--reclaim` value.

This keeps the reclaimer population bounded without removing the live-object
condition needed to test same-zone replacement.

Source SHA-256: `df712d917045d5f4bbc6410e590d8c3a215ae4342686dfc57a994de57324dad3`  
Installed app: `com.example.iosurface-reclaim.miphone`  
Installed CDHash: `a0ba968b3267310dc6dc9180c173e22c7d13aa1c`

## Results

### 1. Same-type ring, eight reclaimers, no contention

Runner tag: `ring8_ios_2026-11-22`  
Command:

```text
--mode staged --dur 4 --staged-pregap 0 --staged-gap 0.02
--staged-inflight 1 --broadcast 1 --reclaim-ring 8
--reclaim-kind ios --exit-after 40
```

Observed:

- 21 reclaimer fills.
- 20 prior-set drains before the panic.
- Every fill returned `got=8, pool=8`.
- The controlled walk returned `st=4` before the oracle panic.
- Panic: `panic-full-2026-11-22-225752.0002.ips`.
- Oracle: `x0=0`, `far=0x8`, `esr=0x96000005`.
- Backtrace remains in IOSurface → IOGPUFamily → AGXG14P.

Verdict: **CLEAN NEGATIVE for bounded same-type replacement producing a
non-null lock pointer.** The underlying UAF/DoS oracle still fires. This run
does not demonstrate kread, kwrite, or a kernel-space pointer.

Evidence: [ring8 console](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_ios_2026-11-22/console.log>), [ring8 panic](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_ios_2026-11-22/panic-full-2026-11-22-225752.0002.ips>)

### 2. Same-type ring with sixteen contention threads

Runner tag: `ring8_hammer16_2026-11-22`  
Command:

```text
--mode staged --dur 4 --staged-pregap 0 --staged-gap 0.02
--staged-inflight 1 --broadcast 1 --reclaim-ring 8
--reclaim-kind ios --hammer 16 --hammer-win 8 --exit-after 40
```

Observed:

- Six reclaimer fills and six bounded ring drains before the oracle panic.
- Every completed fill returned `got=8, pool=8`.
- Panic: `panic-full-2026-11-22-225946.0002.ips`.
- Oracle: `x0=0`, `far=0x8`, `esr=0x96000005`.
- No persistent lock-word write signal appeared.

Verdict: **CLEAN NEGATIVE for the bounded same-type contention schedule.**
The hammer did not convert the null dereference into a non-null pointer or a
write-shaped fault.

Evidence: [hammer console](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_hammer16_2026-11-22/console.log>), [hammer panic](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_hammer16_2026-11-22/panic-full-2026-11-22-225946.0002.ips>)

### 3. Filtered off-type ring with sixteen contention threads

Runner tag: `ring8_cand_m2_hammer16_2026-11-22`  
Command:

```text
--mode staged --dur 4 --staged-pregap 0 --staged-gap 0.02
--staged-inflight 1 --broadcast 1 --reclaim-ring 8
--reclaim-kind cand --reclaim-class M2Scaler
--hammer 16 --hammer-win 8 --exit-after 40
```

Observed:

- 52 reclaimer fills and 51 bounded ring drains before the oracle panic.
- Each fill returned `got=1, pool=1` and identified
  `AppleM2ScalerCSCDriver`; the filtered class exposes one openable candidate,
  not eight.
- Panic: `panic-full-2026-11-22-230150.0002.ips`.
- Oracle: `x0=0`, `far=0x8`, `esr=0x96000005`.

Verdict: **CLEAN NEGATIVE for the filtered off-type candidate schedule.** The
candidate path did not produce a non-null pointer, a kernel VA, or a write
oracle.

Evidence: [candidate console](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_cand_m2_hammer16_2026-11-22/console.log>), [candidate panic](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ring8_cand_m2_hammer16_2026-11-22/panic-full-2026-11-22-230150.0002.ips>)

## State of the kernel-R/W question

These runs strengthen the negative result for the bounded replacement and
contention shapes. They do not close the historical nonzero branch. Earlier
campaigns observed nonzero `x0` values, but those values were user-space
addresses and never became kernel VAs, arbitrary address selection, a stable
read, or a persistent write.

Current standing:

- UAF/DoS at the IOSurface/IOGPU/AGX oracle: **confirmed**.
- Same-type bounded ring replacement: **clean negative**.
- Same-type bounded ring plus contention: **clean negative**.
- Filtered `AppleM2ScalerCSCDriver` off-type ring plus contention: **clean
  negative**.
- Arbitrary kread: **not demonstrated**.
- Arbitrary kwrite: **not demonstrated**.
- UID transition or kernel write sink: **not demonstrated**.
- Historical nonzero user-pointer/page-reuse branch: **OPEN for later
  investigation**, not a positive R/W result.
