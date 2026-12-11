# G5 `copyout` memory-origin triage — eighty-nine scoped clean negatives

<!--
[INPUT]: depends on the 24A446 decompressed kernelcache, the existing
        `alloc_undersize.py` copyout data-flow, Capstone ARM64 disassembly,
        and the prior copyout-source review.
[OUTPUT]: records the 89 `x0=mem` source origins that the allocator pass could
        not classify, with exact call-site evidence for all 89 rows.
[POS]: host-only source-provenance triage for the kern-rw module. It does not
       claim arbitrary kread or kwrite without a caller-selected address and
       a device oracle.
-->

Date: 2026-11-23
Target: iPhone SE (3rd generation) kernelcache `24A446`
Device action: none. MiPhone was not contacted, flashed, updated, restored,
rebooted, or moved into recovery.

## Question

The G5 copyout trace classified 89 of 550 sites as `x0=mem`. This means the
kernel source passed to `copyout` was loaded from memory, but the first pass did
not preserve enough address provenance to classify the source. Triage the
highest-signal origins and determine whether the call has both an attacker-
selected kernel source and an attacker-controlled disclosure length.

## Coverage

The 89 memory-origin rows were extracted from the existing copyout trace and
their load instructions were disassembled in the containing function. The load
base distribution was:

| Load base | Rows | Initial interpretation |
|---|---:|---|
| `sp` (`ldr`/`ldp`) | 42 | Stack-held internal records or saved state. |
| `x0` | 12 | Incoming object or record field; requires caller/provenance review. |
| `x8` | 9 | Derived object/global state. |
| `x19` | 8 | Callee-held object or record state. |
| `x21`/`x24` | 6 | Derived object or table state. |
| `x20`/`x22`/`x25` | 6 | Derived object or table state. |
| Other registers | 6 | `x10`, `x12`, `x23`, `x27`, and `x28`. |

The following eighty-nine rows were selected because their source pointer is loaded
from an object or record rather than directly from a simple stack return path.

Address note: the two earlier mapping headings `0xfffffff00a2ce088` and
`0xfffffff00a2ce174` name their containing function starts. The exact
`copyout` call sites are `0xfffffff00a2ce160` and
`0xfffffff00a2ce220`. The later-investigation list below uses exact
`copyout` call-site addresses for every row.

## Exact call-site review

### `0xfffffff00a7d28b8` — exact bounded negative

The source starts as an incoming object pointer. The function selects an
internal source range from the object, then loads the copyout source from
`[x0, #0x10]`. Before the `copyout`, it checks:

```text
cmp    x10, x0          ; source is not below the lower bound
b.hi   brk
add    x10, x0, #0x10
cmp    x10, x9           ; source plus fixed object size is not above upper bound
b.hi   brk
...
sub    x9, x9, x0       ; remaining source range
cmp    x9, x8           ; requested length <= remaining range
b.lo   brk
mov    x2, x8
bl     0xfffffff00a3ada3c
```

The caller-supplied length is reduced to the checked range before the copy.
Every failing range condition reaches `brk #0x5519` before `copyout`. This is a
**clean static negative for an over-read and arbitrary source selection at this
exact site**. It does not establish a kernel read primitive.

### `0xfffffff00a5467c8` — exact bounded negative

The source and upper endpoint are loaded from the internal record pair
`[x21, #0x18]`. The function computes the available source range and compares
the requested copy length against it:

```text
ldp    x0, x8, [x21, #0x18]
subs   x8, x8, x0
ccmp   x8, x2, #0, hs
b.hs   0xfffffff00a5467c4   ; safe copyout path
brk    #0x5519              ; invalid range or length
mov    x1, x23
bl     0xfffffff00a3ada3c
```

The `b.hs` path is reachable only when the available range is at least the
requested length. This is a **clean static negative for an over-read at this
exact site**. The source remains an internal record-derived pointer, not an
attacker-selected address.

### `0xfffffff00a756720` — clean static negative for arbitrary source selection

The source is formed as `x8 + 0x90`, where `x8` is loaded from
`[x0, #0x5f0]`. The selector index in `w1` is bounded by `w1 <= 6`, and the
copy length comes from a fixed kernel table. The function passes the original
`x2` as the user destination:

```text
cmp    w1, #6
b.hi   error
ldr    x8, [x0, #0x5f0]
...
add    x0, x8, #0x90
mov    x1, x2
mov    x2, x19
bl     0xfffffff00a3ada3c
```

The direct caller at `0xfffffff00a7ec6e0` obtains the object in `x21` from
internal lookup calls before invoking this function. The handler then uses
only the object field or its own stack buffer as the kernel source. The user
argument in `x2` is copied to the destination register `x1`; it is not used as
the source. The copy length is selected from a fixed kernel table indexed by
the bounded selector. The fallback path copies from `sp + 8`, also with a
table length.

This is a **clean static negative for attacker-selected source selection at
this exact direct caller**. It is not a negative for an unrelated corruption
of the object field, and it does not establish a kernel read primitive.

### `0xfffffff00a760de0` — clean static negative for arbitrary source selection

The source, user destination, and length are all fields of the same internal
record:

```text
ldr    w2, [x19, #0x28]
ldr    x1, [x19, #0x18]
ldr    x0, [x19, #8]
bl     0xfffffff00a3ada3c
```

The record layout matches the local XNU `sysdoproc_args` structure used by the
`KERN_PROC` sysctl path:

```text
struct sysdoproc_args {
    size_t       buflen;        // [0x00]
    void        *kprocp;        // [0x08]
    boolean_t    is_64_bit;     // [0x10]
    user_addr_t  dp;            // [0x18]
    size_t       needed;        // [0x20]
    unsigned int sizeof_kproc;  // [0x28]
    int         *errorp;        // [0x30]
    int          uidcheck;      // [0x38]
    int          ruidcheck;     // [0x3c]
    int          ttycheck;      // [0x40]
    int          uidval;        // [0x44]
};
```

The 24A446 function uses those fields in the same way as the local source:
it compares `buflen` with the fixed `sizeof_kproc`, zeroes and fills the
kernel record from a selected process, then calls `copyout(kprocp, dp,
sizeof_kproc)`. On success it advances `dp` and reduces `buflen` by the same
fixed size. The local `sysctl_prochandle` initializes `kprocp` to a stack-held
`user64_kinfo_proc` or `user32_kinfo_proc`, initializes `dp` from the user
`oldptr`, and sets `sizeof_kproc` from the compile-time structure size.

This is a **clean static negative for attacker-selected source selection at
this exact `KERN_PROC` callback path**. The user controls the destination and
available output capacity. The source is a zeroed, sanitized, fixed-size
process record. This does not establish a kernel read primitive and does not
close unrelated `KERN_PROC` producer paths.

### `0xfffffff00a224814` — clean static negative for bounded voucher recipe copyout

The call site is the voucher-recipe Mach trap's first copyout. The source is
the local or heap-backed `krecipe` buffer, and the length is the returned
recipe size:

```text
mov    x0, x22          ; krecipe
ldr    x1, [x21, #0x10] ; user recipe destination
mov    x2, x20          ; returned sz
bl     0xfffffff00a3ada3c
```

The local XNU source bounds the initial size against
`MACH_VOUCHER_ATTR_MAX_RAW_RECIPE_ARRAY_SIZE`, allocates `krecipe` at that
size when the stack limit is exceeded, and asserts `sz <= max_sz` before the
copyout. The source is therefore a kernel-owned bounded recipe buffer. User
input selects the user buffer and the maximum requested recipe size; it does
not select an arbitrary kernel source address. This is a **clean static
negative at this exact voucher trap copyout**.

### `0xfffffff00a224ba4` — clean static negative for bounded dyld-notify copyout

The source is the stack-held local port-name array at `sp - 0x80`. The
24A446 path derives the copy length from the number of active entries and
rejects counts at or above nine before this call:

```text
ldr    x1, [x8]          ; user names destination
lsl    x2, x9, #2        ; copyout_count * sizeof(mach_port_name_t)
cmp    w9, #9
b.hs   error
sub    x0, x29, #0x80    ; local copyout_names array
bl     0xfffffff00a3ada3c
```

The local XNU source uses `copyout_names[DYLD_MAX_PROCESS_INFO_NOTIFY_COUNT]`
and checks `user_names_count >= copyout_count` before copying. The source is a
fixed local array populated from validated port names, and the length is
bounded by the array capacity. This is a **clean static negative at this
exact dyld-notify copyout**. It does not close unrelated IPC port copyout
paths.

### `0xfffffff00a2ce160` — clean static negative for bounded corpse-info mapping
`0xfffffff00a2ce088` is the containing function start.

The call site is the 24A446 implementation of the `task_map_corpse_info_64`
Mach routine. It obtains the source from the selected corpse task's validated
`corpse_info` descriptor, allocates a new mapping in the target task, and then
copies a fixed `0xc000` bytes into that mapping:

```text
ldr    x20, [sp, #8]      ; newly allocated target-task mapping
mov    x0, x19            ; validated corpse-info source
mov    x1, x20            ; target-task mapping
mov    w2, #0xc000        ; CORPSEINFO_ALLOCATION_SIZE
bl     0xfffffff00a3ada3c
str    x20, [x22]         ; returned mapped address
str    x23, [x21]         ; returned fixed size
```

The local XNU implementation first rejects a null task, a corpse target, a
null corpse task, or a non-corpse source task. It then obtains the source with
`kcdata_memory_get_begin_addr(corpse_task->corpse_info)`. The helper
`task_map_kcdata_64` allocates the destination in `task->map` and copies the
fixed `CORPSEINFO_ALLOCATION_SIZE` value. The source is therefore selected by
the kernel's corpse-task object and its KCDATA descriptor, not by a user
address. This is a **clean static negative for arbitrary source selection at
this exact corpse-info mapping site**. It does not classify the contents of a
corpse record as a new arbitrary-read primitive.

### `0xfffffff00a2ce220` — clean static negative for bounded KCDATA mapping
`0xfffffff00a2ce174` is the containing function start.

The sibling call site is the 24A446 implementation of
`task_map_kcdata_object_64`. It obtains the source from a validated KCDATA
object, allocates a new target-task mapping, and copies a fixed `0x5000`
bytes:

```text
ldr    x20, [sp, #8]      ; newly allocated target-task mapping
mov    x0, x19            ; validated KCDATA source
mov    x1, x20            ; target-task mapping
mov    w2, #0x5000        ; BTINFO_ALLOCATION_SIZE
bl     0xfffffff00a3ada3c
str    x20, [x22]         ; returned mapped address
str    x23, [x21]         ; returned fixed size
```

The local XNU implementation rejects an invalid target task or null KCDATA
object, obtains the source from `kcdata_obj->ko_data`, and passes the fixed
`BTINFO_ALLOCATION_SIZE` to the same bounded mapping helper. User input can
select a valid KCDATA object and receives a new mapping, but it cannot supply
the source address or the copy length. This is a **clean static negative for
arbitrary source selection at this exact KCDATA mapping site**.

### `0xfffffff00a7d12b8` — clean static negative for bounded receive-address copyout

The call site is the receive path's `copyout_sa` operation. The source is the
socket protocol's returned `sockaddr` object. The 24A446 code rejects a null
source, reads the source `sa_len`, clamps the requested user name capacity to
that length, and then calls `copyout`:

```text
ldr    x0, [x22]          ; kernel sockaddr returned by receive
cbz    x1, no-address
ldrb   w26, [x0]          ; source sa_len
cmp    w8, w26            ; user capacity versus sa_len
csel   w2, w8, w26, lo    ; copy min(capacity, sa_len)
bl     0xfffffff00a3ada3c
```

The local XNU `recvit` implementation passes the address returned by
`pru_soreceive` to `copyout_sa`. User input selects the destination and the
capacity in `msg_namelen`; it does not select the kernel source address. The
source-plus-`0xff` wrap check is also present before the copy. This is a
**clean static negative for attacker-selected source selection at this exact
receive-address copyout**. It does not close every protocol-specific receive
producer.

### `0xfffffff00a7d15a0` — clean static negative for bounded ancillary-data copyout

The call site is the ordinary `copyout_control` branch for a socket control
message. The source is the current kernel mbuf's `cmsghdr` record. Before the
copy, the function validates the mbuf record extent, aligns `cmsg_len`, and
selects a copy length no larger than both the aligned record size and the
remaining user control-buffer length:

```text
ldp    w10, w9, [x26]     ; cmsg_len and cmsg_level from kernel mbuf
add    w10, w10, #3
and    w19, w10, #0xfffffffc
cmp    w24, w19            ; mbuf extent contains aligned record
b.lo   invalid
cmp    w27, w19            ; remaining user length
csel   x20, x27, x19, lo   ; bounded to user remainder or record size
mov    x0, x26             ; current kernel control record
mov    x1, x25             ; user control destination
mov    w2, w20
bl     0xfffffff00a3ada3c
```

The local XNU implementation obtains `cp` from `mtod(m, struct cmsghdr *)`,
checks `cp_size <= buflen`, and uses `tocopy = min(len, cp_size)` before this
copy. The source is kernel-produced ancillary data in a validated mbuf, not a
user-selected kernel address. This is a **clean static negative for
attacker-selected source selection at this exact ancillary-data copyout**.

### `0xfffffff00a7d3224` — clean static negative for `getsockname` copyout

The source is the address returned by the socket protocol's `pru_sockaddr`
callback, followed by the socket-filter `getsockname` path. The code checks
the source, reads its `sa_len`, clamps the user-provided capacity, and copies
only the bounded sockaddr bytes. The user controls the destination and
capacity, not the kernel source address. This matches the local XNU
`getsockname` call to `copyout_sa` after `pru_sockaddr` and filter processing.

This is a **clean static negative for attacker-selected source selection at
this exact `getsockname` copyout**. It does not close a malformed or corrupt
socket object supplied by an unrelated kernel bug.

### `0xfffffff00a7d3398` — clean static negative for `getpeername` copyout

The sibling site is the `getpeername` path. The source comes from the socket
protocol's `pru_peeraddr` callback and the socket-filter `getpeername` path.
The code checks the source, reads `sa_len`, clamps the requested user
capacity, and copies only the bounded sockaddr bytes. The user controls the
destination and capacity, not the kernel source address.

This is a **clean static negative for attacker-selected source selection at
this exact `getpeername` copyout**. It does not close a malformed or corrupt
socket object supplied by an unrelated kernel bug.

### `0xfffffff00a7eabc0` — clean static negative for bounded process-list copyout

The call site is the `proc_listpids` output copy. The source is the temporary
kernel PID array allocated for the bounded process count, and the copy length is
the number of entries actually written multiplied by `sizeof(int)`:

```text
ubfiz   x21, x28, #2, #0x20   ; n * sizeof(int)
ldr     x22, [sp, #8]         ; kbuf
ldr     x1,  [sp, #0x18]      ; user buffer
mov     x2,  x21              ; n * 4
bl      0xfffffff00a3ada3c
```

The surrounding path caps the process count by `buffersize / sizeof(int)`,
allocates `numprocs * sizeof(int)`, and stops filling when `n == numprocs`.
Therefore the copied range is contained in the zeroed kernel allocation, and
the user-controlled buffer size cannot become an arbitrary source address or a
length larger than the allocation. This is a **clean static negative for
undersized-source and arbitrary-source behavior at this exact process-list
copyout**.

### `0xfffffff00a7ef924` — clean static negative for bounded internal-record copyout

The call site copies from an internal object buffer at `[x8, #0x110]`. The
length is taken from `w8` only after the surrounding compare and zero checks:

```text
cmp     w9, w8              ; requested count versus available count
b.hs    no-copy-or-error
cbz     w8,  no-copy
mov     w2,  w8              ; checked count
ldr     x0,  [x8, #0x110]   ; object-owned source buffer
bl      0xfffffff00a3ada3c
```

The adjacent helper limits the requested count against the fixed allocation or
record capacity before this copyout, and the call uses that checked count
rather than the raw caller value. The source is an internal object buffer, not
a caller-selected kernel address. This is a **clean static negative for
undersized-source and arbitrary-source behavior at this exact copyout**.

### `0xfffffff00a7d1f94` — clean static negative for fixed `recvmsg_x` header copyout

The call site copies the selected `recvmsg_x` header representation back to
the user's header array:

```text
ldr     x1, [sp, #0x30]     ; user header-array destination
mov     x0, x23              ; stack-held msghdrx32/64
mov     x2, x25              ; fixed header size
bl      0xfffffff00a3ada3c
```

The 24A446 function selects either the 32-bit or 64-bit stack header and sets
the size to the corresponding fixed structure size (`0x38` or `0x20`). Both
stack representations are zero-initialized before their fields are filled, and
the local XNU `recvmsg_x` implementation copies exactly that selected header
size to `src + i * size_of_msghdrx`. User input selects the destination array
and bounded count, not a kernel source address or arbitrary copy length. This
is a **clean static negative for arbitrary source and arbitrary length at this
exact `recvmsg_x` copyout**.

### `0xfffffff00a7d77f8` — clean static negative for capped `getpeername` record copyout

The call site is a `getpeername` output branch. The source is an internal
socket record at `x20 + 0x364`; the requested output length is capped to `0x10`
before the copy:

```text
add     x8, x20, #0x364     ; socket-owned source record
ldr     x9, [x1, #0x18]     ; requested length
mov     w10, #0x10
csel    x2, x9, x10, lo     ; min(requested, 0x10)
ldr     x9, [x1, #0x10]     ; user destination
mov     x0, x8
mov     x1, x9
bl      0xfffffff00a3ada3c
```

The source is derived from the validated socket-side object, and the copy
length cannot exceed the fixed record capacity. The user controls the
destination and requests at most a bounded prefix. This is a **clean static
negative for arbitrary source and arbitrary length at this exact `getpeername`
copyout**.

### `0xfffffff00a2cf160` — clean static negative for bounded KCDATA data copyout

The call site is the non-compressed branch of `kcdata_push_data`. The source is
the kernel-owned `input_data` argument, the destination is the address returned
by `kcdata_get_memory_addr`, and the length is the same 32-bit `size` used to
reserve the KCDATA item:

```text
mov     x0, x20              ; input_data
mov     x2, x19              ; checked item size
bl      0xfffffff00a3ada3c
```

The local XNU implementation obtains the destination only after
`kcdata_get_memory_addr` accepts the item header and available-buffer checks.
The copyout branch is selected by `KCFLAG_USE_COPYOUT`; the available
production stackshot and corpse paths initialize their descriptors with
`KCFLAG_USE_MEMCOPY`, while the copyout flag appears only in test scaffolding
in the available source. The exact site therefore has no app-selected kernel
source address or arbitrary copy length. This is a **clean static negative for
arbitrary source and arbitrary length at this KCDATA data-copy site**. The
generic `kcdata_memcpy` entry remains open because it is shared by other
internal callers.

### `0xfffffff00a2cf27c` — clean static negative for bounded KCDATA array copyout

The call site is the non-compressed branch of `kcdata_push_array`. The source
is the kernel-owned array argument, and the length is the 32-bit product
`count * size_of_element` used both for the KCDATA record size and the copy:

```text
mul     w19, w3, w2          ; total_size = count * element_size
...
mov     x0, x20              ; input_data
mov     x2, x19              ; total_size
bl      0xfffffff00a3ada3c
```

The destination is returned only after the KCDATA header and buffer-capacity
checks. An overflowing 32-bit product reduces the copied byte count; it does
not enlarge it beyond the value used for the destination reservation. The
source is an internal KCDATA caller argument, not a user-selected kernel
address. This is a **clean static negative for arbitrary source and
over-length copyout at this exact KCDATA array site**. The generic helper and
its other callers remain open.

### `0xfffffff00a2cf3c4` — clean static negative for bounded compression-window copyout

The call site is the final copy-back in `kcdata_compression_window_close`.
The source is `space_start`, the scratch region immediately after the current
KCDATA end. The copy length is the compressor's `wrote` value:

```text
space_start = data->kcd_addr_end
max_size = kcdata_compression_bound(total_size)
kcdata_do_compress(..., space_start, max_size, &wrote, ...)
copyout(space_start, cd->kcd_cd_mark_begin, wrote)
```

Before compression, the function proves that `max_size` fits in the remaining
KCDATA buffer. The compressor receives that bound as its output capacity, and
the copy length is the returned number of bytes written. The source therefore
stays inside the scratch allocation and the destination is the earlier
KCDATA-window mark. This is a **clean static negative for arbitrary source and
arbitrary length at this exact compression-window copyout**.

### `0xfffffff00a6ff3ec` — clean static negative for bounded kdebug thread-map copyout

The call site is `kdbg_copyout_thread_map`. The source is the kernel-owned
thread map pointer, and the copied length is `kd_mapcount * sizeof(kd_threadmap)`:

```text
ldr     x8, [x20, #0xd50]   ; thread-map count
lsl     x2, x8, #5           ; map_size = count * 0x20
ldr     x8, [x1]             ; user buffer capacity
cmp     x8, x2
b.hs    copyout
ldr     x8, [x21, #0xd40]   ; kd_mapptr
mov     x1, x0               ; user buffer
bl      0xfffffff00a3ada3c
```

The local XNU implementation computes the same `map_size`, rejects a user
buffer smaller than the complete map, and obtains `kd_mapptr` from the
kernel-owned live thread map. The allocation uses the same count and element
size, with checked multiplication before allocation. This is a **clean static
negative for arbitrary source and over-length copyout at this exact kdebug
thread-map site**. It does not close unrelated kdebug copyout paths.

### `0xfffffff00a47a978` — clean static negative for bounded bridge DHCP-list copyout

The call site is the bridge DHCP XID-list ioctl. The kernel snapshots the
entry count, allocates `sizeof(struct ifbrdxe) * count`, and limits the fill
length to the smaller of the user request and that allocation:

```text
buflen = sizeof(struct ifbrdxe) * count
len = min(dxl->ifbdl_len, buflen)
bridge_dhcp_xid_entry_out(..., &len)
copyout(outbuf, user_addr, count * sizeof(struct ifbrdxe))
```

The local XNU fill helper stops before writing when the remaining `len` is
smaller than one record, increments `count` only after writing a complete
record, and decrements the same bounded length. The final copy length is
therefore contained in the allocation even if the list changes while the
bridge lock is dropped for allocation. The source is the kernel-owned
temporary list buffer, not a user-selected kernel address. This is a **clean
static negative for arbitrary source and over-length copyout at this exact
bridge DHCP-list site**.

### `0xfffffff00a81f9d0` — clean static negative for bounded channel-info copyout

The call site is `__channel_get_info`. The function obtains the channel object
through the validated channel lookup, requires a non-null user destination,
and copies exactly `0x180` bytes from the channel's internal info field:

```text
ldr    w8, [x20, #0x10]    ; caller's output capacity
cmp    w8, #0x17f
b.ls   no-copy
ldr    x1, [x20, #8]       ; user destination
ldr    x0, [x22, #0x20]    ; channel-owned kernel record
mov    w2, #0x180
bl     0xfffffff00a3ada3c
```

The user controls the destination and must provide capacity for the fixed
record. The source is a field of the validated channel object, not a user
address, and the copy length is not user-controlled. This is a **clean static
negative for arbitrary source selection at this exact channel-info copyout**.

### `0xfffffff00a8353e8` — clean static negative for bounded channel-option copyout

The call site is `__channel_set_opt`. The function builds the response in a
zeroed stack record and caps the output length at `0x20`. Before the copyout,
the length and source/destination ranges are checked for wraparound and for
containment in their respective buffers:

```text
ldr    x8, [x19, #0x18]
mov    w9, #0x20
cmp    x8, #0x20
csel   x2, x8, x9, lo
sub    x0, x29, #0x80      ; zeroed stack response
...
bl     0xfffffff00a3ada3c
```

The alternate branch checks `source + length`, `destination + length`, and
the remaining source range before reaching the copy. The source is the local
stack response, not an attacker-selected kernel address. This is a **clean
static negative for arbitrary source selection at this exact channel-option
copyout**.

### `0xfffffff00a7d2d30` — clean static negative for arbitrary source selection

The source is loaded from `[x25, #8]`. The function rejects a null source,
limits the byte count with a minimum of two record-derived values, and checks
the source-plus-`0xff` arithmetic for wraparound before the copy:

```text
ldr    x0, [x25, #8]
cbz    x0, error
...
add    x9, x0, #0xff
cmp    x0, x9
b.hi   error
...
csel   w2, w8, w9, lo
bl     0xfffffff00a3ada3c
```

This sequence matches the `copyout_sa` contract in the available XNU source:
the source is a kernel-owned `struct sockaddr *` returned through the socket
receive path, the destination is the user `msg_name`, and the length is the
minimum of the user-provided name capacity and `sa_len`. In the surrounding
code, the message array is kernel-allocated and `psa` is populated by
`pru_soreceive`; user input controls the destination and capacity, not the
kernel source pointer.

The null check, source-plus-`0xff` wrap check, and minimum-length selection
are also present in the 24A446 disassembly. This is a **clean static negative
for attacker-selected source selection at this exact socket copyout site**.
It is not a negative for every socket protocol implementation.

### Task/corpse KCDATA output — eleven exact bounded negatives

The local XNU `bsd/kern/kern_exit.c` implementation identifies the following
branches as KCDATA task or corpse output. The source is a kernel-owned frame
buffer, stack record, or process field. The copy length is fixed, or it is the
same bounded frame count used to reserve the KCDATA item. The descriptor's
copyout branch does not turn the source into a user-selected kernel address.

| Exact copyout site | Local source contract | Length contract |
|---|---|---|
| `0xfffffff00a737040` | `TASK_CRASHINFO_UDATA_PTRS` from the kernel-allocated kqueue UDATA array | `num_knotes * sizeof(uint64_t)`; the caller caps `num_knotes` to `est_knotes + 32`, the allocation size is the same bound, and KCDATA reservation uses the same count |
| `0xfffffff00a73743c` | `TASK_BTINFO_BACKTRACE{,64}` from the kernel `btframes` buffer | `frame_count * sizeof(uintptr_t)`; `backtrace_user` is capped at `max_frames = 100` and reservation uses the same count |
| `0xfffffff00a737520` | `TASK_BTINFO_ASYNC_START_INDEX` from the local `idx` value | Fixed `sizeof(uint32_t)` |
| `0xfffffff00a73793c` | `TASK_BTINFO_PPID` from `p->p_ppid` | Fixed `sizeof(p->p_ppid)` |
| `0xfffffff00a737984` | `TASK_BTINFO_PROC_NAME` from `p->p_comm` | Fixed `sizeof(p->p_comm)` (`0x11` in this build) |
| `0xfffffff00a737bb0` | `TASK_BTINFO_UID` from `p->p_uid` | Fixed `sizeof(p->p_uid)` |
| `0xfffffff00a737bf0` | `TASK_BTINFO_GID` from `p->p_gid` | Fixed `sizeof(p->p_gid)` |
| `0xfffffff00a737d20` | `TASK_BTINFO_CRASH_COUNT` from `p->p_crash_count` | Fixed `sizeof(int)` |
| `0xfffffff00a737d60` | `TASK_BTINFO_THROTTLE_TIMEOUT` from `p->p_throttle_timeout` | Fixed `sizeof(int)` |
| `0xfffffff00a737db4` | `TASK_BTINFO_EXCEPTION_CODES` from the kernel exception-code array | `codeCnt * sizeof(mach_exception_code_t)`; arm64 defines `EXCEPTION_CODE_MAX = 2`, the caller requires two codes, and reservation uses the same product |
| `0xfffffff00a737ee0` | `TASK_BTINFO_THREAD_NAME` from the fixed local `threadname` array | Fixed `sizeof(threadname)` (`0x40`) |

These are **clean static negatives for arbitrary source selection and
over-length copyout at the eleven exact KCDATA sites**. The UDATA source is
kernel-allocated and the exception-code source is supplied by the kernel's
exception path. Neither branch accepts a user-selected kernel address.

### `kern.threadname` and `kern.procargs2` — three exact bounded negatives

The exact site `0xfffffff00a7600c0` is the `kern.threadname` sysctl read path.
The local XNU handler uses `strlen(ut->pth_name)` for the copy length. A thread
name is allocated as `MAXTHREADNAMESIZE` bytes, and the setter rejects a new
length above `MAXTHREADNAMESIZE - 1`. With `MAXTHREADNAMESIZE = 64`, the
copyout length is at most 63 bytes and the source remains the current
thread's kernel-owned name buffer.

The exact sites `0xfffffff00a761404` and `0xfffffff00a761414` are in the
`kern.procargs2` implementation. The first copies the four-byte argc value
from the local stack. The second copies the argument bytes from the temporary
kernel buffer populated by `vm_map_copy_overwrite` from the target task's user
stack. The local source constrains the user buffer to `ARG_MAX`, rounds the
kernel allocation from `argslen`, and selects either the full argument length
or the smaller user buffer length before the copyout. The source is therefore
kernel storage containing target-process user data, not an attacker-selected
kernel address.

These are **clean static negatives for arbitrary source selection and
over-length copyout at the three exact sites**. They do not establish a
kernel read primitive.

### `0xfffffff00a790390` — exact bounded negative

This copyout is in a request/response helper that chooses either a local stack
buffer or a kalloc buffer. The size field is a 13-bit value. Values below
`0x81` use the stack buffer whose capacity is `0x80`; values at or above
`0x81` allocate exactly the requested size. The copyout is reached only when
the same size is nonzero, and it copies that size from the selected internal
buffer to the user destination. The earlier copyin uses the same buffer and
size contract.

This is a **clean static negative for arbitrary source selection and
over-length copyout at this exact site**. The source is an internal stack or
heap buffer, and the size cannot exceed its established capacity.

### `0xfffffff00a7924bc` and `0xfffffff00a792610` — two exact bounded negatives

At `0xfffffff00a7924bc`, the helper first rejects a negative count, clamps the
count to the kernel table maximum, allocates `count * 0x60` bytes, fills that
kernel buffer, and the caller copies and frees exactly that product.

At `0xfffffff00a792610`, the helper applies the same nonnegative and maximum
count checks, selects a fixed element stride of `0x30` or `0x58`, allocates
`count * stride`, fills the buffer, and the caller copies and frees exactly
that product. The count used for the copy is the helper's bounded count, not
the original unchecked input.

These are **clean static negatives for arbitrary source selection and
over-length copyout at both exact sites**. The sources are helper-owned
kernel buffers, and the copy lengths equal the corresponding allocations.

### `accept(2)` and fixed stack response — two exact bounded negatives

The exact site `0xfffffff00a7ceb30` is the `accept_nocancel` sockaddr
copyout. Local XNU obtains the address from the protocol-owned accepted socket,
saves `sa_len`, reduces the copy length to `MIN(namelen, sa_len)`, and only
then copies to the user `name` pointer. The source is freed only after the
copyout and the length is not a kernel-address selector.

The exact site `0xfffffff00a79a0d4` copies a fixed 16-byte record from the
function's stack frame to the user destination. Its length is an immediate
constant and the source is not loaded from user memory.

These are **clean static negatives for arbitrary source selection and
over-length copyout at the two exact sites**. They do not establish a kernel
read primitive.

### persona enumeration and extended file security — two exact bounded negatives

The exact site `0xfffffff00a7981bc` is the `PERSONA_OP_FIND` response loop.
The syscall first copies in the requested ID count, clamps it to the kernel's
maximum persona count, allocates the pointer array for that bounded count, and
asks the persona subsystem to fill no more than the same count. The loop then
copies four-byte `pna_id` fields from each returned kernel persona object to
the user array, advancing the user destination by four bytes per iteration.
This matches local XNU `kpersona_find_syscall` in
`bsd/kern/sys_persona.c` and the `MAX_PERSONAS` bound in
`bsd/kern/kern_persona.c`.

The exact site `0xfffffff00a718208` is the `fstat_extended` security-buffer
copyout. The source is the kernel-owned `kauth_filesec_t` result from the
vnode stat provider. The copy length is recomputed from `fsec_entrycount`
using `KAUTH_FILESEC_COPYSIZE`, and the user capacity is checked before the
copy. Local XNU allocates file-security objects with the same header-plus-ACE
size formula and rejects counts above `KAUTH_ACL_MAX_ENTRIES` in
`bsd/kern/kern_authorization.c`; the size macros are in `bsd/sys/kauth.h`.

These are **clean static negatives for arbitrary source selection and
over-length copyout at the two exact sites**. Neither source is an
attacker-selected kernel address, and neither length is an unchecked
disclosure length.

### `fgetattrlist(2)` attribute buffer — one exact bounded negative

The exact site `0xfffffff00a3e5c0c` is the attribute-list response copyout.
The binary loads the kernel response pointer from the local buffer state,
passes the user attribute destination, and uses the smaller of the caller's
buffer size and the computed response size. The response pointer is released
after the copyout, which matches the local XNU `vfs_attr_pack_internal`
contract in `bsd/vfs/vfs_attrlist.c`: it allocates `fixedsize + varsize`,
sets `ab.needed` to that allocated size, and copies
`min(bufferSize, ab.needed)` bytes. The source is therefore a kernel-owned
attribute buffer, not a caller-selected kernel address, and the copy length
cannot exceed that buffer.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact `fgetattrlist` site**.

The exact site `0xfffffff00a427594` is the `stat_extended` extended-security
copyout. The binary derives the copy length from the source security record's
entry count: `0x2c + count * 0x18`, with the no-ACL sentinel selecting the
fixed `0x2c` header size. It compares that length with the caller's supplied
capacity before invoking `copyout`. This matches local XNU's
`vfs_stat_extended` path in `bsd/vfs/vfs_syscalls.c`, which reports
`KAUTH_FILESEC_COPYSIZE(fsec)` and copies only when the user buffer is large
enough; the allocation bound remains `KAUTH_ACL_MAX_ENTRIES` and the same
size macros apply.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact `stat_extended` site**.

### `posix_spawn(2)` PID response — one exact bounded negative

The exact site `0xfffffff00a7319cc` is in the `posix_spawn` PID response
path. The binary loads a four-byte process identifier into a local stack
slot, passes the address of that slot as the `copyout` source, passes the
caller-supplied PID pointer as the user destination, and uses the fixed
length `4`. The containing function is the symbol-indexed
`0xfffffff00a72fd08` `posix_spawn` body. The local XNU implementation has
the same contract in `bsd/kern/kern_exec.c`: it copies `proc_getpid(p)` to
the user PID pointer only after the success and non-null checks, with
`sizeof(pid_t) == 4` asserted and the aligned path using an atomic four-byte
copyout (`:5684-5698`).

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is a scalar process ID
in the current stack frame; the length is fixed at four bytes. It is not a
caller-selected kernel address and does not establish a kernel read
primitive.

### `0xfffffff00a7c7800` — exact range-checked negative

The containing helper derives the copy source from an internal buffer record.
Before the exact `copyout` call, the binary checks pointer ordering, rejects
integer wrap, and verifies that the signed length fits within the selected
buffer interval. The failure edge is `brk #0x5519`; the call at
`0xfffffff00a7c7800` is reached only after the range chain succeeds. The
source pointer and length passed to `copyout` are the checked values, not
fresh attacker-controlled values.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. A caller cannot use this call to
select an arbitrary kernel address or extend the copy beyond the validated
internal buffer interval.

### `0xfffffff00a75b308` — exact bounded `copyinstr`-buffer negative

The function allocates a `0x400`-byte kernel buffer at
`0xfffffff00a75b18c`, fills it with `copyinstr` from a user pointer using a
`0x400` maximum at `0xfffffff00a75b1ac`, and obtains the copied length from
the helper's out parameter. The exact call at `0xfffffff00a75b308` uses that
kernel buffer as the source and the returned copied length as the copyout
length. The copied length therefore cannot exceed the allocation, and the
source contains user-provided string data rather than an attacker-selected
kernel address.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. It is an echo of a bounded
`copyinstr` buffer and does not establish a kernel read primitive.

### `0xfffffff00a460960` — exact bounded list-element negative

The function walks an internal list of fixed records. It advances the user
destination by four bytes per iteration, checks the current element count
against the bounded record count before the copy, and then copies exactly
four bytes from the current kernel list node. The source node is selected by
the kernel list walk, not by a user-supplied kernel address.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The fixed element size and count
gate prevent an attacker-controlled source or overrun at this call.

### `0xfffffff00a46a3d4` — exact fixed-size response negative

The function populates an internal response object, records the required
response size as `0xf8`, and rejects a caller buffer size below `0xf8`.
Only the success path reaches the exact copyout, which copies
`0xf8` bytes from the object field at `object + 0x1d8` to the validated
destination. The source is an internal object field and the length is an
immediate constant.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The caller cannot select the kernel
source or enlarge the fixed response.

### `0xfffffff00a38b6ec` — exact bounded global-buffer negative

The function searches a kernel-owned circular buffer with bounded start and
end indices. It clamps the end index to the configured buffer limit, rejects
an out-of-range search position before the walk, and computes the exact
copyout length as the remaining bytes from the selected in-range position to
that bounded end. The source is the kernel buffer base plus the checked
position, and the destination is the caller's user buffer.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source remains within the
kernel-owned buffer interval and the length is the checked remaining span.

### `0xfffffff00a38bf28` — exact bounded record-drain negative

The function first copies a fixed `0x20`-byte header from its local stack
record. It then computes the record tail as the smaller of the caller's
remaining capacity and `min(record_count_1, record_count_2) * 0x18`. The
variable copyout uses that capped tail length and the kernel-owned record
buffer selected under the same lock. The total response length is the
header plus the capped tail.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The record-count product and the
caller-capacity clamp prevent the source or length from escaping the
buffer contract.

### `0xfffffff00a46c7dc` and `0xfffffff00a47b79c` — exact bounded fixed-record negatives

These sibling paths serialize internal records into kernel-owned ring buffers.
Before the exact copyout, it computes the response length as
`record_count * 0x50`, verifies that the remaining span from the source
pointer to the ring end is at least that length, and traps on failure. The
copyout then uses the checked ring source, the user destination, and the
same checked length.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The fixed record stride and explicit
remaining-span check prevent an attacker-controlled kernel source or
over-read.

### `0xfffffff00a46a82c` — exact bounded serialized-record negative

The function allocates a fresh kernel buffer through `kalloc_type_impl` at
`0xfffffff00a244988`. The requested allocation size is `x26`, computed from
the object's record-budget fields at offsets `0x1f4` and `0x21c`. The producer
clamps its work to `min(requested, x26)` and emits one `0x30`-byte record per
successful iteration. It stores the resulting `record_count * 0x30` length in
the internal response header before the exact `copyout` call.

Immediately before `0xfffffff00a46a82c`, the code reloads the allocation base,
loads the allocation end, computes `end - source`, and requires that span to be
at least the emitted length. The call then copies from that checked fresh
allocation to the saved user destination. This is a **clean static negative
for arbitrary source selection and over-length copyout at the exact site**.
The length is derived from records written into the same allocation, and the
source is not caller-selected kernel memory.

### `0xfffffff00a488f04`, `0xfffffff00a488f28`, and `0xfffffff00a48900c` — exact bounded stack-response negatives

These three call sites are in one response serializer. The function zeroes the
local response area at entry and fills only the selected fixed record fields
before copying it to the user destination. The exact calls use immediate
lengths of `0x20`, `0x10`, and `0x20`, respectively. The middle path checks
that the caller's remaining capacity covers the selected variable-record
prefix before copying its fixed `0x10` bytes; the final path copies a zeroed
fixed `0x20`-byte fallback response.

All three sources are the initialized stack response area. No call uses a
caller-supplied kernel source pointer, and no call derives its length from an
unbounded caller value. These are **clean static negatives for arbitrary
source selection and over-length copyout at the exact sites**. They do not
establish a kernel read primitive.

### `0xfffffff00a503920` — exact bounded allocation-header negative

The function allocates a kernel buffer with `kalloc_type_impl` and tracks the
allocation base and end. On the exact path, it requires that the remaining
span from the source base to the allocation end is at least four bytes, writes
the generated count into the first four bytes of that allocation, and calls
`copyout` with the source base and immediate length `4`.

The copy therefore reads only the initialized four-byte header from the
freshly allocated buffer. The source is not caller-selected kernel memory and
the copy length cannot be enlarged at this site. This is a **clean static
negative for arbitrary source selection and over-length copyout at the exact
site**.

### `0xfffffff00a52d110` — exact range-checked internal-buffer negative

The exact path derives the source base from the internal response state and
keeps the corresponding end pointer in the stack frame. Immediately before
`copyout`, it computes `end - source`, traps on pointer wrap, and rejects a
requested length larger than the remaining span. The call then uses the same
checked source and length, with the destination loaded from the internal user
response descriptor.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The caller cannot use the site to
select a kernel address outside the checked internal buffer or extend the copy
past its validated end.

### `0xfffffff00a530414` and `0xfffffff00a530924` — exact bounded node and stack negatives

At `0xfffffff00a530414`, the function removes a node from a lock-protected
internal list after validating its forward and backward links. The copyout
source is the fixed node field at `node + 0x10`, and the length is the
immediate `0x10`. The same function accesses node fields through `+0x30`, so
the fixed source interval ends inside the known node layout.

At `0xfffffff00a530924`, a helper serializes a response into the initialized
local stack area at `x29 - 0x70` and reports its output length through the
stack-side result slot. The caller requires that result to equal `0x20` before
copying exactly `0x20` bytes to the user destination.

These are **clean static negatives for arbitrary source selection and
over-length copyout at the two exact sites**. The first source is a validated
internal node field. The second source is an initialized stack response. No
caller-supplied kernel address reaches either `copyout`.

### `0xfffffff00a61fb2c` — exact bounded stack-scalar negative

The function zeroes the four-byte stack scalar at `x29 - 0x34` on entry and
updates that scalar only with bounded status values. On the exact path, it
loads the caller's requested output length, selects `min(requested, 4)`, and
passes the scalar as the `copyout` source. The destination is the user pointer
from the response descriptor.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is a four-byte initialized
stack scalar, and the length cannot exceed four bytes.

### `0xfffffff00a652408` — exact bounded object-scalar negative

The function accepts only the expected object type and validates the embedded
pointer before selecting the source field. The exact path advances the
validated object pointer to `object + 0x34`, copies the four-byte field to the
user destination, and passes the immediate length `4` to `copyout`.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is a fixed in-object scalar
and the copy length is constant.

### `0xfffffff00a652530` and `0xfffffff00a652598` — exact MPTCP list negatives

These call sites are the 64-bit and 32-bit `SIOCGCONNIDS` branches in the exact
function `0xfffffff00a652334`. Both branches derive the source from the
kernel-owned MPTCP subflow list:

```text
ldr  x24, [x0, #0x20]       ; mpte_subflows.tqh_first
add  x0, x24, #0x1c         ; mpts_connid
mov  x1, x19                ; user destination
mov  w2, #4                 ; fixed length
bl   0xfffffff00a3ada3c     ; copyout
ldr  x24, [x24]             ; next mpts_entry
```

The request pointer is used only as the user destination. The source is the
fixed four-byte `mpts_connid` field at each internal subflow node. The loop
advances through the kernel list link and does not load either the source or
the copy length from user memory. The matching structure definitions place
`mpte_subflows` at `+0x20`, `mpte_numflows` at `+0x30`, and `mpts_connid` at
`+0x1c`; the matching XNU implementation walks that list and copies the same
fixed-size field.

These are **clean static negatives for arbitrary source selection and
arbitrary copy length at the two exact sites**. A corrupted list would be a
separate lifetime or object-integrity lead; this row does not demonstrate such
corruption and does not establish arbitrary kread or kwrite.

### `0xfffffff00a764260` — exact bounded global-buffer negative

The containing function takes the shared lock for the global buffer state before
reading the pointer at `0xfffffff00adfc288` and the length at
`0xfffffff00adfc290`. It rejects a caller-provided capacity smaller than that
length, then calls `copyout` with the locked global pointer and the locked
global length. The pair starts zero-initialized and the only direct stores to
these two global fields in the 24A446 image occur in this same function.

The replacement path caps the requested allocation at `0x4000`, allocates the
new buffer, performs `copyin` for exactly that allocation length, and publishes
the new pointer and length while holding the exclusive form of the same lock.
It releases the old pair only after the writer unlocks. A failed allocation or
`copyin` does not publish a partial pair.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is a coherent,
kernel-owned global allocation pair; the caller controls only the destination
and a capacity check.

### `0xfffffff00a7169d4` — exact `F_ADDFILESIGS_INFO` response negative

The exact path checks the requested `user_fsignatures` structure size before
copying the code-signing response. It copies 20 bytes from the validated
code-signing object's `csb_cdhash` field at object offset `+0x58` to the user
structure's `fs_cdhash` field at offset `+0x20`. It then copies a four-byte
local hash-type value to `fs_hash_type` at offset `+0x34`.

The matching XNU structure definitions place `csb_cdhash` at `+0x58` and
define the output as a fixed 20-byte hash plus a four-byte integer. The binary
uses immediate lengths `0x14` and `4`. Neither source pointer nor length is
loaded from user memory.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is a fixed field in a
validated code-signing object or a four-byte local scalar.

### `0xfffffff00a716d50` — exact generic fcntl ioctl-output negative

This is the output copy in the generic fcntl-to-`VNOP_IOCTL` path. The
matching XNU implementation derives `size` from `IOCPARM_LEN(cmd)`, rejects
values above `IOCPARM_MAX`, uses a zeroed 128-byte stack buffer for
`size <= 128`, and allocates exactly `size` bytes for larger requests. The
`VNOP_IOCTL` call receives that same buffer, and the post-call `copyout` uses
the same `size` before freeing the heap buffer with that size.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is either the bounded stack
buffer or the allocation whose extent equals the copy length. The command does
not select an arbitrary kernel address.

### `0xfffffff00a485d74` and `0xfffffff00a485dfc` — exact interface-list negatives

These are the two user-output branches in the 24A446 interface ioctl handler.
The source is formed from the kernel-owned list pointer at the interface object
field `+0x8b0` plus an index multiplied by the fixed element size `0x10`.
The loop increments the index and byte offset together and checks the index
against the object field at `+0x8b8` before every next iteration:

```text
ldr  w8, [x19, #0x8b8]       ; kernel list count
cmp  x26, x8                 ; 64-bit branch index
b.hs stop
add  x0, x27, x25            ; list base + index * 0x10
mov  w2, #0x10               ; fixed copy length
bl   0xfffffff00a3ada3c      ; copyout
```

The 32-bit branch has the same proof with its own index and byte offset. The
user input supplies the destination record and ioctl selector. It does not
supply the list pointer, the list count, or the copy length. The matching XNU
interface ioctl family uses kernel-maintained interface address/record state,
not a user-selected kernel pointer.

These are **clean static negatives for arbitrary source selection and
arbitrary copy length at both exact sites**. An independently corrupted
interface object would be a separate object-integrity lead; this copyout does
not itself demonstrate one.

### `0xfffffff00a1f9d54`, `0xfffffff00a1f9f00`, and `0xfffffff00a1f9fb8` — exact queue-payload negatives

These three branches are the same queue-payload copy shape in the 24A446
function. Each selects a kernel-owned queue node, derives the payload span from
the node's two internal endpoints, subtracts the fixed record prefix, and
checks the available source span before copying:

```text
ldp   x9, x8, [x20, #8]       ; node begin/end
subs  x8, x8, x9               ; node span
sub   x23, x8, #0x10           ; payload length
...
ldp   x11, x8, [x19, #8]      ; queue state
add   x10, x11, w10            ; available-source endpoint
sub   x10, x10, x8             ; available source span
cmp   x10, x23
b.lo  error                   ; no copyout on a short source span
...
add   x0, x9, #0x10            ; node payload
mov   x1, x8                   ; user destination
mov   w2, w23                  ; checked payload length
bl    0xfffffff00a3ada3c      ; copyout
```

The three exact sites differ only in which queue branch supplies the node and
which error return is used. The source pointer comes from the kernel queue
node, while the user-controlled value is the destination. The available-span
comparison precedes each copyout, so a stale or short node does not become an
over-read at these sites.

These are **clean static negatives for arbitrary source selection and
over-length copyout at all three exact sites**. A separate queue lifetime
corruption would be a different lead and is not demonstrated by this trace.

### `0xfffffff00a536b5c` — exact NECP client-result negative

This call is the NECP client result copy. The source is the client result
buffer at the object field represented by `+0x5a8`; the length is the paired
result length at `+0x5a0`; the destination is the user buffer in the action
argument at `+0x20`. Before the call, the handler checks the user capacity at
`+0x28` against the result length:

```text
ldr  x8, [x21, #0x28]        ; user buffer capacity
ldr  x2, [x19, #0x5a0]       ; result length
cmp  x8, x2
b.hs copy_result
...
ldr  x0, [x19, #0x5a8]       ; client result buffer
ldr  x1, [x21, #0x20]       ; user destination
bl   0xfffffff00a3ada3c
```

The matching XNU implementation requires `buffer_size >= result_length` and
stores the result in a fixed, kernel-owned NECP result area. The result writer
uses the same area bound when it updates `result_length`; the copy path does
not accept a kernel source pointer from user memory.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. It is not an arbitrary kread.

### `0xfffffff00a536bb4` — exact NECP assigned-group-members negative

This call copies the optional kernel-owned assigned-group-members buffer. The
object carries the counted pointer/length pair at `+0x4b8`/`+0x4b0`. The
handler checks the user buffer capacity before reaching the copy path, and the
matching XNU source declares this pair as an allocation counted by the stored
length. The destination is the action buffer plus the already-copied result
length:

```text
ldr  x2, [x19, #0x4b0]       ; counted assigned-members length
ldr  x0, [x19, #0x4b8]       ; assigned-members source
ldr  x9, [x21, #0x20]
add  x1, x8, x9               ; user destination + result offset
bl   0xfffffff00a3ada3c
```

The outer NECP copy routine precomputes the assigned-result size and rejects a
user buffer smaller than the result plus assigned-members total before this
helper runs. This is a **clean static negative for arbitrary source selection
and over-length copyout at the exact site**.

### `0xfffffff00a5371e4` — exact NECP flow-result negative

This call is the flow registration's optional assigned-results copy. The
source and length are the counted pair at the flow object fields represented
by `+0xa8` and `+0xa0`. The caller accumulates this length into the total
assigned-result size and checks the user buffer before entering the flow TLV
emitter. The emitter uses that same counted pair for the copy:

```text
ldr  x2, [x24, #0xa0]        ; assigned-results length
ldr  x0, [x24, #0xa8]        ; assigned-results source
add  x1, user_buffer, cursor
bl   0xfffffff00a3ada3c
```

The local NECP implementation declares the source as an allocation counted by
`assigned_results_length`, includes it in the preflight total, and advances
the output cursor by the same length. This is a **clean static negative for
arbitrary source selection and over-length copyout at the exact site**.

### `0xfffffff00a20ed78` — exact zeroed-stack response negative

The call is the final eight-byte response copy in the containing record-builder
function. The function initializes the local slot at `[sp, #8]` to zero. When
the optional response is needed, it stores the address `sp + 8` in `[sp]` and
sets the copy length to the immediate value `8`; no later instruction writes a
different source pointer or payload into that slot before this call:

```text
str   xzr, [sp, #8]          ; zeroed local response slot
...
mov   w27, #8
add   x8, sp, #8
str   x8, [sp]               ; source pointer becomes sp + 8
...
mov   w2, w27                ; fixed length 8
ldr   x0, [sp]
mov   x1, x22                ; user destination
bl    0xfffffff00a3ada3c
```

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. The source is an initialized local
stack scalar and the copy length is fixed at eight bytes. The surrounding
variable-length copies use separate checked internal ranges.

### `0xfffffff00a40265c` — exact bounded circular-buffer negative

The containing function allocates the circular buffer with the fixed size
`0x4a7680` through the kernel allocator wrapper. Its global state stores the
buffer pointer and two bounded cursors. Before the copyout, the reader holds
the buffer lock, derives the available span from the cursors, and checks the
user capacity against that span. The non-wrapped branch copies from
`buffer + read_cursor` for `write_cursor - read_cursor` bytes. The wrapped
branch copies the tail for `buffer_size - read_cursor` bytes, then copies the
head for the bounded `write_cursor` bytes:

```text
mov   w23, #0x4a7680
...
ldp   w11, w10, [cursor_pair]
subs  w2, w11, w10
add   w12, w2, w23
csel  w12, w2, w12, hi
ldr   x13, [response, #0x18]
cmp   x13, w12, sxtw
b.hs  copy_path
...
add   x0, read_cursor, buffer
bl    0xfffffff00a3ada3c
...
sub   x2, w23, read_cursor
add   x0, read_cursor, buffer
bl    0xfffffff00a3ada3c
...
mov   x0, buffer
mov   x2, write_cursor
bl    0xfffffff00a3ada3c
```

The initializer publishes the allocation pointer and clears the cursors. The
writer advances its cursor by fixed `0x1e8`-byte records and resets it before
the `0x4a7680` limit; the reader publishes the consumed cursor under the same
lock. The exact source remains the kernel-owned allocation, and the copy
length is either a cursor difference or a bounded ring remainder.

This is a **clean static negative for arbitrary source selection and
over-length copyout at the exact site**. A corrupted ring cursor would be a
separate global-state integrity lead; this call site does not itself provide
an attacker-selected source address or length.

### `0xfffffff00a5304a0` — exact NECP observer-update lifetime negative

This is the optional update-buffer copy in
`necp_client_copy_client_update`. The handler removes the first update node
under the observer file lock, decrements the queue count, and retains the
removed node in a local register. It releases the lock before the copyout, but
the node is no longer reachable from the queue and is freed only after both
copyouts complete. The source and length are the node's paired fields:

```text
ldr   x0, [x19, #0x28]       ; detached update allocation
ldr   x1, [x23, #0x20]       ; user update destination
bl    0xfffffff00a3ada3c
...
necp_client_update_free(x19)
```

The path checks the user buffer capacity at `x23 + 0x28` against the node
length at `x19 + 0x20` before reaching the call. The matching XNU allocator
computes `alloc_size = length + sizeof(*buffer)`, stores that same allocation
size in `update_length`, and frees the allocation with the stored size. The
observer queue owns the node until removal, so another queue operation cannot
free or rewrite it during this copy.

This is a **clean static negative for arbitrary source selection, over-length
copyout, and the suspected detached-node UAF at the exact site**. A corrupted
NECP update object would be a separate object-integrity lead; this path does
not itself select the source address or copy length from user memory.

### `0xfffffff00a72f414` and `0xfffffff00a72f5a8` — exact bounded ring-buffer negatives

Both calls are in the same internal event-buffer output helper. The object is
created by the kernel and its backing buffer is installed by the setup path with
a fixed `0x48000` allocation request. The setup path initializes the ring
counters from fixed constants (`0x40000` and `0x44000`) and sets the output
cursor to the kernel-owned buffer base.

The producer does not accept a kernel address or a free-form length. Its common
append helper receives the internal object, copies the user record into the
buffer, checks the remaining counter before each append, performs pointer-wrap
checks, advances the cursor, and decrements the remaining capacity. The parser
returns an error before publishing a record when the remaining capacity is
insufficient. The consumer-side parser also keeps the record counters bounded by
the same remaining-capacity accounting.

At `0xfffffff00a72f414`, the source is `[object + 0x70]`, the destination is an
internal caller-provided user address, and the length is
`[object + 0x78] - [object + 0x70]`. At
`0xfffffff00a72f5a8`, the source is the current internal cursor and the length
is the checked record-size product derived from the object counters. The
copyout wrapper still validates the final user destination and rejects address
wrap. Neither call permits a user-selected kernel source, and neither call
provides an unchecked disclosure length.

These are **clean static negatives for arbitrary source selection and
over-length copyout at both exact sites**. A prior corruption of the event
object or its accounting fields would be a separate object-integrity lead; the
copyout sites themselves do not provide that corruption.

### `0xfffffff00a38b768` — exact zero-length global-buffer negative

The containing function protects the global state with the lock at
`0xfffffff00ad94a58`. The kernel-init function at
`0xfffffff00aa7a104` publishes the backing allocation at
`0xfffffff00ad94a18` and stores the configured maximum at
`0xfffffff00ad94a20`, capped at `0xa00000`.

The two adjacent zerofill words at `0xfffffff00ad94a24` and
`0xfffffff00ad94a28` are the state words used by the scan and copy paths. A
whole-kernelcache address-reference scan found no store to either word. They
therefore remain zero on this build. The scan path cannot reach its preliminary
copy when the end word is zero, and the exact call at
`0xfffffff00a38b768` loads its length from `0xfffffff00ad94a24`, which is also
zero:

```text
adrp    x8, 0xfffffff00ad94000
add     x8, x8, #0xa18
ldr     w2, [x8, #0xc]       ; ad94a24: zero on 24A446
add     x1, x0, w10, uxtw    ; user destination
ldr     x0, [x8]             ; kernel-init buffer pointer
bl      0xfffffff00a3ada3c
```

The user-controlled index is compared against the kernel-published maximum
before the scan. At the exact call site the copy length is zero, so this path
does not disclose even a bounded kernel byte and does not provide an
attacker-selected source address.

This is a **clean static negative for the exact site**. A future build would
need a writer for the two zerofill state words before this conclusion changes.

### `0xfffffff00a57fc8c` and `0xfffffff00a57ff8c` — exact fixed-object negatives

These calls are the two fixed-size branches of the same internal list walker.
The first copies `0x428` bytes and the second copies `0x4b0` bytes. Both source
objects are nodes in the global list rooted at `0xfffffff00adf68a0`.

The node constructor at `0xfffffff00a57f238` obtains one object from the
dedicated allocator, zeroes the complete `0x508`-byte object, and copies only
`0x428` bytes from its validated input. It then links the object through the
list insertion helper at `0xfffffff00a57f318`. The matching cleanup path
unlinks the node before the object is released. The two copyout functions
have one direct caller each, and their source registers are the selected list
nodes, not user addresses.

The source capacity therefore exceeds each fixed copy size on every object
created by the reviewed constructor:

```text
constructor allocation/object size: 0x508
first copyout length:               0x428
second copyout length:              0x4b0
```

The input string is bounded to `0x400` bytes before construction, and the
list search compares bounded internal keys before selecting a node. This is a
**clean static negative for arbitrary source selection and over-length
copyout at both exact sites**. A prior corruption of a list link or node
header would be a separate object-integrity lead; these fixed copies do not
provide that corruption or an arbitrary kernel read.

## Classification

| Scope | Result |
|---|---|
| Exact site `0xfffffff00a7d28b8` | Clean static negative: range and length checks trap before `copyout`. |
| Exact site `0xfffffff00a5467c8` | Clean static negative: available range is checked against requested length. |
| Exact site `0xfffffff00a756720` | Clean static negative for arbitrary source selection at the reviewed direct caller; source is an internal object field or stack buffer and the length is table-selected. |
| Exact site `0xfffffff00a7d2d30` | Clean static negative for arbitrary source selection; this is the bounded socket `copyout_sa` shape. |
| Exact site `0xfffffff00a760de0` | Clean static negative for arbitrary source selection; record matches the bounded `KERN_PROC` callback layout. |
| Exact site `0xfffffff00a224814` | Clean static negative: voucher recipe source is stack/allocated storage and returned size is bounded by the recipe maximum. |
| Exact site `0xfffffff00a224ba4` | Clean static negative: dyld-notify source is a fixed local port-name array and the count is bounded before copyout. |
| Exact site `0xfffffff00a2ce160` (function `0xfffffff00a2ce088`) | Clean static negative: corpse-info source is validated KCDATA storage and the mapping size is fixed at `0xc000`. |
| Exact site `0xfffffff00a2ce220` (function `0xfffffff00a2ce174`) | Clean static negative: KCDATA-object source is validated KCDATA storage and the mapping size is fixed at `0x5000`. |
| Exact site `0xfffffff00a7d12b8` | Clean static negative: receive `sockaddr` source is protocol-produced and the copy length is bounded by `sa_len` and user capacity. |
| Exact site `0xfffffff00a7d15a0` | Clean static negative: ancillary-data source is a validated kernel mbuf record and the copy length is bounded by record and user lengths. |
| Exact site `0xfffffff00a7eabc0` | Clean static negative: `proc_listpids` copies `n * sizeof(int)` from a temporary allocation sized for the capped process count. |
| Exact site `0xfffffff00a7d1f94` | Clean static negative: `recvmsg_x` copies a zero-initialized 32-bit or 64-bit header with a fixed size. |
| Exact site `0xfffffff00a7d3224` | Clean static negative: `getsockname` uses the bounded `copyout_sa` shape. |
| Exact site `0xfffffff00a7d3398` | Clean static negative: `getpeername` uses the bounded `copyout_sa` shape. |
| Exact site `0xfffffff00a7ef924` | Clean static negative: the internal object-buffer source and checked count are bounded before `copyout`. |
| Exact site `0xfffffff00a7d77f8` | Clean static negative: `getpeername` copies from a socket-owned record with a fixed `0x10` maximum. |
| Exact site `0xfffffff00a81f9d0` | Clean static negative: `__channel_get_info` copies a fixed `0x180`-byte channel-owned record after the capacity gate. |
| Exact site `0xfffffff00a8353e8` | Clean static negative: `__channel_set_opt` copies a capped zeroed stack response after range checks. |
| Exact site `0xfffffff00a2cf160` | Clean static negative: `kcdata_push_data` reserves the KCDATA item before copying its kernel-owned input with the same checked size. |
| Exact site `0xfffffff00a2cf27c` | Clean static negative: `kcdata_push_array` uses the same 32-bit element-count product for reservation and copy; overflow shrinks the copy length. |
| Exact site `0xfffffff00a2cf3c4` | Clean static negative: compression output is written into a bounded scratch region and copied back using the compressor's bounded `wrote` value. |
| Exact site `0xfffffff00a6ff3ec` | Clean static negative: the kdebug thread map is allocated from the same checked count and element size used for the copyout length, and user capacity is checked first. |
| Exact site `0xfffffff00a47a978` | Clean static negative: the bridge DHCP-list fill is bounded by the allocated record buffer and the final count is derived from complete records only. |
| Exact sites `0xfffffff00a737040`, `0xfffffff00a73743c`, `0xfffffff00a737520`, `0xfffffff00a73793c`, `0xfffffff00a737984`, `0xfffffff00a737bb0`, `0xfffffff00a737bf0`, `0xfffffff00a737d20`, `0xfffffff00a737d60`, `0xfffffff00a737db4`, and `0xfffffff00a737ee0` | Clean static negatives: task/corpse KCDATA sources are kernel-owned and the fixed or bounded lengths match the reserved item sizes. |
| Exact site `0xfffffff00a7981bc` | Clean static negative: persona IDs are copied from a bounded persona array with a fixed four-byte element size. |
| Exact site `0xfffffff00a718208` | Clean static negative: file-security copy length is derived from the bounded `fsec_entrycount` and checked against user capacity. |
| Exact site `0xfffffff00a3e5c0c` | Clean static negative: the attribute response copy length is `min(bufferSize, needed)` and the source is the allocated attribute buffer. |
| Exact site `0xfffffff00a427594` | Clean static negative: extended-security copy length is derived from the bounded entry count and checked against user capacity. |
| Exact site `0xfffffff00a7319cc` | Clean static negative: `posix_spawn` copies a fixed four-byte process ID from a local scalar stack slot. |
| Exact site `0xfffffff00a7c7800` | Clean static negative: pointer, wrap, and length checks reach `copyout` only for an in-range internal buffer. |
| Exact site `0xfffffff00a75b308` | Clean static negative: the source is a `0x400`-byte `copyinstr` buffer and the copy length is the bounded returned length. |
| Exact site `0xfffffff00a460960` | Clean static negative: the source is an internal fixed-size list element and the four-byte copy is count-gated. |
| Exact site `0xfffffff00a46a3d4` | Clean static negative: the source is an internal response field and the copy length is the fixed `0xf8` bytes after the capacity check. |
| Exact site `0xfffffff00a38b6ec` | Clean static negative: the source and length are derived from checked indices inside a kernel-owned circular buffer. |
| Exact site `0xfffffff00a38bf28` | Clean static negative: the response is a fixed header plus a tail capped by record count and caller capacity. |
| Exact sites `0xfffffff00a46c7dc` and `0xfffffff00a47b79c` | Clean static negatives: each copy length is `record_count * 0x50` and is checked against the remaining ring-buffer span. |
| Exact site `0xfffffff00a46a82c` | Clean static negative: the source is a fresh `kalloc_type_impl` buffer, the emitted length is `record_count * 0x30`, and the remaining allocation span is checked before copyout. |
| Exact sites `0xfffffff00a488f04`, `0xfffffff00a488f28`, and `0xfffffff00a48900c` | Clean static negatives: each copies from an initialized stack response area with an immediate `0x20`, `0x10`, or `0x20` length; the variable-record branch also checks remaining capacity. |
| Exact site `0xfffffff00a503920` | Clean static negative: the source is the initialized four-byte header of a fresh kernel allocation, and the allocation span is checked before the immediate four-byte copy. |
| Exact site `0xfffffff00a52d110` | Clean static negative: pointer-wrap and remaining-span checks precede the copyout, and the call uses the checked source and length. |
| Exact sites `0xfffffff00a530414` and `0xfffffff00a530924` | Clean static negatives: the first copies a fixed `0x10`-byte node field, and the second copies a helper-produced fixed `0x20`-byte stack response. |
| Exact site `0xfffffff00a61fb2c` | Clean static negative: the source is an initialized four-byte stack scalar and the length is clamped to at most four bytes. |
| Exact site `0xfffffff00a652408` | Clean static negative: the source is a fixed four-byte field at the validated object offset `0x34`, and the copy length is immediate `4`. |
| Exact sites `0xfffffff00a652530` and `0xfffffff00a652598` | Clean static negatives: the 64-bit and 32-bit MPTCP `SIOCGCONNIDS` paths copy the fixed four-byte `mpts_connid` field from the kernel-owned subflow list. |
| Exact site `0xfffffff00a764260` | Clean static negative: shared/exclusive locking protects a global pointer/length pair; publication follows a bounded allocation and same-length `copyin`, and the caller capacity is checked before copyout. |
| Exact sites `0xfffffff00a485d74` and `0xfffffff00a485dfc` | Clean static negatives: interface-list indices are count-gated and each copy length is fixed at `0x10`. |
| Exact site `0xfffffff00a536b5c` | Clean static negative: the NECP result buffer is kernel-owned, counted, and capacity-checked. |
| Exact site `0xfffffff00a536bb4` | Clean static negative: the NECP assigned-members pointer/length pair is counted and included in the outer capacity check. |
| Exact site `0xfffffff00a5371e4` | Clean static negative: the NECP flow assigned-results pair is counted and included in the outer capacity check. |
| Exact sites `0xfffffff00a1f9d54`, `0xfffffff00a1f9f00`, and `0xfffffff00a1f9fb8` | Clean static negatives: each queue payload length is derived from the node span and checked against the available source span before copyout. |
| Exact site `0xfffffff00a20ed78` | Clean static negative: the source is a zeroed eight-byte stack slot and the copy length is fixed at eight bytes. |
| Exact site `0xfffffff00a40265c` | Clean static negative: the source is a fixed-size kernel circular buffer and both wrap branches use bounded cursor differences after the user-capacity check. |
| Exact site `0xfffffff00a5304a0` | Clean static negative: the detached NECP update node remains owned until post-copy free, its source allocation is sized by the stored length, and the user capacity is checked first. |
| Exact sites `0xfffffff00a72f414` and `0xfffffff00a72f5a8` | Clean static negatives: the source is a kernel-owned fixed-size event buffer, and the cursor span or internal record-size product is bounded by the append accounting. |
| Exact site `0xfffffff00a38b768` | Clean static negative: the kernel-init path publishes the buffer pointer and maximum, while the two state words used for the copy length have no writer and remain zero on 24A446. |
| Exact sites `0xfffffff00a57fc8c` and `0xfffffff00a57ff8c` | Clean static negatives: the selected list nodes are constructed as zeroed `0x508`-byte objects, while the two copyout lengths are fixed at `0x428` and `0x4b0`. |
| Exact site `0xfffffff00a714f3c` | Scoped clean static negative: deadfs either returns `EBADF` or forwards to an already-audited vnode provider; the FIFO socket route has no registered socket-filter callbacks and no `0x4b` protocol-control branch, so no app-openable provider mutation reaches the fixed key copyout. |
| Exact site `0xfffffff00aa41534` | Clean static negative: the provider table has four authenticated component-owned importers; three callback slots are zero, and the sole live AMFI callback passes the two output pointers through a result routine that never stores through them. The fallback table helpers do not populate the pair, so the final source/length pair remains zero at this copyout branch. |
| All other `x0=mem` rows | None; all 89 exact call sites are listed explicitly above. |

No row establishes all of the following: an app-reachable caller, an
attacker-selected kernel source address, a caller-controlled disclosure length,
and a reproducible device oracle. No device test is justified by this triage.

```text
kread backend: NONE
kwrite backend: NONE
arbitrary kread: NOT DEMONSTRATED
arbitrary kwrite: NOT DEMONSTRATED
```

## Closure and residual for later investigation

The classifier was rerun against the same 24A446 kernel. It found 89
`x0=mem` rows, and all 89 exact call sites are now scoped clean static
negatives for attacker-selected source and over-length copyout on the
enumerated app-openable routes. The final row,
`0xfffffff00a714f3c` in function `0xfffffff00a712b84`, is closed by the
`F_TRANSCODEKEY` provider-dispatch review in the companion report.

No exact `x0=mem` row remains open. Device testing stays deferred because no
row has a caller-selected source or a distinct value/address oracle. The
no-flash schedule attempted this turn was `LAUNCH-FAIL` because MiPhone was
unavailable; it is not a device negative. Do not install or flash another iOS
image.

