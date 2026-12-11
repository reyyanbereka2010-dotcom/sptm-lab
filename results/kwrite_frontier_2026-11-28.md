<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the 24A446 copyin
        destination census, the IPC request-table caller receipts, and
        targeted A446/B156 indexed-store comparisons for app-facing kexts.
[OUTPUT]: records the current kernel-write sink frontier and separates a
          static write-shaped defect from an app-controlled arbitrary write.
[POS]: host-only defensive follow-up for the kern-rw campaign. It does not
       construct a trigger, run MiPhone, or provide an exploit procedure.
-->

# Kernel-write frontier recheck — 24A446 versus 24B156

Date: 2026-11-28  
Scope: host-only, read-only static analysis. MiPhone was not contacted. No
installation, reboot, recovery, firmware operation, trigger construction, or
exploit development was performed.

## Result

No new app-reachable kernel-write sink was found in this pass. The strongest
instruction-level write-shaped defect remains the A446 IPC request-table free
path at `0xfffffff00a215050`. The B156 body adds a checked-span reject path and
uses the checked pointer. The separate direct-caller recheck found that the
remaining internal-entry path has four direct callers per build, with immediate
indices `0`, `1`, `0`, and `0`. The reviewed direct callers do not provide an
app-controlled out-of-range index.

The standing result is therefore:

```text
static write-shaped defect: IPC request-table path on 24A446
arbitrary app-controlled kernel write: not demonstrated
kwrite backend: NONE
```

## Write-sink checks

| Surface | Fresh observation | Write classification |
|---|---|---|
| IPC request-table consumer | `ipc_port_callers.py` reproduced 13 direct calls to the A446 consumer. The paired body and caller receipts show the discarded-bound-result store in A446, the B156 fix, twelve internal `+0xc` state-field callers, and the remaining direct-call set restricted to indices `0`/`1`. | **Static defect; no arbitrary write demonstrated.** Indirect function-pointer reach and unmodeled state corruption remain OPEN. |
| `copyin` destination census | The current A446 scan reproduced 420 `copyin` sites and six memory-loaded destination rows. The six rows resolve to an object field with a bounded length, two stack slots, a helper-filled stack slot, an internal object buffer, and two range-checked mbuf/socket destinations. | **Clean negative for a caller-selected kernel destination at these six rows.** The complete 420-site family remains outside this exact provenance closure. |
| IOSurface, AppleM2ScalerCSCDriver, IOMobileGraphicsFamily-DCP, AppleDCP | Targeted indexed-store delta comparisons were run with the A446 image and the local B156 image. Each completed scan reported zero paired-changed functions with an inserted indexed store/guard and zero new-B functions containing an indexed store. | **No new write-shaped delta found.** This does not close unrelated indirect state or provider contracts. |
| AppleSEPKeyStore, AppleFirmwareKit, AppleJPEGDriver, IOHIDFamily | The same targeted A446/B156 comparisons reported zero inserted indexed-store/guard pairs and zero new-B indexed-store functions. | **No new write-shaped delta found.** Existing parser/provider residuals remain separate OPEN questions. |
| AppleH11ANEInterface | The paired delta is the B156 zero-fill rewrite at `0xfffffff0089d1998`: `strb wzr, [x19, x8]` with `x8 = 0x4242..0x4244`. Its direct B156 caller allocates `0x4368` bytes and passes `x0 = allocation + 0x18`, so the three-byte range is internal and within the allocation. The B-only row at `0xfffffff008a769f8` uses a fixed zeroing loop with `x9 = 1..31`. | **Scoped clean negative for an attacker-controlled index/value or out-of-range store.** The complete indirect ANE dispatch/provider graph remains a separate OPEN reachability question. |
| VM/COW helper and pager callbacks | Existing 24A446/24B156 receipts trace the reviewed copy-on-read, object-copy, page-push, and pager callback outputs to stack-owned or internal VM state. They do not show a source-page write-back or caller-selected destination. | **Scoped clean negative for the reviewed direct write sinks.** Whole-function VM-state and stripped-provider residuals remain OPEN. |

## Tooling caveat

The reused `kext_idxstore_delta.py` module has a hard-coded banner that says
`A(24A446)->B(24B119)`. For the targeted comparisons in this receipt, the
module's B-image path was explicitly set to the local
`../.analysis/27.2.1_24B156/kernel-24B156.decompressed` artifact. The printed
banner was not used as build evidence; the pinned artifact path was the build
identity. The ANE scan completed in 55 seconds and returned one paired delta
and one B-only indexed-store row; both are covered above.

The copyin and IPC tools completed without writing artifacts. The post-run
checks revalidated the pinned inputs, available host tools, documentation
protocol markers, and clean Git diff whitespace. MiPhone remained connected
but untouched.

## Disposition

This pass does not produce a confirmed arbitrary kernel write. Keep these
items open rather than closing them from a zero-result scan:

1. Indirect IPC function-pointer reach and any state corruption outside the
   reviewed direct caller set.
2. The residual VM/COW state transitions and stripped pager-provider contracts.
3. AppleKeyStore downstream parser/provider ownership, capacity, and lifetime.
4. Unresolved copyout provenance rows outside the exact completed subsets.

No address-selected write, value-selected write, credential mutation, UID
transition, or arbitrary `kwrite` was demonstrated.


## Taste self-check

- The A446 IPC defect is not presented as an app-controlled primitive.
- Zero indexed-store deltas are not treated as proof that every indirect path
  is safe.
- Device state was not changed.
- No trigger, payload, or escalation procedure is included.
