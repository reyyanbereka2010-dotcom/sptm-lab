# G5 fcntl output-provenance audit — three scoped clean negatives

<!--
[INPUT]: depends on the 24A446 decompressed kernelcache, exact ARM64
        disassembly of fcntl function `0xfffffff00a712b84`, and the matching
        XNU fcntl and code-signing structures.
[OUTPUT]: classifies copyout sites `0xfffffff00a7169d4`,
          `0xfffffff00a716d50`, and `0xfffffff00a714f3c` as scoped clean
          negatives for app-openable source provenance and over-length
          copyout on the enumerated 24A446 dispatch routes.
[POS]: host-only source-provenance audit for the G5 kern-rw triage. It does
       not claim a device result or an arbitrary kread/kwrite primitive.
-->

Date: 2026-11-23
Target: iPhone SE (3rd generation), iOS 27.0.1, kernelcache `24A446`
Kernelcache SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`
Device action: none. MiPhone was not contacted, flashed, updated, restored,
rebooted, or moved into recovery.

## Question

Determine whether the three fcntl-family `x0=mem` rows in the exact function
`0xfffffff00a712b84` can select an attacker-controlled kernel source or pass a
copy length larger than the source storage.

## `0xfffffff00a7169d4` — `F_ADDFILESIGS_INFO` bounded response

The exact path first requires the returned signature object and checks the
caller-provided structure size before reaching either copyout:

```text
ldr   x19, [sp, #0x108]       ; validated code-signing object
...
cmp   x8, #0x38               ; sizeof(user_fsignatures)
b.lo  skip-output
cbz   x19, skip-output
add   x0, x19, #0x58           ; cs_blob.csb_cdhash
add   x1, user_arg, #0x20      ; user_fsignatures.fs_cdhash
mov   w2, #0x14                ; 20 bytes
bl    copyout
...
ldr   x8, [x19, #0xa0]         ; build-specific hash-type source
ldrb  w8, [x8]
str   w8, [sp, #0x110]
add   x0, sp, #0x110
add   x1, user_arg, #0x34      ; user_fsignatures.fs_hash_type
mov   w2, #4
bl    copyout
```

The matching XNU path defines `F_ADDFILESIGS_INFO` as the code-signature
information response. It copies `blob->csb_cdhash` with the fixed
`USER_FSIGNATURES_CDHASH_LEN` of 20 and copies a local four-byte `hashtype`
value. The `cs_blob` layout places `csb_cdhash` at offset `0x58`, matching the
binary source expression. The user structure places `fs_cdhash` at `0x20` and
`fs_hash_type` at `0x34`, matching both destinations.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The first source is a fixed field in a
validated code-signing object. The second source is a four-byte local scalar.
The requested structure size gates both writes, and neither the source pointer
nor either copy length comes from user memory.

## `0xfffffff00a716d50` — generic fcntl ioctl output buffer

The exact call is the binary equivalent of the generic fcntl path's final
output copy:

```text
sxtw  x1, w24                ; ioctl command
mov   x2, x19                ; data buffer
...
bl    VNOP_IOCTL
...
tbz   w24, #0x1e, no-copy    ; IOC_OUT gate
cbz   x22, no-copy           ; zero-size gate
mov   x0, x19
ldr   x1, [sp, #0x30]        ; user argument
mov   x2, x22                ; encoded ioctl size
bl    copyout
```

The matching XNU implementation derives `size` from `IOCPARM_LEN(cmd)` and
rejects values greater than `IOCPARM_MAX`. It uses a zeroed 128-byte stack
buffer when `size <= 128`, and otherwise allocates `size` bytes with
`kalloc_data`. The `VNOP_IOCTL` call receives that same buffer. The output
copy uses the same `size`, and the heap buffer is freed with the same size
after the copy.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is either the bounded
stack buffer or the allocation whose size equals the copy length. The command
can select the ioctl family, but it cannot select a kernel address or decouple
the output length from the storage extent.

## `0xfffffff00a714f3c` — `F_TRANSCODEKEY`: scoped clean negative

The remaining fcntl row initializes a `cp_key_t` response with a 128-byte
kernel allocation and calls `VNOP_IOCTL` with command `F_TRANSCODEKEY` (`0x4b`).
The provider can change the one-byte `len` field before the caller copies the
key to the user destination. The exact 24A446 caller bounds that length before
the final copy:

```text
ldr   w8, [sp, #0x40]       ; provider-produced length
adds  w1, w8, #0x3f         ; overflow guard
b.hs  error
...
mov   w8, #0x1400           ; a7f1e8c maximum encoded request
cmp   w1, w8
b.hi  error
...
ldr   x0, [sp, #0x48]       ; provider-produced source pointer
ldr   x1, [sp, #0x38]       ; user destination
ldr   w2, [sp, #0x40]       ; final copy length
bl    copyout
```

The arithmetic gives `len <= 0x13c1` at this caller, so the length is not
unbounded. This arithmetic alone does not prove that the fixed 128-byte
allocation is large enough for every provider-produced length. The provider
reachability review below is therefore required before assigning a verdict.

The known provider families narrow the dispatch boundary. APFS and LIFS reject
command `0x4b`; tmpfs accepts only command `0x33` and therefore rejects it.
The built-in ARM64 block-device table has 24 `NO_BDEVICE` entries. The XNU
memory-device block handler is installed dynamically only for a privileged
memory-device path and its command switch contains no `0x4b` case. The
24A446 host census contains 2,439 cdevsw-shaped entries; scanning each unique
`d_ioctl` body found no exact `0x4b` command branch. These are clean negatives
for the enumerated block and character device branches, not for the unresolved
indirect filesystem callback.

The complete `vnop_ioctl_desc` census adds the remaining built-in dispatch
shapes. The `deadfs` implementation at `0xfffffff00a44c5c0` checks the vnode
lock state. A stable dead vnode returns `EBADF`. During an operation-state
transition, the VCALL loads the pre-existing vnode operation vector; it does
not create a new provider or source pointer. The forwarded provider is already
covered by the filesystem and device inventory above.

The `fifo` implementation at `0xfffffff00a44cc40` forwards the command to the
socket ioctl path. The 24A446 `_soioctl` body at `0xfffffff00a796800` reaches
`sflt_ioctl` at `0xfffffff00a7e6834` only when `so_filt` is populated, then
dispatches to protocol control. The socket-filter registration wrappers at
`0xfffffff00a7e95fc` and `0xfffffff00a7e9b4c` are the only callers of the
common registration body at `0xfffffff00a7e9608`; a full kernel and kext
reference scan found no direct caller or data/GOT reference to either wrapper.
Therefore this pinned image has no registered filter callback that can mutate
`cp_key_t` on the FIFO route. Attaching an already-registered filter cannot
populate an empty registration set.

The 30 unique `pru_control` bodies in the 24A446 image contain no exact `0x4b`
command branch. The not-supported default returns `EOPNOTSUPP`. The
`specfs`/`devfs` implementation at `0xfffffff00a44e78c` is the cdevsw/bdevsw
path already covered above, and the `err_ioctl` implementation at
`0xfffffff00a433254` returns a fixed error. The enumerated app-openable routes
therefore do not successfully mutate the fixed key allocation or produce a
provider length that reaches the final copyout.

This is a scoped clean static negative for the exact 24A446 row's app-openable
provider dispatch and source provenance. It does not claim facts about a
hypothetical post-boot kernel state outside the pinned image.

## `0xfffffff00aa41534` — indirect provider output — scoped clean negative

The final source is `[sp+0x48]`, the destination is `[sp+0x38]`, and the
length is `[sp+0x40]`. The upstream response-builder call uses a maximum
output buffer of `0x400`. The later allocator gate rejects any request whose
rounded length exceeds `0x1400`, and the buffer helper checks the destination
object capacity before its internal copies. A separate source-object helper
also checks source offset plus source length against the object capacity.

This closes the over-length question for the exact row, but not source
selection by itself: the final source pointer comes from a kernel-global
provider table and an authenticated callback. No user-supplied kernel address
is passed directly to `copyout`.

The provider-table boundary is now pinned to the 24A446 image. The consumer
loads the provider count from `0xfffffff007c6f11c` and the provider array from
`0xfffffff007c6f128`. Kernel initialization at
`0xfffffff00aa72524` clears the table metadata and publishes the array
pointer. The registration routine at `0xfffffff00aa3894c` inserts a provider
object into that array and increments the count. The only four authenticated
import slots that target this registration routine belong to
`com.apple.security.AKSAnalytics`, `com.apple.security.AppleImage4`,
`com.apple.driver.AppleMobileFileIntegrity`, and `com.apple.security.sandbox`.
Each importer has one call site in its own kernel component, and the call
sites pass static component-owned objects. No app binary, syscall path, or
user-controlled pointer reaches the registration routine in this image. This
is a clean negative for caller-controlled provider-table insertion.

The callback slots for the four registered objects are also bounded in the
24A446 image. The AKSAnalytics, AppleImage4, and sandbox objects point to
component-owned method tables whose `+0x158` callback slots are zero. The AMFI
object is initialized by its component and supplies the one live callback at
`0xfffffff008ed96d4`. The caller initializes `[sp+0x40]` and `[sp+0x48]` to
zero before dispatch. The AMFI callback passes those two pointers through its
`0xfffffff008edab40` result path into
`0xfffffff008edb134`; that routine saves the pointers but never dereferences
them for a store before returning. The fallback helpers
`0xfffffff00aa3820c` and `0xfffffff00aa382e8` only lock and unlock the provider
table; they do not populate the output pair. Therefore the registered
provider set does not produce a non-zero source/length pair for the
`aa41534` copyout branch in this pinned image.

This is a scoped clean negative for attacker-selected source provenance and
over-length disclosure at the exact `aa41534` row. It is independent of the
`F_TRANSCODEKEY` closure above.

A new no-flash device schedule was attempted after this trace. CoreDevice
reported MiPhone unavailable for all 60 reachability attempts, and the helper
then produced `LAUNCH-FAIL` without starting the app. This is a harness-gated
result, not a clean device negative and not evidence of survival or
disclosure. Receipt: `results/iosurface_reclaim_miphone_2026-11-18/devruns/ios1_hammer64_pregap5_2026-11-23/devrun.log`.

## Boundary

The three fcntl rows and the `aa41534` provider row are scoped clean negatives
for the enumerated 24A446 routes. No row provides a demonstrated
attacker-selected kernel source address, an arbitrary copy length, or a write
direction. No device test was justified by this provenance result.

```text
kread backend: NONE
kwrite backend: NONE
arbitrary kread: NOT DEMONSTRATED
arbitrary kwrite: NOT DEMONSTRATED
```

