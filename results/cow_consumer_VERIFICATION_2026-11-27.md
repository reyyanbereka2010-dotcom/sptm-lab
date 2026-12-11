# Independent verification of the CONSUMER-FOUND claim (CVE-2026-112576)

**Date:** 2026-11-27 · **Verifier:** lead agent, not the subagent that wrote the claim
**Subject:** `results/sub_cow_consumer_kext_2026-11-27.md` (verdict CONSUMER-FOUND)
**Method:** re-derived every load-bearing claim from `kernel-24A446.decompressed` with independent
scripts (`lab/tmp_work/verify_consumer_claims.py`, `verify_table_index.py`, `verify_table_select.py`,
`verify_bit_setter.py`, `read_ent_strings.py`, `find_stub_refs.py`). Binary evidence only; no reliance
on the subagent's own tooling.

## Result: VERIFIED — all five load-bearing claims reproduce

| # | claim | how it was checked | result |
|---|---|---|---|
| 1 | regular dispatch table at `0xfffffff008077620`, 60 entries, stride 40 B | located each claimed handler by its fixup target and read its index | **10/10 selectors land at exactly their own index** (0→[0], 9→[9], 10→[10], 11→[11], 24→[24], 26→[26], 46→[46], 47→[47], 48→[48], 54→[54]) |
| 2 | selector 9's handler maps `args->structureInputDescriptor` with `kIOMapReadOnly` | disassembled `0xfffffff009c5f484` | **exact**: `ldr x0,[x2,#0x40]` → `autda` (div `0xcda1`) → `ldr x8,[x16,#0xe8]!` → `mov w1,#0x1000` → `blraa` → result at slot `0x78` (`getVirtualAddress`) |
| 3 | OOL wrap uses `0x20002` = `kIODirectionOut\|kIOMemoryMapCopyOnWrite` then `withAddressRange` | disassembled `is_io_connect_method` `0xfffffff00a9ce9f4`, `…var_output` `0xfffffff00a9ce430` | **exact** at both: `mov w2,#0x20002` + `bl 0xfffffff00a99ad70` |
| 4 | the two-table switch is entitlement-derived, so an unentitled app gets the *regular* table | disassembled `externalMethod` `0xfffffff009c6576c` + the single writer of the flag byte + read the entitlement strings | **exact**: `adrp/add x8=…77620` (regular) / `x10=…77f80` (restricted) / `ldrb w9,[x0,#0x127]` / `tst w9,#1` / `csel x3,x10,x8,ne` / `mov w4,#0x3c` / `b …9c7024c`; the flag is `com.apple.private.gpu-restricted \|\| com.apple.developer.gpu-restricted` (strings at `0x78a44ee`, `0x78a450f`), both *absent* for an ordinary app → `csel` takes `x8` = regular table |
| 5 | the restricted table carries `s_restricted` stubs (`0xe00002e2`) while the regular one has none | scanned the whole IOSurface kext for the stub's fixup target | **confirmed**: 23 references, at restricted-table selectors 4–8 among others; stub body verified `mov w0,#0x2e2; movk w0,#0xe000,lsl#16; ret` |

## Two corrections / refinements to the subagent's report

1. **Slide used for fixup targets on this build is `0x7004000`, not `0x7000000`.** Many of this
   session's notes quote `0x7000000` (inherited from another build). With `0x7004000` every claimed
   selector index matches perfectly; with `0x7000000` none do. Use `0x7004000` for 24A446 kext
   fixup→VA conversion, or better, derive it per-build rather than copying it (the standing rule).
2. My first pass at claim 5 wrongly reported "0 references to the stub" — my own scan compared the
   decoded target against the full 64-bit VA instead of the 32-bit fixup target. Re-run correctly,
   the subagent's claim is **right** and my contradiction was the error, not its claim. Recording this
   because a verifier's own bug is exactly the failure mode this effort keeps hitting.

## What this changes for the lead

The missing half of CVE-2026-112576 is **no longer missing**. `IOSurfaceRootUserClient` is:

- **app-reachable** without entitlement (regular table confirmed for unentitled clients, §4);
- **a kernel-context mapper of app-supplied OOL input** (`structureInputDescriptor` → `map(kIOMapReadOnly)`
  → `createMappingInTask(kernel_task, …)`), §2;
- reached through a descriptor built as `kIODirectionOut|kIOMemoryMapCopyOnWrite` over the client's
  memory, i.e. a genuine COW shadow chain (not a flat map), §3;
- present at **10 selectors** with `checkEntitlement = NULL` and variable structure input, so the
  input can exceed 4096 B and be delivered OOL.

The kernel's first touch of each such page is therefore a **kernel-pmap fault resolving down the COW
chain to an app-owned object** — precisely the case the 27.2 predicate fixes with
`cmp pmap, &kernel_pmap_store`. On 24A446 that fault takes the code-signed early exit and no
copy-on-read is made.

**Remaining preconditions, stated honestly** (they are attacker-side work, not blockers discovered
later):

- the OOL region must point at the app's own memory that maps **code-signed** content (the stock
  `IOConnectCallStructMethod` path wraps an anonymous buffer, which takes the non-code-signed branch
  and misses the bug) → requires a hand-built `io_connect_method` MIG message;
- the app must be able to *change* that backing after the kernel has mapped/parsed it (it owns the
  file, so this is the plan, but it is the step that must be demonstrated on-device);
- `vm.copied_on_read_kernel_map` (measured by `cowtest`, see
  `results/cowtest_instrument_2026-11-27.md`) is the instrument for that demonstration.

**Status unchanged on the goal:** this is not yet a kernel read or write. It is the first fully
verified route by which app-controlled bytes can be made to be read by the kernel.
