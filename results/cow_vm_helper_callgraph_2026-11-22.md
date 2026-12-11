# 27.2 copy-on-read helper call graph and arbitrary-R/W check

Date: 2026-11-22

Builds:

- A: iOS 27.0.1, 24A446, stripped `com.apple.kernel` kernelcache.
- B: iOS 27.2, 24B119, stripped `com.apple.kernel` kernelcache.
- Comparand: macOS 26.7.2 KDK arm64e kernel with DWARF names.

## Result

The 27.2 image adds a real VM copy-on-read hardening family. The direct
arbitrary `kread`/`kwrite` hypothesis is a clean bounded static negative for
this family. The broader COW vulnerability impact remains open because this
check does not prove the absence of a separate state-confusion or lifetime
bug elsewhere in the VM path.

This result does not close the kernel R/W objective. It classifies this lead
as `NEGATIVE-DIRECT-RW / OPEN-BROADER-IMPACT`.

## Helper identity

The B-only function at `0xfffffff00a337720` matches the structure of the
named macOS KDK function `_vm_fault_need_copy_on_read` at
`0xfffffe00074327a0`:

- both return immediately when the copy-on-read inputs are absent or equal;
- both inspect flags in the third object argument;
- both apply a privileged-process/security-policy check;
- both return a Boolean decision;
- neither function accepts a user pointer as a destination or writes through a
  caller-selected address.

The iOS B-side version uses build-specific offsets and policy addresses, so the
macOS name is a structural match, not a symbol claim about the stripped iOS
image.

The following B-only helpers match the adjacent macOS VM helper family:

| B address | Structural match | Relevant operation |
|---|---|---|
| `0xfffffff00a33c1ac` | `_vm_object_get_locked_copy` | walks an internal copy chain and stores the selected VM object through an output slot |
| `0xfffffff00a33c2a8` | `_vm_page_push_to_copy` | derives an aligned VM-page offset and optionally stores it through an output slot, then updates VM/page state |
| `0xfffffff00a33b9f4` | internal VM cleanup wrapper | releases an object/page-chain entry and clears its internal slot |
| `0xfffffff00a33bf14` | cleanup/refcount helper | decrements VM metadata and clears internal flags or queues |

The first two identities are supported by the distinctive field offsets,
loop structure, return values, and direct correspondence to the named KDK
functions. The cleanup names are intentionally left generic.

## Caller and data-flow check

### Copy-on-read predicate

The VM-fault-family function at `0xfffffff00a333230` calls
`0xfffffff00a337720` at:

- `0xfffffff00a333d74`: `x0` and `x1` are loaded from VM-fault stack state;
  `x2` is the current VM object; `x3` is the compared VM object.
- `0xfffffff00a334aa0`: `x0` is a VM object; `x1` is a VM/task-derived
  object; `x2` and `x3` are VM-fault state and page/object state.

The helper returns a Boolean and the caller branches on `w0`. No arbitrary
address or arbitrary value reaches a store in this path.

### Object-copy and page-push helpers

The function at `0xfffffff00a339330` calls the two helpers in sequence:

- `0xfffffff00a33abd0` calls `0xfffffff00a33c1ac` with `x1 = sp - 0x60`.
- `0xfffffff00a33abe8` calls `0xfffffff00a33c2a8` with `x2 = sp + 0xa0`.

The other direct caller, `0xfffffff00a33151c`, passes stack-owned output
slots at `sp + 0xe0` and `sp + 0xe8`.

Therefore:

- `str x20, [x21]` in `a33c1ac` writes an internal VM object into a local
  output slot;
- `str x22, [x2]` in `a33c2a8` writes a page offset derived from VM state into
  a local output slot;
- neither destination is a user-selected address;
- neither stored value is attacker-selected data;
- the subsequent stores update VM objects, page metadata, per-CPU counters,
  or allocator bookkeeping.

The cleanup wrapper is similarly internal. At its observed call site the
caller passes `x0 = x29 - 0xc8`, and the wrapper clears that local slot after
releasing the referenced VM object. This is not a write-what-where path.

## Evidence and limits

Evidence sources:

- `lab/kc/kernel-24A446.decompressed`
- `lab/kc/kernel-24B119.decompressed`
- `lab/tmp_work/a446_b119_func_index.json`
- `lab/tmp_work/mac_delta_270_272.json`
- macOS 26.7.2 KDK executable and DWARF companion under
  `/path/to/sptm-resources/lab/tmp_work/kdk_2672/`
- XNU VM source under
  `/path/to/sptm-resources/lab/tmp_work/xnu-main/osfmk/vm/vm_fault.c`

The iOS images are stripped. The helper names are structural cross-build
matches, not recovered iOS symbols. The analysis proves the direct pointer
and value flow for the inspected helper call sites. It does not prove that no
other VM entry point contains an exploitable race, stale-object use, or
mapping-confusion condition. No device run was performed in this pass because
MiPhone was not an authoritative available target.

## Disposition

- Direct arbitrary `kread`: **not demonstrated here**.
- Direct arbitrary `kwrite`: **clean bounded static negative for this helper
  family**.
- Bounded kernel disclosure already observed through decmpfs: **remains a
  separate positive read-side finding**.
- Selector-17 same-zone IOSurface replacement: **OPEN**.
- COW/VM broader exploitability: **OPEN**, not promoted to R/W.

