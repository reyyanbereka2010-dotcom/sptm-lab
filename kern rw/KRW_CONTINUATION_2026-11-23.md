# Kernel R/W continuation — verified findings and residuals (2026-11-23)

<!--
[INPUT]: depends on the existing 24A446 MiPhone receipts, the verified
        24B156 and 24C5037i host-side DCP audits, and the kern-rw evidence
        chain recorded under /path/to/sptm-lab/results/.
[OUTPUT]: records the current clean kernel-read positives, clean negatives,
          and residual branches without converting bounded disclosure into
          arbitrary kread or kwrite.
[POS]: current continuation record for the kern-rw module. It preserves the
       distinction between a real read-side vulnerability and an arbitrary
       address/value primitive.
-->

## 1. Core implementation

### Selector-112 callback-argument provenance residual

The A446 selector-112 handler callsite at `0xfffffff009172918` and the B156
callsite at `0xfffffff0091abb10` pass four explicit arguments to their outer
builders. The matching inner builders call record-to-pair helpers at
`0xfffffff00919bacc` and `0xfffffff0091d4e5c`; those helpers write a pair into
the inner builders' local output slots. The inner builders then load `x5` and
`w6` from those slots before calling the generic authenticated executor. The
PAC-return helpers at `0xfffffff0091767e0` and `0xfffffff0091af9d8` return a
signed function pointer and do not modify `x5` or `x6`. The generic executor
therefore receives an internally produced pair on this caller path, not raw
uninitialized incoming registers.

The reviewed `0x44` terminal family at A446 `0xfffffff009179520` and B156
`0xfffffff0091b2718` loads `x5` into a persistent local and `x6` into an
output-slot local. It clears its local record, passes a fixed `0x44` callback
length, and conditionally loads and stores one 64-bit value through the
`x6`-derived slot. The stripped images do not prove that selector 112's
operation-3 descriptor resolves to this family, and they do not establish the
provider ABI or the source, destination, capacity, and lifetime contract for
the two unresolved arguments.

Disposition: **Scoped clean negative for direct `x5`/`w6` initialization at the
generic boundary; OPEN provider-ABI and output-slot contract.** The fixed
callback length and local-frame initialization remain scoped clean negatives.
The exact operation-3 descriptor-to-terminal mapping, provider identity, output
slot source/capacity/lifetime, and downstream parser semantics remain open.
This is not a confirmed bug, arbitrary `kread`, or arbitrary `kwrite`; keep the
broader provider branch for later investigation. Receipt:
`results/applekeystore_selector112_callback_args_recheck_2026-11-29.md`.

### Address and artifact-provenance correction

The three values previously discussed as AppleM2Scaler custom-request handlers
(`0x9082c8c`, `0x90f1ac8`, and `0x9100b1c`) are abbreviated addresses from
historical `m2s.27.0.1.macho` and `m2s.27.2.macho` artifacts. Their canonical
prefix is `0xfffffe000`, not the current kernelcache prefix used by the local
24A446 image. The historical report records an unconditional `x2+0x1088`
status write and an approximately `0x1090`-byte request, but it leaves request
allocation, source size, and selector reachability unresolved. The historical
Mach-O files are absent from the current workspace, and the historical 27.2
file is not verified as 24B156. The current standalone A446/B156 images have
different bases and yield zero exact `+0x1088` displacement hits. Therefore
the lead stays **OPEN / historical and not revalidated**. It is not a clean
negative and not a confirmed kernel R/W finding. Receipt:
`results/m2scaler_1088_address_mapping_recheck_2026-11-28.md`.

### Device boundary

MiPhone remains provisioned on iOS 27.0.1 / build `24A446`. The historical
session receipts below were collected while CoreDevice reported the phone as
available and the existing SPBYHelper2 was reachable over a USB `iproxy`
tunnel as uid/euid/gid `501/501/501`. No iOS image was installed. No flash,
restore, update, or recovery transition was performed for that continuation.
The latest filtered IOSurface run intentionally reached the kernel panic path,
so the device rebooted as a consequence of that test.

The live CoreDevice check on 2026-11-24 reports MiPhone as `unavailable`.
There is no fresh device receipt in this continuation, and no retry is treated
as a test result. A later read-only inventory check on 2026-11-27 reports
MiPhone as available and paired, with the physical iPhone14,6 UDID
<DEVICE_UDID_14_6>. The check did not launch an app or send a device
test command. Availability is not a runtime security receipt, so the
host-only work below remains the active path.

The fresh device session ran `ksysfuzz fdprobe`, `krwprep status`,
`krwprep leak 3`, and `krwprep race ipc 30 4`. The helper reported
`kread backend: NONE`, `kwrite backend: NONE`, and
`stable-same-offset=0`; the bounded IPC stress joined with 21,485
`KERN_SUCCESS` results, three `KERN_INVALID_NAME` results, and no kernel
abort in the first receipt. The subsequent USB recheck completed 21488
calls with 21482 `KERN_SUCCESS` results and six `KERN_INVALID_NAME` results.
These results are clean negatives for an arbitrary R/W primitive in those
exact device schedules. They do not close an unmapped static copyout row.

The exact residual route was then exercised without a new install:
`bsd_syscall_table[386].sy_call = aa3a4b0`, `aa3a4b0 -> aa3a104 ->
copyout aa3a238`. `ksysfuzz one 386 128 24a446386` completed all 128 calls
with `EFAULT=95`, `EINVAL=33`, `oob=0`, `weak_overrun=0`, `userfault=0`, and
`slow_calls=0`. The journal held 128 valid records and the hit log was empty.
This is a clean device negative for that exact schedule, but not a closure of
`aa3a238` by device evidence alone, because no successful provider result
reached the output contract.

A later USB recheck of the same installed helper returned three 131072-byte
decmpfs buffers with `kernel-shaped-qwords=28` and
`stable-same-offset=0`. The bounded IPC stress completed 21488 calls with
21482 `KERN_SUCCESS`, six `KERN_INVALID_NAME`, and no kernel abort. These
receipts remain clean negatives for arbitrary R/W in those exact schedules.

The host callback-contract recheck now closes `aa3a238` as a bounded label
serialization path. `aa3a104` limits `m_buflen` to `0x2000`, the output
buffer is allocated at that size, `aa39750` passes a capacity-tracked buffer
object to the provider, and the append helpers reject writes beyond the
remaining capacity before the final `strlen + 1` copyout. The row is no
longer an unknown allocator-resolved suspect; the other 513 `copyout` sites
remain open. Receipt:
`results/g5_copyout_aa3a238_callback_recheck_2026-11-23.md`.

The existing workqueue probe receipt was reviewed instead of rebuilding it.
The current built helper does not contain the `wdqrace` command, while the
probe source exists only in historical commit `620a9b11`. Repeating that test
would require a new build and install without adding a new oracle.

### Clean read-side positives

The campaign has found real kernel-memory disclosure behavior, but not an
attacker-selected kernel read.

| Surface | Observed result | Classification |
|---|---|---|
| `decmpfs` chunked zlib path, `chunked-produce0-one` | Three 131072-byte reads returned changing stale residue. Kernel-range qwords appeared at moving offsets. The second chunk was zero-filled instead of the expected compressed data. | **Clean positive: bounded kernel-heap disclosure.** |
| `csops`, operation `5` | Five calls returned the fixed 0x14-byte stack-copyout shape with deterministic non-canary bytes. | **Clean positive: bounded kernel-stack disclosure.** |
| `csops`, operation `0x12` | Five calls returned the fixed 0x42-byte stack-copyout shape with deterministic non-canary bytes. | **Clean positive: bounded kernel-stack disclosure.** |

The evidence does not establish `kread64(address)`. The disclosure paths do
not accept a kernel address, do not expose a stable kernel pointer, and do
not provide a caller-selected copy length beyond their fixed or internally
bounded shapes. The current device status remains `kread backend: NONE`,
`kwrite backend: NONE`, uid/euid/gid `501/501/501`, and target proof `CLOSED`.

| Artifact-keyed copyout stack scan, 24A446 versus 24B156 | The wrapper validates both hashes and build-specific endpoints, resets the function-start cache between artifacts, and finds zero candidate rows in both images. | Clean static negative for 159 direct-initialization and 17 call-covered sites per build. OPEN for 75 moved-stack plus 41 undecidable-length sites on 24A446, and 73 plus 41 on 24B156. Receipt: results/copyout_artifact_gate_2026-11-27.md. |
| Copyout dynamic-length pair, `csel x2` | Manual A446/B156 review proves the selected length is at most 16 bytes, the source is an initialized 16-byte stack value, and the stack coordinate is stable through the call. | Scoped clean static negative for this pair only. Generated residual counters remain unchanged; all other moved-stack and undecidable-length rows stay OPEN. Receipt: results/copyout_csel_manual_recheck_2026-11-27.md. |
| Copyout dynamic-shift pair, `lsl x2, x8, #2` | Independent A446/B156 review proves the count is 1–17, the maximum length is 0x44 bytes, and the complete 0x44-byte stack source range is initialized before the call. | Scoped clean static negative for this pair only. Generated residual counters remain unchanged; all other moved-stack and undecidable-length rows stay OPEN. Receipt: results/copyout_lsl_manual_recheck_2026-11-27.md. |
| Copyout object-derived clamp, `csel x2` | Manual A446/B156 review proves the object-derived value is clamped to 16 bytes, zero is rejected before the call, and the complete 16-byte stack source is initialized. | Scoped clean static negative for this pair only. Generated residual counters remain unchanged; all other moved-stack and undecidable-length rows stay OPEN. Receipt: results/copyout_csel_object_length_recheck_2026-11-27.md. |
| Copyout object-derived contract, `mov x2, x22` | Full A446/B156 callee trace derives `x22 = 4 + n*0x28` locally, enforces `n*0x28 < 0x7d0`, stores the four-byte count, and bounds each `0x28`-byte record write. | Scoped clean static negative for this pair only. Generated residual counters remain unchanged; other moved-stack, undecidable-length, and mixed-source rows stay OPEN. Receipt: results/copyout_object_length_contract_recheck_2026-11-27.md. |
| Copyout constant-length pair, `const:0x4f8` | Direct A446/B156 traces show a zero-fill of the complete `[sp+0x20, sp+0x518)` source interval before the copyout. The reported stack movement is the epilogue after the call. | Scoped clean static negative for this pair only. Generated residual counters remain unchanged; other moved-stack and undecidable-length rows stay OPEN. Receipt: results/copyout_const_4f8_manual_recheck_2026-11-27.md. |
| Copyout residual count-bound pair, `x8 << 2` | Direct A446/B156 traces show a zeroed `[sp+0x40, sp+0x84)` source interval, a count clamp at `0x12 -> 0x11`, and a maximum copy length of `0x44` bytes. | Scoped clean static negative for source initialization and length capacity only. The generated residual counters remain unchanged; all other moved-stack and undecidable-length rows stay OPEN. Receipt: results/copyout_residual_count_bound_recheck_2026-11-27.md. |
| Copyout residual stack-counter rows, `a224bc0` / `a224d98` and `a264d68` / `a264f40` | A446/B156 traces initialize the complete `sp+0x50` word and pass a constant four-byte length. The `sp-moved` marker is the epilogue after the active copyout paths. | Scoped clean static negative for uninitialized stack disclosure and source-length over-read at these four rows. Destination, indirect-provider, and aggregate residual questions stay OPEN. Receipt: results/copyout_stack_counter_recheck_2026-11-27.md. |
| Copyout aligned-chunk residual pair, `a2ce86c` / `a30ec74` | A446/B156 traces zero the complete 16-byte `sp+0x18` source and cap the selected length at `0x10`; only the prologue and epilogue change `sp`. | Scoped clean static negative for source over-read and uninitialized stack disclosure at this pair. Destination, provider, and aggregate residual questions stay OPEN. Receipt: results/copyout_aligned_chunk_recheck_2026-11-27.md. |
| Copyout residual pair, four-byte `copyin` source | A446/B156 traces fill `sp+0xc` with `copyin` before the four-byte copyout; the analyzer's `sp-moved` address is on a separate path. | Scoped clean static negative for this exact pair. The aggregate residual counters remain unchanged; other moved-stack and undecidable-length rows stay OPEN. Receipt: results/g14_sp_aware_followup_2026-11-21.md and results/g14_jump_table_followup_2026-11-21.md. |
| Copyout residual labeled `const:0xffffffffffffffff` | Register-level traces correct the false all-ones attribution. The existing guarded-path receipt proves the staging flag stays clear in this caller, so the later copyout branch is not reached. | **Scoped clean negative** for this exact caller shape. The broader indirect-provider and residual families remain separate and OPEN. Receipt: results/copyout_allones_provider_contract_recheck_2026-11-27.md and results/g14_nonconstant_length_followup_2026-11-21.md. |

Receipts:

- [`g14_decmpfs_read_positive_2026-11-21.md`](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21.md)
- [`g14_jump_table_followup_2026-11-21.md`](/path/to/sptm-lab/results/g14_jump_table_followup_2026-11-21.md)
- [`g14_decmpfs_krwprep_device_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g14_decmpfs_krwprep_device_recheck_2026-11-23.md)
- [`krw_device_session_2026-11-23.md`](/path/to/sptm-lab/results/krw_device_session_2026-11-23.md)

### Clean negatives completed or re-confirmed

| Lead | Result | Boundary |
|---|---|---|
| `_fill_procworkqueue` / `_workq_exit` workqueue lifetime candidate | `wdqrace` could not create a child (`EPERM` for every spawn). `wdqscan` returned zero full foreign records. The helper survived. | Clean negative for the required uid-501 app-facing trigger. Not a negative for the internal UAF with a valid foreign process. |
| AppleCLCD2/DCP remaining 24A446→24B156 delta | Changed bodies and three alternate `+0xa10` provider clusters contain fixed-size copies, bounded indices, internal records, and fixed object destinations. | Clean static negative for direct arbitrary R/W, controlled copyout, and controlled DMA in the reviewed bodies. |
| AppleCLCD2/DCP 27.3 beta delta | The 23 changed-body candidates contain bounded internal tables, fixed records, property-value caps, and internal callback state. | Clean static negative for direct arbitrary R/W in the reviewed delta. The beta build was not installed. |
| Validated app-openable inventory and A446→24B156 delta sinks | 36 tables / 436 selectors produced 10 collapsed audit families and 427 indexed-store rows; reviewed stores resolve to framework-owned outputs, internal objects, bounded arrays, or stack records. | Clean static negative for arbitrary R/W in the reviewed inventory and delta-sink families. This does not close indirect or privileged paths. |
| G5 structural allocator trace, `copyout` direction | 550 call sites were scanned. 37 traced to a structural allocator; the current host ledger has 37 converged size relations and 0 concrete suspects. The exact syscall-table route to `aa3a238` completed 128 device calls with no OOB, overrun, crash, or R/W oracle. | Scoped clean static negative for all 37 allocator-resolved sites and a clean device negative for the exact schedule. The other 513 sites remain open because allocator provenance was not recovered. |
| G5 structural allocator trace, `copyin` direction | 420 call sites were scanned. 49 traced to a structural allocator; 23 size comparisons converged, 23 remained unknown, 3 had no size relation, and 0 were concrete suspects. | Scoped clean static negative for the 49 allocator-resolved sites only. The other 371 sites remain open because destination provenance or the size relation was not recovered. No arbitrary `kwrite`. |
| G5 canonicalized internal-table source recheck | The two `x0=imm` rows at `a7917e8` and `a791828` actually use a PAC-authenticated table from the current thread/per-CPU state. Their indices and `copyout` length derive from internal metadata; the `movk #0xc8a2` instruction only repairs pointer top bits after the range guard. | Clean static negative for arbitrary kernel-source selection at the two exact rows. No arbitrary `kread`. |
| G5 definition-source recheck | The 23 `x0=def` rows and the three apparent `x0=imm` rows resolve to null, static/global, bounded internal ring/table, or kernel-object/helper sources. No row takes `x0` from a raw user pointer or caller-selected kernel address. | Clean static negative for caller-selected source selection at the 26 exact rows. The other 524 census rows and unresolved indirect provenance remain open. No arbitrary `kread`. |
| G5 `copyin` memory-destination recheck | The 13 `x1=mem` rows resolve to stack, global allocation, object-owned, helper-owned, or span-checked ring buffers. The only eight-argument candidate has one caller, which passes `x7 = sp+0x88`; the callee uses that stack address as the destination. | Clean static negative for caller-selected kernel-destination selection at the 13 exact rows. The other 407 `copyin` rows remain open. No arbitrary `kwrite`. |
| G5 `copyin` allocator-return destination recheck | The one `x1=callret` row at `a730fc4` uses the return value of internal allocator `a2b6a18` as the destination and bounds the copy length to `0x400`. Its enclosing function `a72fd08` is the fixup-decoded BSD syscall slot 244 / `posix_spawn` entry at `0xfffffff007c269b0`. | Clean static negative for caller-selected destination selection and app-facing entry resolution at the exact row. No arbitrary `kwrite`. Receipt: `results/g5_copyin_allocator_return_destination_recheck_2026-11-23.md`. |
| G5 `copyin` definition-destination recheck | The 12 `x1=def` rows resolve to authenticated internal pointers, static response buffers, or object state. The only function-argument row, `a78fe00`, receives `x5` as `0`, `1`, or a one-bit internal flag from all six direct callers; `x1` is therefore not a kernel pointer. | Clean static negative for caller-selected destination selection at the 12 exact rows. The other 408 `copyin` rows remain outside this exact recheck. No arbitrary `kwrite`. |
| G5 `copyin` immediate-destination recheck | The five `x1=imm` rows are taint-tool artifacts. `a20cd44` writes into the final half of an `8*n` allocation with length `4*n`; `a7322a4` writes each record into a checked prefix of a summed allocation; `a790a1c`/`a790a68` write into checked `4*n` and `8*n` segments of an authenticated `12*n` buffer; `a7d09e8` writes at most `16*count` bytes into the helper's `16*count` allocation. | Clean static negative for caller-selected destination and an undersized internal range at the five exact rows. The other 415 `copyin` sites remain outside this exact recheck. No arbitrary `kwrite`. |
| G5 `copyin` `connectx` zero-count allocation branch | **REFUTED 2026-11-27 [O]:** the register trace shows `x0` at the wrapper call is `iovcnt` (loaded at `a7cf2ec`, never overwritten before `a7cf488`); the wrapper allocates `iovcnt*16`, the converter copies/expands to exactly `iovcnt*16`, and the consumer walks `iovcnt*16` — no size mismatch on mode 5 or 8. The 2026-11-24 "x0 = 0" premise was a provenance misread. | **Clean static negative.** Supersedes `results/g5_copyin_connectx_zero_count_recheck_2026-11-24.md`. Receipt: `results/g5_copyin_connectx_zero_count_refutation_2026-11-27.md`. |
| G14 decmpfs descriptor-array pointer groom (steer the disclosure slot) | Three arms on device (groom-ports 8 rounds; groom-ooldesc v1 8 rounds, 24 × 41.6 KB pointer-dense kmsgs; v2 6 rounds, 256 kmsgs ≈ 10.6 MB/round). Sends verified (256/256) after fixing the LP64 OOL descriptor layout (`size` at +0xC, flags at +0x8 — the old builder had them swapped; `MACH_SEND_INVALID_TYPE`). Zero descriptor-signature landings in 14 buffers; stable (offset,value) pairs: none beyond one sentinel repeat. Real kernel memory does land (physmap value ×8, KC-range pointer once, 603×`-1` page, 73-qword 0x40-stride table) but moves every round. | **UNSTABLE-DISCLOSURE confirmed with steering refuted.** Channel 100 % reliable; page provenance uncontrollable; no stable kread, no kwrite. Receipt: `results/g14_decmpfs_groom_ooldesc_2026-11-27.md`. |
| Raw-socket families + PF_ROUTE route-message probe | `kptrswipe` 0 kernel hits (mach_port_kobject zeroed, dispatch_qaddr userspace); `mapmem` all IOConnectMapMemory64 types gated 0xe00002c2; raw-socket option census 0 canary violations / 384 probes, only generic SOL_SOCKET reachable (all SOCK_RAW variants EPERM); **PF_ROUTE opens from uid 501**; route-message probe stage A clean ×2, stages B/C pending (probe died twice on its own builder bug — EXC_BREAKPOINT in buildRtm, fixed in ool-v3+; no panic-*.ips). | **Scoped negatives + one open probe.** Receipt: `results/rawsock_rawmsg_infra_2026-11-27.md`. |
| APFS purgeable gate measurement + route-parser deep stages F/G/H | `apfspurge`: ioctl 0xc0184a4f and 0xc0184a32 return EPERM unconditionally from uid 501 on an app-owned APFS file (all types) — the verified class-byte OOB write is unreachable, lead closed by measurement. `rawsock deep`: 152 calls (tail sa_len=255 over-walks, unaligned/zero walks, NEWMADDR/IFINFO types) — 0 unusual errnos, 0 panics; responses are error echoes (our own bytes) or route-owned data — the rt_xaddrs over-read has no user-visible path. | **Both closed [O].** Receipt: `results/rawsock_rawmsg_infra_2026-11-27.md` §5. |
| G5 `copyout` indirect-return recheck | Exact ARM64e tracing closes all 18 `x0=callret` rows. The `a9cb354` and `a9cb748` returns resolve to `OSSerialize::text()` on serializer-owned data after `OSSerialize::getLength()` capacity checks. | Clean static negative for arbitrary source selection at all 18 exact rows. The route is bounded serializer output, not arbitrary `kread`; no arbitrary `kwrite`. |
| G5 `copyout` helper-family recheck | Six exact helper-family rows were traced. `a7c654c`, `a302be0`, `a302c00`, and `a6ff304` now have complete kernel-owned source and bounded-length proofs. `a680850` re-confirms the prior definition-source negative. `a7ea1fc` is closed for 24A446 app-facing reachability because its containing function has zero branch, fixup, literal, and PC-relative references. The separate `a7f23fc` row is closed for its three decoded 24A446 caller families by the authenticated-contract receipt. | Six clean static negatives and one re-confirmed negative. No exact 24A446 app-facing indirect-entry row remains open. Hypothetical external callers and the other 513 provenance rows remain outside this closure. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` `_aio_anchor` allocator-size recheck | The exact `a7eb664` row copies from the `kalloc_type_impl` result at `a7eb610`. Walker `a2ff548` emits only 0x38-byte records while decrementing the same allocation capacity, so `count * 0x38` cannot exceed the allocation. | Clean static negative for the exact row. The 37 allocator-resolved rows now classify as 6 converged and 31 unknown, with 0 suspects. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` record-count allocator-size recheck | Exact rows `a7ec9dc`, `a7efa1c`, `a7ee9fc`, and `a7ee19c` copy from allocator results. Their final lengths are bounded by `min(record_count * 16, allocation/caller capacity)`, `min(record_count * 8, allocation capacity)`, the `a2c0454` helper's bounded `count * 8` result, and a loop count no larger than its `x25 * 8` allocation. | Clean static negatives for all four exact rows. The 37 allocator-resolved rows now classify as 10 converged and 27 unknown, with 0 suspects. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` cursor-span allocator-size recheck | Exact rows `a834970`, `a834ea0`, `a835388`, and `a5c6b54` copy from allocator-backed cursors only after checking the requested span against `allocation_end - cursor`. | Clean static negatives for all four exact rows. The 37 allocator-resolved rows now classify as 29 converged and 8 unknown, with 0 suspects. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` fixed-record allocator-size recheck | Exact rows `a46ada8`, `a47ac18`, `a46c304`, `a47b2c0`, `a48564c`, `a486588`, and `a7974a4` use linked-list or clamped record counts. Each copy length is bounded by the same allocation span or by a checked cursor/end relation. | Clean static negatives for all seven exact rows. The 37 allocator-resolved rows now classify as 20 converged and 17 unknown, with 0 suspects. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` fixed-capacity recheck | Exact rows `a3682b0`, `a52a410`, `a56ce28`, `a56eed4`, `a56fa34`, `a5a3ff8`, `a426ac0`, `a7262cc`, `a420e3c`, `a6fd334`, `a56995c`, `a7601010`, `a775c10`, and `a772994` use a second-allocation clamp, fixed-size copies, typed fixed-size metadata, or a count/length clamp against the allocation capacity. | Clean static negatives for all fourteen exact rows. The separate `aa3a238` callback-contract recheck closes the fifteenth exact allocator-resolved row; the 37-row subset now has 37 converged relations and 0 concrete suspects. No arbitrary `kread` or `kwrite`. |
| G5 `copyout` helper-length recheck | `a431d70` allocates the exact helper capacity and copies the helper's returned `end - cursor` length. The helper checks each backward-built fragment against the remaining destination span. | Clean static negative for the exact row. The 37 allocator-resolved rows now classify as 33 converged and 4 unknown, with 0 suspects. No arbitrary `kread` or `kwrite`. |
| G5 `x0=mem` source-origin triage | 89 memory-origin rows were inspected. Sites `a7d28b8`, `a5467c8`, `a756720`, `a7d2d30`, `a760de0`, `a224814`, `a224ba4`, `a2ce160` (function `a2ce088`), `a2ce220` (function `a2ce174`), `a7d12b8`, `a7d15a0`, `a7eabc0`, `a7d1f94`, `a7d3224`, `a7d3398`, `a7ef924`, `a7d77f8`, `a81f9d0`, `a8353e8`, `a2cf160`, `a2cf27c`, `a2cf3c4`, `a6ff3ec`, `a47a978`, `a737040`, `a73743c`, `a737520`, `a73793c`, `a737984`, `a737bb0`, `a737bf0`, `a737d20`, `a737d60`, `a737db4`, `a737ee0`, `a7600c0`, `a761404`, `a761414`, `a790390`, `a7924bc`, `a792610`, `a7ceb30`, `a79a0d4`, `a7981bc`, `a718208`, `a3e5c0c`, `a427594`, and `a7319cc` (function `a72fd08`) are exact bounded negatives. The other 41 exact call sites are listed in the report. | Clean static negative for the forty-eight exact reviewed sites only. No reviewed site exposes an attacker-selected kernel source or arbitrary length. |
| G5 `x0=mem` source-origin triage | 89 memory-origin rows were inspected. Sites `a7d28b8`, `a5467c8`, `a756720`, `a7d2d30`, `a760de0`, `a224814`, `a224ba4`, `a2ce160` (function `a2ce088`), `a2ce220` (function `a2ce174`), `a7d12b8`, `a7d15a0`, `a7eabc0`, `a7d1f94`, `a7d3224`, `a7d3398`, `a7ef924`, `a7d77f8`, `a81f9d0`, `a8353e8`, `a2cf160`, `a2cf27c`, `a2cf3c4`, `a6ff3ec`, `a47a978`, `a737040`, `a73743c`, `a737520`, `a73793c`, `a737984`, `a737bb0`, `a737bf0`, `a737d20`, `a737d60`, `a737db4`, `a737ee0`, `a7600c0`, `a761404`, `a761414`, `a790390`, `a7924bc`, `a792610`, `a7ceb30`, `a79a0d4`, `a7981bc`, `a718208`, `a3e5c0c`, `a427594`, `a7319cc` (function `a72fd08`), `a7c7800` (function `a7c775c`), `a75b308` (function `a75b05c`), `a460960` (function `a4607dc`), `a46a3d4` (function `a46a328`), `a38b6ec` (function `a38b610`), `a38bf28` (function `a38be04`), `a46c7dc` (function `a46c414`), `a47b79c` (function `a47b3d4`), `a46a82c` (function `a46a3f4`), `a488f04`, `a488f28`, and `a48900c` (function `a488c24`), `a503920` (function `a50240c`), `a52d110` (function `a52c43c`), `a530414` (function `a530264`), `a530924` (function `a5305d8`), `a61fb2c` (function `a61ed38`), and `a652408` (function `a652334`) are exact bounded negatives. The other 23 exact call sites are listed in the report. | Clean static negative for the sixty-six exact reviewed sites only. No reviewed site exposes an attacker-selected kernel source or arbitrary length. |
| G5 `x0=mem` source-origin triage (current recheck) | The 24A446 follow-up adds `a764260` as an exact bounded negative: the global pointer/length pair is read under a shared lock, published only after a bounded allocation and same-length `copyin` under the exclusive lock, and checked against caller capacity. The report now has 67 exact negatives and 22 open call sites. | Clean static negative for the reviewed site. No attacker-selected kernel source or arbitrary length was demonstrated. |
| G5 `x0=mem` MPTCP `SIOCGCONNIDS` recheck | The 24A446 follow-up closes `a652530` and `a652598`: the 64-bit and 32-bit branches walk the kernel-owned MPTCP subflow list and copy only the fixed four-byte `mpts_connid` field at node offset `+0x1c` to the user destination. The report now has 69 exact negatives and 20 open call sites. | Clean static negative for arbitrary kernel-source selection and arbitrary copy length at both exact sites. No device test was justified. |
| G5 fcntl output-provenance recheck | The 24A446 follow-up closes `a7169d4` (`F_ADDFILESIGS_INFO`, fixed 20-byte code-directory hash plus four-byte hash type) and `a716d50` (generic fcntl ioctl output backed by a zeroed 128-byte stack buffer or an exact-size heap allocation). The report now has 71 exact negatives and 18 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at both exact sites. No device test was justified. |
| G5 interface/NECP source-provenance recheck | The 24A446 follow-up closes `a485d74` and `a485dfc` (count-gated kernel interface-list records, fixed 16-byte copies), `a536b5c` (counted NECP client result buffer), `a536bb4` (counted NECP assigned-members buffer), and `a5371e4` (counted NECP flow assigned-results buffer). The report now has 76 exact negatives and 13 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at the five exact sites. No device test was justified. |
| G5 queue-payload source-provenance recheck | The 24A446 follow-up closes `a1f9d54`, `a1f9f00`, and `a1f9fb8`: each queue-node payload length is derived from the node span and checked against the available source span before copyout. The report now has 79 exact negatives and 10 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at the three exact sites. No device test was justified. |
| G5 zeroed-stack and circular-buffer source-provenance recheck | The 24A446 follow-up closes `a20ed78` (fixed eight-byte copy from a zeroed stack slot) and `a40265c` (fixed-size `0x4a7680` circular buffer with lock-protected, wrap-aware cursor spans and a user-capacity check). The report now has 81 exact negatives and 8 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at the two exact sites. No device test was justified. |
| G5 NECP observer-update lifetime recheck | The 24A446 follow-up closes `a5304a0`: the detached update node remains owned by the caller until after copyout, its allocation size is stored with the node, and the user capacity is checked before copying. The report now has 82 exact negatives and 7 open call sites. | Clean static negative for arbitrary kernel-source selection, over-length copyout, and the suspected detached-node UAF at the exact site. No device test was justified. |
| G5 internal event-buffer output recheck | The 24A446 follow-up closes `a72f414` and `a72f5a8`: the backing buffer is kernel-owned and installed with a fixed `0x48000` request; append operations advance the cursor only after remaining-capacity and pointer-wrap checks; both output lengths are derived from the bounded cursor span or internal record counters. The report now has 84 exact negatives and 5 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at both exact sites. No device test was justified. |
| G5 global-ring zerofill-state recheck | The 24A446 follow-up closes `a38b768`: kernel initialization publishes the backing pointer and capped maximum, while the two adjacent zerofill state words used by the scan and copy path have no writer in any kernelcache image and remain zero. The report now has 85 exact negatives and 4 open call sites. | Clean static negative for the exact site; its final copy length is zero. No device test was justified. |
| G5 fixed-object source-provenance recheck | The 24A446 follow-up closes `a57fc8c` and `a57ff8c`: both selected nodes come from a constructor that zeroes a `0x508`-byte object and copies only `0x428` bytes of validated input; the two copyout lengths are fixed at `0x428` and `0x4b0`. The report now has 87 exact negatives and 2 open call sites. | Clean static negative for arbitrary kernel-source selection and over-length copyout at both exact sites. No device test was justified. |
| G5 residual provider-dispatch recheck | The built-in ARM64 block table is all `NO_BDEVICE`; the XNU dynamic memory-device block handler is privileged and has no `F_TRANSCODEKEY` case; 2,439 cdevsw-shaped entries contain no exact `0x4b` command branch. The remaining length and source questions were closed by the filesystem, FIFO, socket-filter, and protocol-control review. | Scoped clean negative for the enumerated 24A446 provider routes. No exact G5 source-provenance row remains open. No device test was justified. |
| G5 `vnop_ioctl` provider census | The 24A446 census resolves the built-in `deadfs`, FIFO, `specfs`/`devfs`, error, APFS, LIFS, and tmpfs shapes. Stable deadfs returns `EBADF`; transitional deadfs reuses the existing vnode vector. FIFO reaches the socket ioctl path, but no socket-filter registration wrapper has a kernel/kext direct or GOT reference, and 30 unique protocol-control bodies contain no exact `0x4b` branch. | Scoped clean negative for the standard `F_TRANSCODEKEY` dispatch inventory. No exact G5 source-provenance row remains open; no device test was justified. |
| G5 provider-table registration and callback trace | The `aa41534` consumer loads its count from `0xfffffff007c6f11c` and table from `0xfffffff007c6f128`. Kernel initialization publishes the table. The sole registration routine, `0xfffffff00aa3894c`, has four authenticated importers: AKSAnalytics, AppleImage4, AMFI, and sandbox. Their call sites pass component-owned static objects; three `+0x158` callback slots are zero, and the live AMFI callback does not store through the caller's source/length output pointers. No app or syscall path inserts a provider in 24A446. | Clean negative for caller-controlled provider insertion and the exact `aa41534` source/length branch. Together with the provider-dispatch closure below, all 89 G5 `x0=mem` rows are closed. |
| G5 `F_TRANSCODEKEY` provider-dispatch closure | The final `a714f3c` row is backed by a fixed 128-byte allocation. Stable deadfs returns `EBADF`; transitional deadfs only VCALLs the existing vnode provider. FIFO reaches socket ioctl, but the `sflt_register_internal` and `sflt_register` wrappers at `a7e95fc` and `a7e9b4c` have no kernel/kext direct or GOT references, and the 30 unique `pru_control` bodies have no exact `0x4b` branch. | Scoped clean negative for the enumerated 24A446 app-openable routes. The G5 report now has 89/89 exact `x0=mem` rows closed. No arbitrary kread/kwrite. No device test. |
| IOSurface selector-17 replacement schedule `ios1_hammer64_pregap5_2026-11-23` | The no-flash runner waited through 60 CoreDevice reachability attempts. The app never started and the helper recorded `LAUNCH-FAIL`. | Harness-gated. Not a clean negative, not a positive, and not survival evidence. |
| IOSurface 32-client in-flight ring | 130 rounds reached the null-UAF schedule without a same-zone replacement, controlled pattern, non-null stale pointer, or kernel pointer. | Clean negative for that exact schedule only. |
| IOSurface 64-client in-flight ring | 106 rounds filled a 64-client same-type ring after each victim close. All 106 controlled walks and 105 release-test walks returned `st=4`; there was no new panic and the app exited `rc=0`. | Clean negative for that exact schedule only. The wider replacement branch remains open. |
| IOSurface 16-client staged in-flight ring, 500 pre-gap rounds, 20 ms gap | 170 rounds completed. Every close reported `ok=1,inflight=1`; every fill reported `got=16,pool=16`; every GPU and ring-release walk returned `st=4`; no run-local `kptr`, `khit`, controlled pattern, non-null stale field, new panic, or non-zero exit occurred. | Clean negative for this exact schedule only. The wider selector-17 replacement branch remains open. |
| IPC1 Site-2 grow race, 20 seconds / 2 threads | The table grew through 60 rounds to `68266`; the Site-2 carrier executed `1244610` arms; all `18140` notify calls returned `kr=0`; the helper survived and emitted no panic or mutation oracle. | Clean negative for this exact schedule only. The broader device reachability/oracle path remains open because this arm registered no notifications; the host-side producer invariant is separately closed. |
| IOKit type-4 selector complement | AppleCLCD2 completed 484 declared-shape calls with 55 reached handlers; H1xANELoadBalancer completed 144 calls with 8 reached handlers. Neither receipt contained a `KPTR` or `GUARD=` line, and neither run crashed. IOMobileFramebuffer type 4 selector 0 and zero-pattern selector 6 completed, but the four-pattern selector-6 isolation reproduced the silent hang before the local SSH wait was interrupted. | Clean negative for the two completed exact schedules and the two completed IOMobileFramebuffer isolated cells. The nonzero selector-6 path remains liveness-inconclusive; the broader display-provider and indirect-dispatch paths remain open. |
| `_ipc_port_dnnotify` H1 lifetime race, 30 seconds / 4 threads | The installed helper completed its intentional 30-second cap with `1713935` owner loops, `5141805` successful registrations, and `594876` kernel calls (`273364` `kr=0`, `321512` `kr=0xf`). It survived with no panic, reboot, mutation oracle, or privilege transition. | Clean negative for this exact `ring` schedule. The static lifetime candidate and other IPC request-table consumers remain separate open questions; no arbitrary kread or kwrite was demonstrated. |
| IPC1 `site4` mode validation | `ipc1race 30 4 site4` printed `mode=grow`, so the installed helper ignored or fell back from the requested mode. The actual default grow run completed 254 rounds with no table growth, `9185624` allocations, `5163283` registrations, and no panic or mutation oracle. | Clean negative for the exact default grow schedule that actually ran. Not Site-4 coverage; the distinct Site-4 device mode remains an open harness item. |
| IPC1 low-water default grow arm, 12 seconds / 2 threads | After relaunch, `portcount` reported `table_size=256`, `in_use=162`, and `headroom=94`. The arm completed 60 entry-table growth rounds to `68266`, made `7444925` successful registrations and cancels, returned `kr=0` for all `7456197` notify calls, and survived. | Clean negative for the exact low-water grow schedule. The static discarded-bounds sink still lacks an out-of-range producer value and kernel mutation oracle. |
| IPC controls: `dnnotify 12 1` and `ipcfuzz 12000 2` | `dnnotify` completed `2979569` owner loops with `kr=0` and `kr=0xf` only; `ipcfuzz` completed its 12,000-operation run with 13,464 `kr=0` and six `kr=0xf` results. Both helpers survived. | Clean negatives for the exact controls. No arbitrary kread or kwrite. |
| CVE-2026-86950 vendored glyph trigger | The exact 852-byte trigger font and 1,397-byte embedded-font PDF survived `pdfdraw`, six-second `pdfpreview`, and `qltest` with zero new crashes. `fontservicesd` remained alive after registration. | Clean negative for the exact tested iOS PDF/QuickLook/font-service vehicles on 24A446. Not a global statement about every CoreGraphics entry point. |
| Public CVE-2026-112611 Type-5 read-only target seed | The public 24,509-byte Type-4/CMYK seed with invalid target `0x41414141` survived the six-second in-process preview but produced one new `QuickLookUIExtension` crash. | Scoped QuickLook crash positive. No pulled `WnR=1`/`far` receipt, no kernel address/value target, and no arbitrary kread or kwrite. |
| 24A446 CoreGraphics and FontParser static lead | The extracted 24A446 `CoreGraphics` image still contains the publication's scalar `fcvtzs` move conversion versus vector `fcvtzs` plus `xtn` line conversion, with neither published `CG-SEC` fix string. The same cache contains `TType1Scaler` and Type 1/CFF parser symbols but lacks the `TBufferedCharStringStreamingContext::Push`/`Pop` additions seen in 24B156; the missing names can reflect inlining. | **Open static reachability lead.** It identifies pre-fix-looking userspace code, but the exact PDF trigger did not reach it in the tested vehicles and no kernel address/value oracle exists. It is not arbitrary kread or kwrite. |
| CFF/Type1 embedded-PDF control | A temporary 4,151,223-byte PDF embedding the system `SF-Pro-Text-Regular.otf` CFF table survived `pdfdraw`, a three-second `pdfpreview`, and `qltest` with zero new crashes. | Clean negative for the exact benign CFF/Type1 vehicle. It keeps the adversarial Type 1/CFF parser branch open and supplies no kernel address/value oracle. |
| Type-5 function-range boundary, generated `/DeviceGray` family | In-process draw survived `R=1..7` and lost the helper at `R=8,16,32,64,136`; the journal recorded `PRE` without a `POST` for the latter cells. | Userspace crash positive for this generated family. No kernel panic, kernel pointer oracle, uid transition, arbitrary kread, or arbitrary kwrite. |
| IOSurface filtered `AppleM2ScalerCSCDriver` reclaimer, 94 staged rounds | The class opened repeatedly with `got=1,pool=1`, but the run ended in the known selector-17 null stale-client panic: `x0=0`, `far=0x8`, `esr=0x96000005`. No controlled pattern, non-null replacement, kernel pointer, selected address, or selected value appeared. | Clean positive for the exact null-UAF/DoS execution. Clean negative for controlled replacement and arbitrary kread/kwrite in this exact schedule. The broader replacement branch remains open. |
| decmpfs groom recheck, three 131072-byte reads | The device returned 43, 4, and 6 kernel-range qwords across the three fills. Pairwise fingerprints differed, and the stable kernel-range offset set was empty. | Clean positive for bounded unstable kernel-data disclosure. Clean negative for a stable address oracle, caller-selected kread, and kwrite. |
| AppleKeyStore selectors 0/1/16, 24A446 versus 24B156 | Both selector handlers ignore `IOExternalMethodArguments.structureInput` and `structureInputSize`; the generic size-accurate OSData helper is a separate path. | Clean static negative for caller-controlled variable-size memory safety, stable address-selected kread, and kwrite in selectors 0/1/16. Deeper SEP-command parsing through other selectors remains open. Receipt: `results/applekeystore_selectors_24b156_recheck_2026-11-27.md`. |
| IONVMeFamily flash-type table index, 24A446 versus 24B156 | The `+0xc1c` byte reaches an unchecked scaled table load in both images. The table contains diagnostic NAND-name strings; the IONVMe kext has no writer for `+0xc1c`. | Clean static positive for the unchecked-index robustness defect. Clean negative for app-controlled kernel R/W in the reviewed path. Hardware-invalid runtime behavior and an upstream writer outside the kext remain open. Receipt: `results/ionvme_flash_type_index_24b156_recheck_2026-11-27.md`. |
| VM/COW copy-on-read/object-copy/page-push helper family, 24B156 | Same-train KDK matching names the predicate, locked-copy, and page-push blocks. A446 contains the external-object COW panic that B156 replaces. The helper outputs remain stack-owned; traced stores update internal VM/page state. The enclosing `vm_object_update` and `vm_fault_page` functions retain indirect pager/page callbacks and unresolved VM-state stores. | Clean static negative for direct arbitrary kread/kwrite through the helper family; scoped COW panic/handling defect. Whole-function COW state-transition impact remains OPEN because the stripped kernel does not prove every changed-path store or indirect callback contract. Receipt: `results/cow_vm_24b156_recheck_2026-11-27.md`. |

Receipts:

- [`wdqrace_recheck_2026-11-21.md`](/path/to/sptm-lab/results/wdqrace_recheck_2026-11-21.md)
- [`dcp_remaining_delta_audit_2026-11-23.md`](/path/to/sptm-lab/results/dcp_remaining_delta_audit_2026-11-23.md)
- [`dcp_27_3_beta_delta_audit_2026-11-23.md`](/path/to/sptm-lab/results/dcp_27_3_beta_delta_audit_2026-11-23.md)
- [`iosurface_ios32_inflight_ring_recheck_2026-11-23.md`](/path/to/sptm-lab/results/iosurface_ios32_inflight_ring_recheck_2026-11-23.md)
- [`iosurface_ios64_inflight_ring_recheck_2026-11-23.md`](/path/to/sptm-lab/results/iosurface_ios64_inflight_ring_recheck_2026-11-23.md)
- [`iosurface_ios16_inflight_pregap500_ring_recheck_2026-11-23.md`](/path/to/sptm-lab/results/iosurface_ios16_inflight_pregap500_ring_recheck_2026-11-23.md)
- [`ipc1race_site2_20s2_recheck_2026-11-23.md`](/path/to/sptm-lab/results/ipc1race_site2_20s2_recheck_2026-11-23.md)
- [`iokit_type4_selsweep_recheck_2026-11-23.md`](/path/to/sptm-lab/results/iokit_type4_selsweep_recheck_2026-11-23.md)
- [`dnnotify_recheck_2026-11-23.md`](/path/to/sptm-lab/results/dnnotify_recheck_2026-11-23.md)
- [`ipc1race_site4_mode_validation_2026-11-23.md`](/path/to/sptm-lab/results/ipc1race_site4_mode_validation_2026-11-23.md)
- [`ipc_device_matrix_2026-11-23.md`](/path/to/sptm-lab/results/ipc_device_matrix_2026-11-23.md)
- [`pdf_parser_miphone_matrix_2026-11-23.md`](/path/to/sptm-lab/results/pdf_parser_miphone_matrix_2026-11-23.md)
- [`openable_validated_inventory_krw_regrade_2026-11-23.md`](/path/to/sptm-lab/results/openable_validated_inventory_krw_regrade_2026-11-23.md)
- [`g5_copyout_undersize_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_undersize_recheck_2026-11-23.md)
- [`g5_copyin_undersize_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyin_undersize_recheck_2026-11-23.md)
- [`g5_copyout_canonicalized_table_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_canonicalized_table_recheck_2026-11-23.md)
- [`g5_copyout_definition_source_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_definition_source_recheck_2026-11-23.md)
- [`g5_copyout_indirect_return_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_indirect_return_recheck_2026-11-23.md)
- [`g5_copyout_helper_family_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_helper_family_recheck_2026-11-23.md)
- [`g5_copyout_aio_anchor_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_aio_anchor_recheck_2026-11-23.md)
- [`g5_copyout_record_count_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_record_count_recheck_2026-11-23.md)
- [`g5_copyout_cursor_span_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_cursor_span_recheck_2026-11-23.md)
- [`g5_copyout_fixed_record_span_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_fixed_record_span_recheck_2026-11-23.md)
- [`g5_copyout_fixed_capacity_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_fixed_capacity_recheck_2026-11-23.md)
- [`g5_copyin_memory_destination_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyin_memory_destination_recheck_2026-11-23.md)
- [`g5_copyin_allocator_return_destination_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyin_allocator_return_destination_recheck_2026-11-23.md)
- [`g5_copyin_definition_destination_recheck_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyin_definition_destination_recheck_2026-11-23.md)
- [`g5_copyout_mem_origin_triage_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_mem_origin_triage_2026-11-23.md)
- [`g5_fcntl_output_provenance_audit_2026-11-23.md`](/path/to/sptm-lab/results/g5_fcntl_output_provenance_audit_2026-11-23.md)
- [`ios1_hammer64_pregap5_2026-11-23` device log](/path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/ios1_hammer64_pregap5_2026-11-23/devrun.log)

- [iosurface_m2scaler_filtered_ring_2026-11-23.md](/path/to/sptm-lab/results/iosurface_m2scaler_filtered_ring_2026-11-23.md)
- [g14_decmpfs_groom_recheck_2026-11-23.md](/path/to/sptm-lab/results/g14_decmpfs_groom_recheck_2026-11-23.md)

### Repeatability measurement — decmpfs read-back (2026-11-27)

A repeatability harness now exists and was run on the device: `krw`
(`JBApp/KRWRepeat.swift`) plus `lab/krw_repeat.py`. Five invocations
(3, 4, 6, 6, 6 samples of the `chunked-produce0-one` vector, 300–400 ms apart)
all returned `NO_STABLE_OFFSET` with host/device parity `OK`.

| Measure | Result |
|---|---|
| Within-run offsets that repeat with the same value | 0 of 1,886 distinct kernel-shaped offsets |
| Cross-invocation pairs matching the previous ledger record | 0 |
| Pointer-shaped words (`0xfffffff0…` / `0xffffffe0…`) in the final plain run | 2 in 98,304 words, each once, both outside the mapped image |
| Groom mode (`repeat N 0 groom`, xattr fill + 64-port spray) | `NO_CONTROLLED_FILL`, 2 runs, 0 of 163,840 fill words returned |
| Groomed pointer incidence | 1 of 10 groomed samples: 101 page-aligned pointers in one 24 KiB window, non-repeating offset |
| Backend state | `kread` NONE, `kwrite` NONE, `address_select` ABSENT |
| `read64` / `write64` | `E_NOSYS`, exit 3, address never dereferenced |

The classifier correction matters for older rows in this ledger: the historical
"kernel-shaped qwords" count used `value >= 0xffff000000000000`, which also
matches `0xffffffffffffffff` fill and `0xffffffff…` sign-extended data. In the
2026-11-27 samples those two classes account for essentially every hit, so the
earlier "bounded kernel-heap disclosure" rows should be read as "bounded
unstable disclosure of non-address data" until a run produces a pointer-shaped
value at a repeated offset.

This is a clean negative for an address oracle on this vector and schedule. It
does not close other vectors or other read paths.

CVE localization pass: `lab/kc/va_disasm.py` + the kext delta give a 276-row guard census over app-openable families; one row is localized at instruction level — AppleSEPKeyStore state switch, A `0xfffffff00917dd98` (`{0,1}`) vs B `0xfffffff0091b7010` (`{0,1,2}`) — registered in `krw_pin.json` as `examined_not_primitive`. No address-select backend; grading still `NO_STABLE_OFFSET`.

Receipt: [`krw_repeat_receipt_2026-11-27.md`](/path/to/sptm-lab/results/krw_repeat_receipt_2026-11-27.md) ·
Symbolization pass: `lab/kc/sym_transfer_macos.py` names 1103 core-kernel functions on 24A446 from the host arm64e nlist (exported API only); the 426 changed A→B pairs have zero names, so the binary-only route to 112606 is measured-closed, not just blocked. Grading rerun `--samples 4`: `NO_STABLE_OFFSET`, 23 kernel-shaped words all sentinel, `parity: OK`.

Round-4: fuzzy naming takes the map to 2324 and names 75 of 426 changed pairs; endpoint anchoring resolves only `copyoutstr`; openable-kext text has 91,684 branches and 0 leaving the kext, so the dispatch→copyout walk is unanchorable by branch scan. Grading unchanged.

Round-5: kext→kernel call resolution works (GOT low-32 = kernelcache file offset; 23,021 sites / 437 targets); decmpfs vectors regenerated but not yet pushed — device launch blocked on the on-device developer-certificate trust prompt.

Round-7: callee-graph anchoring is calibrated (gated 14/14 correct) but yields no gated candidate for copyout/copyin/uiomove — copyout's only resolvable neighbours are panic and memcpy. Endpoint naming stays open; device loop paused (phone hot, helper trust blocked).

Round-8: device loop restored (certificate trusted; helper had been uninstalled by the system); 16 rfork layouts all read back 0 B, so the vector payload stays unrecoverable; new guard refuses grading an empty capture. `write64` verified to issue no store.

Round-8: [`round8_loop_restored_2026-11-28.md`](/path/to/sptm-lab/results/round8_loop_restored_2026-11-28.md) ·
Round-7: [`callee_graph_anchor_2026-11-27.md`](/path/to/sptm-lab/results/callee_graph_anchor_2026-11-27.md) ·
Round-5: [`round5_vectors_and_indirect_calls_2026-11-27.md`](/path/to/sptm-lab/results/round5_vectors_and_indirect_calls_2026-11-27.md) ·
Reachability: [`ios_side_symbols_and_reachability_2026-11-27.md`](/path/to/sptm-lab/results/ios_side_symbols_and_reachability_2026-11-27.md) ·
Symbol map: [`sym_transfer_arm64e_2026-11-27.md`](/path/to/sptm-lab/results/sym_transfer_arm64e_2026-11-27.md) ·
Localization: [`cve_112606_112665_localization_2026-11-27.md`](/path/to/sptm-lab/results/cve_112606_112665_localization_2026-11-27.md) ·
protocol: [`KRW_REPEAT_HARNESS.md`](/path/to/sptm-lab/kern%20rw/KRW_REPEAT_HARNESS.md)

### Open residuals

The following items remain open because they are not clean negatives or clean
positives for the broader arbitrary kernel R/W objective:

1. The IOSurface selector-17 replacement branch. The null-UAF consumer is
   real, and the filtered AppleM2ScalerCSCDriver reclaimer is reachable, but
   its stale field remained null through 94 rounds. The current 16-, 32-, and
   64-client schedules also have not produced a controlled replacement object.
   The large spray run remains resource-confounded and inconclusive.
2. The 24A446 IPC request-table device reachability and oracle branch.
   Site-2/Site-4 contains an instruction-level discarded-bounds write shape,
   but the device schedules so far have not supplied an out-of-range index or
   produced a kernel mutation oracle. The reviewed host-side `ie_request`
   producer invariant is closed. The 20-second/2-thread Site-2 arm was a clean
   negative for its exact cell; the 45-second/4-thread arm was helper
   resource-inconclusive. The installed `ipc1race ... site4` token fell back
   to `mode=grow`, so it did not exercise a distinct Site-4 carrier.
   The fresh low-water grow arm did exercise 60 table-growth rounds and still
   produced no out-of-range index or kernel mutation. The broader producer
   invariant and oracle question remains open.
3. The broader G14 dynamic complement. The bounded `decmpfs` and `csops`
   disclosures are positive read-side findings, but the fresh decmpfs groom
   still has no stable address oracle or write direction.
4. DCP provider and transport provenance outside the reviewed vtable clusters,
   including privileged or non-app callers and the AppleDCP EPI response
   transport.
5. The CoreTrust 24A446→24B119 validation delta. It remains a code-signing
   logic-audit lead, not a kernel R/W finding.
6. Indirect app-openable dispatch and the remaining non-app DCP/ANE producer
   paths. The validated inventory is negative for the reviewed direct sinks,
   but it does not prove a negative for unresolved indirect calls.
7. G5 copyout allocator provenance. The copyout pass resolved 37 of 550
   sites and found no concrete undersized-buffer suspect in that subset. The
   `_aio_anchor`, record-count, cursor-span, fixed-record, fixed-capacity,
   and `aa3a238` callback-contract rechecks now close all 37 resolved rows.
   The exact device route to `aa3a238` completed 128 calls with no OOB,
   overrun, crash, or R/W oracle. The remaining 513 allocator-provenance
   rows are not closed because their allocator source or size data flow is
   unresolved.
8. G5 copyin destination provenance. The copyin pass resolved 49 of 420
   sites and found no concrete undersized-buffer suspect in that subset. The
   remaining 371 sites are not closed because their destination provenance or
   size relation is unresolved. One of those rows is now prioritized as the
   app-facing `connectx` zero-count allocation lead. It remains open because
   the runtime non-null allocation and converter reachability are unverified.
9. The IOMobileFramebuffer type-4 exact-shape device schedule timed out before
   producing a digest. AppleCLCD2 and H1xANELoadBalancer type-4 schedules are
   clean negatives for their completed calls, but the timeout is not evidence
   of a negative for IOMobileFramebuffer or for the broader display-provider
   path.
10. The PDF branch now has a reproducible userspace Type-5 crash family, a
    clean negative for the vendored CVE-2026-86950 glyph trigger on the tested
    24A446 vehicles, and an open static reachability lead because the 24A446
    CoreGraphics image still contains the publication's pre-fix-looking
    conversion pattern. Neither result supplies a kernel boundary or closes
    the remaining IPC/kernel producer branches.
11. AppleKeyStore blob-consuming selectors and their deeper SEP-command
    parsers. The generic inline pointer/length boundary, output-size helper,
    and exact out-of-line descriptor mapping path are clean negatives. The
    downstream SEP-command parser for selectors 101, 162, and 168 remains
    open. Receipt:
    results/applekeystore_blob_selectors_24b156_recheck_2026-11-27.md.
12. IONVMe flash-type provenance outside the IONVMeFamily kext and runtime
    behavior for an invalid hardware value. The app-controlled R/W question is
    closed for the reviewed path, but the broader producer and device behavior
    are not.
13. The broader CVE-2026-112576 VM/COW state-transition family. The inspected
    helper stores are internal, but the stripped core kernel does not separate
    every changed VM row or prove the impact of each transition.
14. CVE-2026-112665 remains open. The AppleSEPKeyStore state-switch row is
    localized, but it has no demonstrated disclosure sink or address-selection
    path. The fixed `0x1000` descriptor-length theory is a clean negative.
    The downstream out-of-line source, length, and capacity contract remains
    open. The reproducible B156 stack scan has zero candidates in its covered
    rule, but leaves 73 moved-stack sites and 41 undecidable-length sites open.
    The historical 35-row result is not canonical because the scanner has an
    artifact-keying defect and a hard-coded A446 copyout target. The core
    kernel is stripped, and other disclosure-fix shapes remain uncovered. The
    IOHID caps-table pair stays under CVE-2026-112515. Receipt:
    results/cve_112665_24b156_localization_recheck_2026-11-27.md.
15. Artifact-keyed copyout residual coverage remains open. The moved-stack
    sites cannot be compared in one frame coordinate without path-sensitive
    stack tracking: 75 on 24A446 and 73 on 24B156. The undecidable-length
    bucket has 41 sites per build with no proven upper bound. No clean positive
    or clean negative was assigned within either residual bucket. Receipt:
    results/copyout_artifact_gate_2026-11-27.md.
16. The residual buckets now have an exhaustive row list. The artifact-keyed
    wrapper emits 116 rows for 24A446 and 114 rows for 24B156. The accounting
    assertions preserve 75/73 `sp-moved` rows and 41/41
    `undecidable-length` rows. The verdict remains OPEN, with zero candidates.
    The row list is diagnostic evidence, not a kernel read or write primitive.
    Receipts:
    results/copyout_residual_rows_2026-11-27.md and
    results/copyout_residual_rows_2026-11-27.json.
17. The copyout analyzer has a confirmed coverage defect for direct
    `mov x0, sp`: the documented form is not seeded in the `SP` map. An
    in-memory shadow recovered 39 rows per build from the prior non-stack
    bucket. The writeback-aware result has 25 rows per build under the narrow
    coordinate-model condition and 14 uncertain rows per build. Five rows per
    build contain stack-memory writeback before the source definition. The
    shadow produced zero candidates. This is an analyzer false-negative risk,
    not a kernel leak or R/W finding. Receipts:
    results/copyout_mov_sp_shadow_2026-11-27.md and
    results/copyout_mov_sp_manual_review_2026-11-27.md.
18. An independent linear-not-CFG SP-provenance model reproduces 43 missed
    SP-derived rows per build: 39 constant rows and four dynamic rows. All
    43 rows per build have branch or call context, and zero candidates were
    produced. The conditional `csel` form remains unresolved rather than
    being counted as definitely SP-derived. This is corroborating analyzer
    undercoverage, not a kernel leak or R/W finding. Receipt:
    results/copyout_sp_provenance_gap_2026-11-27.md.
19. A direct-branch CFG review now covers the 39 shadow-recovered rows per
    build. Twenty-two rows per build have direct `mov x0, sp` origin and no
    modeled pre-source stack change on every modeled path. Thirteen rows have
    direct origin with a stack-change concern, three have mixed or unknown
    origins, and one is behind an unresolved indirect transfer. The review
    records one possible post-source stack change per build. Definition
    tracking finds 33 rows per build with one modeled definition address for
    each of x0, x1, and x2; the remaining rows have alternate or unknown
    definitions. Zero candidates were produced, and all rows remain OPEN
    because initialization, length, and caller reachability are separate
    gates. Receipt:
    results/copyout_sp_cfg_review_2026-11-27.md.
20. A bounded path-state coverage pass re-disassembled the 39 recovered rows
    per build without rebuilding the full kernel call index. It carried the
    stack delta, simple stack-relative registers, x0 source, x1 definition,
    constant x2 length, and direct store coverage. Twenty-three rows per build are
    scoped clean negatives for the exact stack-byte initialization predicate.
    The remaining 16 rows per build are OPEN: 36 are direct-branch reachable,
    two hit the explicit path-state budget, and one remains behind an
    unresolved indirect transfer. The dominant unresolved semantics are
    unknown lengths, unresolved destinations, and incomplete direct coverage.
    Unknown store-address state is retained when source bytes are missing and
    ignored only when known direct stores already cover every source byte.
    The pass preserves x19 through x29 across direct bl calls and clears all
    tracked registers across indirect calls. Zero candidates were produced.
    Receipt:
    results/copyout_sp_path_coverage_2026-11-27.md.
21. A separate in-memory check raised the local path limits for the two
    stored budget rows. Both functions are 277 instructions and 45 direct-CFG
    blocks. The final `x2` definition is `csel x2, x21, x8, eq` at
    `0xfffffff00a420aac` / `0xfffffff00a4618e8`, so the length is not a fixed
    constant in the bounded model. Both rows still hit the state cap and stay
    OPEN. The authoritative receipt was not changed. No candidate or kernel
    R/W claim was produced. Receipt:
    results/copyout_sp_path_coverage_2026-11-27.md.
22. An exact helper-body recheck covered the five previously unresolved
    direct-coverage rows per pinned build. The large-path helper receives
    `sp` or `sp+0x10` with a length at least `0x80` and follows its verified
    zero-fill path. The record helper unconditionally writes the first 16
    bytes before its first branch. All ten source ranges are therefore scoped
    clean negatives for stack-byte initialization, with zero candidate rows.
    The broader review remains OPEN and this receipt makes no kernel leak or
    kernel R/W claim. Receipt:
    results/copyout_helper_fill_recheck_2026-11-27.md.
23. A finite-value CFG recheck covered the paired `csel` copyout callsites
    `0xfffffff00a420980` and `0xfffffff00a4617bc`. Both select only `0x12f`
    or `0x150`; both use `mov x0, sp`; and the initial zeroing block dominates
    the call block in the direct-branch CFG. The contiguous `[0, 0x150)`
    stack range is initialized on both builds, so both rows are scoped clean
    negatives for stack-byte initialization. The broader review remains OPEN.
    Receipt: results/copyout_csel_length_recheck_2026-11-27.md.
24. A bound-and-zeroing recheck covered the paired copyout rows
    `0xfffffff00a3dceac` and `0xfffffff00a41dcc0`. Both builds compare the
    unsigned `x19` length against `0x100`, route accepted values through a
    dominating zeroing block that covers `[sp, sp+0x100)`, and copy with
    `x2 = x19`. Both rows are scoped clean negatives for stack-byte
    initialization, with zero candidate rows. The broader review remains
    OPEN. Receipt: results/copyout_bounded_length_recheck_2026-11-27.md.
25. A loop-invariant CFG recheck resolved the two path-budgeted final
    copyout rows `0xfffffff00a420ab8` and `0xfffffff00a4618f4`. Both builds
    select only `0xff` or `0x110`, and the zeroing block dominates the call
    block in the 45-block direct CFG. The active prefix has no indirect
    control flow or stack-pointer change after zeroing. The contiguous
    `[sp, sp+0x110)` range covers both lengths, so both rows are scoped clean
    negatives for stack-byte initialization. The broader review remains OPEN.
    Receipt: results/copyout_budget_csel_recheck_2026-11-27.md.
26. A fixed-source recheck resolved the paired unknown-destination rows
    `0xfffffff00a38bef4` and `0xfffffff00a3ccab8` for the narrow source
    question. In both builds, `ldp q0, q1` reads the same 32-byte record from
    `com.apple.kernel.__const`, `stp q0, q1, [sp]` fills the stack source,
    `mov x0, sp` selects that source, and `mov w2, #0x20` fixes the copy
    length. The fill block dominates the copyout block, and no active-path
    stack adjustment follows the fill. Both rows are scoped clean negatives
    for uninitialized stack-source bytes, with zero candidate rows. Constant
    provenance does not close destination provenance, caller reachability, or
    the broader kernel R/W review. Receipt:
    results/copyout_const_fill_recheck_2026-11-27.md.
27. A clamped-zero recheck resolved the paired unknown-length rows
    `0xfffffff00a5bdd40` and `0xfffffff00a600930` for the narrow source
    question. Both builds compute `x19 = min(unsigned w8, 0x1a8)`, select
    `x0 = sp`, and copy with `x2 = x19`. A dominating zero-fill covers the
    complete `[sp, sp+0x1a8)` range through the tail `str xzr` and the
    vector stores. No explicit `x19` write or active-path stack adjustment
    follows the clamp/fill before copyout. Both rows are scoped clean
    negatives for stack-byte initialization, with zero candidate rows. The
    broader destination, reachability, and kernel R/W questions remain OPEN.
    Receipt: results/copyout_clamped_zero_recheck_2026-11-27.md.
28. An overlapping-store recheck resolved the paired unknown-destination rows
    `0xfffffff00a774220` and `0xfffffff00a7b793c` for the narrow source
    question. Both builds clamp `x2` to `min(unsigned input, 0x4c)`, set
    `x0 = sp`, and use `stp q0, q0` at offsets `0x00` and `0x20` plus
    `stur q0` at offset `0x3c`. The overlapping stores cover every byte in
    `[sp, sp+0x4c)`, and the fill block dominates the copyout block without
    an active-path stack adjustment afterward. Both rows are scoped clean
    negatives for stack-byte initialization, with zero candidate rows. The
    broader destination, reachability, and kernel R/W questions remain OPEN.
    Receipt: results/copyout_overlap_zero_recheck_2026-11-27.md. An
    independent reviewer confirmed the same clamp, CFG-dominance, complete
    byte-coverage, and no-stack-change result against both pinned images.
29. A `0x190`-clamped recheck resolved the paired unknown-length rows
    `0xfffffff00a7972c8` and `0xfffffff00a7da9b0` for the narrow source
    question. Both builds retain the input in callee-saved `x20`, select
    `x2 = min(unsigned input, 0x190)`, set `x0 = sp`, and zero the complete
    `[sp, sp+0x190)` range before copyout. The zero-input branch targets a
    post-call block and cannot reach the reviewed call. The fill block
    dominates the call block, with no active-path stack adjustment. Both rows
    are scoped clean negatives for stack-byte initialization, with zero
    candidate rows. The broader destination, reachability, and kernel R/W
    questions remain OPEN. Receipt:
    results/copyout_clamped_zero_190_recheck_2026-11-27.md. An independent
    reviewer confirmed the same bound, full coverage, and no-stack-change
    result against both pinned images.
30. A variant `0x1a8` recheck resolved the paired unknown-length rows
    `0xfffffff00a687d10` and `0xfffffff00a6ca7f4` for the narrow source
    question. Both builds clamp `w20 = min(unsigned w8, 0x1a8)`, pass
    `x2 = x20`, set `x0 = sp`, and zero the complete `[sp, sp+0x1a8)` range
    before copyout. The fill block dominates the call block, and no active
    path stack adjustment or explicit `x20` rewrite follows the clamp. Both
    rows are scoped clean negatives for stack-byte initialization, with zero
    candidate rows. The broader destination, reachability, and kernel R/W
    questions remain OPEN. Receipt:
    results/copyout_clamped_zero_1a8_variant_recheck_2026-11-27.md.
31. A direct-branch CFG recheck split the paired mixed-source rows
    `0xfffffff00a74c5fc` and `0xfffffff00a78fc4c`. In both builds, the
    `E0 == 0` path selects `x0 = sp`, copies exactly eight bytes, and uses the
    earlier `str xzr, [sp]`; that subpath is a scoped clean negative for stack
    initialization. The alternate `E0 != 0` and `E2 >= E1` path reaches the
    same copyout with `x0 = E0`, `x1 = E3`, and `x2 = E1`. The function does
    not prove kernel ownership for `E0` or an independent upper bound for
    `E1`, so the complete row remains OPEN. The verifier found two direct
    call states per build, zero candidates, and no indirect transfer before
    the requested call. Receipt:
    results/copyout_mixed_source_recheck_2026-11-27.md.
32. A bounded finite-length recheck resolved the paired former
    path-budget/unknown-source rows `0xfffffff00a835004` and
    `0xfffffff00a878e34` for the narrow source question. In both builds,
    `stp q0, q0, [sp]` dominates the target call and initializes the complete
    `[sp, sp+0x20)` source range. The preceding unsigned compare and `csel`
    select a length in `1..0x20` on every call-reaching path. The direct CFG
    reaches the call through 53 active blocks with no indirect transfer before
    the call. Both rows are scoped clean negatives for stack-source
    initialization, with zero candidates; destination validity and the
    broader R/W scope remain OPEN. Receipt:
    results/copyout_path_budget_20_recheck_2026-11-27.md.
No kernel R/W item above is closed as a negative. No item above is promoted to a kernel
read or write primitive without a caller-selected address or value and a
reproducible device oracle.

### Host-only re-pins on 2026-11-24

The live device check remained unavailable, so this checkpoint used the pinned
24A446, 24B119, and 24C5037i kernelcaches only. No app was installed. No iOS
image was flashed, restored, updated, or moved into recovery.

The corrected IOHID enumerator found nine `*0x14` multiplies in each image:
eight caps readers and one allocator-size multiply. The A-side readers remain
the two fixed-record OOB-read defects plus six bounded or invariant-preserving
readers. B119 and C5037i retain the count checks for the two defective readers.
The B1 producer trace still places the descriptor container behind hardware or
entitlement-gated paths. This is a 27.0.1 read-side defect, not uid-501 kread,
kwrite, or arbitrary R/W.

The independent register-aware rerun against the pinned 24B156 image confirms
the same family on iOS 27.2.1. It finds nine `0x14` multiplies: eight readers
and one allocator-size calculation. The two fixed-record readers and two
record-loop readers have explicit count guards in B156. The four remaining
wrap-only labels are the caller-index readers that already check the record
index against the record count before loading the record. The B156 caps-reader
family is therefore a clean static recheck for the reviewed bound question;
the A446 fixed-record read defect remains a CVE-2026-112515-family read shape,
not arbitrary `kread`. Receipt: `results/iohid_caps_24b156_recheck_2026-11-27.md`.

The IPC request-table census found ten request-table functions and six
stride-16 consumers in both A446 and B119. A446 still contains the
`0xfffffff00a215050` unchecked store shape. B119 adds the point-of-use bound.
The 24A446 producer proof remains the limiting fact: live `ie_request` writers
are in-range or participate in the grow-table convergence protocol. No new
device oracle was available, so this remains an instruction-level write shape,
not a demonstrated kernel write.

The 2026-11-27 A446/B156 recheck confirms the same body-level result and finds
13 direct callers in each build. Twelve callers load the index from an
internal `+0xc` state field, skip and clear zero values, then call the routine.
One caller loads `[x22,#0x18]` from an authenticated request-table entry and
still needs a complete producer-range proof. The old A446 mismatch is a real
static OOB-write-shaped defect; B156 uses the checked pointer and fail-stops on
an invalid span. No app-controlled out-of-range index, arbitrary destination,
kernel mutation oracle, `kread`, or `kwrite` was demonstrated. Receipt:
`results/ipc_request_table_b156_caller_recheck_2026-11-27.md`.

The independent CVE-2026-112606 review completed with a scoped clean negative
for the 21 app-openable kext families: no added caller-controlled type-tag
check, incompatible indirect dispatch, or kernel-memory destination was found.
The global core-kernel row remains OPEN because the A446/B119/B156 root images
are stripped and the changed-pair census is unnamed. B119 and B156 have
byte-identical file-backed `__TEXT_EXEC` for this review. No type-confusion
primitive, kernel memory corruption, `kread`, or `kwrite` was demonstrated.
Receipt: `results/cve_112606_112665_localization_2026-11-27.md`.

The G5 direction checks did not produce a new primitive. The stack copy-in
scan reported 420 sites, 290 stack destinations, six memory-loaded
destinations, and zero stack-frame overruns. The allocator-resolved copy-in
subset has zero size suspects. The copyout ledger still leaves 513 provenance
rows open; the existing 89 memory-source, 18 indirect-return, and 26
definition/immediate source rows remain scoped negatives. Unknown provenance
is not converted into a clean negative.

The 2026-11-24 G5 source-provenance recheck closed four exact copyout rows as
host-only negatives. `0xfffffff00a536ac8` sources from a kernel-owned NECP
object field. `0xfffffff00a75d600` sources from a PAC-authenticated internal
chunk span with a bounded remaining length. `0xfffffff00a766a60` is reached by
six immutable read-only statistics OIDs whose `arg1` fields are fixed kernel
objects. `0xfffffff00a8b1f2c` sources from a persona object string field and
clamps the output to `0x400`. These are source-provenance closures only; they
do not establish arbitrary kread or kwrite. The a7ea1fc row is closed for
24A446 app-facing reachability: its containing function has zero in-image
branch, fixup, literal, and PC-relative references. A hypothetical external
caller remains outside this build-scoped result. The remaining unresolved G5
rows stay open. The exact a7f23fc path is
closed for the three decoded 24A446 caller families: IOSurface supplies a
zeroed kernel stack buffer with fixed length 0x40; sandbox supplies either
a fixed kernel string or a kernel-owned internal buffer capped at 0x21
bytes. The destination path keeps its descriptor and user-range checks.
This is a host-only source/length negative, not a device receipt and not
arbitrary kread/kwrite.
The source-provenance receipt is
`results/g5_copyout_source_provenance_recheck_2026-11-24.md`.
The authenticated-contract receipt is
`results/g5_copyout_a7f2350_contract_recheck_2026-11-24.md`.

The 2026-11-27 switch-dispatch recheck resolved the former entry-to-call
copyout pair at `0xfffffff00a7551b0` / `0xfffffff00a798800`. The baseline
`br x16` is a bounded 16-entry in-function jump table. The runtime selector
guard restricts the index to `0..15`, the `adrp`/`add` sequence reconstructs
the pinned table address, and every table entry is a decoded basic-block
boundary. An augmented CFG proves that every handler reaches the requested
copyout through direct branches, with no indirect transfer after dispatch.
The common `str wzr, [sp,#8]` plus `str xzr, [sp]` sequence covers the final
`[sp, sp+0xc)` source, dominates the source and call blocks, and is followed
by no stack-pointer change on active paths. This is a scoped clean negative
for stack-source initialization in both builds. The destination loaded from
`[x19,#8]`, callee behavior, and broader arbitrary-R/W scope remain OPEN. The receipt is
`results/copyout_switch_dispatch_recheck_2026-11-27.md`; no device operation
was performed.

The 2026-11-27 mixed-source contract recheck kept the alternate path OPEN in
both builds. The A446 helper `0xfffffff00a70dbb8` returns fields at `+0x50`
and `+0x40`; the A446 `0xfffffff00a7a62fc` helper and B156
`0xfffffff00a7e9dc8` helpers return an object plus byte-swapped `[object+4]`.
The authenticated callback callers at `0xfffffff00a74bf50` and
`0xfffffff00a78f644` check only callback status, then forward the callback
object and the unbounded byte-swapped `+4` field to the mixed callee. The
output slots are zeroed, but object ownership/lifetime and an independent
length bound are not proven. This is an OPEN residual with zero candidates,
not a clean positive and not a clean negative. Receipt:
`results/copyout_mixed_contract_recheck_2026-11-27.md`; no device operation
was performed.

The same mixed-contract receipt narrows the downstream callee. On both
builds, the `x2 < x1` branch emits a fixed eight-byte normalized stack record;
that subpath is a scoped clean negative for a variable-length kernel source.
Only the alternate `x2 >= x1` branch forwards the callback object as the
kernel source with the byte-swapped `x1` length. The callback object's
allocation capacity and lifetime remain unproven, so that alternate branch
stays OPEN with zero candidates and no kernel R/W result.

The same mixed-source follow-up resolved the first internal helper's resolver
in both builds. Callees `0xfffffff00a7ab1dc` on 24A446 and
`0xfffffff00a7eecb0` on 24B156 have identical normalized 119-instruction
bodies. Both perform internal-record, reference, pointer-authentication,
address-range, type, and owner-link checks before selecting a record. This
closes the direct caller-address question at that resolver boundary. The
returned record's `+0x50` source, `+0x40` length-related field, allocation
capacity, and lifetime through copyout remain unresolved. The complete row
stays OPEN with zero candidates. Receipt:
`results/copyout_mixed_contract_recheck_2026-11-27.md`; no device operation
was performed.

The 2026-11-27 AppleSEPKeyStore descriptor recheck narrowed the blob-selector
residual in both 24A446 and 24B156. The generic helper loads
`structureInputDescriptor` from `args + 0x40` and passes a fixed instruction
immediate `0x1000` to the descriptor mapping slot `+0xe8`; caller control over
that immediate is a clean negative. The `+0xe8` implementation is resolved on
both builds and has an exact 27-instruction mnemonic match. The returned
`IOMemoryMap` getters are also resolved: slot `+0x78` returns the map's
`+0x28` address field, and slot `+0x88` returns its `+0x30` length field.
The first resolved consumer rejects null source and zero length and takes its
destination from an internal `self + 0x18` field. The paired `doMap` bodies
reject an offset/length range outside the descriptor length, the map stores
the descriptor-derived length in its own `+0x30` field, and the helper keeps
the map alive until after the OSData factory returns. This closes the exact
fixed-constant, map-range, and caller-selected-destination theories at the
reviewed boundary. It does not prove every descriptor object's source
ownership, lifetime, or downstream capacity contract. SEP-command parsing
after OSData creation remains an open boundary; there is no arbitrary kread or
kwrite in this mapping sequence. Receipt:
`results/applekeystore_descriptor_recheck_2026-11-27.md`; no device operation
was performed.

The 2026-11-27 CVE-2026-112576 consumer recheck verified a separate
kernel-context input-safety lead in `IOSurfaceRootUserClient`. Its regular
dispatch table has ten selectors that accept variable-size structure input,
including the OOL descriptor at `args + 0x40`, map it with the read-only
descriptor method, and parse the resulting kernel mapping. The whole-image
descriptor scan found 37 `map()` sites in both A446 and B156; 11 sites belong
to the IOSurface family in each build. The map getter bodies are simple field
loads, and the handlers are reachable from the ordinary type-0 IOSurface
user-client surface without an entitlement. This proves the kernel-context
consumer and the relevant version-fix shape. It does not prove attacker-
controlled signed backing, changed-page visibility, a kernel disclosure, or
arbitrary R/W. The A446 copy-on-read path also contains an external-object
panic corner that B119/B156 implement instead of panicking. Receipt:
`results/sub_cow_consumer_kext_2026-11-27.md` and
`results/sub_cow_mechanism_2026-11-27.md`; no device operation was performed.

The post-map sink review now separates the ten IOSurface consumers. Selectors
0 and 9 reach typed IOSurface object-state updates. Selectors 10, 11, 24, 46,
47, 48, and 54 reach bounded parser or state storage. Selector 26 reaches its
corresponding parser/helper in both builds. A bounded A446/B156 comparison
matches the selector-26 handler and parser mnemonic sequences after
relocation. The mapped input is read and passed to internal helpers, with no
direct store through the mapped-input register and no direct copyout or
caller-selected destination. The indirect helper contracts remain open, so
selector 26 stays an open parser-contract residual. No reviewed selector
writes back into the mapped pages, copies the mapped bytes directly to the
caller, or uses them as a caller-selected kernel destination. This strengthens
the consumer finding without producing an arbitrary kread or kwrite. Receipt:
`results/sub_cow_consumer_kext_2026-11-27.md`; no device operation was
performed.

The selector-wide A446/B156 follow-up reviewed the remaining nine app-openable
OOL consumers individually. Selectors 0, 9, 10, 11, 24, 46, 47, 48, and 54
all remain confirmed kernel-context consumers, but their audited wrapper and
first-parser sinks are clean negatives for a caller-selected kernel
destination, mapped-page write-back, direct kernel disclosure, or arbitrary
R/W. Indirect parser/object contracts remain unresolved, so the broader COW
impact is still OPEN. Receipt:
`results/cow_ool_selector_sweep_recheck_2026-11-27.md`; no device operation
was performed.

The selector-26 residual received a narrower A446 helper-boundary recheck. The
parser's `0xfffffff009c705dc` authenticated veneer resolves through GOT slot
`0xfffffff00807b338` to the overlap-safe copy routine at
`0xfffffff00aa84d30`. The parser passes the standard `structureOutput` pointer
as the destination, an internal object pointer as the source, and a returned
length that is checked against `args + 0x60` before the copy. The reviewed
stores therefore do not select a kernel address and do not write back into the
mapped input. Internal source provenance and the broader COW memory-integrity
effect remain OPEN, so selector 26 is not promoted to a global clean negative.
Receipt: `results/cow_selector26_helper_recheck_2026-11-27.md`; no device
operation was performed.

The 2026-11-27 CoreTrust recheck identified two concrete validation-hardening
gaps in A446. The internal length path increments a parsed value without an
upper bound, while B119/B156 clamp it to `0xf` before the increment. The
linked-record traversal has per-record extent and duplicate checks in A446
but no traversal-count cap; B119/B156 reject after `0x10` records. The
identified consumer uses the length as an index comparison rather than a raw
copy length, and attacker-controlled provenance plus invalid-signature
acceptance are unproven. This remains a code-signing validation robustness
lead, not a bypass or kernel-R/W finding. Receipt:
`results/coretrust_amfi_misagent_hunt_2026-11-09.md`; no device operation was
performed.

The 2026-11-24 PDF/scaler/scalar re-pin found no new kernel-R/W primitive.
The host corpus contains 183 `pdfinfo`-valid PDFs, but 173 are members of the
same Type-5 shading sweep; Type-4/6, DCT, JPX, object-stream, encryption, and
form branches remain open coverage gaps. The 24A446 CoreGraphics scalar/vector
conversion pattern remains present, while the exact Calif glyph vehicle stays
a clean negative for the tested PDF, QuickLook, and font-service paths. The
PDF Type-5 range mismatch remains a userspace corruption/DoS family only.

The scalar M2Scaler re-pin confirms the old plane-count write shape: 24A446 and
24B119 use the raw IOSurface `+0x98` count for indexed writes into the three-
entry arrays at object offsets `+0x298` and `+0x2a4`; 24C5037i clamps the count
to three. The 24A446↔24C5037i comparison has 25 vtable fixup references, zero
direct callers, and six register-tracked `vptr+0x140` sites in both images.
The whole-image scan still finds no AppleM2Scaler Hal dispatcher. This remains
a static write defect with a closed host-only uid-501 reachability branch, not
arbitrary kwrite. The historical `scalerprops` canary result remains a clean
negative for its accepted and rejected property shapes. Full detail:
`results/pdf_scaler_scalar_repin_2026-11-24.md`.

The earlier 2026-11-24 G5 `connectx` zero-count lead is superseded by the
2026-11-27 register-level refutation. BSD syscall slot 447 loads `iovcnt`
into the wrapper's first argument and does not overwrite it before the call.
The wrapper allocates `iovcnt * 16`, the converter copies or expands to the
same `iovcnt * 16` footprint, and the consumer walks the same record count.
The A446, B156, and 24C5037i traces therefore show no allocation/copy/consumer
size mismatch. This is a clean static negative for the exact internal
heap-overflow premise, not a kernel R/W finding. Full detail:
`results/g5_copyin_connectx_zero_count_refutation_2026-11-27.md`.

The 2026-11-27 AppleSEPKeyStore descriptor follow-up resolved the concrete
`+0xe8`, `+0x78`, and `+0x88` implementations on both pinned builds. The A
and B mapping bodies have an exact 27-instruction mnemonic match. The method
gets the descriptor length from its own `+0xb0` operation, uses offset zero,
and passes that descriptor-derived length into the mapping constructor. The
paired mapping implementations reject out-of-range spans, populate the
object-owned address/length fields, and keep the map alive across the two
getters and OSData creation. The exact out-of-line mapping lead is therefore
clean static negatives for the fixed-constant and direct mapping-range
theories. The complete out-of-line path remains OPEN for descriptor ownership,
mapped-range lifetime, source capacity, and downstream SEP-command parsing.
The three selector fragments 101, 162, and 168 are
identical between A446 and B156 after build-specific branch addresses are
normalized; downstream SEP-command parsing remains open, but it adds no
known address-selection path. Full detail:
`results/applekeystore_descriptor_recheck_2026-11-27.md`.

The same descriptor follow-up identified an additional downstream parser
residual at A `0xfffffff00a7a5fcc` and B `0xfffffff00a7e9a98`. Both parsers
read a nonzero descriptor count from `[base + 8]` and load table entries from
`base + 0xc + index*8` before checking the entry's encoded record offset and
the record end against the supplied length. No independent pre-load proof
that the descriptor-table span fits inside the supplied buffer was found.
This is an OPEN static parser-bound lead in both builds, not a confirmed
app-reachable OOB read or kernel R/W result. The direct callers still source
the pointer from record `+0x50` and the length from `+0x40`; ownership,
lifetime, capacity, and caller influence remain unresolved. Full detail:
`results/applekeystore_descriptor_recheck_2026-11-27.md`.

The whole-image branch scan found 14 direct parser callsites per build. Seven
per build use the record-field source/length pattern immediately before the
parser call; the other seven use stack-held or computed inputs. This broadens
the reviewed callsite set without proving attacker control of the parser
buffer or count. The lead remains OPEN with no kernel R/W result.

The matching record-provenance census found 72 `mov w1, #0x8000` occurrences
per build but only two complete constructor matches per build. The four
constructors copy parser-facing fields from internal template registers or
synthesize the final `+0x40` scalar from the new object; the allocation size
is an immediate. Their direct callers use internal object/list state or
stack-built templates. The AppleSEPKeyStore descriptor remains caller-supplied
at its external-method boundary, but no direct descriptor-to-constructor or
descriptor-to-parser-field dataflow was found. This narrows the lead without
closing upstream template influence, descriptor lifetime/capacity, or the
parser table-span issue. Receipt:
`results/applekeystore_record_provenance_2026-11-27.md`.

An independent AppleSEP parser recheck reproduced the same A446/B156 ordering:
the nonzero count feeds `base + 0xc + index*8` before any table-span proof, and
the later checks protect only the encoded record range. The fixed `0x1000` map
argument remains a clean negative, while the indirect source/length/factory
contract, descriptor capacity, object lifetime, and upstream template influence
remain unresolved. The complete path therefore stays OPEN with no confirmed
OOB, disclosure, kread, or kwrite. Receipt:
`results/applekeystore_parser_independent_recheck_2026-11-27.md`; no device
operation was performed.

The caller-bound follow-up found a related outer `C00C` validator at A446
`0xfffffff00a7a861c` and B156 `0xfffffff00a7ec0f0`. Each validator checks its
own decoded count against `(length - 0xc) >> 3`. The current control-flow
evidence does not prove that this check dominates every call to the downstream
parsers, so it is a scoped upstream positive and not a parser closure. The
14-call family remains internally sourced at the immediate call boundary, with
upstream template influence, capacity, and lifetime OPEN. No device operation
was performed.

The 24A446-only deep AppleKeyStore user-client audit closes the generic
structure-input contract for that build. Inline and out-of-line input become
size-accurate OSData objects, the TLV count/length/end checks dominate the
bounded element walk, and generic copyout uses a kernel-owned source length
checked against the declared output capacity. This is a scoped clean negative
for the 24A446 user-client input/TLV/copyout surface only. It does not close
the paired 24B156 descriptor/selectors `101/162/168` residual, SEP
command-builder internals, or the separate internal parser table-span
contract. Receipt: `results/sub_aks_deep_2026-11-28.md`.

The proc_info call-number 9 follow-up reclassified the device-positive output
shape. The 24A446 path drops the caller's declared size and emits the fixed
flavor-sized rusage record; the A446/B156 comparison shows the same behavior in
both images. The write is bounded, fully defined, and confined to caller-owned
userspace memory; the query is gated to same-UID callers or approved privilege.
It is a real ABI/robustness footgun, not a
kernel disclosure or arbitrary kread/kwrite finding. Receipt:
`results/sub_proc_info9_2026-11-28.md`.

The final direct-call recheck closed the remaining IPC request-table producer
residual at its reviewed boundary. The one caller that loads `[entry + 0x18]`
has exactly four direct callers per build. Their immediate `w0` values are
`0`, `1`, `0`, and `0`, and the paired stack records are local zeroed buffers.
The A446 discarded-bounds-result defect remains a real static old-build
write-shaped bug, but the reviewed direct callers do not supply an
app-controlled out-of-range index, arbitrary destination, kread, or kwrite.
Indirect function-pointer reach and unmodeled state corruption remain outside
this direct-call closure. Receipt:
`results/ipc_remaining_caller_recheck_2026-11-27.md`; no device operation was
performed.

A final ANE delta check resolved the previously uncaptured write-shaped row.
The paired B156 store at `0xfffffff0089d1998` zeroes exactly three bytes at
fixed offsets `0x4242..0x4244`. Its direct caller allocates `0x4368` bytes and
passes the constructor an object pointer at allocation offset `0x18`, so the
store remains inside the allocation. The B-only indexed store is another fixed
zeroing loop over indices `1..31`; it is not an A446 sink. This is a scoped
clean negative for attacker-controlled index/value and out-of-range write at
the reviewed ANE rows. Indirect ANE dispatch remains a separate reachability
question. Receipt: `results/kwrite_frontier_2026-11-28.md`; no device operation
was performed.

The 2026-11-28 write-focused frontier recheck reproduced the 420-site A446
`copyin` census and its six memory-loaded destination rows. Those rows resolve
to bounded object, stack, helper, or range-checked mbuf/socket destinations;
none is a caller-selected kernel address at the reviewed boundary. Targeted
A446/B156 indexed-store comparisons for IOSurface, AppleM2ScalerCSCDriver,
IOMobileGraphicsFamily-DCP, AppleDCP, AppleSEPKeyStore, AppleFirmwareKit,
AppleJPEGDriver, and IOHIDFamily reported zero inserted indexed-store/guard
pairs and zero new-B indexed-store functions. The reused delta tool's banner
is hard-coded to B119, but its B image was explicitly set to the pinned local
24B156 artifact. This adds no second kernel-write sink. The IPC request-table
shape remains a real old-build static defect without a demonstrated
app-controlled out-of-range index or arbitrary `kwrite`. Receipt:
`results/kwrite_frontier_2026-11-28.md`; no device operation was performed.

The selector-96 builder recheck narrowed one AppleKeyStore residual on 24A446.
The first TLV element must have a non-null byte pointer and an exact `0x10`
byte length. The builder forwards that fixed length and serializes a fixed
`0x90`-byte record from an initialized stack area. This is a scoped clean
negative for the selector's input-length and stack-source question. Later
authenticated callback/SEP semantics and the separate internal parser
table-span contract remain OPEN. Receipt:
`results/aks_selector96_builder_recheck_2026-11-27.md`.

The B156 COW follow-up also completed the direct `vm_fault_page` output-slot
census. All 12 direct callsites resolve `x6` and `x7` to stack-owned result
slots. The only non-immediate form, `x7=x20` at
`0xfffffff00a33e0f8`, is reached through an enclosing helper whose two callers
pass stack addresses as `x4`. This closes the direct result-store question for
the family. Indirect pager/page callbacks and broader VM-state stores remain
OPEN. Receipt: `results/cow_vm_24b156_recheck_2026-11-27.md`.

The COW indirect-callback follow-up closes the specific source-page write-back
hypothesis. The reviewed `memory_object_data_request` and
`memory_object_data_return` calls receive pager/page-in or pager/pageout
arguments, not a raw source-page pointer or caller-selected destination. The
broader stripped-provider, lifetime, and VM-state residuals remain OPEN. No
arbitrary `kread` or `kwrite` was demonstrated. Receipt:
`results/cow_indirect_callbacks_recheck_2026-11-27.md`.

The AppleSEPKeyStore parser stack-contract follow-up closes a narrower part of
the remaining lead. The six stack/computed callers write an initialized local
record at `sp+0x80`, `sp+0x90`, and `sp+0xf0`, and the record remains live through
the parser calls. The related C00C count check does not dominate every parser
call: both builds contain a parser call before the validator call. The
pre-load table-span check, source capacity, and source lifetime therefore stay
OPEN. No arbitrary `kread` or `kwrite` was demonstrated. Receipt:
`results/applekeystore_parser_stack_contract_recheck_2026-11-27.md`.

The 2026-11-27 artifact-keyed copyout gate completed for both pinned builds.
It checked 550 copyout sites per build with zero analysis failures and zero
concrete candidates. The remaining 75/73 stack-moved rows and 41 undecidable-
length rows stay OPEN because source capacity and lifetime are not proven.
The mixed-source resolver review found identical normalized 119-instruction
bodies on A446 and B156, with internal record and ownership checks but no
independent allocation-capacity proof. Full detail:
`results/copyout_artifact_gate_2026-11-27.md` and
`results/copyout_mixed_contract_recheck_2026-11-27.md`.

The follow-up reconciliation joined the 16 aggregate-OPEN path rows per build
to their dedicated manual receipts. Every row has a narrower scoped clean
negative for source initialization, length bounding, bounded dispatch, or
helper coverage. This does not close the aggregate ledger: destination
provenance, caller reachability, indirect control flow, allocation capacity,
and lifetime remain outside those receipts. The reconciliation produced zero
concrete candidates and no kernel R/W claim. Full mapping:
`results/copyout_sp_path_coverage_2026-11-27.md`.

The 2026-11-27 object-derived-length follow-up closed one more exact residual
pair: A446 `0xfffffff00a50458c` / `0xfffffff00a50471c` and B156
`0xfffffff00a5458d0` / `0xfffffff00a545a60`. The earlier open classification
treated `x22` as caller-provided. Full callee traces show that both builds
derive `x22` locally from the record count `n`: `x22 = 4 + n*0x28`, while
`n*0x28 < 0x7d0` is enforced before the record loop. The source begins with
the stored four-byte count, each record is `0x28` bytes, and the loop checks the
remaining span before every write. The final copyout length therefore matches
the initialized source prefix. This is a clean static negative for the exact
pair, with no over-read, disclosure, or kernel R/W primitive. The generated
residual counters remain unchanged by design; other residual classes remain
OPEN. Receipt: `results/copyout_object_length_contract_recheck_2026-11-27.md`;
no device operation was performed.

The 2026-11-27 constant-length follow-up closed one scoped residual pair for
stack-source initialization and pre-copyout coordinate stability: A446
`0xfffffff00a7eed1c` and B156 `0xfffffff00a8328f4`. Both functions zero the
complete `[sp+0x20, sp+0x518)` source interval with length `0x4f8` before the
copyout. The gate's reported stack movement is the epilogue after the
copyout, not a coordinate change on the active copy path. This is a clean
negative for the exact pair only; the generated residual counters remain
unchanged and all other moved-stack and undecidable-length rows remain OPEN.
Receipt: `results/copyout_const_4f8_manual_recheck_2026-11-27.md`; no device
operation was performed.

The 2026-11-27 AppleSEPKeyStore parent-caller follow-up completed the direct
branch census for the parser parent at A446 `0xfffffff00a7a8bc4` and B156
`0xfffffff00a7ec698`. Each build has exactly two direct `BL` caller sites,
and all four sites are in stripped `com.apple.kernel` `__text`, not the
AppleSEPKeyStore kext section. This narrows direct reachability but does not
close indirect dispatch, upstream template influence, source capacity,
descriptor ownership, or lifetime. The parser-bound lead remains OPEN and
there is no arbitrary kread or kwrite result. Receipt:
`results/applekeystore_parent_callers_recheck_2026-11-27.md`; no device
operation was performed.

The bounded direct-call extension follows the parent through four caller-chain
levels in both builds. The expanded A446 branch remains in `com.apple.kernel`
through `0xfffffff00a72bf34`; the expanded B156 branch remains there through
`0xfffffff00a76f444`. The sibling wrapper has no direct caller in each build.
This is a direct-`BL` result only. It does not classify indirect branches,
vtable dispatch, function-pointer tables, or upstream data influence. The
AppleSEP parser lead therefore remains OPEN with no kernel R/W result. The
same receipt records the chain extension; no device operation was performed.

The post-run tooling gate passed with 4/5 iOS tools available. All eight
host-analysis scripts compiled, and both kernelcache hashes still match their
pinned receipts. MiPhone remains unavailable. No install, flash, reboot, or
device trigger was performed in this continuation.

## 2. Taste self-check

- The decmpfs and `csops` observations are labeled as bounded disclosure
  positives, not arbitrary `kread64`.
- Device results are separated from host-only DCP results.
- The workqueue result is scoped to app reachability because it made zero
  race calls.
- The IOSurface results are scoped to their exact 16-, 32-, and 64-client
  schedules.
- MiPhone was not flashed or otherwise moved to a different iOS image.
- The new IOSurface 16-client run was recorded as a clean exact-schedule
  negative; its run-local receipt was separated from the aggregate analyzer.
- The filtered M2Scaler run was recorded as a null-UAF panic positive and a
  controlled-replacement negative; its panic-induced reboot was recorded.
- The decmpfs groom result was recorded as bounded unstable disclosure, not
  arbitrary kread.
- The IPC1 Site-2 arm was recorded as a clean exact-schedule negative; its
  missing notification registrations were kept separate from a reachability
  closure.
- The completed IOKit type-4 cells were recorded as scoped negatives, and the
  IOMobileFramebuffer timeout was kept open instead of being treated as a
  negative.
- The `dnnotify` receipt was recorded as a clean negative for its exact
  30-second/4-thread schedule; survived stress was not promoted to a write
  primitive.
- The requested `ipc1race ... site4` arm was recorded as a helper-mode
  fallback, not as Site-4 coverage.
- The 2026-11-24 IOHID, IPC, and G5 checks were host-only re-pins. They did
  not convert the known panic or static write shape into arbitrary R/W.
- Unrelated existing dirty worktree files were not changed.

## 3. Suggestions for improvement

1. Keep the decmpfs disclosure as the verified kernel-read finding and focus
   escalation work on a stable address-selection mechanism, not on repeating
   the same unstable residue measurement.
2. For IOSurface, choose the next replacement schedule only after defining a
   consumer-side oracle that distinguishes a reclaimed controlled object from
   the existing null-UAF fault.
3. For DCP, continue host-only resolution of the remaining indirect provider
   and EPI transport classes. Use the already-installed build only when a
   reachable, non-flashing caller has been identified.
4. Isolate IOMobileFramebuffer type 4 by selector and one pattern before any
   full four-pattern retry. Preserve the per-selector journal and stop on a
   repeat of the display hang.

The authenticated-stub/GOT follow-up used `lab/kc/indirect_calls.py` against
the AppleSEPKeyStore kext in both images. It resolved 1,308 A446 and 1,309
B156 indirect call sites, with zero direct targets to the parser, parser
parent, either parent-wrapper call site, or either containing wrapper
function. This is a decoder-scoped negative only. Vtable dispatch, other
computed indirect calls, upstream template influence, capacity, and lifetime
remain OPEN. The parser lead still has no arbitrary kread or kwrite result.
Receipt: `results/applekeystore_parent_callers_recheck_2026-11-27.md`; no
device operation was performed.

The decoder was also checked against every containing function in the
resolved depth-four caller chain. It produced zero AppleSEPKeyStore indirect
entries into any of the 11 A446 chain addresses or 11 relocation-equivalent
B156 chain addresses. This closes only the authenticated-stub/GOT entry form;
vtable and computed indirect dispatch remain OPEN.

The AMFI-to-shared-parser follow-up found three authenticated-stub parser call
sites in each build. At every site, the parser receives `object + 0x50` as its
source and loads parser `x1` from `object + 0x40` through simple core-kernel
field getters. Parser register use confirms that `x1` is a numeric byte-span,
but the separate matching `0x8000` constructor writes a pointer-shaped
self-relative value to its own `+0x40` field. The same offset therefore does
not prove the same object type or constructor path. The direct AMFI caller families remain inside
`com.apple.driver.AppleMobileFileIntegrity` through the reviewed depth-two
graph. This narrows immediate caller control but does not prove the backing
allocation capacity, ownership, lifetime, upstream object construction, or
indirect AMFI entry. The parser-bound lead remains OPEN with no arbitrary
kread or kwrite result. Receipts:
`results/applekeystore_parser_amfi_callers_recheck_2026-11-27.md`; no device
operation was performed, and
`results/applekeystore_parser_argument_semantics_recheck_2026-11-27.md`.

The constructor-caller follow-up performed a vectorized direct-`BL` census over
the outer `__TEXT_EXEC` segment and attributed callsites with exact
`com.apple.kernel` `LC_FUNCTION_STARTS`. Each build has four direct callsites
to the primary matching `0x8000` constructor and two to the secondary
constructor. The primary callsites pass stack addresses (`sp`, `sp+0x30`, or
`sp+0x68`); the secondary callsites pass an existing internal record in
`x21`, and the secondary constructor is called only from the primary one. Both
builds pass an immediate `0x8000` allocation size. This is a scoped clean
negative for direct descriptor control at the constructor boundary, not a
global reachability proof. Upstream template influence, object lifetime,
indirect dispatch, parser table-span validation, and complete app reachability
remain OPEN. No arbitrary kread or kwrite was demonstrated. Receipt:
`results/applekeystore_constructor_callers_recheck_2026-11-27.md`; no device
operation was performed.

The same constructor receipt now includes a non-text encoded-pointer census.
It scanned 14,600,813 qwords in 24A446 and 14,613,696 qwords in 24B156 and
found zero pointer references to either matching `0x8000` constructor in
either build. The decoder recovered the expected shared-parser pointer in
AMFI data and one internal wrapper pointer, so this is a decoder-scoped
negative for the constructor-pointer form rather than an empty scan. Vtable
slots, alternate authenticated-pointer encodings, and computed dispatch remain
OPEN. No arbitrary kread or kwrite was demonstrated.

The AMFI indirect-dispatch review completed. The smaller parser-bearing AMFI
function has five direct `BL` entries per build, all from the already-resolved
AMFI-internal caller family. The larger parser-bearing function has no
recovered direct `BL`, ordinary branch, relative-dispatch-table, vtable-slot,
or aligned static-function-pointer entry in the scanned forms. The A446 and
relocation-inferred B156 vtable scans covered 2,049 slots each; four relative
dispatch tables per build had valid counts `21`, `21`, `16`, and `12`, with no
entry into either parser-bearing range. PAC-authenticated object contents,
provider registration, and other computed indirect forms remain OPEN. This
narrows reachability only and adds no arbitrary kread or kwrite evidence.
Receipt: `results/applekeystore_parser_amfi_indirect_dispatch_recheck_2026-11-27.md`;
no device operation was performed.

The paired copyout csel residual at A446 `0xfffffff00a652f74` and B156
`0xfffffff00a695d18` received a register-level source/length recheck. Both
builds enter a path that zeroes the contiguous `[sp+0x30, sp+0x1d8)` interval,
then cap the selected length at `0x1a8` before copying from `sp+0x30`. This is a
scoped clean negative for source over-read and uninitialized stack disclosure.
The destination is still an object field, and the aggregate moved-stack and
undecidable-length residual sets remain OPEN. No device operation was
performed, and no arbitrary kread or kwrite was demonstrated. Receipt:
`results/copyout_csel_1a8_recheck_2026-11-28.md`.

The paired csel residual at A446 `0xfffffff00a52f210` and B156
`0xfffffff00a570aa4` received a path-sensitive recheck. Both builds zero the
complete `[sp+0x40, sp+0xb4)` interval in the unconditional prologue and cap
the selected length at `0x74`. The helper writes inside an already-zeroed
range, so the source-over-read and uninitialized-stack questions are scoped
clean negatives. Destination provenance, caller reachability, and the
aggregate residual contract remain OPEN. No device operation was performed,
and no arbitrary kread or kwrite was demonstrated. Receipt:
`results/copyout_csel_074_recheck_2026-11-28.md`.

The complete csel-family review covers 19 paired A446/B156 residuals. All
nineteen rows are scoped clean negatives for source initialization, stable
frame-relative coordinates, and selected-length coverage. The family contains
no demonstrated arbitrary kread or kwrite. Receipt:
`results/copyout_csel_family_recheck_2026-11-28.md`.

The paired csel rows 3–5 are scoped clean negatives for source initialization,
frame stability, and selected length. The recovered A446/B156 paths keep
`sp+0xc` stable through each sink, initialize the four-byte slot at entry or
on the path, and cap the selected length at four bytes. Destination provenance,
external mid-function entry, caller reachability, and the aggregate residual
contract remain OPEN. Receipt:
`results/copyout_csel_rows3_5_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a654624` and B156
`0xfffffff00a6973c8` is a scoped clean negative for source initialization and
length. Both builds initialize `sp+0x40` at entry or in the row-specific path,
make no second stack-pointer adjustment before the sink, and cap the selected
length at four bytes. Destination provenance, caller reachability, and the
aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row7_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a695f94` and B156
`0xfffffff00a6d8a80` is a scoped clean negative for source initialization and
length. Both builds converge on a complete `sp+0x3c` source-word store, and
the only apparent bypass is dead under the repeated selector guard. The
selected length is capped at four bytes. Destination provenance, caller
reachability, and the aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row9_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a6a0868` and B156
`0xfffffff00a6e348c` is a scoped clean negative for source initialization,
frame stability, and length. The reported stack movement is an early-return
epilogue. Both builds entry-zero `sp+0x1c`, keep that coordinate stable on
the sink-reaching paths, and cap the selected length at four bytes. Destination
provenance, caller reachability, and the aggregate residual contract remain
separate questions. Receipt:
`results/copyout_csel_004_row11_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a698078` and B156
`0xfffffff00a6dab64` is a scoped clean negative for source initialization and
length. Both builds zero `sp+0xc`, write a complete 32-bit value on the path
to the sink, and cap the selected length at four bytes. Destination provenance,
caller reachability, and the aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row10_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a7d7794` and B156
`0xfffffff00a81b2f4` is a scoped clean negative for source initialization and
length. Both builds write a complete 32-bit value to `sp+0x20` immediately
before the capped four-byte copyout. Destination provenance, caller
reachability, and the aggregate residual contract remain OPEN. Receipt:
`results/copyout_csel_004_row15_recheck_2026-11-28.md`.

The paired csel row at A446 `0xfffffff00a817b3c` and B156
`0xfffffff00a85b734` is a scoped clean negative for source initialization and
length. Both builds zero `sp+0x8` at entry or successfully fill the complete
8-byte source before the capped copyout; failed input returns before the sink.
Destination provenance, caller reachability, and the aggregate residual
contract remain OPEN. Receipt:
`results/copyout_csel_008_row17_recheck_2026-11-28.md`.

The AppleSEPKeyStore parser-parent dominance follow-up is a scoped clean
negative for the reviewed parent paths. Exact A446/B156 CFGs show the
preparation call dominates all six parser calls in each parent function. The
helper records the source pointer and length, then invokes the format
validator; no direct post-validation store to those record fields appears in
the reviewed transform path. Other parser callers, indirect side effects,
source capacity, ownership, lifetime, and complete table-span coverage remain
OPEN. No arbitrary kread or kwrite was demonstrated. Receipt:
`results/applekeystore_parser_parent_dominance_recheck_2026-11-28.md`.

The pre-validated non-parent AppleSEPKeyStore parser path is a scoped clean
negative for direct source/span stability. In both pinned builds, the parent
records the source pointer and span, invokes the format validator, and exits
on failure before calling the transform helper. The transform helper reloads
the same fields for the parser call, with no direct overwrite or intervening
call in the reviewed interval. This does not close other parser callers, the
pre-load table-span proof, backing capacity, ownership, lifetime, or indirect
dispatch. No device operation was performed and no arbitrary kread or kwrite
was demonstrated. Receipt:
`results/applekeystore_parser_prevalidated_nonparent_recheck_2026-11-28.md`.

The independent selector-112 review is a scoped clean negative for the
reviewed direct-dereference boundaries. Both pinned builds enforce the fixed
input-size contract, construct an internal pointer/length record, and do not
directly use that pair as an unchecked memory-access size in the reviewed
marshalling or terminal bodies. The shared submit body also forwards its
incoming command through authenticated indirect calls without a direct
dereference in the inspected instructions. Authenticated provider callbacks,
downstream SEP parsing, and selector-to-terminal indirect identity remain
OPEN. No arbitrary kread or kwrite was demonstrated. Receipt:
`results/sub_aks_selector112_direct_recheck_2026-11-28.md`.

The non-parent AppleSEPKeyStore parser-caller follow-up checked the eight
remaining direct parser callers in each pinned build. Five callers invoke
other internal helpers with guard operations, two contain local count/size
guards, and one thin wrapper has only a flag test before it loads the object
source and length and calls the parser. A direct `BL`/`B` census found zero
A446 direct references to the thin wrapper and one B156 direct `BL` site. The
B156 site is in a CFG-unreachable block from the canonical entry of its
containing routine; that routine has no direct `BL` callers and two internal
`B` entries. These are kernel control-flow observations, not app reachability;
mid-function entry and indirect dispatch remain outside the census. A direct
branch scan also found zero references to the B156 parser-call block or its
sole predecessor. This strengthens the direct-CFG negative but does not close
alternate entry forms. The A446 vtable scan found no matching slot, and the
qword-aligned whole-image scan found no exact or common 32-bit rebased pointer
form for the thin wrapper in either build. PAC-bearing and computed encodings
remain outside the scan. The authenticated-stub/GOT resolver found zero
kernel auth-GOT slots and zero resolved indirect sites for `com.apple.kernel`
in both builds; kernel vtable and computed table dispatch remain outside that
resolver. This is an OPEN caller/provenance
boundary, not a confirmed OOB or disclosure: alternate-helper contracts,
thin-wrapper source capacity, inherited validation, indirect contract,
ownership, lifetime, and table-span proof remain unresolved. No device
operation was performed, and no arbitrary kread or kwrite was demonstrated.
Receipt:
`results/applekeystore_parser_nonparent_callers_recheck_2026-11-28.md`.

The residual AppleSEPKeyStore executor recheck compared four indirect-callback
families in A446 and B156. The relative layouts match across builds. The
reviewed callbacks use fixed record sizes `0x40`, `0x42`, `0x48`, and `0x44`,
and the `0x44` family clears its local stack record before passing it through
the authenticated callback. This is a scoped clean negative for the reviewed
fixed-size and local-stack-source questions. Provider identity, object
ownership, source capacity, lifetime, downstream SEP parsing, and indirect
dispatch remain OPEN. No device operation was performed and no arbitrary
kread or kwrite was demonstrated. Receipt:
`results/applekeystore_sep_executor_indirect_recheck_2026-11-28.md`.

The shared AppleSEPKeyStore submit-core follow-up checked the apparent masked
callback-length site in both pinned builds. The direct CFG has one incoming
edge to that block. On the edge, the value copied into the length register is
the local counter explicitly initialized to zero; the `0x14` comparison comes
after the callback. This is a scoped clean negative for that apparent length
lead, not a global provider proof. Other indirect callbacks, object contracts,
and downstream SEP parsing remain OPEN. No device operation was performed and
no arbitrary kread or kwrite was demonstrated. Receipt:
`results/applekeystore_sep_submit_length_recheck_2026-11-28.md`.

The direct AppleSEPKeyStore parser-caller follow-up checked the fixed record
wrapper in both pinned builds. Sixteen direct callers pass stack- or
frame-relative records and one passes null. The selector-112 builder passes a
local record and fills the fixed `+0x04` and `+0x14` 16-byte fields before the
parser call. This is a scoped clean negative for direct record capacity and
selector-112 source provenance. PAC/computed indirect entries, provider
callbacks, ownership, lifetime, and downstream parser capacity remain OPEN.
No device operation was performed and no arbitrary kread or kwrite was
demonstrated. Receipt:
`results/applekeystore_parser_record_capacity_direct_recheck_2026-11-28.md`.

The selector-112 descriptor lookup recheck found the same bounded table shape
in A446 and B156. Operation values above `0x61` fail, the descriptor stride is
fixed at `0x50`, the multiplication is checked, and the selected callback is
authenticated. Selector-112 supplies fixed operation value `3`. This is a
scoped clean negative for table selection and bounds only. The callback body,
argument contract, object lifetime, and downstream SEP parser remain OPEN. No
device operation was performed and no arbitrary kread or kwrite was
demonstrated. Receipt:
`results/applekeystore_selector112_descriptor_recheck_2026-11-28.md`.

The shared AppleSEPKeyStore object-lookup helpers received an A446/B156
normalized disassembly recheck. The helper bodies have equal instruction
skeletons. Both builds authenticate the nested pointer, check allocator and
page metadata, verify the nested owner pointer, walk linked entries with range
filters, and release the object guard before return. This is a scoped clean
negative for the reviewed lookup-pointer boundary. The helper never validates
the returned object's `+0x50` source against its `+0x40` parser span, and the
post-return ownership interval through the parser call remains unproven. The
pre-load parser table-span issue and indirect-dispatch boundary remain OPEN.
No device operation was performed and no arbitrary kread or kwrite was
demonstrated. Receipt:
`results/applekeystore_parser_object_lookup_recheck_2026-11-28.md`.

The `csops` parser-contract recheck is a scoped clean negative for direct
user-selected source or kernel destination at the reviewed path. A446
`csops` passes a kernel process object through authenticated lookup helpers;
the parser-bearing accessor loads source/span from object fields `+0x50` and
`+0x40`, while user pointers appear only as later output destinations. The
B156 accessor has the same normalized source/span shape, and its `csops` body
uses a separate lookup and validation layout. Direct branch scans found no
direct reference to the accessor entry in the reviewed forms. Source
capacity, object lifetime, alternate lookup contracts, PAC/computed dispatch,
and the pre-load table-span proof remain OPEN. No device operation was
performed and no arbitrary kread or kwrite was demonstrated. Receipt:
`results/applekeystore_parser_csops_contract_recheck_2026-11-28.md`.

The IOSurface selector-10 and selector-11 parser sinks received an A446/B156
normalized comparison and direct-store census. The parser skeletons are equal
across builds. Selector 10 stores only to a stack temporary and an internal
result-length slot before its output copy, whose destination is an
`x24`-derived output record and whose source is internal. Selector 11 has no
direct body store beyond stack saves. Both are scoped clean negatives for
mapped-input write-back and caller-selected kernel destinations. Authenticated
indirect object methods and the broader CVE-2026-112576 COW state-transition
question remain OPEN. No device operation was performed and no arbitrary kread
or kwrite was demonstrated. Receipt:
`results/iosurface_selectors10_11_sink_recheck_2026-11-28.md`.

The IOSurface read-twice reachability recheck records a static A446
validate-then-re-read over-read window in the mapped-blob parser family.
The current device calls stop at the IOSurface dispatch gate, so the window
is not a device positive. The measured AppleKeyStore selector-112 path
snapshot-copies OOL input into fresh kernel OSData before parsing. The
classification is OPEN-UNREACHABLE STATIC OVER-READ LEAD. The broader COW
state-transition question remains separate. No arbitrary kread or kwrite was
demonstrated. Receipt:
`results/iosurface_read_twice_reachability_recheck_2026-11-28.md`.

The focused A446/B156 selector-10 build-diff recheck confirms that the
validate-then-re-read sequence remains in 24B156. A446 checks the mapped
terminator at `0xfffffff009c62ef4` before the string helper; B156 has the
corresponding check at `0xfffffff009c9f0dc` before its build-local string
helper. The normalized parser shape is unchanged. This is a static
build-diff confirmation only. Device reachability remains negative, and the
result is not an arbitrary kernel-read or kernel-write primitive. Receipt:
`results/iosurface_read_twice_a446_b156_recheck_2026-11-28.md`.

The copyout residual recheck compared A446 function
`0xfffffff00a3dcdbc` with B156 function `0xfffffff00a41dbd0`. Both builds
reject lengths above `0x100`, clear the complete stack source, fill it through
the bounded internal helper loop, and call copyout with the stack as source and
the caller pointer as the userspace destination. This is a scoped clean
negative for that direct source, length, and destination boundary. The
aggregate copyout residual set and indirect helper contracts remain OPEN. No
device operation was performed and no arbitrary kread or kwrite was
demonstrated. Receipt:
`results/copyout_user_roundtrip_recheck_2026-11-28.md`.

The IOSurface selector-10 callback/output provenance follow-up resolved the
previously indirect edge on A446. The object at `client + 0x1a8` is an
internal `OSDictionary`; its authenticated vtable slot `0x128` resolves to
fixed `OSDictionary::getObject`, not to an input-controlled callback. The
input-derived `OSSymbol` selects a pre-existing dictionary value. That value
serializes into kernel-owned `OSSerialize` state, and the final output copy
uses serializer-owned data and length with the existing output-capacity
check. This closes only the attacker-controlled callback and arbitrary
source/destination/length questions for this chain. The validate-then-reread
window, handler reachability, dictionary-population question, and whole
COW-state transition remain OPEN. No device operation was performed and no
arbitrary kread or kwrite was demonstrated. Receipt:
`results/iosurface_selector10_callback_recheck_2026-11-28.md`.

The caller-addressed store census is closed for all 12 app-openable kexts
(2026-11-28). `lab/kc/store_taint.py` tracks two-level provenance from the
IOExternalMethodArguments pointer and splits stores into class A
(`A_field_kernel`: destination is a pointer stored in a kernel-written arguments
field) and class B (`B_input_bytes`: destination is a pointer read from memory an
arguments field points to). Result: A = 10, B = 3, unguarded B = 0. All three B
sites were read at instruction level: `0xfffffff008967cb4` is a bounded
hash-bucket insert with a kernel table base, `0xfffffff008dd246c` copies into the
kernel-provided output buffer, and `0xfffffff0082f2888` indexes a kernel array at
`this + 0x1c0`. Verdict boundary: this covers `__TEXT_EXEC` of the 12 kexts only,
seeds `x0..x7` at each `pacibsp`, and `guarded_between` means a conditional
branch sits in the window, not that it validates the pointer. No device operation
was performed and no kwrite was demonstrated. Receipt:
`results/store_taint_all_kexts_2026-11-28.md`.

One store lead stays OPEN: AppleARMPMU function `0xfffffff0082f2548`, store at
`0xfffffff0082f2888`. The index `x27` is the function's second argument (`mov w27,
w20` at `0xfffffff0082f264c`, zero-extended), the base `x21` is `this + 0x1c0`, and
the guard rejects only `x27 >= 2^28`, so the destination is `x21 + 8*x27`
(forward-only, up to +2 GiB) with the third argument as the stored value. Whether
`x1` is caller-influenced is not statically resolvable in this image: the function
has no on-disk reference in any form — 0 direct `bl`/`b` across all 256 filesets,
0 slot in four pointer encodings (low-48 VA, low-32 file offset, offset minus
fileset header, offset from kernel `__TEXT` base), not among the 101 decoded
AppleARMPMU GOT targets, 0 `adrp+add`, 0 `movz` immediates, 0 raw words. It is
reached through a pointer not stored on disk, or not reached at all [I]. iOS-side
symbols were measured [O]: `/Library/Developer/KDKs` is absent, no
`kernel.release.t*` dSYM exists on the host, `com.apple.kernel` has
`LC_SYMTAB nsyms=0` with no exports trie, and the 12,771-entry name map contains
none of `copyout`/`copyin`/`uiomove`/`copyio`. The kernel `LC_UUID` is
`DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`. Next executable step belongs to the
operator: supply the iOS 27.0.1 (24A446) KDK or a `kernel.release.t8110` dSYM with
that UUID, after which `lab/kc/callee_graph.py` is re-run with the real
`copyout`/`copyin`/`uiomove` names and the caller search for `0xfffffff0082f2548`
is repeated against the dSYM symbol table. A named address is necessary, not
sufficient: `address_select_implemented` stays `[]` until a reviewed primitive
accepts a caller-supplied kernel address. `kread`/`kwrite` remain NONE. Receipt:
`results/store_lead_x27_provenance_2026-11-28.md`.

Device loop regressed and was restored again (2026-11-28). Observed [O]:
`lab/krw_repeat.py status` printed `build gate FAILED — device is not the pinned
build`, and the helper answering on `127.0.0.1:2224` reported `unknown command
'krw'` with the pre-KRW builtin set (`krwprep`, `dirace`, …). `devicectl device info
details` still reported `OS Version: 27.0.1`, `OS Build Update: 24A446`, and
`uname -a` reported `Darwin Kernel Version 27.0.0 … xnu-13432.2.10~2/RELEASE_ARM64_T8110`,
so the gate failure was a fail-closed on a missing identity report from an older
helper build, not a build change. `bash lab/krw_build.sh /tmp/krw_out` rebuilt the
helper (signed Release, `com.sptm-lab.SPBYHelper2`, `CFBundleVersion=1795868062`),
`devicectl device install app` and `process launch -- -startHelper` succeeded, and
`krw status` returned `build=24A446 pinned=24A446 MATCH`, `kread backend: NONE`,
`kwrite backend: NONE`, `address_select[address_select]=absent`, ledger 0 records
(reinstall wipes `Documents`). `write64 0xfffffff007004000 0x41414141` again issued
no store. The harness is reachable; the write primitive does not exist.

The copy-endpoint verdict in this ledger's later rows was stale (2026-11-28).
STATUS.md §349.1 had already pinned `copyin 0xfffffff00a3acec0`, `copyout
`0xfffffff00a3ada3c` and `copyinstr 0xfffffff00a3ad8b0` by behaviour; the
symbol-transfer rounds recorded `copyout: UNMATCHED` without reconciling with
those rows. Re-verified [O] on three properties: wrapper disassembly (user operand
validated against the thread map, length rejected above `0x4000000`), direct `bl`
caller counts (256/313 functions), and kext GOT import counts over all 256
filesets (12/14/3 kexts). The shape-based candidate list was wrong; none of its
addresses is imported by any kext. `uiomove` stays unnamed [O]: 99 kernel
functions call both copy wrappers and no exported one-instruction thunk enters
any of them (`lab/kc/uiomove_anchor.py`, 2,142 imported targets). The anchors name
kernel copy helpers and select no kernel address; the `copyin` destination census
(420 sites, §139/§231) is the write-side use of that anchor and is clean. The
on-disk KDKs (`lab/tmp_work/kdk_2672|270|272`) are macOS-only dortania kits with
no `t8110` kernel and, in `kdk_270`, a 0-byte dSYM payload — they are not an iOS
symbol source, so the AppleARMPMU lead `0xfffffff0082f2548` is unchanged. No device
operation; `address_select_implemented` stays `[]`. Receipt:
`results/endpoint_anchor_reconcile_2026-11-28.md`.

The AppleARMPMU lead `0xfffffff0082f2548` is marked **statically undecidable,
needs runtime observation** (2026-11-28). No iOS symbol source exists on this
machine: an iOS 27.0.1 (24A446) KDK or a `kernel.release.t8110` dSYM with UUID
`DC15DBFE-CEAA-3968-BF5F-C5B5C3587577` has no public source, the on-disk kits
are macOS-only, and the function has zero on-disk references. The goal moves
to reachable write surfaces instead of waiting for symbols.

Write-side double-fetch census (2026-11-28, host-only). `lab/kc/double_fetch.py`
resolves the user-address argument of every `copyin`/`copyinstr` call to a
function argument and groups re-fetches per function. Result [O]: 460 kernel
sites in 286 functions; 6 EXACT re-fetch functions and 2 FIELD pairs; every
EXACT hit read at instruction level is an ABI-width alternative (8 vs 16 bytes,
guarded by `[x0+0x444]` bit 2 or `tbnz w0,#8`, or a fixed copyin followed by
copyinstr with no branch between), so **0 validate-then-reread windows** exist.
The 12 app-openable kexts contain no `copyin`/`copyinstr` site at all; IOSurface
has 4 `copyout` stub sites. Boundary: an address re-materialised through a load
counts as unknown, non-openable kexts are out of scope, and length-field double
fetches are not tracked. No device operation, no kwrite; `address_select_implemented`
stays `[]`. With the store census (0 unguarded), the `copyin` destination census
(420 clean) and this pass, no caller-addressed write surface has been found on any
census so far. Receipt: `results/double_fetch_census_2026-11-28.md`.

Length-field dependency census (2026-11-28, host-only) — the last adjacent write
surface. `lab/kc/double_fetch.py --length` marks each `copyin` destination as a
user-tainted region and flags any later copy whose `x2` derives from a register
loaded from it. Two tracker defects were caught by reading its first output
(`sp`/`x29` never seeded; `w2` stored but `x2` looked up) and fixed. Result [O]:
**1** dependency in 460 sites, **validated** — function `0xfffffff00a41d1b4`
range-checks the fetched length to `[2, 0x2000]` (`cmn x8,#0x2000; b.hi`), allocates
exactly that many bytes, and uses it as the `copyinstr` maxlen; 0 unvalidated, 0
re-fetched. Boundary: lengths that size a `memcpy`/loop rather than a copy wrapper
are out of scope; validation inside a called helper is not recognised. No device
operation; `address_select_implemented` stays `[]`. Receipt:
`results/length_dependency_census_2026-11-28.md`.

Runtime observation of the ARMPMU lead (2026-11-28, MiPhone, read-only). The
live census and today's probe agree: `AppleARMPMUPowerSensor` and
`AppleARMPMUTempSensor` open from the container at type 2 (`conn=0xb98f`,
`conn=0xf13f`) and reject selectors 0..39 with empty arguments
(`kIOReturnBadArgument`, struct-input signature). Both belong to
`com.apple.driver.AppleEmbeddedTempSensor`, which was **not** in the 12-kext
census; `store_taint --kext` on it gives A=0, B=0, unguarded=0 and it imports
none of the copy wrappers (69 slots). `AppleARMPMUPowerSource`, the class that
owns `0xfffffff0082f2548`, is **not present in the registry and has no user
client**, so the lead is not an app-reachable write surface on this build; it
is closed as such while staying statically undecidable. 13 app-reachable kexts
are now censused, all negative. Helper defects seen: `reg` on these services
crashes the helper (relaunched twice), and the pinned build `cacdf228` predates
the `probe NAME TYPE` fix. No write; `address_select_implemented` stays `[]`.
Receipt: `results/armpmu_runtime_reachability_2026-11-28.md`.

User-index store census (2026-11-28, host-only) — the write-side class the earlier
censuses never covered, and the exact shape of the closed lead: a user-fetched index
driving `add xA, xBase, xIdx, sxtw` → `str xV, [xA]`, or `str xV, [xBase, xIdx, …]`,
in the 286 kernel functions that call `copyin`/`copyinstr`. The tracker's first zero
was not trusted: a positive control on the known AppleARMPMU store
(`--control 0xfffffff0082f2888`, arguments seeded as user-fetched) reported 0, exposing
two defects — `csel` treated as a kill, and the four-operand scaled add rejected by a
`len == 3` test. After the fixes the control flags `0xfffffff0082f2888` and 11 siblings
(exit 0), and the census gives **0** user-index stores, validated or not. Boundary:
`validated` counts the 32-bit overflow `cmp` as validation (it does not bound the index);
helper-fetched indexes and `mul`/`madd` scaling are out of scope. This corrects the
round-18 wording that the static write side was "exhausted": it is now, with a
control-verified pass for this class. No device operation; `address_select_implemented`
stays `[]`. Receipt: `results/user_index_store_census_2026-11-28.md`.

ANE symbolIndex kernel write — LOCALIZED and both-build verified (2026-11-28).
Lead supplied by kindmops ([duper-cves](https://github.com/Ping-2o/duper-cves), 11_kext_oob,
CVE-2026-84494 / 112696); every address re-localized on MY images via the kext's own
`__func__` strings with a new instrument, `lab/kc/ane_site_diff.py`. On the pinned
24A446 (the device build), `processInputBufferMappingInfo` (entry `0xfffffff0089cef8c`)
and `processOutputBufferMappingInfo` (entry `0xfffffff0089cf524`) in
`com.apple.driver.AppleH11ANEInterface` load `symbolIndex` (`ldr w22,[x10]` at
`0xfffffff0089cf050`) with **no index-vs-count check** — the nearby `cmp w8, w22; b.ne`
is an equality test with the record's own field, present in both builds — then index
kernel tables at ×16 (`[obj+0x20]+idx*16`) and ×0x200 (`[obj+0x40]+idx*0x200`) with a
storeback `str w22, [x12]` at `0xfffffff0089cf3d0` / `0xfffffff0089cf958`. 24B119 adds
the gate the vulnerable build lacks: `ldr w8,[x22,#0x48]; cmp w19,w8; b.hs → error`
(`0xfffffff008a0c4fc`, twin in the output fn, plus a `#0xff` count gate); the functions
grow 358→434 and 354→430 insns. Two of my own decoder defects were caught during
localization (a 48-bit mask that corrupted kernel VAs in the adrp decoder — caught by
self-test — and an inverted name/VA dict). This is the first verified kernel-write site
on the pinned build; the trigger campaign (model mutation + on-device load) is NOT
started, and the device oracle carries a real panic/reboot risk, so `address_select_implemented`
stays `[]`. Receipt:
`results/ane_symbolindex_write_localization_2026-11-28.md`.

ANE program layout and the live mapping copy (2026-11-28, host-only). The
mapping-record layout is pinned on 24A446 [O]: procedure stride `0xb40`, mapping
region at `proc*0xb40+0x600`, `symbolIndex` at `+0x204+inputIdx*4`, copied
verbatim into kernel memory by `makeKernelCopyOfProgramInfo` (body memcpy from
`[x20+0xd8]`); upstream validation covers only procedure count (≤0x100) and the
declared size. The standalone `processInput/OutputBufferMappingInfo` functions
have zero static references anywhere in the kernelcache (no bl/b, no vtable or
GOT slot, no adrp+add, no movz/movk) — they are out-of-line copies; the LIVE
inlined copy is `0xfffffff008972c58` (24A446), which performs the same
`symbolIndex × 0x200` table access with no gate at the site. The 24B119
counterpart (`0x8982cec`) shows the same shape at `0x8982ecc`, but the whole
function has not been read — whether 27.2 gates the live path upfront is OPEN
and not claimed either way; the verified gate lives in the standalone copies
only. Loader chain starts at `0x89826b4` → `bl 0x8981d24`. User client:
`H11ANEInUserClient` (vtable `0xfffffff007dcde18`, 287 slots, no externalMethod
override); the selector reaching the load chain is not yet identified. Tooling
defect found and recorded: function bounding by `pacibsp` only is wrong — this
kext mixes `bti c` entries (`0x8981d24`). No device operation; `address_select_implemented`
stays `[]`. Receipt: `results/ane_layout_and_live_copy_2026-11-28.md`.

Live-copy both-build verdict (2026-11-28, host-only). Full dumps of the live pair on
both builds (A: `0x8971c20`/`0x8972c58`, 1038+871 insns; B: `0x8981cb4`/`0x8982cec`,
1038+871) and a strict structural diff (mnemonics + registers, immediates masked):
**0 diff lines** — the live copies are instruction-identical across builds, and the
symbolIndex `×0x200` site sits at the identical line position with only the PAC
overflow idiom around it. The `#0x48` loads present in the live copies are at identical
positions in both builds (loop counts, not the gate). Verdict: **the 24B119 fix gates
only the standalone out-of-line copies; the live inlined path is ungated on BOTH
builds.** Since a source-level check would propagate to every inlined copy, the live
pair comes from a different source function the fix did not touch. Two open readings:
the live path is unreachable with file-controlled symbolIndex (the standalone pair is
the CVE surface, dispatch mechanism still unfound), or it is reachable — in which case
the A-build device is exploitable through it and 27.2 remains exposed on the same path
(unfixed sibling). The `×0x200` site feeds a 0x200-byte call, so the primitive would be
a 0x200-byte block op at `table + symbolIndex*0x200`. No device operation;
`address_select_implemented` stays `[]`. Receipt:
`results/ane_live_copy_both_build_verdict_2026-11-28.md`.

Reachability walk round 1 (2026-11-28, host-only, `lab/kc/ane_reach.py`). The
call graph is closed with bl/b edges, every `__DATA` pointer word (KC low-30-bit
encoding), and adrp+ldr dispatch edges — after fixing two graph defects (bti-c
entries shattered the graph; seeds unmapped through fn_of). Result [O]: the
forward closure from `H11ANEInUserClient`'s 203 vtable methods reaches 212
functions including **`makeKernelCopyOfProgramInfo`** (UC slot [172] → 6 hops:
`0x89fb3bc → 0x89fb524 → 0x89c3da4 → 0x89b3efc → 0x89809f0 → 0x8980664`) and the
mapping-lookup consumer `0x89410d4` (slot [191] → 4 hops) — so the app CAN
place file-controlled program-info records into kernel memory. In the
UC-reachable set, `symbolIndex` is used only as lookup keys (`cmp w?,w?; b.eq/b.ne`),
no stores. The store-shaped code (live pair `0x8972c58`, standalone pair) sits
behind a separate dispatch: vtable slot `0x7dc83b0 → 0x8973c60 (fn 0x8973ad8) →
programLoadFromMachoFile → 0x8972c58`, a slot not in the UC vtable. The closure
is still under-approximate — indexed dispatch-table loads
(`ldr [xTable, xIdx, lsl #k]`, the selector lookup idiom) are not yet modelled,
so the absence is not a negative verdict. Round 2: model table bases and indexed
loads, re-ask whether the UC chain reaches the live pair. No device operation;
`address_select_implemented` stays `[]`. Receipt:
`results/ane_reach_walk_round1_2026-11-28.md`.

Reachability walk round 2 — the ANE lead goes reachability-NEGATIVE (2026-11-28).
`lab/kc/ane_reach.py` now models the dispatch idiom (`adrp+add` table bases,
pointer-word runs, direct and indexed `ldr [xTable, xIdx, lsl #k]` loads): 2,899
functions with out-edges, 6,845 edges. UC seeds collapse to 18 functions; the UC
closure is 207 and contains `makeKernelCopyOfProgramInfo` and the lookup-only
consumer `0x89410d4`, but **not** `0x8973ad8`, `programLoadFromMachuFile`, or the
live pair `0x8972c58`. Per-function closures from the load path
(`makeKernelCopyOfProgramInfo`=2, `0x89809f0`=4, `0x89410d4`=24, UC slot [172]
`0x8a022d8`=176) none reach the live pair. The single candidate inbound reference
(`0x7dc83b0 → 0x8973c60`) points INTO fn `0x8973ad8` with no `pacibsp` at the
target — spurious data, not a vtable slot. With it rejected, both the live pair and
the standalone pair have zero genuine static references: **the symbolIndex
table-index consumer is dead code on the device build**, which also explains why
Apple's fix landed in functions with no callers. The ANE lead is therefore not a
usable target for the model-mutation trigger campaign; the app-reachable surface
copies file bytes into kernel memory but only reads mapping records as lookup keys.
No device operation; `address_select_implemented` stays `[]`. Receipt:
`results/ane_reach_walk_round2_2026-11-28.md`.

UC-closure index census and pivot (2026-11-28, host-only). `lab/kc/uc_index_census.py`
asks without stride keying whether any store in the 207-function UC closure is addressed
`base + idx*scale` with an index that came from a memory load. The first run reported 0;
the positive control (the known ANE storeback `0x89cf3d0`) also reported 0, exposing two
tracker defects — missing address lineage (`add xA, xBase, xIdx, sxtw` → `str [xA]`) and
`csel` killing the lineage — both fixed before quoting. With the control passing, the
census finds **2** data-dependent store indices, both the same bounded hash-bucket idiom
(`and` mask + `cmp` + `udiv/msub`, value `xzr`) at `0x89c3da4:0x89c3fec` and
`0x8a7e158:0x8a7e304`. **No reachable symbolIndex-shaped consumer exists** — the ANE
family is closed for this build (write sites verified both-build but unreachable).
Pivot lead opened: the XNU ipc request-table wave (CVE-2026-112507 family), app-reachable
via mach ports. First measurement [O]: `__DATA_CONST,__assert` grows 242 → 258 records
(16 new asserts in 27.2), five of them ipc-related (`ipc_importance.c`, `ipc_notify.c`,
`ipc_object_copyout_dest: strange rights`, `ipc_right_terminate: strange type`,
`pol->pol_movability == IPC_MOVE_POLICY_NEVER`). Next: xref the new asserts in 24B119 to
functions, diff against 24A446, read the missing check. No device operation;
`address_select_implemented` stays `[]`. Receipt:
`results/uc_census_and_ipc_pivot_2026-11-28.md`.

ipc request-table free-path OOB write — LOCALIZED both-build on my images (2026-11-28).
Method: the table's PAC fingerprint (`movk x17,#0xb9dc,lsl #48` + `autda` + `ldr [x17,#0x68]!`)
gives 10 sites per build, 1:1; the free path was then matched by instruction pattern.
**24A446 (device)**: fn `0xa214eac`, `ubfiz idx*16` → `add x12, x8, x10, lsl #4` (unchecked)
→ `cmp x11,x9` → **`csel x10,xzr,x12,hi` discards the bound** → `ldr x9,[x12]` (OOB read),
`str w11,[x12,#8]` and `str xzr,[x12]` (OOB writes) at `0xa2150e0/0xa2150e8/0xa2150ec`.
**24B119 (fixed)**: fn `0xa254ed4`, `cmp x9,x10; b.hi 0xa2551dc` before any table access
(trap block `brk #0xbffc`, assert record `0x7c7bda0`), plus new `ipr != NULL` `cbz` guards.
Corroborating census: `str xzr,[x12]` = 14 sites in 24A446 vs 13 in 24B119 — the A-only one
is this store. This is a **caller-addressed 16-byte write at `rq_table + idx*16`** with a
32-bit unchecked index, on a Mach-IPC-reachable path. Remaining question before any device
attempt: how to make `idx >= table_entries` deterministically (lead hypothesis is a stale
saved-index race); a blind attempt can panic and reboot, which the operator's rule forbids,
so no store has been driven. `address_select_implemented` stays `[]`. Receipt:
`results/ipc_request_table_write_localized_2026-11-28.md`.

ipc free-path caller trace (2026-11-28, host-only). The free-path function `0xa214eac`
has **exactly one caller**: `bl 0xa214eac` at `0xa20c29c` inside fn `0xa20b788`. At that
site the index is `x2 = x26`, and on that path `x26` is `ldr w26, [x27, #0xc]`
(`0xa20c080`) — a 32-bit field of a kernel object — with only a `cbz` NULL check and a
`ldrh/ldrh` compare on two *other* fields before use. No user argument reaches the index
on any path to the call. **Verdict: no race-free path to `idx ≥ table_entries`; the OOB
requires the stored index to disagree with the live table capacity — i.e. the
stale-index/realloc race the lead hypothesised.** Residual, named: the object type at
`x27` and every writer of its `+0xc` field were not audited; a user-reachable writer would
change this. Consequence: the ipc write is race-only on this build — app-reachable via
Mach IPC but not deterministically triggerable, and an out-of-range success would write
16 bytes at an uncontrolled table-relative address (panic/reboot risk, forbidden by the
operator's rule). `address_select_implemented` stays `[]`. Receipt:
`results/ipc_free_path_caller_trace_2026-11-28.md`.

ipc index field / writer audit — BLOCKED on symbols (2026-11-28, host-only). Data flow is
pinned: the object reaches fn `0xa20b788` as arg5 of the ipc-right-style helper
`bl 0xa21d968`, lands in `x27` (`mov x27, x26` at `0xa20bfe0`), and the index is the u32 at
`[x27+0xc]` (`ldr w26,[x27,#0xc]` at `0xa20c080`), passed as `x2` to the free path.
**The object type could not be established**: the image is stripped (`nsyms=0`), there is
no RTTI and no string reference on this path, and `+0xc` is compatible with several ipc
structures — naming it would be a guess. The **writer audit is not executable** as posed:
"every writer of `+0xc` of an untyped object" degrades to every `str w?,[x?,#0xc]` in a
15,728-function image, which is noise, not a verdict. The lead therefore moves from "open"
to **BLOCKED**, and advancing it needs one of: symbols for this build (the 24A446 KDK or
`kernel.release.t8110` dSYM with UUID `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`), a
panic-tolerant device oracle (forbidden by the no-reboot rule), or a different surface.
No store driven; `address_select_implemented` stays `[]`. Receipt:
`results/ipc_index_field_blocked_2026-11-28.md`.

ipc type probe and oracle design (2026-11-28). The helper that carries the object
(`0xa21d968`, 612 insns) has **no string references** and only generic field offsets
(`[obj+8]` u32 read/written, `[obj+0xa]` byte, `[obj+8]` pointer in its own second
object) — so the type remains unnameable without symbols, confirming the BLOCKED verdict
by a second route. Prepared, not executed: `results/ipc_panic_oracle_design_2026-11-28.md`
— a bounded `ipcrace` stimulus (mach_port_allocate + mach_port_request_notification +
concurrent send/teardown, capped iterations), whose only observable signal is a panic
with PC inside `0xa2150b0–0xa2150f8`, or a later heap-corruption panic. Because a silent
OOB write is unobservable from userspace, the oracle requires an explicitly granted
panic window on MiPhone — the operator's decision, not mine. The alternative that needs
no device risk stays: supply the 24A446 KDK / `kernel.release.t8110` dSYM (UUID
`DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`) and the type/writer question is settled
statically. No store driven; `address_select_implemented` stays `[]`.

ipc struct layout from Apple's source (2026-11-28, host-only). The exact `xnu-13432.x` tag is
not published (newest upstream is `xnu-12377.121.6`), so the nearest source was read with a
drift caveat. It settles one fact decisively: `struct ipc_port` has `ip_requests` at **+0x68**
with `ip_sorights` at +0x8c and size 0x90 — matching the binary fingerprint exactly — so the
request table is a **per-port** `ipc_port.ip_requests`. `ipc_space` is ruled out (its +0xc is
`is_table_hashed` and it has no +0x68 table). But fn `0xa20b788` never touches `[x27+0x68]` —
only `[x26,#8]` and `[x27,#0xc]` — so `x27` cannot be shown to be an `ipc_port`, and an
`ipc_port`'s +0xc falls inside `ip_object`/`waitq`, not an index field. The object type, and
with it the meaning of the +0xc value, stay unnamed; the race-only verdict stands and the
writer audit remains impossible without symbols. Three independent routes (disassembly,
helper probing, published source) converge on the same wall. No store driven;
`address_select_implemented` stays `[]`. Receipt:
`results/ipc_struct_layout_from_source_2026-11-28.md`.

ipcrace campaign on MiPhone — executed, no anomaly (2026-11-28, device, under the
operator-granted panic window). Kindmops asked for the KDK to be installed if needed; the
KDK trees were re-scanned definitively: **no `t8110` artifact exists and every KDK dSYM is an
empty directory (0 files, 0 bytes)**, so there was nothing to install and the granted panic
window became the operative route. Built `KRWIpcRace` in `JBApp/KRWRepeat.swift` (the file
the reproducible build overlays) + `ipcrace [ITERS] [sp|dead|mix] [SENDERS]` dispatch in
`lab/krw_patch_sshserver.py`; stimulus = allocate port, arm send-possible / dead-name /
no-senders notification requests, send from N threads (100 ms send timeout), destroy the
receive right so the request free path races the send path. Results [O]: smoke 2k ok;
`mix` 200k in 0.42 s; **`mix` 1,000,000 iterations — 3,000,000 request registrations,
2,000,000 sends, 1,000,000 destroys, 0 errors, 1.94 s, 516k/s — no panic, no anomaly,
device alive**. `sp` and `dead` modes hang the command in a kernel-side
notification-teardown wait (harness limitation, not a kernel event; helper and device stay
healthy). Per the lead's own falsifier this stimulus does not reproduce the stale-index
race, so the ipc family re-grades to prophylactic hardening for this shape; the growth-based
variant (long-lived ports + forced `ipc_port_request_grow`) is the next test and needs the
KDK/dSYM semantics. No store issued; `address_select_implemented` stays `[]`. Receipt:
`results/ipcrace_campaign_2026-11-28.md`.

The missing KDK was on disk — recovered, and it names functions (2026-11-28). Earlier rounds
recorded "on-disk KDKs are macOS-only with 0-byte dSYMs"; the second half was an artifact of
`pkgutil --expand` writing only the package skeleton. `pkgutil --expand-full` on
`Kernel_Debug_Kit_27.0.1_build_26A434.dmg` yields real payloads: `kernel.release.t8142.dSYM`
DWARF **81,027,792 B**, UUID `8E93DE39-E3F1-35B4-BF19-CD45DDB63361`, **44,243 code symbols**
(29,250 in `__TEXT_EXEC`), XNU **13432.1.9~1** vs the device's **13432.2.10~2** — same train,
one minor revision apart. No kit contains a `t8110` kernel, so the device kernel itself is
still stripped; the kit is a transfer source, not a symbol table for 24A446. New tool
`lab/kc/name_from_kdk.py` (names from the symbol-only dSYM Mach-O, instructions from the
plain kernel; mnemonic-histogram cosine with count prefilter). Transfers: `0xa21d968` →
**`_ipc_right_copyin`** at an **exact 1.000 mnemonic-multiset match** (612 vs 604 insns) —
strong; `0xa214eac` (free path) and `0xa20b788` (caller) stay **unnamed** (best 0.899 /
0.967 on implausible neighbours) and are not claimed. With full macOS names now available,
the gated callee-graph comparison (score ≥0.80, margin ≥0.10) is the next route for those
two. No device operation; `address_select_implemented` stays `[]`. Receipt:
`results/kdk_recovered_and_naming_2026-11-28.md`.

KDK naming of the ipc cluster (2026-11-28, host-only). `lab/kc/kdk_transfer_all.py` keys every
function on both sides by mnemonic multiset (names from the dSYM symbol-only Mach-O,
instructions from the plain kernel): 24,849 macOS functions keyed, and of 15,728 iOS functions
**3,183 named uniquely** (1,554 ambiguous keys, 10,991 unmatched); map at
`lab/tmp_work/kdk_names_24A446.json`. Graded results: `0xa21d968` = **`_ipc_right_copyin`** [O]
on two independent methods (exact multiset 1.000, 612 vs 604 insns, plus 8 shared named
callees at Jaccard 0.400 — `_ipc_right_check`, `_ipc_port_make_sonce_locked`,
`_ipc_port_copy_send_any_locked`, `_ipc_mqueue_changed`, `_mach_port_guard_exception…`);
`0xa20b788` (1044 insns) = the **kmsg send copyin path** (`ipc_kmsg_copyin_from_user`-like) [I]
bounded by its callee signature (`_ipc_right_copyin`, `_ipc_right_copyin_check_reply`,
`_ipc_right_copyin_cleanup_destroy`, `_ipc_kmsg_init_trailer_and_sign`,
`_mach_port_guard_exception`, `_memmove`) — not an exact name; `0xa214eac` (free body, 156
insns) stays **unnamed** (8 callees, none in the map). Consequence: the `x2` index arrives as
`[x27+0xc]` through an argument of `ipc_right_copyin` in the copyin path, which is more
consistent with a rights/cleanup code than with a stored request-table index. Receipt:
`results/kdk_naming_ipc_cluster_2026-11-28.md`.

Growth-shaped ipcrace — the growth route is closed by measurement (2026-11-28, device). Built
`ipcrace grow|growmix` in `JBApp/KRWRepeat.swift`: long-lived ports, many distinct
notification msgids per port (`MACH_NOTIFY_FIRST + m`), sender threads hammering exactly those
ports, teardown only at the end; the accepted-msgid count per port is the direct evidence of
table growth. Result [O]: **`maxSlotsOnOnePort = 4` in every run** — `grow` (64 ports × 64
msgids) armed 256 and rejected 3,840; `growmix` (512 ports × 128 msgids) armed 2,048 and
rejected 63,488. Exactly the four standard notification kinds fit and every further msgid is
refused: **`ipc_port_request_grow` is unreachable from userland**, no panic occurred, the
device stayed alive. The ipc request-table OOB write is therefore closed as *not
deterministically reachable from an app on 24A446* on three independent lines: 1M-iteration
churn produced no anomaly; userland cannot grow the table past 4 slots; and the KDK naming
shows the index rides an argument rather than a stored table index. The code defect remains
real and both-build verified. No store driven; `address_select_implemented` stays `[]`.
Receipt: `results/ipcrace_growth_variant_2026-11-28.md`.

Name-annotated re-census and the atomic-diff lead (2026-11-28, host-only). The KDK naming
lever **does not reach the app-reachable surface**: the UC closure is 207 functions of
`AppleH11ANEInterface` and the KDK is a macOS *kernel* kit, so **0 of 207** are named; the
earlier closure census result stands (2 bounded hash-bucket stores, no caller-addressed
store). Separately, the atomic-instruction instrument was repaired — a linear capstone pass
aborts at the first literal pool in `__TEXT_EXEC`, so the earlier `ldadd` count of 0 was an
artifact; with `skipdata=True` the kernels carry **19,445 (24A446) / 19,546 (24B119)** atomic
sites. That is the surface for the last write-graded, app-reachable lead on the board
(CVE-2026-84495/112474, `vm_map_entry` shared-lock count: unchecked increment in 27.0,
saturation traps in 27.2). A first discriminator (atomic op plus adjacent overflow trap)
finds 95 sites in *each* build and does not separate the fix, so the lead is **scoped but not
localized**: it needs an A↔B function-pairing pass followed by instruction-level reads of the
changed pairs, and that is the next concrete action. No device operation;
`address_select_implemented` stays `[]`. Receipt:
`results/nameless_kext_and_atomic_lead_2026-11-28.md`.

A↔B function pairing built — the 84495 fix is narrowed to 459 functions (2026-11-28,
host-only). `lab/kc/atomic_fix_pair.py` walks each kernel once, splits at `pacibsp` and keys
each function by its mnemonic tuple: **15,290 of 15,749 functions are unchanged**, leaving
**459 changed**, **224 with atomics**, 55 minimal-change atomic pairs (ratio ≥0.90), 45 with
control-flow diffs. Two candidate "inserted `brk`" pairs were read at instruction level and
**refuted**: `A 0xa835088`/`B 0xa878eb8` and `A 0xa45d640`/`B 0xa49e6d0` both already carry
`brk #0x5519` range receipts in *both* builds — the diff reported an insertion at a shifted
alignment index, not a new gate. The `b.vs` saturation idiom is absent from the changed
atomic set (0 hits). KDK names cannot triage the changed set either: the transfer keys on
identical multisets, so only **1 of 459** changed functions is named. The lead stays
**SCOPED, not localized**; closing it needs a structural signature for the shared-lock RMW or
a shape-map of the repo's B115 sites. No device operation; `address_select_implemented` stays
`[]`. Receipt: `results/atomic_pairing_84495_2026-11-28.md`.

vm_map_entry shared-lock signature — measured limit (2026-11-28, host-only). Inside the 224
changed functions that contain atomics there are **936 32-bit atomic RMW sites**, of which
**931** have a "clamp/saturation-shaped" neighbour (`cmp`/`cmn`/`csel`/`csinc`/`b.vs`) — i.e.
no discriminating signature: this kernel emits PAC/overflow/refcount guards around nearly
every RMW. Separating the reported saturation fix needs the exact field offset of
`vm_map_entry.shared_lock` in `xnu-13432.2.x` (the 27.x source tag is unpublished; newest
upstream is `xnu-12377.121.6`) or the reporter's B115 byte sequences, neither of which is
available. **CVE-2026-84495/112474 is therefore not localizable here, and the
user-driveability question has no answer in this session.** Session position recorded: ANE
= unreferenced dead code; ipc request-table = not user-reachable (1M churn clean, ≤0x4 slots
per port, index rides an `_ipc_right_copyin` argument); vm shared-lock = fix not localized,
changed set bounded to 459. No store driven; `address_select_implemented` stays `[]`.
Receipt: `results/vm_shared_lock_signature_limit_2026-11-28.md`.

Fallback branch audited (2026-11-28, host-only). Branch (a) — `xnu-13432.2.10` source, a KDK
for that revision, or the reporter's B115 byte sequences — is not obtainable here: the tag is
unpublished (newest upstream `xnu-12377.121.6`), the on-disk kits are 13432.1.9/27.2/26.7.2,
and the bytes were never published. Branch (b) — a straight-line-trigger, write-class CVE —
was audited against the board and fails: every remaining straight-line write lands in a
**userspace** heap or stack (ImageIO TIFF/libTIFF/JPEG/DDS/APNG, libarchive Joliet, CoreMedia
RPU, CoreAudio marshaller, LC3), while the kernel-write lines are exactly the ones this
session already worked to a verdict (ipc closed, ANE dead code) plus the vm line that cannot
be localized without source. Building an oracle against an invented primitive is the one thing
this session has refused to do at every step. Position unchanged: no store driven;
`address_select_implemented` stays `[]`. Receipt:
`results/fallback_branch_audit_2026-11-28.md`.

84495 pairing hunt closed — best candidate refuted at instruction level (2026-11-28,
host-only). The sharpest candidate from the RMW-adjacent insertion search (61 blocks in 55
minimal-change pairs) was `A 0xa2ecac0 ↔ B 0xa32cec8` (ratio 0.976, inserted `cmp|csel`
next to a `casa`). Reading both builds: the saturated increments
(`ldadd w9,w10,[x10] ; cmn w10,w9 ; b.hs`), the overflow checks
(`sxtw/sub/lsl #0x1f/cmp/b.ne`) and every `casl` lock sequence are **identical in both
builds** — the saturation predates 27.2, so this pair is not the CVE. The only real delta is
a guard merge (`cmp w8,#0 ; csel w8,wzr,w9,ne ; tbnz w8,#0` replacing `tbnz w9,#0` +
`cbz w8`), recorded as an unexplained 27.2 change and attributed to no CVE. Conclusion: the
pairing route cannot localize 84495 in this build — the fix is not a local insertion beside an
RMW, and is likely a wholesale rewrite that mnemonic pairing cannot align (the same wall the
reporter hit with "unpairable reworked functions"). `mach_vm_*` driveability therefore stays
unanswered. No store driven; `address_select_implemented` stays `[]`. Receipt:
`results/84495_candidate_refuted_2026-11-28.md`.

Rewrite-aware pairing built and calibrated (2026-11-28, host-only). `lab/kc/rewrite_pair.py`
uses an identity channel that survives a total body rewrite: a rewritten function keeps its
**callers**, and unchanged callers are exactly pairable A↔B by mnemonic tuple and nameable by
the KDK. Calibration: 12,834 identical pairs, 459 changed B functions, **373 rewrite-aware
candidate pairs** (identical caller context), **2** with a vm-named caller. First vm pair read:
`A 0xa31dbcc (54) ↔ B 0xa35e4f4 (57)`, whose callers are `0xa296638`, `0xa30343c` and
`_vm_map_create_with_page_shift` — bodies are **identical** (same loop over `[x19+0x48]`,
same field offsets, same callees retargeted, same trailing `stur q0,[x19,#0x48]`); the +3
instructions belong to the *adjacent* helper, which gained `ldrb w8,[x0,#0x2c]; cmp w8,#0xe;
b.hs` — a state/type bound, not a shared-lock saturation, and attributed to no CVE. 84495
stays not localized, but the instrument that can find it now exists: enumerate all 373 pairs,
keep those with `vm_map_*`/`vm_page_*` callers, and read their size deltas. No store driven;
`address_select_implemented` stays `[]`. Receipt:
`results/rewrite_pair_instrument_2026-11-28.md`.

Rewrite-aware enumeration complete (2026-11-28, host-only). Of the **373** caller-context
candidate pairs, exactly **one** has a `vm_map_*`/`vm_page_*`/`vm_object_*` caller:
`A 0xa31dbcc (54) ↔ B 0xa35e4f4 (57)`, Δ+3 — the pair already read, whose bodies are
identical and whose delta is a state/type bound in the adjacent helper
(`ldrb w8,[x0,#0x2c]; cmp w8,#0xe; b.hs`). **No new vm-context candidate.** The channel's
binding limit is coverage: it sees a vm caller only when that caller is KDK-named, and only
**3,183 of 15,728** A-side functions are named (20%). CVE-2026-84495/112474 is therefore
**not localized after four routes** — mnemonic pairing (best candidate refuted: identical
`ldadd; cmn; b.hs` in both builds), RMW-adjacent insertions (61 blocks, all noise or
pre-existing), rewrite-aware caller context (373 pairs, one vm pair, bodies identical), and
source/KDK/bytes (unavailable). The `mach_vm_*` driveability question remains unanswered and
no oracle was built for this lead. No store driven; `address_select_implemented` stays `[]`.
Receipt: `results/rewrite_enumeration_complete_2026-11-28.md`.

84495 hunt exhausted — last filter read (2026-11-28, host-only). Broadened the caller-context
filter from `vm_*` to any caller name containing lock/map/pmap: **6 pairs**. The largest,
`A 0xa30c7fc (394) ↔ B 0xa34d02c (448)`, Δ+54 with caller `_remap_and_wire_guest_ipa`, is a
**wholesale rewrite** — dozens of insert/delete blocks across the entire body (a 60-instruction
insert at B[120:180], a 37-instruction insert at B[403:440]), so no isolable saturation check
exists in it. The only small candidate left unread is `A 0xa343178 (59) ↔ B 0xa383d0c (63)`,
Δ+4 with caller `_buf_map_range`. With this the automated hunt is exhausted: four routes on
84495 (mnemonic pairing — candidate refuted; RMW-adjacent insertions — noise; rewrite-aware
caller context — 373 pairs, one vm pair, bodies identical; lock/map caller filter — 6 pairs,
largest is a rewrite). Every remaining route needs operator input (the `13432.2.10` source or
KDK, or the B115 byte sequences). No store driven; `address_select_implemented` stays `[]`.

