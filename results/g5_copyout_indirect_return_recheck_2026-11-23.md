<!--
[INPUT]: depends on the 24A446 decompressed com.apple.kernel __text,
        the 550-site copyout census, and the exact ARM64e instruction traces
        for the 18 rows classified as x0=callret.
[OUTPUT]: records 18 scoped clean source-provenance negatives for the
          classifier's call-return rows, including the two OSSerialize paths.
[POS]: host-only G5 copyout follow-up. It separates an internal callback
       result from an attacker-selected kernel source and does not claim
       arbitrary kread without a reachable address oracle.
-->

# G5 `copyout` indirect-return recheck — 24A446

## Core implementation

The pass reviewed all 18 rows that the structural classifier labeled
`x0=callret` in the 24A446 `com.apple.kernel` `copyout` census. The classifier
is linear and produces false call-return labels when a branch leaves an
internal register live. Exact instruction traces close 16 rows as scoped
source-provenance negatives. The two remaining rows are authenticated
indirect calls on an `OSSerialize` object; the matching 27.0 KDK and the
current `OSSerialize` vtable resolve both returns to the serializer's bounded
length and internal data-buffer methods.

No row produced an attacker-selected kernel address, an arbitrary source
length, or a verified arbitrary `kread`. No device action was performed.

### Exact rows closed

| Site | Exact source proof | Verdict |
|---|---|---|
| `0xfffffff00a20ed60` | The source register is the internal record-builder cursor assembled from object state and a bounded cursor offset. The path checks the available input span before the final copy and passes the derived record length. | Clean static negative for caller-selected kernel source. |
| `0xfffffff00a3b1304` | `x0` is `x26`, the four-byte `copyin` status value produced in the same branch. It is a scalar error/status result, not a pointer. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a4b56d0` | The path keeps `x0` as the kernel-owned object passed to the function. The adjacent branch validates the internal record pointer against `x0 + 0x18`; the copy length is fixed at four bytes. | Clean static negative for arbitrary source selection at the exact row. |
| `0xfffffff00a5464e4` | `x0` is the base from the global internal span at `[x22,#0x90]`. The path checks the source cursor and available span before copying the derived bounded length. | Clean static negative for arbitrary source selection and over-length copyout. |
| `0xfffffff00a6524d8` | `x0` is advanced by `0x34` from the validated internal object. The copy length is fixed at four bytes; the packed user value only supplies the destination-side value. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a714998` | `x22` is the return of `a2b6a18` with a component-owned global pair and an internal selector. The source is an internal pool result; the length comes from the bounded operation record. | Clean static negative for caller-selected source. |
| `0xfffffff00a715e1c` | The corresponding branch uses the same internal pool/state path. The copyout result is an internal buffer/status path, not a raw caller-supplied kernel address. | Clean static negative for caller-selected source. |
| `0xfffffff00a735da8` | `a2b6a18` receives the component-owned global pair and fixed selector `4`; its result is copied with fixed length `0x400`. The user controls the destination only. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a737b3c` | The sibling path uses the same component-owned global pair and fixed selector, then copies the internal result with length `0x400`. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a74c18c` | `a70db20` returns a pointer into a validated internal frame. The caller derives the output length from the parsed record and copies from that internal pointer. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a75a374` | On the exact reaching branch, `x0` is `x21 + 0x56d`, an internal fixed-field address. The nearby `aa84d30` return belongs to a different branch and is not the final source at this site; the copy length is fixed at `0x21`. | Clean static negative for the classifier artifact. |
| `0xfffffff00a797be0` | `a742c3c` walks a kernel-owned global list and returns a matching internal node. The copyout source is that node plus eight bytes and the length is fixed at four bytes. | Clean static negative for caller-selected kernel source. |
| `0xfffffff00a7984d0` | `a7422e8` returns an internal object. The final source is the object plus eight bytes and the copy length is fixed at four bytes. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a846c70` | `a83666c` returns an internal object under the surrounding lock. The final source is object offset `+0x30` and the copy length is fixed at `0x10`. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a847508` | `a836dc8` returns an internal object under the surrounding lock. The final source is object offset `+0x28` and the copy length is fixed at `0x10`. | Clean static negative for arbitrary source selection. |
| `0xfffffff00a9f1984` | The apparent secondary block is not reachable from the direct entry path: the function zeroes `[sp+0x60, sp+0x8a8)` and then loads `x20` from `[sp,#0xb8]`, so `x20=0`; `x20-1` takes the checked return branch before the site. | Clean static reachability negative for the exact row. |

### The two apparent callback rows closed

| Site | Why the indirect return is bounded | Verdict |
|---|---|---|
| `0xfffffff00a9cb354` | `x21` is created by the local `OSSerialize::binaryWithCapacity(0x1000, 0, 0)` helper. In the current image, vtable `+0xb8` resolves to the four-byte load at `0xfffffff00a8ed770` (`getLength`), while `+0x78` resolves to `0xfffffff00a8edf34`, which returns the serializer-owned field at object offset `+0x10` (`text`). The resulting length is checked against `*x27` before `copyout` uses that buffer. | Clean static negative for arbitrary kernel-source selection. This is a bounded serializer-output path, not arbitrary `kread`. |
| `0xfffffff00a9cb748` | `x20` is created by the same bounded `OSSerialize` construction path. Its `+0xb8` call returns the internal serialized length, checks that length against the saved caller capacity, and its `+0x78` call returns the serializer-owned `+0x10` data buffer before `copyout` writes to the saved user destination. | Clean static negative for arbitrary kernel-source selection. This is a bounded serializer-output path, not arbitrary `kread`. |

The KDK twin confirms the slot identity: KDK `OSSerialize` vtable `+0x148`
targets `OSSerialize::text()` at `0xfffffe0007b45b5c`, and `+0x188` targets
`OSSerialize::getLength()` at `0xfffffe0007b452ec`. The current build uses the
same methods at `+0x78` and `+0xb8` after its vtable layout shift. Both exact
rows are therefore clean static negatives for arbitrary kernel-source
selection. They do not establish arbitrary `kread`, and no arbitrary kernel
write is present in this `copyout` class.

## Taste self-check

- The exact call-return label was not treated as proof of a kernel pointer.
- The two genuine indirect-return cases were resolved to `OSSerialize` methods,
  not attacker-controlled callbacks.
- Bounded disclosure, internal object output, and arbitrary `kread` remain
  separate verdicts.
- No device install, flash, reboot, restore, or recovery action was used.

## Suggestions for improvement

1. Keep the existing 513 unresolved copyout allocator-provenance rows open;
   this report closes source provenance for these 18 exact rows only.
2. Treat the serializer path as a bounded-output lead unless a separate
   device oracle shows an attacker-controlled serializer state or length.

