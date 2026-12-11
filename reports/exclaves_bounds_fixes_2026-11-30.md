# Exclaves bounds-safety fix set — absent on iPhone 16e (23E254)

Device: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Comparison build: iOS `26.6.1` / `23G83`. No flash, no restore.

## 1. Method

XNU is built with `-fbounds-safety`. A violated `__counted_by` / `__sized_by`
annotation compiles to a `brk` trap whose immediate encodes the trap class and
whose preceding `adrp`/`add` pair loads a descriptor in `__assert`:

```
brk #0xbffc -> 0xD437FF80      (bounds)
brk #0xbffd -> 0xD437FFA0
brk #0xbffe -> 0xD437FFC0
```

Descriptor layout in `__assert`: `word[1]` = file-string file offset,
`word[3]` = expression-string file offset (both into the image).

The script below scans the whole `com.apple.kernel.__text` of both builds, decodes
every trap to `(file, expression)`, and diffs the pair sets. A pair present in
`23G83` but absent in `23E254` is a bounds check the device does not have.

Census: `23G83` = 2010 trap words (518 decoded), `23E254` = 1998 (510 decoded).
Recompilation-only traps decode to identical pairs on both sides.

## 2. The fix set (present in 26.6.1, absent on the device)

`file : expression` from the descriptor, with 23G83 trap VAs:

| 26.6.1 trap VA | file | expression | effect |
| --- | --- | --- | --- |
| `0xfffffff00a6bd38c` | `exclaves_inspection.c` | `i < scid_list_count` | **OOB read** |
| ~~`0xfffffff00a6bd4c4`~~ | `exclaves_inspection.c` | `output_length <= EXCLAVES_STACKSHOT_BUFFER_SIZE` | **re-annotation, see §3.3** |
| `0xfffffff00a6c3030` | `exclaves_resource.c` | `idx < page_count` | **OOB write** |
| `0xfffffff00a6be648` `0xfffffff00a6be6c8` | `exclaves_memory.c` | `(paddr & PAGE_MASK) == 0` | page-ownership |
| `0xfffffff00a6bf51c` `0xfffffff00a6bf528` | `exclaves_panic.c` | `exclaves_memory_pa_page_is_sk_shared_ro(...)` | page-ownership |
| `0xfffffff00a6c75f8` `0xfffffff00a6c7604` | `exclaves_xnuproxy.c` | IPC buffer paddr is sk-shared-rw | IPC buffer check |
| `0xfffffff00a72b418` | `task.c` | `buffer_size >= output_size` | bounds |
| `0xfffffff00a735a64` | `task.c` | `exclaves_memory_pa_page_is_sk_shared_ro(paddr)` | page-ownership |

None of these expressions appears in a decoded device trap: a direct scan of the
device `__text` for a trap whose descriptor decodes to any of these expressions
returns **0 sites**. The 26.5 build (`23F77`) was already shown to add no new
bounds traps against the device, so the fix landed at 26.6.1, i.e. the device is
exposed. (One row is nevertheless a false positive — see §3.3 — so expression-set
difference alone is not sufficient; the device counterpart must be decoded.)

This is a single coherent hardening of the Exclaves subsystem, not incidental
recompilation: the expressions name specific `__counted_by` fields.

## 3. Two fully-decoded OOB shapes

### 3.1 `exclaves_inspection.c : i < scid_list_count` — OOB read

26.6.1, `0xfffffff00a6bd314`:

```
adrp x8, #0xfffffff00b294000 ; ldr x8,[x8,#0xed0]   ; count
cmp  x1, x8 ; b.hs -> brk #0xbffc                   ; ADDED CHECK
adrp x8, #0xfffffff00b294000 ; add x8,x8,#0xe50
ldr  w8, [x8, x1, lsl #2]                            ; scid_list[x1]  <-- OOB if unchecked
```

Device `0xfffffff00a6a8e58` (and 26.6 `0xfffffff00a6f227c`) index the table with
no `count` comparison. `x1` is the SCID index.

### 3.2 `exclaves_resource.c : idx < page_count` — OOB write

26.6.1, `0xfffffff00a6c2ff8`:

```
ldp  x8, x10, [x0, #0x20]     ; x10 = capacity ([obj+0x28])
ldr  x9, [x8, #8] ; ldr w8,[x9,#0x18]   ; w8 = count
cmp  x10, x8 ; b.ls -> brk #0xbffc      ; ADDED CHECK  (require capacity > count)
lsr  x10, x1, #0xe                        ; page index = pa >> 14  (16 KB pages)
ldr  x11, [x0, #0x30]                     ; base
add  w12, w8, #1 ; str w12,[x9,#0x18]     ; count++
str  w10, [x11, x8, lsl #2]               ; list[count] = page index  <-- OOB if unchecked
```

Device counterpart `0xfffffff00a6ae9ac` is **9 instructions with no check**:

```
bti c ; lsr x8,x1,#0xe ; ldp x10,x9,[x0,#0x20] ; ldr x10,[x10,#8]
ldr w11,[x10,#0x18] ; add w12,w11,#1 ; str w12,[x10,#0x18]
str w8,[x9,x11,lsl #2] ; ret
```

26.6 `0xfffffff00a6c2dfc` is byte-identical to the device (9 instructions). The
struct grew a capacity field at `+0x28` and moved the base to `+0x30`.

### 3.3 `exclaves_inspection.c : output_length <= ...` — NOT a missing check

Correction. The 26.6.1 trap `0xfffffff00a6bd4c4` is a **re-annotation**, not an
added bounds check. The device already bounds the same buffer with a manual
compare and a different trap class:

```
DEV 0xfffffff00a6a8eb8   bti c
DEV 0xfffffff00a6a8ebc   cmp  x1, #0x40, lsl #12   ; 0x40000 == EXCLAVES_STACKSHOT_BUFFER_SIZE
DEV 0xfffffff00a6a8ec0   b.hi 0xfffffff00a6a8fe4
DEV 0xfffffff00a6a8fe4   brk  #0xbffe
```

26.6.1 expresses the identical `0x40000` limit through the
`__sized_by(EXCLAVES_STACKSHOT_BUFFER_SIZE)` annotation (`brk #0xbffc`). Same
bound, different encoding — a false positive in the set-diff. It is removed from
the actionable set. This is the reason each row must be confirmed by decoding the
device counterpart instruction stream, not by expression-set difference alone.

## 4. Reachability of the two shapes

Both remaining functions have **no direct `bl`/`b` caller** and no literal
pointer in the image. They are reached indirectly:

- `exclaves_resource.c` append (`0xa6c2ff8`) is registered as a PAC-signed
  completion callback inside `0xfffffff00a6c2c48`, which materializes it with
  `adrp x16,#0xfffffff00a6c2000 ; add x16,x16,#0xff8 ; pacia x16, x10` and passes
  it to `bl 0xfffffff00a6c4b48`. That caller is an Exclaves shared-memory mapper:
  it page-rounds a length (`adds x23,x20,#0x3fff`, `and x24,x23,#~0x3fff`,
  `lsr x23,x23,#0xe`), takes a `casl` lock on `tpidr_el1+0x4e8`, and drives
  `__assert` descriptors at `0xfffffff007d41f20/0xf70/0xfc0`.
- `exclaves_inspection.c` SCID lookup (`0xa6bd314`) is not materialized by any
  `adrp`/`add`; its callers are likewise indirect.

Neither is a syscall entry: the device sysent table has 558 records, and neither
function nor a direct `bl` caller appears among them.

### 4.1 The `exclaves_inspection.c` path is boot-initialized

Tracing the SCID lookup upward reaches a single convergence node,
`0xfffffff00a6a7f24` (device), which itself has **no direct caller and no
`adrp`/`add` materialization** — the signature of a boot/init entry. Its string
arguments identify it exactly:

```
0xfffffff0070b2dc3  'com.apple.kernel'
0xfffffff007046050  'com.apple.service.Stackshot'
0xfffffff007046107  'com.apple.sharedmem.stackshotserver'
0xfffffff0070460ac  'exclaves_inspection.c'
0xfffffff00704606c  'exclaves: requirement failed: stackshot server not found'
0xfffffff0070460c2  'exclaves stackshot: stackshot_redactedtaker__init error 0x%x'
```

So `0xa6a7f24` is `stackshot_redactedtaker__init`: it resolves the
`com.apple.service.Stackshot` IOService and the `com.apple.sharedmem.stackshotserver`
shared-memory server, stores the exclave object at `[0xfffffff00b27cd40]`, and
then calls the `idx < page_count` caller `0xfffffff00a6ae5fc` with
`w3 = 0x40000`. The same node is the L2 parent of every function in the two
chains. The SCID index and page-list contents are supplied by the exclave
(SPTM) through the upcall, not by userspace.

Consequence: reaching these bounds bugs requires driving the **exclave** side, not
a syscall argument. The device-side chains terminate at a boot init that no
userspace path materializes.

## 5. What owns Exclaves, and who can drive it

String evidence in `23E254`:

- `IOClass = IOExclaveProxy; IOProviderClass = IOService; IOExclaveProxy = 1`
- `IOService::exclaveEndpoint(IOExclaveProxyState*)`, `IOService::exclaveStart(...)`
- `/arm-io/isp-exclave-proxy`
- `ANEExclaveProxy`, `aneexclave`, `H11ANEIn`
- `ExclavesAudioKext/ExclavesAudioProxy/{Debug,Driver,Endpoint}` — including a
  Debug interface (`ExclavesAudioProxyDebugInterface.cpp`,
  `ExclavesAudioProxyDebugTightbeam.cpp`)
- `exclaves_sensor_start/stop(CAM_ALT_FACEID...)`, `_exclaves_display_healthcheck_rate`
- upcall entry points: `pauseExclaveWork`, `resumeExclaveWork`,
  `saveExclaveState`, `restoreExclaveState`, `exclaveIspHardwareIrq`

So Exclaves is the isolation substrate for the **ANE, ISP/camera, Audio and
Display** engines. The XNU side (`exclaves_memory.c`, `exclaves_resource.c`,
`exclaves_xnuproxy.c`) manages shared pages and IPC buffers on behalf of those
engines; the exclave itself upcalls into it. There is no plain app-facing syscall.

The app-reachable candidates that can drive these engines are the openable
services from §8 of the scaler report — in particular `H11ANEIn` (`[1,4]`) and
`H1xANELoadBalancer` (`[1]`), plus any published `IOExclaveProxy` node. The
ExclavesAudioProxy **Debug** tightbeam interface is also a candidate.

## 6. Verdict

- Confirmed: the device build is missing a **coherent set of `-fbounds-safety`
  bounds checks in the Exclaves subsystem**, including two concrete shapes
  (OOB read of `scid_list`, OOB write of a page index into a page list). All are
  present in 26.6.1 and absent in 26.5 and 26.4.1. One previously listed row
  (the stackshot length) was a re-annotation and is withdrawn (§3.3).
- Reachability: **not userspace-reachable as shown.** The two shapes are reached
  only from Exclaves shared-memory / inspection paths that are boot-initialized
  by `stackshot_redactedtaker__init` (`0xfffffff00a6a7f24`) and driven by the
  exclave or its proxy clients. Neither function, nor a direct `bl` caller, is a
  syscall entry, and no `adrp`/`add` materialization exists for either.
- The device is **exposed in principle** (missing checks, real OOB-write shape),
  but no userspace trigger is demonstrated. This stays a **shape-only finding**
  until a proxy path that lets an app choose the SCID index or page-list count is
  found.
- Boundary unchanged: `kread backend: NONE`, `kwrite backend: NONE`. The Exclaves
  lead does not by itself give a kernel read or write.

## 7. Next actions (device-gated)

All remaining checks require the device, which is currently **unreachable**
(`xcrun devicectl device process launch` → `CoreDeviceError 4016`, no assertable
device states; the USB channel returns `kex_exchange_identification: connection
reset`). Static work is exhausted for this lead.

1. On reconnect: enumerate the external-method surface of `H11ANEIn` and
   `H1xANELoadBalancer` on `23E254` and map which selectors reach the ANE
   exclave-memory path (`ANEExclaveProxy`). The helper already opens `H11ANEIn[1,4]`.
2. On reconnect: locate the `IOExclaveProxy` node in the IORegistry (`svcscan`)
   and test whether an app can open it; if so, enumerate its methods.
3. On reconnect: read `com.apple.service.Stackshot` /
   `com.apple.sharedmem.stackshotserver` reachability from a `501` process — the
   exclave stackshot server is the most plausible app-facing edge into the
   `exclaves_inspection.c` path.

Reproduce trap-set diff with the script embedded in this report's method (§1).
Standing device boundary unchanged: uid/euid/gid `501`, `kread backend: NONE`,
`kwrite backend: NONE`.
