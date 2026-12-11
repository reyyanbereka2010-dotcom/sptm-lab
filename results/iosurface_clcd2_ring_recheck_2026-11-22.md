/**
 * [INPUT]: uses the 24A446 AppleCLCD2 staged-run NDJSON, panic artifact, and the v19 IOSurface
 *          reclaim harness source hash.
 * [OUTPUT]: records the AppleCLCD2-specific replacement result and its kernel R/W implication.
 * [POS]: device-result note for the filtered AppleCLCD2 reclaim lead; it does not claim that a
 *        null oracle is an arbitrary read or write.
 */

# AppleCLCD2 staged reclaim recheck — clean negative

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), iPhone14,6  
OS: iOS 27.0.1, build 24A446  
Source: `main.reclaim.v16.m`, SHA-256 `ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`  
App: `com.example.iosurface-reclaim.miphone`  
Flash/restore/update: none

## Question

Test the previously unlisted `AppleCLCD2` class as a filtered reclaimer for the known IOSurface
client UAF. The test asks whether an openable AppleCLCD2 client changes the dangling client's
`+0xd8` value into a controlled pointer or a persistent kernel read/write condition.

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh clcd2_ring_2026-11-22 60 \
  --mode staged --tag clcd2_ring_2026-11-22 --dur 8 \
  --staged-pregap 1000 --staged-gap 0.02 --staged-inflight 1 \
  --broadcast 1 --reclaim 1 --reclaim-ring 8 \
  --reclaim-release-test --reclaim-kind cand --reclaim-class AppleCLCD2 \
  --struct-in 24 --pat 0xfffffff000700018 --exit-after 40 \
  --hammer 16 --hammer-win 1
```

## Observed evidence

- The launch record identifies the filtered class as `AppleCLCD2`.
- The harness opened one AppleCLCD2 reclaimer after the first victim close:
  `got=1`, `pool=1`, `cls=AppleCLCD2`.
- The victim used the valid 24-byte input shape and completed one async close with `ok=1`.
- The run then produced `panic-full-2026-11-22-233008.000.ips`.
- The panic register state is `x0=0`, `far=0x8`, `esr=0x96000005`.
- The panic is in the known IOSurface/IOGPU oracle path. It is not an AppleCLCD2-controlled
  pointer dereference, a kernel address disclosure, or a write confirmation.
- The panic occurred before the ring-drain walk, so this run cannot answer the separate
  persistent-after-drain question. That phase remains a later lead if a non-null replacement
  is observed.

## Verdict

**Clean negative for the tested AppleCLCD2 schedule.** One openable AppleCLCD2 client did not
change the known oracle: the dangling walk still saw `x0=0`. No arbitrary kernel read, arbitrary
kernel write, KASLR disclosure, credential mutation, or controlled nonzero dereference was
demonstrated.

This is a clean negative for this boot and input schedule. It does not close all possible
AppleCLCD2 allocator timing variants, because the oracle fired on the first staged walk before
the ring-release phase. The next meaningful escalation requires a non-null or wedge-shaped
oracle; repeating the same null schedule without changing the allocator condition is not evidence
of kread/kwrite.

## Device state

The device rebooted from the kernel panic and remained on iOS 27.0.1 / 24A446. No flash,
restore, update, or firmware operation was performed.

