<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        copyout census, the authenticated import references, and direct
        ARM64e traces for the IOSurface and sandbox caller families.
[OUTPUT]: records the source, length, destination, and reachability contract
          for the exact 0xfffffff00a7f23fc copyout row.
[POS]: host-only contract receipt for one authenticated G5 copyout path. It
      closes only the decoded caller families and keeps unrelated provenance
      rows separate.
-->

# G5 copyout authenticated a7f2350 contract recheck — 24A446 — 2026-11-24

## 1. Core implementation

This is a host-only ARM64e recheck of the exact copyout row at
0xfffffff00a7f23fc in the helper beginning at 0xfffffff00a7f2350. It used
the pinned 24A446 decompressed kernelcache and the complete reference scan
for the helper and its authenticated entry points. MiPhone was unavailable.
No device action or iOS image operation was performed.

The register contract recovered from the helper is:

| Register | Meaning at the copyout branch |
|---|---|
| x0 | source pointer supplied by the caller |
| x1 | destination pointer returned by the descriptor helper |
| x2 | requested length, copied from x3 |
| x3 | incoming length before the copyout helper |

The helper first rejects an overflowing length with
adds w1, w3, #0x3f and b.hs. It then locks the descriptor, calls
0xfffffff00a2ce64c with the descriptor, destination descriptor, and length,
and receives a bounded destination pointer in the stack slot at sp+0x18.
The descriptor flag at object+0x34 selects the two copy paths:

* the clear-bit path calls the internal kernel memcpy at
  0xfffffff00aa84d30 with the returned destination and the caller source;
* the set-bit path reaches 0xfffffff00a3ada3c, the normal user-destination
  validator and copyout helper, with source x21, checked destination x1,
  and length x22.

The destination-side helpers perform descriptor-capacity, cursor, and
overflow checks before returning the pointer. The user-copy branch then
checks the user range and its end address before copying. These checks do
not make an arbitrary source address safe by themselves; the source verdict
comes from the caller traces below.

### Authenticated reachability

The complete pinned-image reference scan found no direct branch to
0xfffffff00a7f2350. It found two data references used as authenticated
import or dispatch entries:

| Reference | Caller family |
|---|---|
| 0xfffffff00807b348 | IOSurface-side entry |
| 0xfffffff0080ebcc0 | sandbox-side entry |

The absence of a direct branch is not treated as an absence of reachability.
Both entries were traced through their surrounding callers.

### IOSurface caller

The IOSurface-side caller at 0xfffffff009c40a00 reaches the imported entry
with a kernel-owned object, w1 = 2, a zeroed stack buffer at sp+0x10, and
w3 = 0x40. The source argument used by the copyout row is therefore a fixed
kernel stack buffer for this family. The request length is the fixed
64-byte value, and the destination is still subject to the descriptor and
user-range checks.

This family has no caller-controlled source address or caller-controlled
length large enough to turn the row into an arbitrary kernel read.

### Sandbox static-string caller

The first direct sandbox call is at 0xfffffff009fa6964 and enters the
wrapper at 0xfffffff009f993bc. The caller constructs the source with an
adrp/add pair at 0xfffffff009fa6934, so the source is a fixed kernel string
address in the pinned image. The wrapper computes strlen(source)+1 before
passing the value through the authenticated entry.

The string is kernel-owned and fixed by the binary. A user process cannot
replace the source address through this call family. The resulting copy
length is the terminator-inclusive length of that fixed string.

### Sandbox internal-buffer caller

The second direct sandbox call is at 0xfffffff009fb2258. It enters the same
wrapper with its source from the one-load getter at 0xfffffff00a78e5ec,
which returns the pointer stored in an internal object. The parent builder
creates that object with an internal allocation request of 0x80 bytes at
0xfffffff009fba610. The builder limits the emitted string to 0x20 content
bytes and terminates it before the wrapper computes strlen(source)+1. The
wrapper therefore receives at most 0x21 bytes from this source family.

The internal allocation is kernel-owned. The builder's explicit 0x20-byte
content limit and the wrapper's terminator-inclusive length prevent the
caller from turning this path into an unbounded source disclosure.

### Exact family verdicts

| Family | Source provenance | Length bound | Verdict |
|---|---|---|---|
| IOSurface | zeroed kernel stack buffer | fixed 0x40 | clean host-only negative |
| Sandbox static | fixed kernel string | fixed-string strlen+1 | clean host-only negative |
| Sandbox internal | kernel allocation returned by internal object | builder 0x20 plus terminator, at most 0x21 | clean host-only negative |

## 2. Open residuals

This receipt closes only the exact 0xfffffff00a7f23fc row for the three
decoded caller families above. It does not close the separate
0xfffffff00a7ea1fc row, the remaining 513 unresolved G5 copyout provenance
rows, or any other caller that is introduced by a different image or a
future import table.

Unknown provenance is not promoted to a clean negative. No device receipt is
claimed because MiPhone was unavailable during this recheck.

## 3. Verdict

The exact 0xfffffff00a7f23fc path is a clean host-only negative for arbitrary
kernel read and arbitrary kernel write in the pinned 24A446 caller families.
The source is fixed kernel state or a bounded internal buffer, the length is
fixed or explicitly capped, and the destination follows the existing
descriptor and user-range checks. The result is not a proof that every
future authenticated caller is safe.

The standing kernel-R/W status remains:

    kread backend: NONE
    kwrite backend: NONE

The null-lock panic and the PDF/scaler findings remain separate DoS,
userspace-corruption, or static-write-shape evidence. None supplies an
arbitrary kernel address/value primitive.

## 4. Taste self-check

- The indirect entry is traced instead of being dismissed because it lacks a
  direct branch.
- Source, destination, and length are separated in the verdict.
- Fixed kernel data is not described as a caller-selected kernel address.
- The exact row is closed only for the recovered caller families.
- The unresolved a7ea1fc row and the 513-row residual stay open.
- Host-only evidence is not presented as a device result.

## 5. Suggestions for improvement

1. Recover the authenticated contract for 0xfffffff00a7ea1fc.
2. Partition the remaining G5 rows by callback and descriptor contract.
3. Re-run only when MiPhone becomes available or a new pinned image changes
   the import or caller set.

