# Smallest residual core-kernel delta follow-up — A446 to B119

Target: iPhone SE (3rd generation), A15, iOS 27.0.1 / 24A446. The comparison
uses the local A446 and B119 decompressed kernelcaches and the function pairs in
`results/core_kernel_align_2026-11-07.json`. This is a static, non-destructive
review. No kernel-memory corruption, credential modification, deliberate crash,
or KRW payload was built or run.

## Executive result

The remaining very small core-kernel changes are validation, revoke-state,
cleanup, or boot/configuration checks. None establishes the two facts required
for a kernel read/write primitive: an attacker-controlled kernel destination
and an attacker-controlled value or disclosure length. The best residual item
is a `spec_vnops.c` revoke-wait change, but its direct-call scan is empty and
its new operations are authenticated internal-object checks.

## Residual candidates

| Area / function | A446 to B119 evidence | Reachability and sink assessment | Verdict |
|---|---|---|---|
| `vnode_spec_revokewait` / `spec_vnops.c` (`0xfffffff00a44e78c` to `0xfffffff00a48f810`) | B adds an authenticated load from the vnode-side object at `+0xd8`, null checks, then reads a state byte at `+0x70` and diverts when bit 4 is set before continuing the revoke path. | The function is a device-vnode lifecycle path, but the direct-call scan found no code callers; two constant-pool references remain consistent with a function-pointer/table entry. No user pointer, length, indexed destination, or caller-supplied value is introduced. | Lifecycle/revoke hardening; no KRW evidence. |
| `vm_map_delete_preflight_submap` (`0xfffffff00a304578` to `0xfffffff00a344da0`) | B adds the transparent-submap/sealed-submap validation path and the associated diagnostic strings. The preflight still derives the range from VM-map entries and calls an internal helper. | VM map deletion is a user-reachable kernel service, but the changed values are map-entry metadata and internal ranges. No arbitrary kernel destination or value flow appears. | VM integrity validation; not a write primitive. |
| `fg_removeuipc` (`0xfffffff00a7d78d8` to `0xfffffff00a81b438`) | B adds a null backing-object fallback and explicit range/arithmetic checks around the internal descriptor window before loads and list/node updates. | The added stores operate on authenticated internal flowgraph/IPC nodes after the window checks. The stripped image does not resolve a direct app caller or expose a user-supplied base. | Cleanup robustness and bounds hardening; no KRW evidence. |
| `vm_compressor_segment_buffer_size` (`0xfffffff00aaba724`, B-only) | The helper initializes compressor globals from the internal `kern.compressor_pool_multiplier` setting and retains the `numoutput < 0` diagnostic. | No direct code caller was found by the local caller scan; it is boot/compressor configuration, not an app-controlled read/write interface. | Configuration validation; not app-reachable KRW. |
| `mpsc_queue` invalid-kind guard (`0xfffffff00a296c9c`, B-only) | A small B-only helper checks the queue kind, emits the `mpsc_queue.c` diagnostic, and enters the failure path for an invalid kind. | No direct caller was found. The queue kind is internal state; no user buffer, pointer, or length is consumed. | Internal assertion; not a primitive. |
| Host special-port setter (`0xfffffff00a239100` to `0xfffffff00a2793dc`) | B preserves the size/index checks and adds a special-port-type branch for `0x21` with an explicit invalid-port diagnostic before the internal CAS/list update. | The changed operation is task/Mach special-port bookkeeping. The update targets the task's internal port slot selected by the validated port kind; it does not accept a user-supplied kernel address. | Mach-port validation; no KRW evidence. |

## Why this does not justify a MiPhone run

The device-side evidence already establishes the relevant baseline: the helper
remains uid/euid/gid 501, `target proof` is closed, and both kread and kwrite
backends are absent. The residual paths above either have no confirmed
sandboxed entry point (`vnode_spec_revokewait`, `fg_removeuipc`) or are
internal/boot paths (`mpsc_queue`, compressor configuration). Driving them with
malformed state would add crash pressure without resolving the missing
attacker-controlled destination/value condition, so no new MiPhone test was
run.

## Final grade

* Confirmed: B119 adds small kernel hardening and lifecycle checks in these
  regions.
* Unresolved: the exact vtable/table route into the spec-vnode revoke helper
  and the indirect flowgraph cleanup callers in the stripped image.
* Unsupported: kernel pointer leak, arbitrary kernel read, arbitrary kernel
  write, credential modification, uid 0, or a KRW chain.

The KRW frontier remains `kread backend: NONE`, `kwrite backend: NONE`, and
`target proof: CLOSED`.
