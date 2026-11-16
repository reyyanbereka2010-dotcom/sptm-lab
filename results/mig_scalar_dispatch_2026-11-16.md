# MIG `io_connect_*` scalar entry class — direct-to-virtual dispatch (bounded NEGATIVE)

Host-only static analysis. No device run; no primitive claim. Standing gate
unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

**Verdict up front.** The `io_connect_*` routines are the mach-message entry into
`IOUserClient` and are a **distinct entry class** from the `T-INPUT-BASE`
method/trap roots: they dispatch directly to overridable virtual methods,
bypassing the `IOExternalMethodDispatch` selector maps that `T-INPUT-BASE`
enumerates. The app-openable `*UserClient*` vtable slots they dispatch to were
swept; the only register-indexed accesses are **three** overrides at
`+0x548` (reached via `io_connect_set_notification_port`), and **all three bound
their index** by a count field in the same kernel object. `add_client` and
`get_service` move ports only. **No unbounded index; no user value used as a
kernel address.** Bounded negative, with one caveat on slot identity (§6).

## 1. The entry routines

All are `com.apple.kernel/__text`, adjacent, symbolicated:

| routine | VA |
|---|---|
| `_Xio_connect_method` | `0xfffffff00a3721c8` |
| `_Xio_connect_async_method` | `0xfffffff00a371ed0` |
| `_Xio_connect_set_notification_port_64` | `0xfffffff00a371dc8` |
| `_Xio_connect_set_notification_port` | `0xfffffff00a375f9c` |
| `_Xio_connect_add_client` | `0xfffffff00a375c50` |
| `_Xio_connect_get_service` | `0xfffffff00a3760a4` |
| `_Xio_connect_set_properties` | `0xfffffff00a375b14` (G17) |

Each validates the message header (`ldr w8,[x0]; tbz w8,#0x1f` complex-bit;
`ldr w8,[x0,#4]; cmp w8,#<size>` msgh_size; `ldrh w8,[x0,#0x2e]` descriptor
count) before touching any field, exactly like a MIG server stub.

## 2. Port→object conversion

Every routine converts the connection port (message field `+8`) to its kernel
object with `bl 0xfffffff00a36f044` before dispatch. Additional port descriptors
are likewise converted (§5), so what reaches the handlers is a validated kernel
object, not a raw `mach_port_t` integer.

## 3. `set_notification_port` → client vtable `+0x548`

Both variants (`0xa371dc8` / `0xa375f9c`) do:

```
… port→client (bl 0xa36f044) ; x19 = client object
ldr  w1, [x8, #8]            ; user scalar A  (from the message/args struct)
ldr  x16,[x17,#0x24]! ; autda ; x2 = ptr-or-0   (user scalar B)
ldur x3, [x8, #0xc]          ; user scalar C
mov  x0, x19                 ; x0 = client
bl   0xa9cd574   (+0x64) / 0xa9cd498  (32-bit)
```

The helper (`0xa9cd574`, disassembled) validates the **metaclass** by walking the
client's `+0x38` slot against the sentinel `0xfffffff00adc0160`, locks
(`ldadd w9,w8,[x19+0x9c]`), then dispatches:

```
0xa9cd604 mov  x17, #0x548
0xa9cd608 add  x16, x16, x17
0xa9cd60c ldr  x8, [x16]        ; vtable[+0x548]
0xa9cd610 mov  x0, x19          ; this
0xa9cd614 mov  x1, x22          ; helper arg2
0xa9cd618 mov  x2, x21          ; helper arg1
0xa9cd61c mov  x3, x20          ; helper arg3
0xa9cd624 blraa x8, x16         ; PAC call
```

So the override receives `(this, helper_arg2, helper_arg1, helper_arg3)`; i.e. the
override's **arg1 is the helper's arg2** (the pointer-or-0 read from
`msg+0x24`), and its arg2/arg3 are the two scalars from the args struct.

## 4. Census of openable `+0x548` targets, and the three indexed overrides

Enumerating every `vtable for *UserClient*` whose kext is in `OPENABLE_KEXTS`
(21 kexts) and reading slot `+0x548`:

- The **most common** target is the shared implementation `0xfffffff00a9c1774`
  (**29** vtables), which contains **no register-indexed** memory access.
- Across *all* such vtables, **exactly three** `+0x548` targets contain a
  register-indexed access:

| override | kext (class) | indexed access | bound | post-load call |
|---|---|---|---|---|
| `0xfffffff00a9349a8` | AHSPowerInterfaceUserClient | `ldr x8,[x8,x9]` (`0xa9349e8`) | see below | `+0x568` |
| `0xfffffff00a934d5c` | AppleSMCSensorDispatcherUserClient | `ldr x8,[x8,x9]` (`0xa934d9c`) | see below | `+0x560` |
| `0xfffffff00a935054` | IOHIDEventServiceUserClient | `ldr x0,[x8,x9]` (`0xa9350a8`) | see below | `+0x540` |

All three share the **identical, fully bound** shape
(`0xa934d5c` shown; the other two are byte-for-byte equivalent in structure):

```
mov  x19, x1                  ; x19 = arg1  (the index)
mov  x20, x0                  ; x20 = this
ldr  x8,  [x20, #0x80]        ; array base (kernel-owned field)
cbz  x8,  error               ; null array -> error
tbnz w19, #0x1f, error        ; reject NEGATIVE index (bit 31)
ldr  w8,  [x20, #0x78]        ; element count (same object)
cmp  w19, w8
b.ge error                    ; reject index >= count   <-- UPPER BOUND
ldr  x8,  [x20, #0x80]
ubfiz x9, x19, #4, #0x20      ; stride 16, zero-extend 32-bit index
ldr  x8,  [x8, x9]            ; array[index]
cbz  x8,  error               ; null element -> error
ldr  x16, [x8] ; autda ...    ; PAC-load element vtable, then braa  (object method)
```

So the index is confined to `[0, count)` where `count` is the array's own length
field (`this+0x78`) in the **same kernel object** as the array base
(`this+0x80`), the negative case is rejected, and the loaded element is
null-checked before the PAC virtual call. This is the same bounded-array
(`L_OFF`) class recorded for the `T-INPUT-BASE` `idxbase` rows (§3/§7) and for
G17 — an object base plus a checked index.

## 5. `add_client` (`0xa375c50`) and `get_service` (`0xa3760a4`)

- **`add_client`**: converts the connection port (`bl 0xa36f044`) *and* the
  second port descriptor at `msg+0x24` (`bl 0xa36f044` again), calls
  `bl 0xfffffff00a9ce1e8(client, obj)` with the two kernel objects, stores the
  status, then PAC-releases both. **No user scalar is used as an index or
  address.**
- **`get_service`**: converts the connection port, then
  `bl 0xfffffff00a9cd3ac` (a metaclass-validated helper that calls the client's
  vtable **`+0x570`**), which returns a new **port**; the routine `pacda`'s it
  into `msg+0x24` and writes the reply header. **No index.**

Neither adds a register-indexed access.

## 6. The `io_connect_method*` wrappers bound counts and sizes

The typed method wrappers are also part of this entry class, and each validates
its user-supplied count/size **before** the handler dispatch — so a huge
`scalarInputCnt` / `structureInputSize` never reaches a handler:

| wrapper | VA | bound |
|---|---|---|
| `_Xio_connect_method` (scalarI+scalarO) | `0xa3721c8` | `ldr w9,[x1,#0xc]; cmp w9,#0x10; b.hi` → **scalar count ≤ 16**; `msgh_size == 0x5c + 8·count`; struct sizes `cmp #1,lsl#12` → ≤ 0x1000 |
| `_Xio_connect_method_scalarI_scalarO` | `0xa3759e0` | `cmp w9,#0x10; b.hi` → count ≤ 16; `msgh_size == 0x34 + 4·count` |
| `_Xio_connect_method_scalarI_structureI` | `0xa37578c` | `cmp w10,#0x10; b.hi` → count ≤ 16; struct size `cmp #1,lsl#12` |
| `_Xio_connect_method_scalarI_structureO` | `0xa3758a8` | `cmp w9,#0x10; b.hi` → count ≤ 16 |
| `_Xio_connect_method_structureI_structureO` | `0xa375618` | `cmp w9,#1,lsl#12; b.hi` → struct size ≤ 0x1000 |
| `_Xio_connect_method_var_output` | `0xa371470` | `cmp w9,#0x10; b.hi` → count ≤ 16 |
| `_Xio_connect_async_method` | `0xa371ed0` | complex-bit + `msgh_size` / descriptor-count checks |

Every scalar count is capped at **16** and every structure size at **0x1000**
(4 KiB), with `msgh_size` cross-checked against `fixed + stride·count`. So the
wrapper layer adds **no unbounded index or length**; combined with §4 (the three
`+0x548` overrides bounded) this is the same bounded-negative conclusion for the
whole `io_connect_*` entry family.

## 7. Limitation (explicit)

The C++ identity of the `+0x548` slot per class is **not pinned**: the
vtable/C++ symbol table is stale in the `0xa8b7…`/`0xa9c40xx` range (the base
`+0x28` slot decodes to a forward-thunk/`ret`, the `+0x38` base to a global
accessor), and vtables are per-class so the same offset need not name the same
method across classes. §4 is therefore a **census of the offset** across the
openable `*UserClient*` vtables, not a proof about a named method. What is
decided is that *whatever* method those classes place at `+0x548`, the three
that index a kernel array all bound the index. This is the same
negative-with-caveat discipline as G13–G17.

## 8. Reproduce

Disassemble at exact file offsets (`fileoff = VA − 0xfffffff007004000` for core):
`0xa371dc8` / `0xa375f9c` (`set_notification_port`), `0xa9cd574` / `0xa9cd498`
(helpers), `0xa9349a8` / `0xa934d5c` / `0xa935054` (the three indexed `+0x548`
overrides), `0xa375c50` (`add_client`), `0xa3760a4` + `0xa9cd3ac`
(`get_service`), and the wrappers §6. Kext/class membership is by VA via
`lab/kc/openable_audit.py::OPENABLE_KEXTS` + `kext_callers.kext_regions`.

> Tooling note: a linear `md.disasm` over the whole core `__text` desyncs on
> embedded data (a `bl 0xa9cd574` scan returned 0 callers although the `bl` is
> present at `0xa371e7c`), so every instruction here was decoded at its exact
> file offset, which is desync-free.
