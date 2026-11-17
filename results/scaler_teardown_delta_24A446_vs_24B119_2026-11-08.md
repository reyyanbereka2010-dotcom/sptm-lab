# AppleM2Scaler teardown delta — 24A446 versus later 27.x builds

Device: iPhone14,6 / A15 / t8110 / iOS 27.0.1 / 24A446 / app uid 501.

## Why this lead matters

The public scaler UAF report describes a shared asynchronous-scheduler entry surviving client teardown and later being consumed through a reused operation object. It demonstrates stale-object access and scheduler field updates, but it does not by itself demonstrate arbitrary kernel read/write or a uid transition. The relevant public disclosure is [CVE-2026-43655](https://github.com/Somisomair/CVE-2026-43655-AppleM2ScalerCSCDriver-UAF).

The local firmware comparison gives a stronger build-specific signal than the earlier generic scaler sweep: the 24A446 scaler client close path has the old object layout, while 24B119, 24B5099f, and 24C5037i contain a coordinated close-state/layout change.

## 24A446 observations

The extracted A15 kext is:

`/tmp/scaler-kext.azPXaS/com.apple.driver.AppleM2ScalerCSCDriver`

The A15 client close routine at `0xfffffff008d0203c` does not store a closed-state byte at offset `0x138`. It loads the scheduler pointer from `client + 0x138`, calls the scheduler teardown routine, and then dispatches the close vtable operation. The related client initializer stores the scheduler at the same offset.

The separate request finalization path calls the asynchronous callback/bucket bookkeeping routines before releasing request-owned resources. This leaves a meaningful lifetime split to audit: per-client queue teardown is explicit, while request/bucket bookkeeping is updated through a separate path.

The on-device selector probe already established that the class is openable on 24A446. The exact-size probe reached selector 10 and selector 11 successfully; selector 1 returned `0xe00002f0` for the tested seed. Earlier device-side scaler/IOSurface formation runs produced zero structured kernel-memory hits and retained uid 501.

## Later-build change signature

The 24B119 kext has SHA-256 `b1c1bed030657996d4b7295592cafd985b86f12be2b0be7573a253692f14294f`. Its client close routine at `0xfffffff008d38bc8` contains:

```text
0xfffffff008d38be8: strb w8, [x0, #0x138]
0xfffffff008d38c5c: ldr  x8, [x19, #0x140]
0xfffffff008d38c74: ldr  x0, [x19, #0x140]
0xfffffff008d38c78: bl   0xfffffff008deefd0
```

In other words, close marks the client closed at `+0x138` and uses the scheduler at `+0x140`. The same signature is present in the later local kexts:

- 24B5099f: `strb [x0,#0x138]`, scheduler at `+0x140`.
- 24C5037i: `strb [x0,#0x138]`, scheduler at `+0x140`.

The 24B119 disassembly also contains multiple request/async paths that load the byte at `+0x138` and branch on it. This is consistent with a post-close guard being added alongside the pointer relocation. The 24A446 close routine lacks the corresponding close store and uses the pre-relocation scheduler offset.

## Offset and portability limits

The public report names operation offsets `+0xc94`, `+0xc1c`, and `+0x1fe4`. On the local 24A446 binary, `+0xc94` and `+0xc1c` have code references, but no literal `+0x1fe4` access was found. The request object is `0x2380` bytes in the local A15 analysis. Therefore the public PoC's exact field offsets are not a drop-in ABI for this build; the lifetime/layout comparison is the useful evidence, not source-level equivalence.

## Public iOS 26 claim versus local 24A446 evidence

The public disclosure is more specific than the earlier generic scaler lead:
it identifies iOS 26.4 as affected and iOS 26.5 as fixed, and describes the
bug as shared-scheduler stale operation pointers surviving client teardown.
Its PoC uses the same app-visible shape found in the local 24A446 binary:

- selector 1 accepts a `0x1b0` structure and routes the async case through the
  scheduler;
- selector 10 accepts an `0x18` structure and stores a caller-controlled
  marker/credit value in the client object;
- the async path allocates an operation, records the owning client, and queues
  it through the scheduler object;
- the public PoC's victim/spray distinction is a stale-object test, not an
  arbitrary-address read/write test.

The 24A446 Ghidra evidence for those points is:

- selector-10 handler `0xfffffff008d035ec`, evidence
  `ev_40d5dfadba9000a32e58154d7443eac17a6f5cca41dcc65376c2c4a9565bd725`;
- async submission path `0xfffffff008d026a4`, evidence
  `ev_2bc9c8e2b96b4ec2ad90b84926bc5acbed022d95af913e4d9557747382738bb1`;
- request enqueue path `0xfffffff008d0258c`, evidence
  `ev_5de23556550f9bb32ec1d0d92810943c190650a2d4226b74f47ed769b51a2cbd`.

This is a strong structural match, but it does not prove that 24A446 is still
vulnerable: 24A446 is an iOS 27.0.1 build, the public affected artifact is
iOS 26.4, and the local later-build offset change may be unrelated to or only
one part of Apple's fix. A pre-fix 26.x scaler binary or an authorized
crash-only device reproduction is still required to bridge that gap.

## Direct iOS 26.4 versus 26.5 kext evidence

The exact A15/iPhone14,6 iOS 26.4 build is 23E246. Its extracted scaler kext
has SHA-256 `1eb4183fdda874a309aad1920fb41a9444cc66a55c8af59e809e0ed32928349f`.
The iOS 26.5 build 23F77 kext has SHA-256
`dcbfc0efecfe15eed39d58c164c01571cb74a9f8ec6a409cd954863819455180`.

The pre-fix 26.4 disassembly provides exact field-level confirmation of the
public report:

- `0xfffffff008a3156c` reads the queued operation's `+0xc94` state, then reads
  the nested client marker at `operation->+0x50->+0x158`, and sets bits in
  `operation+0x1fe4`.
- `0xfffffff008a98210` compares operations by `+0xc94`, increments and stores
  the scheduler credit at `+0xc1c`, and sets the `+0x1fe4` state bit when the
  credit crosses its limit.
- `0xfffffff008a8f3e8` clears `operation+0xc1c` while rebuilding the scheduler
  heap.
- `0xfffffff008a2ca58` gates a scheduler path on `operation+0xc94`.

The 26.5 kext retains these same bookkeeping offsets in its corresponding
functions, while the client-close path remains the relevant lifetime boundary:
it tears down the per-client scheduler object and invokes the close vtable
operation. This means the patch cannot be described as a simple removal of
the `+0xc94`/`+0xc1c`/`+0x1fe4` fields. The public UAF fix is therefore a
lifetime/teardown change that needs to be isolated by a binary diff or
controlled crash-only reproduction; the field matches alone do not expose an
arbitrary-address read or write.

## Assessment

The public iOS 26.4 disclosure confirms a real scaler kernel UAF. The local
24A446 binary has a strong structural match to the public operation/marker/
async paths, but that is not enough to label iOS 27.0.1 vulnerable. This is
still below the threshold for an arbitrary kernel read/write primitive:

- static analysis shows a likely pre-fix lifetime layout;
- the scaler service is reachable on the device;
- prior device-side probes did not demonstrate a structured kernel-memory hit;
- no arbitrary kernel address read, arbitrary kernel write, credential mutation, or uid 0 transition has been observed.

The next safe validation step is a crash-only reproduction of the public victim-close/scheduler-reuse sequence on the already-authorized test device, with panic collection and no privilege-modification payload. A successful crash or stale-marker observation would validate reachability, not uid 0.
