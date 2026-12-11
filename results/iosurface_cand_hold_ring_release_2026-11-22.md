/**
 * [INPUT]: uses the iOS 27.0.1 / 24A446 panic artifact, the ReclaimA15 launch console, and the
 *          v19 candidate-ring source hash from the IOSurface reclaim harness.
 * [OUTPUT]: records whether held candidate IOKit clients changed the IOSurface UAF oracle and
 *           whether the run produced any kernel read or write primitive.
 * [POS]: device-result note for the candidate-held race-spray lead; it does not change the
 *        harness or upgrade an oracle panic into a kernel R/W claim.
 */

# IOSurface held-candidate ring recheck — clean escalation negative

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), iPhone14,6  
OS: iOS 27.0.1, build 24A446  
Source: `main.reclaim.v16.m`, SHA-256 `ce5e99047a4ca7f5f49ee5f8a157a9f9909646fb3761a998847dfbcce895da85`  
App: `com.example.iosurface-reclaim.miphone`  
Flash/restore/update: none

## Question

The earlier `--post-spray cand` path did not retain candidate clients. The v19 harness change
added a bounded candidate ring, so this run asks whether live candidate clients can replace the
freed IOSurface node and turn the known oracle into a controlled pointer or a kernel R/W path.

## Exact run

```text
./results/iosurface_reclaim_miphone_2026-11-18/devrun.sh cand_hold_ring_release_2026-11-22 60 \
  --mode race-spray --tag cand_hold_ring_release_2026-11-22 \
  --post-spray cand --broadcast 0 --rate-us 150 --spray-dur 30 --dur 35 \
  --exit-after 50 --spray-threads 4 --spray-window 64 --spray-cap 256 \
  --hold --release-test
```

The launch record confirms `postKind=cand`, four sprayer threads, a 64-entry rolling window,
and a 256-entry cap. The argument tag is truncated by the harness to its 32-byte field; the
launch console still records the full run identifier in the host log.

## Observed evidence

- The run opened two candidate clients per observed spray round.
- The held pool advanced from 8 to 66 entries before the device connection was invalidated.
- The device produced `panic-full-2026-11-22-232536.0002.ips`.
- The panic belongs to process `ReclaimA15` (pid 517) on the target build.
- The panic register state is `x0=0`, `far=0x8`, `esr=0x96000005`.
- The kernel backtrace contains `com.apple.iokit.IOSurface` and `com.apple.iokit.IOGPUFamily`.
- The panic PC is the same null-oracle shape used by the earlier IOSurface control runs. It is not
  a candidate-controlled value, a kernel address disclosure, or a write confirmation.
- The process panicked before its persistent NDJSON file was pulled. The host console is therefore
  the authoritative run-local evidence for the candidate pool; the host analyzer's aggregate
  counts over older pulled traces are not attributed to this run.

## Verdict

**Clean negative for candidate-controlled escalation.** The held candidate ring was genuinely
exercised, but the oracle still dereferenced null at `+0x8`. No user-controlled pointer reached
the IOSurface walk, and no arbitrary kernel read, arbitrary kernel write, KASLR disclosure, or
credential mutation was demonstrated.

This result closes this exact four-thread, 64-window, 256-cap blanket-candidate schedule as an
escalation lead. It does not close the AppleCLCD2-specific class lead, which was not included in
the candidate substring list used by this run. That lead remains listed for the next device test.

## Follow-up

Run a filtered, one-class staged test for `AppleCLCD2` with a valid 24-byte async input and a
bounded reclaim ring. Keep the test on the currently installed 24A446 device. Do not flash,
restore, update, or install another iOS build.

