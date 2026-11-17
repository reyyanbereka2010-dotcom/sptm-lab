# iPhone SE 3 kernel-memory-safety candidate review — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6`, A15/T8110, iOS 27.0.1,
build `24A446`, sandboxed helper uid 501. Comparison artifacts are the
24B119/27.2 kernel and the local 24B156/27.2.1 comparison where present.

## Scope and evidence rule

This review consolidates the existing static diff work, the latest reports,
and non-destructive device observations. It does not treat a successful API
call, `KERN_SUCCESS`, a crash, a pointer-shaped qword, or a survived stress
run as proof of kernel read/write. No deliberate new kernel-corruption or
credential-modification test was run for this review.

The only fresh device checks were bounded AVE property/encode probes, a
three-run decmpfs repetition, and an IOSurface lifecycle run that was already
in flight when the scope was narrowed. The latter completed without a panic or
device loss.

## Ranked candidate table

| Rank | Component / function | Evidence of a memory-safety issue | SE 3 compatibility and reachability | Patch difference | Confirmed behavior | Remaining uncertainty |
|---|---|---|---|---|---|---|
| 1 | AppleFSCompressionTypeZlib `ChunkCompression` / decmpfs 113910 | Under-production leaves part of a kernel heap buffer unwritten before the read path returns it. This is an uninitialized kernel-heap disclosure, not a write. | Confirmed on `iPhone14,6` through sandbox-allowed decmpfs activation using files in the app container. | 24B119 adds a produced-versus-expected check in the chunk loop; the destination copy remains bounded in both builds. | Confirmed disclosure behavior. Fresh `decmpfs repeat 3 chunked-produce0-one` returned 131072 bytes each time; the hole classification varied across all three runs, while the prior controls were deterministic. | No stable pointer offset was found. The observed kernel-shaped values are mostly sign-extension/poison-like values; grooming a clean KASLR pointer remains unproven. There is no decmpfs write sink. |
| 2 | IOSurfaceRootUserClient selector 17; insertion `0x9c5c1c0`, teardown `0x9c5c434`, consumer `0x9c5c3c0` → `0x9c66018` | The 24A446 client-state gate is missing during teardown, allowing a stale notification node to retain a freed client pointer. The consumer later reads client fields and passes `client+0xd8` to a lock routine; teardown also performs stale-list unlink writes. | Confirmed reachable from uid 501 with the exact 24-byte asynchronous shape. | 24B119 adds `[client+0xf1]` not-ready checking before insertion and sets the flag before teardown removes/releases nodes. | Confirmed kernel-side UAF/lifecycle race candidate. A bounded run completed 2,533 open/close cycles, 343 selector-17 insert calls, 203,999 surface create/drop operations, and 16.6M lookups without panic or corruption. A pre-scope 15-second double-close run also survived 5.08M inserts and 6.37M lookups. | The freed client and notification node are type-segregated; no controlled replacement object or attacker-chosen pointer/value was obtained. This remains a write-shaped condition, not an arbitrary kernel write. |
| 3 | AppleAVE2 encoder validation and `AVE_PSInfo_Make`; `AVE_Client_CheckInfo` | 24A446 lacks several 27.2 configuration bounds, including the global PS-count check associated with `saBuf[iNum]`. The store is intra-object in the A15 client layout, not a demonstrated out-of-allocation write. | AppleAVE2 913.43.1 exists and hardware encode is reachable from the app through VideoToolbox. The public property path does not carry the requested large temporal-layer value. | 24B119 adds bounds for PS count and multiple MCTF/LRME/session fields. A15 also contains a kext-side `min(NTL,6)`-shaped clamp in the existing encode path. | Fresh direct/spec HEVC probes accepted only ordinary values; `HEVCAuxiliaryIDs` and `HEVCAuxiliaryLayerIDs` accepted lengths 3/4/8 and rejected 16. `AuxiliaryLayerProperties` rejected the tested dictionary. Six ordinary frames encoded successfully. The NTL recheck retained `readback=1` for requested values 1/7/13/15 and the guarded 16463 probe refused to classify the request as reached. | The private AVE user-client input path is not fully decoded. A different privileged/configuration path could still feed the missing fields, but no uid-501 address/value-controlled write was found. The public 112705 crash report is for a different SoC/device and explicitly does not provide arbitrary KRW. |
| 4 | AppleH11ANEInterface CVE-2026-112696 / 84494; program/memory-map paths | Static advisory/diff evidence describes kernel-memory corruption/write behavior, but the reachable user-client path requires a program/descriptor state that was not created. | H1xANELoadBalancer opens on the SE 3, but the required program-create and descriptor-table state stays absent. | The localized A/B changes are refcount/acquire-load and state-management changes, not a demonstrated new app-controlled destination. | Selectors and bounded map probes returned ordinary errors; `IOConnectMapMemory64` types 0–20 all returned `kIOReturnBadArgument`. No descriptor or writable mapped range was returned. | A privileged/internal ANE protocol may populate the table, but it was not reachable from the measured sandbox client. |
| 5 | IOHIDFamily preparsed-data OOB-read candidate, CVE-2026-112515 | The public description is an OOB read/termination issue, not an arbitrary write. | Type-2 IOHID clients open on the device, but the decoded method table requires structured inputs and the empty-shape sweep was inert. | The A/B delta has no localized bounds-fix fingerprint; the observed changes are code-generation/offset churn. | No kernel pointer disclosure, crash, or arbitrary read was observed. | Exact structured-input reachability is not fully characterized, but the current evidence does not justify kread. |
| 6 | IOGPU bitmap CVE-2025-24257 and VM shared-lock/counter changes | The historical IOGPU issue is an integer-underflow-to-bitmap-index condition. The VM issue is counter-wrap hardening. Neither is an observed current write primitive. | A15 kernel and IOGPU paths exist; the public small-capacity trigger is gated before bitmap initialization. The VM additions are comparison-build changes, not a current A446 device path. | 24A446, 24B119, and 24B156 all retain the IOGPU minimum-capacity and power-of-two checks. B-only VM code adds overflow diagnostics/assertion paths. | Static classification is high confidence: no weakened check, attacker-selected destination, or indirect call was found. No crash trigger was run. | The historical VM reproduction's real-world reachability is not independently established on this target. |
| 7 | AppleFirmwareKit shared-memory selector 1 | Static A446 code has a caller-sized 8-byte copy into `client+0x108+i*8`, which is a genuine counted-overwrite shape if the service and input are available. | The relevant AFK shared-memory service is absent from the SE 3 live registry; no selector call was possible. | The A/B comparison localized the static shape, but not a live A15 entry point. | No device crash, write, or mapped range. | A different hardware configuration could instantiate the service; that does not make it an SE 3 finding. |
| 8 | CoreGraphics Type-5 shading 112611 / related CMap issue | Confirmed attacker-controlled userland OOB write and process crash in CoreGraphics/QuickLook. | Reachable from the sandbox, but the write is in the consuming user process/extension, not XNU or an IOKit kernel object. | 27.2 changes the userland parser; the repository's own live result is a userspace crash. | Confirmed userspace memory corruption/DoS only. No kernel pointer, kernel destination, or uid transition. | A separate cross-boundary primitive would be required; none is present in the evidence set. |
| 9 | Kernel IPC request-table 112507 | A446 has real unchecked request-table slot accesses, including stores in the cancel/alloc paths. | The candidate was already tested repeatedly; no attacker-controlled out-of-range `ie_request` producer was found and the device survived the corrected growth/notification runs. | B119 adds point-of-use bounds checks/traps. | Retained as a static write-shaped bug class, but not as a validated SE 3 exploit path. | The producer invariant is the remaining theoretical question; this review does not repeat the closed race campaign. |

## Candidate-specific conclusions

### AppleAVE2

The comparison is a security-hardening change, not evidence of a new A15
regression. The 27.2 additions target session/configuration counts and
parameter-set generation. On this device, the public VideoToolbox path either
normalizes or rejects the relevant values before they reach the suspected
fields. The A15 Bench27 panic record is also not a KRW result: its fault
address was `0x59`, with a fixed/small-object pointer formation and no
attacker-selected destination.

### IOSurface

The A/B diff independently establishes the missing lifecycle state gate in
24A446 and the added gate/teardown ordering in 24B119. That is enough to call
this a genuine kernel UAF candidate. The device runs establish reachability
and substantial race pressure, not successful reuse. `0x10000003`
(`MACH_SEND_INVALID_DEST`) and `0xfffffecc` (`MIG_SERVER_DIED`) observed in the
double-close run are IPC teardown artifacts, not kernel memory writes.

### decmpfs

This is the strongest confirmed memory-safety result on the SE 3, but it is a
read-side disclosure. The fresh repetition preserved the important distinction:
the output length stayed 131072 bytes, the hole content changed between runs,
and there was no stable nonzero offset. The corrected host pull/scoring tools
pulled the fresh `r1..r3` captures with `ok=3 fail=0` and again found zero
stable nonzero qwords; the only kernel-ish qword in that pull occurred once.
The leak can support a separate exploit only if another independently reachable
write primitive exists; it does not supply one.

## Overall verdict

No candidate currently demonstrates both attacker-controlled kernel address and
attacker-controlled kernel value on `iPhone14,6`/24A446. The ranked state is:

1. **Confirmed kernel disclosure:** decmpfs 113910, read-only.
2. **Confirmed reachable kernel UAF candidate:** IOSurface 112477, not
   weaponised and allocator-restricted.
3. **Static/configuration candidates:** AppleAVE2 and ANE, with their required
   app-to-kernel input paths unproven or closed.
4. **Static-only or non-kernel findings:** AFK, IOHID, IOGPU/VM, CoreGraphics.

The authoritative post-test identity remains `uid=501/euid=501/gid=501`; the
existing KRW readiness state is still `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.

## Next non-destructive inspection targets

1. Extract the exact A15 AppleAVE2 private user-client submission table and
   trace each missing `pInfo` field to its producer; do not use the known
   panic threshold as a reachability test.
2. Attribute the fresh decmpfs hole bytes by pulling the three raw captures and
   comparing offsets, then test only whether a stable disclosure exists; do not
   interpret sign-extension patterns as KASLR until an offset repeats.
3. Continue IOSurface static allocator/field provenance work: identify which
   legitimate same-type initializer values can reach `client+0xd8` and the
   notification-node links. A survived race is not a negative proof, but it is
   also not a write primitive.
4. Keep IOHID and AFK as reachability audits only unless a live, structured
   input path is found on this exact device.

## Addendum — AppleAVD decode-command guard

The subsequent small-driver follow-up identified an additional A446→B119
candidate in `com.apple.driver.AppleAVD`: `processFrameDone`
(`0xfffffff0083a48b0` → `0xfffffff0083ccf50`). B119 adds an internal
ring-buffer slot/length validation path, including wrap detection, comparison
against `[buffer+0x2c]`, and a 0x40-byte transfer cap before consuming
`buffer+8+offset`.

The exact external attribution is A446 AppleAVD selector 2 at
`0xfffffff0083a3b40`, with `structIn=2888` and `structOut=4`. Its thunk
forwards fields at `+0x30` and `+0x58` into `createAndSubmitDecodeCMD`.
The service is not sandbox-openable on the measured device:
`IOServiceOpen` returned `kIOReturnNotPrivileged`. Existing hardware
VideoToolbox fuzzing therefore supplies only a bounded negative for the
out-of-process path; it does not prove that this selector's fields are
sandbox-controlled.

Classification remains: real kernel hardening signal, exact A446 bug class
and sandbox trigger unresolved, no attacker-controlled destination/value, and
no kread/kwrite. Detailed evidence is in
`results/appleavd_decode_guard_2026-11-09.md`.

