# IOGPU bitmap and VM counter recheck — 2026-11-09

Target artifacts:

- `lab/kc/kernel-24A446.decompressed` — MiPhone, iPhone14,6, iOS 27.0.1
- `lab/kc/kernel-24B119.decompressed` — 27.2-era comparison kernel
- `.analysis/27.2.1_24B156/kernel-24B156.decompressed` — 27.2.1 comparison kernel

This is a static recheck plus a bounded identity check of the attached MiPhone.
No crash trigger, lock-counter spray, or kernel-write payload was run.

## 1. Patch versus feature verdict

### IOGPU bitmap / CVE-2025-24257

**Verdict: security fix already present in 24A446; no 27.0.1 regression found.**
Confidence: **High**.

The current `IOGPUResource::newResourceGroup` body rejects capacities below 64
before allocating the resource group or reaching the counted-map initializer.
The historical bitmap-mask underflow condition therefore cannot be reached by
the public small-capacity trigger on 24A446. The same guard is present in
24B119 and 24B156.

### VM entry shared-lock overflow

**Verdict: silent hardening / panic-on-counter-wrap guard, not a new write
primitive.** Confidence: **High** for the classification, **Medium** for the
real-world reachability of the reported 3/3 reproduction.

The 27.2-era kernels add a B-only diagnostic helper and overflow branch around
the packed VM-entry shared-lock counter. The path terminates in the kernel's
assert/panic logging sink when the counter is at its maximum encoded value.
There is no attacker-selected destination, length, or indirect call controlled
by the overflow value in the added helper.

### Adjacent VM-object counters

**Verdict: counter-overflow/underflow hardening, not an OOB primitive on the
evidence available.** Confidence: **Medium-High**.

The replacement for `vm_object_pl_req_begin` adds a 32-bit wrap check around a
counter at object offset `+0xe8`. Existing 16-bit paging/activity guards remain
visible in both generations; their new or relocated strings must not be
mistaken for newly introduced memory corruption.

## 2. Root cause and bug-class analysis

### IOGPU bitmap

The historical bug class was an **integer underflow leading to an OOB bitmap
index/write**. The old counted-map setup derived a mask equivalent to:

```c
bitmap_mask = (capacity >> 6) - 1;
```

For a capacity below 64, the subtraction wraps and the subsequent hash-bucket
index can escape the allocated bitmap/table. The public PoC used a small
capacity and reached the resource-group path on vulnerable releases.

In 24A446, `newResourceGroup` first executes the equivalent of:

```asm
cmp w2, #0x3f
b.hi valid_capacity
```

The bad path logs `newResourceGroup bad initial capacity`, substitutes the
diagnostic value `0x40` for formatting, and returns without creating the group.
The valid path then checks that the capacity is a power of two. This check is
before the group allocation and before the counted-map initializer, so the
historical underflow is gated off at the caller boundary.

### VM entry shared-lock counter

The pre-27.2 fast path atomically adds `0x40000` to a packed lock word and
validates mode/owner bits, but it has no explicit check for the shared-count
field reaching its maximum. The relevant field is the high portion selected by
`0xfffc0000`; the increment is one count in that field.

The bug class is therefore **integer counter wrap / lock-state corruption**.
If the maximum encoded shared count were reached, the atomic add could wrap
the packed state and make subsequent lock decisions operate on a corrupted
word. The diff does not establish a resulting UAF, OOB access, or arbitrary
write; those would require an additional reachable misuse after the wrap.

### VM-object request counter

The 27.2-era replacement adds an explicit **integer overflow guard** to the
request counter used by `vm_object_pl_req_begin`. In B, the function reads the
32-bit field at `object + 0xe8`, increments and stores it, then checks whether
the increment crossed the representable range before continuing. The failure
branch enters the non-returning kernel assertion/logging sink.

The adjacent 16-bit `paging/activity` counters already had wrap/underflow
branches in the A446 function. Their presence in the B-only string inventory
is not, by itself, evidence of a newly exposed OOB access.

## 3. New attack surface and regressions

### IOGPU

No weakened validation was found. The 24A446, 24B119, and 24B156 implementations
all contain the minimum-capacity check followed by the power-of-two check. No
new IPC or IOKit selector was added by this fix, and the current driver table
does not expose a bypass around `newResourceGroup` for the historical input.

### VM lock

The added helper at `0xfffffff00aabe6e0` formats the lock pointer and packed
state into a diagnostic record and calls the common kernel assertion/logging
routine at `0xfffffff00aab1114`. Its stores are to its own stack frame; it does
not dereference the supplied lock pointer for a write and does not use the
packed state as an address or length.

The only residual concern is a very small implementation window: the atomic
increment occurs before the returned old value is tested, so a wrapped word is
briefly published before the non-returning failure path. Static evidence does
not show a second consumer can exploit that window, and reaching the terminal
count would require approximately 16,384 nested shared acquisitions on one
VM-entry lock. This is a hardening-quality question, not evidence of a usable
kernel R/W primitive.

### VM-object counters

The new paths terminate in assertion/logging code after detecting wrap or
underflow. No removed bounds check, new user pointer dereference, uninitialized
length, or new indirect call was observed in the inspected regions.

## 4. Reachability and privilege boundary

The IOGPU resource-group path is driver code reachable through the IOGPU user
client on devices where the relevant service and selector are available to a
sandboxed process. On the pinned MiPhone, the historical trigger is blocked by
the capacity gate before the vulnerable table initialization.

The VM lock and VM-object paths are kernel-internal VM operations. Ordinary
userland can invoke VM syscalls and create mappings, so the surrounding
functions are not inherently kernel-only. However, the overflow conditions are
internal lock/counter states, not direct syscall arguments. A sandboxed caller
would need to drive the VM object or one VM entry through the required number
of nested operations; no direct user-controlled lock-word or counter write was
found.

The attached MiPhone remained on 24A446, while the new VM lock diagnostic is a
27.2-era B-only function. The bounded SSH identity check reached the device's
SPBY interpreter and confirmed the existing `uid=501` banner; it did not run a
counter-overflow trigger.

## 5. Code-level breakdown

### IOGPU 24A446

Function: `0xfffffff00997a4d0 .. 0xfffffff00997a6d8` in the IOGPUFamily slice.

Relevant sequence:

```asm
mov  x21, x2
cmp  w2, #0x3f
b.hi valid_capacity
mov  w8, #0x40
...  log "newResourceGroup bad initial capacity: %d"
...  return failure
valid_capacity:
sub  w8, w21, #1
tst  w21, w8
b.eq power_of_two_capacity
```

The same sequence is present at `0xfffffff0099b7020` in 24B119 and at the
corresponding IOGPU function in 24B156.

### VM entry shared-lock helpers

The old A446 functions are `0xfffffff00a369abc` and `0xfffffff00a369b3c`.
Their B replacements are `0xfffffff00a3aa600` and `0xfffffff00a3aa698`.

The added overflow test in the first B helper is:

```asm
mov  w8, #0x40000
ldadd w8, w8, [x2]        ; old packed word returned in w8
ldapr wzr, [x2]
mvn  w9, w8
tst  x9, #0xfffc0000
b.eq overflow_failure
```

The second helper has the analogous dynamic-add form:

```asm
mov  w8, #0x40000
ldadd w8, w1, [x0]        ; old packed word returned in w1
ldapr wzr, [x0]
mvn  w8, w1
tst  x8, #0xfffc0000
b.eq overflow_failure
```

`overflow_failure` calls `0xfffffff00aabe6e0`, whose only data stores are to
its local stack frame before the common assertion/logging call. The helper is
referenced from the two fast paths and from the VM-entry slow path; direct
branch sites include `0xfffffff00a3aa694`, `0xfffffff00a3aa728`, and
`0xfffffff00aabe9b8`.

### VM-object request counter

Replacement function: A `0xfffffff00a2f1118` → B `0xfffffff00a33151c`.

The new request-counter guard is at B `0xfffffff00a3315a4` through
`0xfffffff00a3315d8`:

```asm
ldr  w8, [x19, #0xe8]
add  x8, x8, #1
str  w8, [x19, #0xe8]
lsl  x9, x8, #0x1f
cmp  x8, x9, asr #31
b.eq overflow_failure
```

The function also contains the existing 16-bit counter guards, including the
`strh`/`cmp`/`b.hs` sequences that route to the `paging_end` underflow blocks.

## 6. Next inspection targets

To independently validate reachability without turning this into a kernel-write
payload, the next static targets are:

1. The exact vtable or call-chain entry that reaches the VM-entry lock helpers
   from `vm_map`, `vm_map_remap`, and `vm_fault`; verify whether any user
   operation can retain one entry for enough nested shared acquisitions.
2. The structure definition or field map for the VM-entry packed lock word:
   identify bits `0xfffc0000`, the owner/waiter bits, and the lifetime rule for
   the `vm_entry` pointer passed to the diagnostic helper.
3. `vm_object_pl_req_begin` callers at B call sites
   `0xfffffff00a33139c`, `0xfffffff00a332890`, `0xfffffff00a371448`,
   `0xfffffff00a37db78`, `0xfffffff00a37ded0`, and `0xfffffff00a380130`;
   classify which are pager, UPL, memory-object, or user-triggerable paths.
4. The B-only compressor segment-limit guard at
   `0xfffffff00aaba7b0`; it is likely boot/configuration-time hardening and
   should be kept separate from the VM lock path unless a post-boot caller is
   found.
5. The IOGPU callers immediately above `newResourceGroup` and the selector
   argument marshalling, to rule out a second constructor that initializes the
   counted map without passing through the guarded function.

## Current conclusion

Neither lead currently supplies a verified kernel read/write primitive on
MiPhone. The IOGPU bitmap bug is patched before the 24A446 target, and the VM
lock/object changes are overflow hardening that terminates in assertion paths.
The reported “VM Lock Overflow 3/3” result remains unconfirmed locally because
the supplied reproduction artifact was not present in the repository and the
MiPhone does not run the 27.2-era kernel containing the new diagnostic helper.
