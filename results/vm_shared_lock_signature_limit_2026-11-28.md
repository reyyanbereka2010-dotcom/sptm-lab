# vm_map_entry shared-lock signature — why this search cannot converge here

<!--
[INPUT]: lab/kc/atomic_fix_pair.py (459 changed functions), 32-bit atomic RMW scan of
         the changed set, clamp/saturation neighbour filter.
[OUTPUT]: this receipt — a measured negative about the *method*, not a claim about the CVE.
[POS]: round-36 — closes the automated-signature attempt on CVE-2026-84495/112474 and
       names the one input that would make it decidable.
-->

Date: 2026-11-28
No device operation.

## 1. What was tried [O]

Structural signature attempt inside the 459 changed functions:

```text
changed functions with atomics          224
32-bit atomic RMW sites in them         936
sites with a "clamp/saturation-shaped" neighbour
  (cmp / cmn / csel / csinc / csneg / b.vs / b.cs / large immediate)   931
```

931 of 936 is not a signature — nearly every window in this kernel contains a `cmp` or a
`csel`, because the compiler emits PAC/overflow guards and refcount checks everywhere. The
one distinguishing shape the report gives ("saturation traps") would need either

- the exact field offset of `vm_map_entry.shared_lock` in **this** XNU revision, or
- the byte sequence of the reporter's B115 sites (`0xfffffff00ad564fc` / `ad56594`) mapped
  by shape,

and neither is available: the 27.x source tag for `xnu-13432.2.x` is unpublished (newest
apple-oss-distributions tag is `xnu-12377.121.6`), and the report publishes VAs from a
different build without bytes.

## 2. What is established about the lead

- 27.2 changes exactly **459** kernel functions (15,290 of 15,749 are mnemonic-identical);
  **224** of the changed ones contain atomics.
- The `b.vs`-saturation idiom is **absent** from the changed atomic set (0 hits), so the fix
  is not a naive overflow branch; a `csel` clamp is possible but indistinguishable from the
  surrounding guard noise without the field offset.
- The two "inserted `brk`" candidates are pre-existing `brk #0x5519` receipts in both builds.
- KDK names cannot triage the set (1 of 459 named — the transfer keys on identical
  multisets).

## 3. Verdict

**CVE-2026-84495/112474 is not localizable with the sources on this machine**, and the
user-driveability question (does `mach_vm_*` drive the count?) therefore has no answer here.
This is a limit of the evidence, not of the CVE: the same code is presumably trivially
localizable against a KDK for `xnu-13432.2.10` or with the reporter's B115 byte sequences.

## 4. Honest session position

Across this goal the three write-capable lines available on the board have all ended without
a primitive:

| lead | status |
|---|---|
| ANE symbolIndex storeback | both-build verified, **unreferenced dead code** on 24A446 |
| ipc request-table OOB write | both-build verified, **not user-reachable**: 1M churn iterations clean, ≤4 request slots per port, index rides an `_ipc_right_copyin` argument |
| vm_map_entry shared-lock saturation | fix **not localized**; 459-function changed set bounded |

No store has been driven on the device, and `address_select_implemented` remains `[]`
because no backend that accepts a caller-supplied kernel address exists.

## 5. What would change this

1. **The `xnu-13432.2.10` source or its KDK** — makes the 84495 localization mechanical and
   would also settle the ipc index question.
2. **The reporter's B115 byte sequences** for the two saturation sites — enough for a
   shape-map without source.
3. A device campaign on a *different*, deterministically-triggered bug class (a straight-line
   parser/ioctl write rather than a refcount/request-table race), which the duper-cves board
   does not currently offer as app-reachable on this build.
