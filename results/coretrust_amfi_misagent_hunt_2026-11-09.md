# CoreTrust / AMFI / misagent static hunt — 2026-11-09

## Executive result

No confirmed memory-corruption vulnerability, CoreTrust bypass, or kernel read/write primitive was found in the iPhone14,6 iOS 27.2.1 (24B156) artifacts reviewed. The 24A446-to-24B119 comparison does contain two concrete validation-hardening deltas in CoreTrust: an internal parsed length is clamped to `0xf` before incrementing, and linked-record traversal is capped at `0x10` records. The older-build behavior is therefore a validation-robustness and possible resource-exhaustion lead, not a confirmed signing bypass or memory-corruption primitive.

The strongest leads are authorization/reachability candidates in privileged IPC, not demonstrated exploits:

1. `misagent` exposes `Migrate` without a visible entitlement check in the immediate handler. It can update migration state and invoke the migration routine. This becomes a security issue only if an unentitled sandbox client can look up `com.apple.misagent` and reach the generic dispatcher.
2. `amfid` has read-only `getSEPStateWithReply:` and `getStagedProfileWithReply:` methods with no visible entitlement check. These are possible information-disclosure candidates, pending connection-policy verification.
3. Several XPC data/array inputs are passed to Foundation/MIS parsers without a local maximum-size check. Static evidence supports resource-exhaustion/DoS testing only; it does not support an OOB or code-execution claim.

## Patch-versus-feature verdict

- `com.apple.kext.CoreTrust`: security-fix-shaped validation hardening, high confidence. The 24A446→24B156 comparison identifies two semantic changes: the parsed length is clamped to `0xf` before the increment, and linked-record traversal is capped at `0x10` records. The older behavior is a bounded-validation/resource-exhaustion lead; no acceptance bypass or memory-corruption effect is demonstrated.
- `amfid`: benign metadata/unwind update, high confidence. The diff reports unchanged `__TEXT.__text`; only `__eh_frame` content and the embedded plist size changed. The inspected trust and profile-management methods retain strict entitlement checks.
- `misagent`: behaviorally unchanged for the inspected handlers, medium-high confidence. The old/new binaries are the same size; the diff reports an eight-byte text-size delta and data/metadata changes. The trust, migration, offset, and entitlement-gate logic is structurally the same in both versions.
- `installd`/MobileInstallation: new app-replacement feature surface, medium confidence. The added methods are feature code, not evidence of a vulnerability by themselves. Strings show checks for the superseded-application entitlement, same-persona constraints, extension-pair shape, self-replacement, HomeKit correspondence, and MobileInstallation SPI entitlements.

## Candidate findings

### A. `misagent` migration authorization lead

`FUN_1000058dc` handles `MessageType = Migrate` and accepts `MigrationPhase` values 0 or 1. The immediate handler does not call the entitlement verifier used by `Trust` and beta `Install`. Phase 1 writes the device UDID setting and then invokes the migration routine. Evidence: `ev_b1f400814ca319370368c3c62e87041b304e2755c0c3536067c8d7b2408e5850`.

The generic XPC dispatcher routes `Migrate` from an ordinary dictionary connection, while the launchd plist advertises `com.apple.misagent` as a Mach service. Evidence: dispatcher `ev_b69d5ab2607fa46e00c4b81b3ed064f5bb00ab96da590c5252472241a62b965b`, event path `ev_30675cb6ed93bf97e0384c9873f2820f689a99e560e59e8adddca4c09eb96b1`.

Current classification: authorization/reachability lead, not confirmed. The missing fact is whether the iOS sandbox permits a normal app to look up that Mach service. If reachable, test impact is state corruption/DoS first; no path to kernel R/W is shown.

### B. `amfid` read-only state disclosure leads

`AMFIService::getSEPStateWithReply:` reads an LAStorage value and returns the state structure without calling `verifyBoolEntitlement:`. Evidence: `ev_c38b1f89b311c38c53f33624a91cffed52456be15069c412b0bf43ae874035ed`.

`AMFIService::getStagedProfileWithReply:` reads `/private/var/db/amfid/UPPStaging.plist` and returns its contents without a visible entitlement check. Evidence: `ev_d44c8e2d03b530dbeacee0202d5501607ac7e7e3ac099587c62d1afbfa370164`.

The listener accepts an NSXPC connection and installs the AMFI protocol without a visible connection-level filter; privileged mutators separately enforce exact boolean entitlements. Evidence: listener `ev_d54095cbc313bad91b926bd1bfdc5eedd6a56773fe0e69bba5f0aad4c29d0654`, verifier `ev_7b0af1f1859588ffd0d61f96f93fd81ad8818ddbc94c45bf5290a0019bc59672`.

Current classification: possible low-to-moderate information disclosure, unconfirmed until service lookup and sandbox policy are checked.

### C. Size/resource-exhaustion leads

`misagent` passes XPC `Profile` bytes to `_MISProfileCreateWithData` before signature validation and constructs `NSData` from caller-controlled `AuxiliarySignature` length. `CopyMatching` converts every XPC predicate string into an Objective-C array without an application-level count cap. These observations are from the dispatcher/trust handler evidence `ev_b69d5ab2607fa46e00c4b81b3ed064f5bb00ab96da590c5252472241a62b965b` and `ev_b6104d81bee219098709ee410bab66e179a483620ab515c3127e76fcf607e146`.

Current classification: DoS/resource-exhaustion test lead only. No missing arithmetic guard, stack overwrite, UAF, or OOB write was demonstrated.

## CoreTrust-specific conclusion

The CoreTrust parser paths reviewed contain explicit span, canonical-address, index, multiplication, and carry checks. Invalid invariants terminate through `brk`; decoded values are written to caller-supplied output structures rather than arbitrary destinations. No CoreTrust userclient or sandbox-reachable kernel entry point was identified in the reviewed kext.

Therefore the current evidence does not support a CoreTrust signature-bypass claim or a kernel read/write claim.

## Direct binary audit (not a version diff)

The target was analyzed as the shipped arm64e Mach-O itself:

`kexts_b119/com.apple.kext.CoreTrust`, SHA-256 `fc278b22d3eb6a18e49fc1dcb089cce1e5df067487ec2a5de297c450eb67d593`, REA/Ghidra inventory `239` procedures and `6` defined strings. Overview evidence: `ev_01143e61c9eea42a349e5ba354adb1a26ab9f8f4f8f75a3c4886abafa3c198d2`.

The direct primitive hunt covered the parser, record-builder, linked-list, and validation families rather than relying on changed bytes. The observed checks were:

- `0xfffffff009521630` rejects spans over `0x10`, validates table indexes and pointer increments, and checks carry before accumulating decoded values. Evidence: `ev_8a3d2a55eaabcd5a4882ed90362cecf1793f03950e653867987658d77adaa69a`.
- `0xfffffff00952177c` checks `start + length`, requires the decoded first value to fit 32 bits, limits the third value below `0x100`, and only then fills the output record. Evidence: `ev_7468a5757c4fcb3eac39ac3e3788936b5661ce1e3e57c45c00f936a35ce662ef`.
- `0xfffffff009521a98` rejects null/zero inputs, validates canonicalization and `base + length`, and writes a fixed five-word descriptor. Evidence: `ev_5a51a3587751f1f4919cd768b32d8eadb86bc10c2bc20160dd0738c5e0387ccd`.
- `0xfffffff00952518c` parses into a `0x5b0`-byte stack frame, requires the input span to be consumed, and routes through the bounded record builder and validator. Evidence: `ev_1ab786f9e5f0acc7fad18c98a0f7a1569d8ed7c02be8ed35c43c5f649befd9e2`.
- `0xfffffff00952ab98` checks the `0x130` element multiplication and enclosing range before linking records; `0xfffffff00952ae0c` checks record extents, duplicate nodes, pointer ordering, and caps the linked list at `0x10`. Evidence: `ev_781f7b4f4b6be6898e21fb534644bc9e916108b44280c679a2b6e530915a5731` and `ev_26cedecf892ea6e6a6d79160ba5db753ee91824e1c828846e363c2840dbeac28`.
- `0xfffffff00952b178` walks and validates each record with per-field range checks, overflow guards, flag consistency checks, and bounded counters. Evidence: `ev_eb17ecc169a359f9a2c0f993f05fe91eb34ec966c0eaef9647174e92811d3658`.

The higher-level object scanners also keep their caller-provided spans and output capacities bounded. `0xfffffff0095228ec` checks the initial span, advances only through validated subspans, and stops at the one-byte record-count ceiling before writing the fixed `0xb0`-byte entries (evidence `ev_059f684a5dcaeada79d4bcd0c4d4b8ed1c34490920cd6e402c42dbb364e7b645`). `0xfffffff009523210` caps the parsed object size at `0x40` and checks carry/remaining-span conditions before its indirect helper calls (evidence `ev_dfc8c9c147d6572f245803935f188893cba818d36206331c39f635b1c4363485`). `0xfffffff009523fcc` checks the input interval, per-record `0x130` arithmetic, and destination range before populating the `0x26`-word records (evidence `ev_e27b89dde80942d81af15016ed0b8a68fa31f8bc2f192f15c71349a3c958ed42`).

Targeted searches for `UserClient`, `externalMethod`, `copyin`, `copyout`, and `IOConnect` returned no provider-defined strings. This is bounded string-inventory evidence, not proof that arbitrary bytes cannot encode an entry point. The analyzed procedure graph nevertheless exposed no direct userclient or IPC dispatcher; imported indirect calls remain unresolved kernel-library calls in this stripped kext.

Direct-binary verdict: no confirmed OOB read/write, UAF, double-free, type confusion, controllable indirect call, signature-bypass primitive, or kernel read/write sink was established. The remaining uncertainty is reachability through external kernel callers and the semantics of stripped imported routines—not an identified missing bounds check in CoreTrust itself.

## Continued direct sink/callee audit — 2026-11-19

A fresh headless Ghidra export was generated from the same CoreTrust bytes. The export contains 205 local functions and validates as JSON. The repository exporter was used only through a temporary corrected copy: its import package name was stale (`decompile` versus Ghidra's `decompiler`), and its temporary JSON quoting switch was missing `break` statements. Neither correction changed the target or repository source.

The raw ARM64 pass resolved the two copy sites that the decompiler rendered incompletely:

- At `0xfffffff0095232fc`, the destination is a stack scratch area at `fp-0xa0`. The source length is loaded from the validated object-length field and is rejected when it is greater than `0x40` before the `memmove` thunk is called.
- At `0xfffffff009525ff8`, the destination is the contiguous `fp-0x51..fp-0x49` scratch footprint. The third argument is loaded from `[param_5+0x20]`, compared against `9`, and only then passed to the same fixed kernel copy routine. The Ghidra output showed only two arguments because the stripped external thunk had no correct prototype; the assembly supplies all three arguments.
- The zeroing calls use fixed stack extents: `0x4c0` for the parser frames and `0xed0` for the `3792`-byte `auStack_f18` buffer. These sizes match the local stack objects.

The `0xfffffff0095228ec` empty-result fallback remains an invariant lead, not a finding. Its four direct callers (`0xfffffff009523b50`, `0xfffffff009526554`, `0xfffffff009526908`, and `0xfffffff009526fd4`) initialize the output pointer and capacity as a pair. The fallback requires a nonzero capacity and then writes through that pointer without repeating the null check; no direct caller in the analyzed graph supplies a non-null capacity with a null pointer.

The imported helper used by the `0xfffffff009523210` “build temporary object” path is still stripped. Its fixed authenticated GOT entry leads to a kernel helper that allocates a temporary stack-backed object, copies input in bounded chunks, and returns a length that CoreTrust rejects above `0x40`. The helper's source-level object contract is not recoverable from this stripped kernelcache, so this is the remaining callee-level inspection target. It is not evidence of an OOB write or a kernel read/write primitive by itself.

Updated direct-binary verdict: the copy-site false lead is closed, the output-buffer invariant is satisfied by every known caller, and no confirmed CoreTrust OOB, UAF, controllable indirect call, signature-bypass primitive, or kernel read/write sink is established. The next useful static step is to resolve the stripped kernel helper contracts and trace the actual AppleMobileFileIntegrity/CoreTrust callers; repeating the same parser scan would not add evidence.

## Corrected kernel-helper resolution — 2026-11-19

The remaining helper path was resolved against the matching decompressed `com.apple.kernel` fileset. One intermediate note used an incorrect VA conversion for the 32-bit packed kernel offsets. The required conversion is the kernel `__TEXT` base `0xfffffff007004000` plus the full offset. After correction, the five authenticated table callbacks are ordinary entry points:

- `0x31dff48` -> `0xfffffff00a1e3f48`, which returns the fixed global object `0xfffffff0081162e0`.
- `0x31e9c30` -> `0xfffffff00a1edc30`, which returns `0xfffffff008116518`.
- `0x31e9c40` -> `0xfffffff00a1edc40`, which returns `0xfffffff0081165b8`.
- `0x31e9c50` -> `0xfffffff00a1edc50`, which selects between two fixed global objects based on a kernel feature bit.
- `0x31e9c7c` -> `0xfffffff00a1edc7c`, which selects between two other fixed global objects based on the same type of kernel state.

This removes the apparent “interior crypto label” and “unusable return value” concerns from the earlier intermediate mapping. The table callback targets are not input-derived function pointers. The table itself is five fixed 0x20-byte records, and `0xfffffff0095259fc` scans exactly those records before the authenticated call.

The returned object fields are also fixed in the kernel data image. The relevant values are:

| returned object | `[0]` | `[+8]` | `[+0x10]` |
| --- | ---: | ---: | ---: |
| `0xfffffff0081162e0` | `0x14` | `0x14` | `0x40` |
| `0xfffffff008116518` | `0x1c` | `0x20` | `0x40` |
| `0xfffffff0081165b8` | `0x20` | `0x20` | `0x40` |
| `0xfffffff008115f50` / `0xfffffff0081133a0` | `0x30` | `0x40` | `0x80` |
| `0xfffffff008116978` / `0xfffffff008112a48` | `0x40` | `0x40` | `0x80` |

At `0xfffffff0095232c0`, CoreTrust reads the returned `[0]` value and rejects it when it is greater than `0x40`. In the kernel helper at `0xfffffff00a1b52d0`, the stack allocation is derived from the static `[+8]` and `[+0x10]` fields, rounded to the required alignment. The streaming helper at `0xfffffff00a1b6c60` computes each copy length as the smaller of the remaining input and the remaining fixed object capacity, updates the corresponding counter, and flushes the fixed-size block before continuing. The largest table-selected region is `0x80` bytes, and the caller-side stack allocation includes both regions plus alignment slack.

The caller can therefore supply a large validated input span to this hashing/temporary-object path without turning that span into a single unchecked stack copy. The stripped kernel copy thunk remains opaque at the source level, but the call sites pass the bounded per-block value, not the original input length. This closes the last plausible CoreTrust stack-copy lead in the reviewed path as a confirmed memory-corruption finding.

Cross-build identity was rechecked while resolving this path: `kexts_b119/com.apple.kext.CoreTrust` and `kexts/com.apple.kext.CoreTrust` are byte-identical with SHA-256 `fc278b22d3eb6a18e49fc1dcb089cce1e5df067487ec2a5de297c450eb67d593`. The 24A446 copy is a different build (`5cb0fd8e...`), but the existing normalized function comparison found no changed body among the 139 matched functions. The corrected helper analysis does not change the prior patch-versus-feature verdict.

Final status for this branch: no confirmed CoreTrust OOB, UAF, controllable indirect call, signature-bypass primitive, kernel read/write primitive, or new regression. Remaining work is reachability tracing through AppleMobileFileIntegrity callers and external kernel symbols; it is not a presently identified missing bounds check in CoreTrust.

## AMFI userclient follow-up — 2026-11-19

The adjacent `AppleMobileFileIntegrity` kext was exported from the matching 24B156 artifact and inspected as a reachability boundary for CoreTrust-related trust decisions. The target is `kexts_b119/com.apple.driver.AppleMobileFileIntegrity`, SHA-256 `49c1175246d54c65fe6ce1ded85e7561f399c1e7a719d6d5beb7b4f26fd1da7d`. A fresh headless Ghidra export contains 1,345 local functions and validates as JSON; corpus SHA-256 is `6c3bc4d10dc1e4b899a5e65fc5b20ce00409e1b69c1dfb12176c1e9af09bb621`.

### 1. Method-table bounds and privilege gates

The stripped selector mapper at `0xfffffff008f079c8` rejects selectors above `0x11`, computes the table entry with checked arithmetic, and rejects a null method entry. The table contains 18 slots. Only selectors 2, 4, 5, 6, 7, 9, and 11–17 have non-null handlers in the shipped image. The selector bound is therefore not an out-of-bounds method-table read in the reviewed path.

The relevant methods and immediate gates are:

| selector | handler | immediate behavior | gate |
| ---: | --- | --- | --- |
| 2, 7 | `0xfffffff008f07a68` | load trust cache / manifest | `com.apple.private.amfi.can-load-trust-cache` |
| 4 | `0xfffffff008f07c88` | `flushAllValidations` | no entitlement check in the wrapper |
| 5 | `0xfffffff008f07cd8` | load compilation-service cdhash | `com.apple.private.amfi.can-load-cdhash` |
| 6 | `0xfffffff008f07e60` | read-only cdhash membership query | no entitlement check in the wrapper |
| 9 | `0xfffffff008f07f94` | set denylist | `com.apple.private.amfi.can-set-denylist` |
| 11–14 | `0xfffffff008f08270`–`0xfffffff008f08380` | security/developer-mode and profile collection operations | exact AMFI private entitlements |
| 15–17 | `0xfffffff008f083c8`–`0xfffffff008f08478` | developer-mode state/completion helpers | method-shape checks and developer-mode gate where applicable |

The trust-cache, cdhash-loading, denylist, and developer-mode mutators are not sandbox-reachable merely because they are present in the table. Their handlers perform exact private-entitlement checks before the state-changing operation. The service is matched as `AppleMobileFileIntegrityUserClient` from an `IOResources`/`IOBSD` provider, so the generic IOKit connection policy remains the reachability fact that must be verified separately.

The userclient constructor path does not show a root-only open gate. `FUN_fffffff008f07950` calls the base `IOUserClient::initWithTask`, then queries the caller for the `"root"` privilege and stores the result at the object’s `+0xe0` field; it returns the base initializer’s status rather than rejecting a non-root caller. `FUN_fffffff008f08940` stores the AMFI service object at `+0xd8`, which is the target consumed by the method handlers. This makes selectors 4 and 6 plausible policy/reachability leads if the underlying `IOResources` service can be opened by an ordinary sandbox client. It does not prove that service lookup or `IOServiceOpen` succeeds from a sandbox, and it does not weaken the entitlement checks on the mutating selectors.

### 2. Prepared-descriptor completion omission candidate

`copyBytesFromInputArguments` at `0xfffffff008f08498` has two input forms. The plain form reads a caller-provided 32-bit length from `param+0x38`; it rejects values at or above `0x10000000` (256 MiB), allocates that size, and copies from `param+0x30`. The external-descriptor form prepares the descriptor, obtains its length, applies the same 256 MiB cap, reads into the allocation, and calls the descriptor completion operation at the end of the read path. The matching kernel helper is confirmed by the local KDK symbol/disassembly as `copyBytesFromInputArguments`.

`copyTrustCacheAndManifestFromInputArgument` at `0xfffffff008f08674` follows a similar descriptor/plain-input split and has strong arithmetic validation: minimum input size `0x10`, maximum size below `0x10000001`, checked header-length addition, checked pointer-plus-length arithmetic, checked `+0x10` header coverage, and canonical-pointer validation. It then returns the allocated input buffer plus the parsed manifest/trust-cache spans to the caller.

The raw 24B156 ARM64 path contains the descriptor prepare/read operations but no visible descriptor completion call on the external-descriptor branch. The neighboring `copyBytesFromInputArguments` path does contain that completion call. This is a real local cleanup asymmetry, but the matching XNU call path changes its impact. `IOUserClient.cpp` releases the per-call `inputMD` after `callExternalMethod` returns, and `IOGeneralMemoryDescriptor::free()` drains any remaining wire count by calling `complete()` (`IOUserClient.cpp:5121-5123`; `IOMemoryDescriptor.cpp:2496-2499`). The XNU comments also specify that `prepare()` and `complete()` are paired for pageable memory (`IOMemoryDescriptor.cpp:5013-5019, 5073-5079`).

Under that standard external-method path, the descriptor is therefore completed during release even though this helper does not complete it explicitly. The omission remains worth checking against the exact 24B156 arm64e dispatcher and any nonstandard caller that retains the descriptor, but static evidence no longer supports a persistent pinned-buffer leak in the normal path. It is not evidence of an OOB access, UAF, arbitrary free, or kernel read/write primitive: all copy lengths and header offsets are checked before use, and the handler is reached through selectors 2/7, which require `com.apple.private.amfi.can-load-trust-cache`.

Current classification: **cleanup discrepancy, low confidence as a vulnerability**. Close it as a resource-exhaustion finding unless a caller outside the standard per-call `IOUserClient` lifecycle is found.

### 3. Denylist allocation-size candidate

The set-denylist handler at `0xfffffff008f07f94` obtains the entry count from the input, rejects counts with the upper five bits set, and requires the input byte length to equal `count * 0x20`. Although the multiplication is not written as a separate carry check, the preceding `count >> 0x3b == 0` condition limits the count to a range where multiplication by `0x20` cannot wrap. The equality check therefore does not expose an integer-overflow write primitive.

On the external-descriptor form, the handler obtains the descriptor length and allocates that amount before it applies the count/length equality check. Unlike `copyBytesFromInputArguments`, no 256 MiB cap is visible in this handler before the allocation. The method is gated by `com.apple.private.amfi.can-set-denylist`, and the later validator rejects malformed records. The result is a privileged allocation/resource-exhaustion candidate, not a confirmed overflow or sandbox escape.

### 4. Ungated read-only and cache-flush selectors

Selector 6 reaches the read-only cdhash membership query without an entitlement check in the immediate wrapper. It still uses `copyBytesFromInputArguments`, so the input allocation has the 256 MiB cap and the reviewed path frees the copied buffer after the query. No write sink, pointer disclosure, or memory-corruption condition was found. Treat this as a low-priority reachability and information-volume question only.

Selector 4 is `AppleMobileFileIntegrityUserClient::flushAllValidations`, confirmed by the local 24A446 KDK symbol table and the matching KDK implementation. It validates the target object, checks that the internal state pointer at `target+0xd8` is non-null, and calls `AppleMobileFileIntegrity::purgeCachedValidationResults()`. It consumes no caller-controlled buffer and returns an error when the target checks fail. The missing entitlement check can expose an availability/performance lever if an ordinary client can open the userclient, but it does not provide a read, write, code-execution, signature-bypass, or elevation primitive.

### AMFI branch verdict

The AMFI userclient audit adds one bounded, entitlement-gated resource lead: the uncapped descriptor-sized allocation in the denylist path. The trust-cache manifest descriptor omission is a cleanup discrepancy that the standard XNU descriptor-release path appears to close, not a confirmed pinned-buffer leak. The audit also identifies a low-impact un-gated cache flush and a read-only cdhash query. None of these observations establishes CoreTrust corruption, a controllable indirect call, a trust-cache authorization bypass, or kernel read/write.

The strongest current conclusion remains: **no confirmed CoreTrust vulnerability and no kread/kwrite primitive in the reviewed 24B156 binaries**. The descriptor-completion question is only a focused cleanup verification for nonstandard callers; repeating the CoreTrust parser scan would not add evidence.

## Next inspection targets

1. Verify sandbox reachability of `com.apple.misagent`, `com.apple.amfi.xpc`, and `com.apple.amfi.nsxpc` with a read-only lookup/error probe on the authorized test device.
2. Trace `MISAgentClient` methods reached by `Migrate`, `addMonotonicTimeOffset:cdHash:error:`, and `addRTCResetCountOffset:cdHash:error:` in `libmis`.
3. Extract and decompile the new `MIAppReplacementOperation` and `MIClientConnection` methods, especially `_ValidateMIAllowedSPIEntitlement`, `prepareReplacementOfApp:byApp:extensionBundleIDs:`, and state-file serialization/deserialization.
4. Confirm the actual launchd/sandbox policy for the AMFI Mach and NSXPC services before treating the read-only methods as disclosures.
5. Keep CoreTrust work focused on external callers/userclients and parser-to-object lifetime transitions; the current parser-only evidence is defensive, not exploit evidence.
6. Compare the 24B156 arm64e `copyTrustCacheAndManifestFromInputArgument` path with the matching 27.2 KDK implementation only to confirm the cleanup asymmetry; the standard XNU release path already drains the descriptor's wire count.
7. If availability impact is material, inspect locking and cache invalidation around `purgeCachedValidationResults`; do not treat selector 4 as a memory primitive.

## AMFI IOUserClient — kexts_a446 (24A446 / iOS 27.0.1) direct binary analysis — 2026-11-20

**Binary**: `.analysis/27.2.1_24B156/kexts_a446/com.apple.driver.AppleMobileFileIntegrity`
SHA-256: `16c1201f2f7b3437a11a4144f3d6fb7f7efdd929b07676509b5d5ba9dc6240a8`

This section covers the 24A446 build specifically. The prior AMFI section (2026-11-19) analyzed `kexts_b119` (24B156 / 27.2.1). Key section addresses differ by ~`0x38260` (kexts_b119 loaded higher), confirming these are distinct builds.

### 1. Dispatch table structure — 24-byte stride, no checkEntitlement field [O]

The `externalMethod` override at `0xfffffff008ecf768` disassembly:

```asm
0xfffffff008ecf76c:  cmp w1, #0x11          ; bounds check: selector in [0, 17]
0xfffffff008ecf774:  mov w8, #0x18          ; stride = 24 bytes
0xfffffff008ecf778:  adrp x9, #0xfffffff007e7e000
0xfffffff008ecf77c:  add x9, x9, #0x9d0    ; dispatch table = 0xfffffff007e7e9d0
0xfffffff008ecf780:  umull x8, w1, w8       ; offset = selector * 24
0xfffffff008ecf798:  ldr x8, [x3]           ; load handler fn ptr
0xfffffff008ecf79c:  cbz x8, error          ; NULL handler → error
; dispatches via IOUserClient2022::dispatchExternalMethod
```

**Stride is 24 bytes, confirming `IOExternalMethodDispatch` (original API), NOT `IOExternalMethodDispatch2022` (32-byte).** The 2022 struct adds an 8-byte `checkEntitlement` callback field between the handler ptr and the counts. The 24-byte struct has no such field. All entitlement enforcement must therefore occur inside each handler body — there is no dispatch-level gate for any selector in this build. [O]

Dispatch table: `0xfffffff007e7e9d0`, 18 entries × 24 bytes = 432 bytes in `__DATA_CONST.__const` at offset `0x670`.

### 2. Full 18-selector dispatch table [O, kexts_a446 24A446]

| sel | handler VA | entitlement check | notes |
| ---: | --- | --- | --- |
| 0 | NULL | — | no-op / error |
| 1 | NULL | — | no-op / error |
| 2 | `0xfffffff008ecf808` | `copyClientEntitlement` + DATA OSString* | shared with sel 7 |
| 3 | NULL | — | no-op / error |
| 4 | `0xfffffff008ecfa28` | `copyClientEntitlement` + DATA OSString* | — |
| 5 | `0xfffffff008ecfa78` | `copyClientEntitlement` + DATA OSString* | — |
| 6 | `0xfffffff008ecfc00` | `copyClientEntitlement` + DATA OSString* | 1 scalar in |
| 7 | `0xfffffff008ecf808` | `copyClientEntitlement` + DATA OSString* | shared with sel 2 |
| 8 | NULL | — | no-op / error |
| 9 | `0xfffffff008ecfd34` | `copyClientEntitlement` + DATA OSString* | 1 scalar in |
| 10 | NULL | — | no-op / error |
| 11 | `0xfffffff008ed0010` | `"com.apple.private.amfi.developer-mode-control"` | 1 scalar in |
| 12 | `0xfffffff008ed009c` | `"com.apple.private.amfi.developer-mode-control"` | — |
| 13 | `0xfffffff008ed00e4` | `"com.apple.private.amfi.garbage-collect-profiles"` | — |
| 14 | `0xfffffff008ed0120` | `"com.apple.private.amfi.developer-mode-control"` | — |
| 15 | `0xfffffff008ed0168` | `copyClientEntitlement` + `IOTaskHasEntitlement` | 1 scalar out |
| **16** | `0xfffffff008ed01c4` | **NONE** | 1 struct in → `AMFICompleteSecurityBootMode(u32)` |
| **17** | `0xfffffff008ed0218` | **NONE** | → `AMFIUpdateDeviceState()` |

Entitlement cstrings in `__TEXT.__cstring` used as check targets: `can-load-trust-cache`, `can-load-cdhash`, `can-execute-cdhash`, `can-check-trust-cache`, `can-set-denylist`, `developer-mode-control`, `garbage-collect-profiles`.

### 3. Sel 16 — AMFICompleteSecurityBootMode, zero entitlement check [O]

Handler at `0xfffffff008ed01c4`:

```asm
ldr x8, [x2, #0x20]   ; x8 = args->structureInput ptr
cbz x8, error         ; NULL input → error
ldr w9, [x2, #0x28]   ; w9 = args->structureInputSize
cbz w9, error         ; 0 size → error
ldr w0, [x8]           ; w0 = u32 bootMode from first word of struct input
bl  0xfffffff008ed770c ; AMFICompleteSecurityBootMode(bootMode)
mov w0, #0
retab
```

No entitlement check, no privilege check, no caller-identity check before dispatching to `AMFICompleteSecurityBootMode`. The only guard is the NULL/zero input shape check.

`AMFICompleteSecurityBootMode` at `0xfffffff008ed770c`:

```asm
mov x19, x0            ; save bootMode
adrp x0, #0xfffffff00763d000
add x0, x0, #0x469    ; "AMFI: AMFICompleteSecurityBootMode | bootMode: %u\n"
bl  stub(0x8ef9d98)    ; log via os_log
mov x0, x19
b   0xfffffff008efa288 ; tail-call authenticated import stub
```

The branch at `0xfffffff008efa288` is an authenticated import stub, not a
callback-table dispatch. Its `__auth_got` slot at
`0xfffffff007e84b70` resolves to the fixed main-kernel target
`0xfffffff00adb9b9c`. The corresponding 24B119 stub at
`0xfffffff008f3254c` resolves through `0xfffffff007e91fb0` to the fixed
target `0xfffffff00a7c79e4`. The 24B119 target saves the supplied `bootMode`,
calls a fixed helper at `0xfffffff00a7c8c78`, and stores the value to a fixed
kernel state location at `0xfffffff00ae40654`; no visible range check appears
in that target before the store. This is a policy/state-mutation lead if the
userclient becomes reachable. It is not a caller-controlled indirect call and
it is not a CoreTrust memory-corruption primitive.

### 4. Sel 17 — AMFIUpdateDeviceState, zero entitlement check [O]

Handler at `0xfffffff008ed0218`:

```asm
bl  0xfffffff008ed775c  ; AMFIUpdateDeviceState()
mov w0, #0
retab
```

No entitlement, privilege, or shape check of any kind before the call.

`AMFIUpdateDeviceState` at `0xfffffff008ed775c`:

```asm
adrp x0, 0xfffffff00763d000
add  x0, x0, #0x49c   ; "AMFI: AMFIUpdateDeviceState\n"
bl   stub(0x8ef9d98)   ; log via os_log
bl   stub(0x8efaba8)   ; external call 1 (target TBD)
bl   stub(0x8efa518)   ; external call 2 (target TBD)
cbz  w0, done
ldr  w8, [DATA+0xabc]  ; global developer-mode state flag
cmp  w8, #2
b.ne done
; ... developer mode state notification path ...
bl   0x8edb4b0         ; internal: developer mode state setter
```

This function notifies external subsystems about developer mode state changes. It reads a global flag at `[0xfffffff007e7fabc]` and conditionally informs the AMFI daemon of a state transition. Calling this from an unsandboxed-but-unprivileged context (if the userclients is reachable) could force a spurious developer-mode notification.

### 5. Comparison to 27.2.1 kexts_b119 — NOT patched [O]

**Binary**: `kexts_b119/com.apple.driver.AppleMobileFileIntegrity`, SHA-256 `49c1175246d54c65fe6ce1ded85e7561f399c1e7a719d6d5beb7b4f26fd1da7d`

The 27.2.1 dispatch table is at `0xfffffff007e8be10` (stride 24, confirmed from `externalMethod` at `0xfffffff008f079c8` with identical `cmp w1, #0x11; mov w8, #0x18` pattern). Full table slot mapping matches kexts_a446 exactly (NULL: 0,1,3,8,10,13; non-null: 2,4,5,6,7,9,11,12,14,15,16,17).

Sel 16 handler at `0xfffffff008f08424` [O]:

```asm
bti c / pacibsp
ldr x8, [x2, #0x20]        ; structureInput ptr
cbz x8, error
ldr w9, [x2, #0x28]        ; structureInputSize
cbz w9, error
ldr w0, [x8]               ; u32 bootMode
bl  0xfffffff008f0f96c     ; AMFICompleteSecurityBootMode(bootMode)
mov w0, #0
b   exit
```

Sel 17 handler at `0xfffffff008f08478` [O]:

```asm
bti c / pacibsp
bl  0xfffffff008f0f9bc     ; AMFIUpdateDeviceState()
mov w0, #0
retab
```

Callee identity confirmed via log strings: `0xfffffff008f0f96c` loads `0xfffffff007644929` = `"AMFICompleteSecurityBootMode | bootMode:"` [O]; `0xfffffff008f0f9bc` loads `0xfffffff00764495c` = `"AMFIUpdateDeviceState\n"` [O]. The 27.2.1 callees are structurally byte-equivalent to the 27.0.1 versions — same log-then-tail-call pattern, no new entitlement check inserted at any level.

**Conclusion: sel 16 and sel 17 have zero entitlement checks in both iOS 27.0.1 (24A446) and iOS 27.2.1 (24B156). Apple did not patch these selectors across the SPTM race fix window.** [O, kexts_a446 + kexts_b119]

### 6. Sandbox reachability prerequisite [O — verified on MiPhone]

The unprotected sel 16 and sel 17 findings are contingent on the AMFI IOUserClient being openable from a sandboxed process. `initWithTask` stores a root-privilege flag but does not reject non-root callers (consistent with the 27.2.1 audit). The service provider is `IOResources`/`IOBSD`; a sandbox profile `allow iokit-open (iokit-user-client-class "AppleMobileFileIntegrityUserClient")` or equivalent entitlement is required. On MiPhone running 24A446, the uid-501 probe received `0xe00002e2` (`kIOReturnNotPrivileged`) for the AMFI service for types 0 through 7, and no `AppleMobileFileIntegrityUserClient` instance was present. Without sandbox reachability, sel 16/17's missing check is a static policy defect, not an exploitable path in the tested configuration.

### Branch verdict — both 24A446 and 24B156

**Sel 16 and sel 17 lack any entitlement, privilege, or shape check in both iOS 27.0.1 (kexts_a446) and iOS 27.2.1 (kexts_b119) [O].** The unprotected selectors were not addressed in the SPTM patch window.

The practical impact is gated entirely on sandbox reachability. The `initWithTask` path stores a root-privilege flag but does not reject non-root callers (consistent across both builds). The service is `IOResources`-registered; opening it from a sandboxed app without an explicit allow rule is blocked by the default IOKit sandbox policy in modern iOS. The 24A446 app-container test was performed and was denied before any selector call.

**Next steps**:
1. Keep the denied 24A446 userclient result as the reachability boundary. If a future authorized test environment supplies the required IOKit allow rule, re-run the selector-16/17 checks and compare the resulting state transition.
2. Trace the fixed main-kernel helper reached by sel 16 and identify the
exact consumers of the state word at `0xfffffff00ae40654`; determine whether
the value has a range check in the fixed helper at
`0xfffffff00a7c8c78`. Do not treat the authenticated import stub as a
callback-table dispatch.
3. Inspect the `AMFIUpdateDeviceState` developer-mode flag path in detail — if the global state at `[0xfffffff007e7fabc]` can be forced to `2`, the subsequent developer-mode notification call (`0xfffffff008edb4b0`) would be triggered without the hardware physical switch.

## Live reachability follow-up — 2026-11-20

The authorized MiPhone session used the existing `SPBYHelper` uid-501 helper and
the read-only `ioscensus`, `reg`, `probe`, `daemons reach`, and empty-dictionary
`xpcsend` paths. No source or binary was installed for this check.

### AMFI userclient

`ioscensus 60` scanned 1,081 IOService instances and found 49 openable
class/type pairs. `AppleMobileFileIntegrityUserClient` was not among the
openable classes. A direct class probe reported no matching instance for that
class. A probe of the `AppleMobileFileIntegrity` service found the service but
`IOServiceOpen` returned `0xe00002e2` (`kIOReturnNotPrivileged`) for every
tested type from 0 through 31. The extended type range did not expose a hidden
open path.

This closes the sandbox reachability prerequisite for the AMFI selector-17 lead
on the tested MiPhone build. The selector remains an ungated state-notification
handler in the binary, but the uid-501 app cannot open the relevant userclient
through the tested IOKit path. No selector 17 call was made.

### XPC service lookup

Empty-dictionary connection attempts from the uid-501 helper returned
`XPCErrorDescription = Connection invalid` for each of:

- `com.apple.misagent`
- `com.apple.amfi.xpc`
- `com.apple.amfi.nsxpc`

The root-daemon reachability inventory listed `com.apple.MobileFileIntegrity`
(`amfid`) as reachable by name, but an empty-dictionary send to that service
was not used as a parser or disclosure test; the existing report already
classifies direct amfid XPC as gated.

### Updated live verdict

The CoreTrust and AMFI findings remain unconfirmed. The AMFI selector-17 issue
is a static authorization defect with no demonstrated sandbox reachability on
the tested device. The `misagent` migration and AMFI read-only XPC leads also
remain unconfirmed because the candidate services rejected the sandbox
connection before any method-specific request could be sent. No CoreTrust
memory-corruption or kernel read/write primitive was found.

## Final callback and device-boundary closure — 2026-11-20

The remaining CoreTrust indirect-call sites were enumerated in the 24B156
CoreTrust image. The image contains 12 authenticated indirect-call sites.
The parser callback at `0xfffffff0095228ec` is supplied as `param_3`, but all
four analyzed callers pass the fixed in-kext callback
`FUN_fffffff009523a7c`. Evidence: `ev_fcf87398d9f3658977158e4522dc4da4a2517a06670711ad05bd3fc1a881b6c2`,
`ev_004fbd814bcf4473637a80c3f9f477f20bc5bc70a7b940ab6e963762fe9ceb16`,
`ev_378481c49da186a019449a9c86ff0bb0478185f308b7ab03a4fb56156d3628a3`,
and `ev_40c6969d1b86459251be0596d8421980ce2a987f1d508a964a446011289f7e39`.

The higher-level wrapper `FUN_fffffff009526fd4` accepts a callback parameter,
but its four analyzed callers pass fixed internal functions:
`FUN_fffffff009522f2c`, `FUN_fffffff009523210`,
`FUN_fffffff0095276e0`, and `FUN_fffffff009527ccc`. Evidence:
`ev_471cd5ea9ab63e88a32ac34df5948570c9b73fb667e06950f17bf72911aacb04`,
`ev_b8f4906b45be904b05ef55a93430812010d33f2eec6eefed8c3526946f04bb7c`,
`ev_935226cbef3f5af02ffab1d80c0f1d612c28a5ed1d140b7afb690e583d2ae5ce`,
and `ev_c0faf1f6788495d85282a8b998061e41395dd54e4eca49d08e066b5bcf830015`.
The other indirect calls select among fixed CoreTrust functions after shape
checks. The two tiny wrappers at `0xfffffff00952c150` and
`0xfffffff00952c164` load external slots at `0xfffffff00af7ad28` and
`0xfffffff00af7ad30`. The 24B119 kernelcache data words resolve to the fixed
CoreTrust targets `0xfffffff009526508` and `0xfffffff009526548`. The first
target performs initialization through fixed authenticated imports whose
resolved kernel targets are `0xfffffff00a1e3f48`,
`0xfffffff00a1edc40`, `0xfffffff00a1edc50`, `0xfffffff00a1edc7c`,
`0xfffffff00a951540`, `0xfffffff00a3b82b4`, `0xfffffff00aac9b10`, and
`0xfffffff00aac9d70`; it writes only to fixed CoreTrust state. The second
target returns zero. No attacker-controlled target or writer was found. The
wrappers have no direct `bl` callers in the CoreTrust image or in the
all-fileset 24B119 text scan.

The live-device build was corrected. `devicectl` reports MiPhone as iOS 27.0.1,
build 24A446. On that build, the uid-501 helper ran the full probe matrix
against `AppleMobileFileIntegrity`: types 0 through 7 all returned
`0xe00002e2` (`kIOReturnNotPrivileged`), the external-method sweep did not
open a connection, and the userclient-class probe found no instance. The same
result held for `AppleMobileFileIntegrityUserClient` directly. This rules out
the tested sandbox IOKit path to selector 17 even though the 24A446 handler
lacks a visible entitlement check in the static image.

Apple's security-release index lists iOS 27.0.1 as having no published CVE
entries. This does not prove the absence of an undisclosed issue, but it also
does not supply an independent current-build CoreTrust lead. Historical
CoreTrust certificate-validation issues remain distinct older-build findings;
they were not reproduced in the 24A446/24B156 parser or reachability paths.

**Final status:** no confirmed CoreTrust OOB, UAF, controllable indirect call,
signature-bypass primitive, or kernel read/write primitive. The 24B119
callback-slot values are fixed CoreTrust addresses, and no user-reachable path
to those slots or their wrappers was identified. The complete 24A446 kernelcache
is also available at `/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed`
with SHA-256
`786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`.
The full A-side fixup audit therefore resolves the same fixed-slot ownership
pattern as 24B119 and 24C5037i.

The two CoreTrust functions that the 24A446-to-24B156 diff marks as changed
were also rechecked. `FUN_fffffff009528a9c` clamps the returned length to
`0xf` before storing `length + 1`. `FUN_fffffff00952ae0c` bounds each
`0x130`-byte linked record, rejects pointer arithmetic failures, rejects a
candidate already present in the output list, and caps the traversed chain at
16 records. Evidence:
`ev_e409dbb512ec2b17af58f5d809dbc7912391d943596a68f1cff8a580fca155a4`
and `ev_26cedecf892ea6e6a6d79160ba5db753ee91824e1c828846e363c2840dbeac28`.
These are defensive changes or layout-aligned checks, not a newly exposed
CoreTrust memory-corruption path.

## Scope correction and current-branch comparison — 2026-11-20

The active device target is iOS 27.0.1 / build 24A446. The extracted
24A446 CoreTrust image is
`.analysis/27.2.1_24B156/kexts_a446/com.apple.kext.CoreTrust`, SHA-256
`5cb0fd8ef386702ff29934073f2a0c15a638acd58988c2908f4c46bb128f527d`.
A fresh REA overview reports 239 procedures and 6 defined strings. The
24A446 image has the same ten non-stub authenticated indirect-call sites as
the reviewed 24B156 image, plus two local wrapper `braa` sites that load
external authenticated slots. The other sequential `braa` instructions are
the 34-entry `__auth_stubs` import-stub region, not CoreTrust parser control
flow.

An earlier checkout snapshot did not expose the 27.3 beta bytes. The current
shared resources do contain the full decompressed 24C5037i kernelcache and the
27.3 beta IPSW. The kernelcache is
`/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed`,
SHA-256
`da21c56d0a2c38fc3615be26c71e17d44134f004938aa2430ca3512402818d0f`.
The earlier metadata-only statement is superseded by the direct comparison
below. The 24B119 kernelcache still contains the CoreTrust fileset member at
VM address `0xfffffff007777f30` and file offset `7814960`; the whole-kernel
REA import timed out, so that mapping remains a container fact rather than
caller-graph evidence.

The active comparison set is therefore 24A446, 24B119, and the actual 24C5037i
kernelcache. No new 27.0.1 CoreTrust vulnerability or primitive was
established by the metadata correction alone.

## Whole-fileset caller and dispatch audit — 2026-11-20

The available 24B119 kernelcache was disassembled with `ipsw` across all
fileset `__TEXT_EXEC.__text` entries. A direct-branch scan found zero `b` or
`bl` targets from outside the CoreTrust range
`0xfffffff009521630`–`0xfffffff00952c724` into that range. This rules out a
direct external branch edge in the inspected kernelcache. It does not rule
out an authenticated function-pointer edge.

The CoreTrust fileset's authenticated import region is a 34-entry
`__auth_got` table. Its inspected entries resolve to kernel addresses outside
CoreTrust. The two `__auth_ptr` entries both contain
`0xfffffff00952c188`, which is the local stack-page touch helper, not a
callback slot. The `__got` entry at `0xfffffff007f77c68` is the stack-canary
reference used by the local guard checks.

The remaining non-stub indirect calls were traced to their target sources:

- The parser call at `0xfffffff009522c28` loads its target from the callback
  parameter. Every direct caller examined first authenticates the fixed
  in-kext address `0xfffffff009523a7c` with `pacia`; no external callback
  source was found.
- The calls at `0xfffffff009523280`, `0xfffffff0095238d8`, and
  `0xfffffff0095247e4` use method pointers from records returned by
  `FUN_fffffff0095259fc`. That function scans a fixed table in CoreTrust's
  read-only data and returns a table record after matching fixed tuples. The
  inspected table contains CoreTrust addresses, not caller-supplied targets.
- The calls at `0xfffffff00952a044`, `0xfffffff00952a918`, and
  `0xfffffff009529c0c` select authenticated callbacks from fixed in-kext
  addresses or fixed dispatch branches before the call. Their target values
  are not derived from the parsed byte ranges.

The 24B119 AMFI fileset was scanned for direct branches into the CoreTrust
range and produced zero hits. That direct-branch result does not include
authenticated GOT imports. The corrected fixup audit below finds nine fixed
AMFI imports into CoreTrust and traces their direct stub callers; it still
finds no user-controlled callback path.

## Fixed AMFI state-write trace — 2026-11-20

The selector-16 lead was rechecked after resolving its apparent tail call.
On 24A446, `0xfffffff008efa288` is an authenticated import stub whose GOT
slot `0xfffffff007e84b70` resolves to the fixed main-kernel address
`0xfffffff00adb9b9c`. On 24B119, the corresponding stub
`0xfffffff008f3254c` uses GOT slot `0xfffffff007e91fb0` and resolves to
`0xfffffff00a7c79e4`. The value is therefore an argument to a fixed helper,
not an index into a caller-controlled callback table.

The 24B119 helper saves the supplied `bootMode` in `w19`, constructs a fixed
local record, calls `0xfffffff00a7c8c78`, and stores `w19` to the fixed
address `0xfffffff00ae40654`. The helper at `0xfffffff00a7c8c78` consumes
the local record through fixed queue and record operations. The inspected
path contains no user-controlled pointer dereference or indirect branch. A
whole-kernel exact-offset scan found this helper's store as the only exact
store to `[x8, #0x654]` paired with `adrp x8, 0xfffffff00ae40000`; the other
`#0x654` references are object-field accesses with different base values.

Selector 17 has the same shape. Its 24A446 authenticated imports resolve to
fixed main-kernel addresses `0xfffffff00adb9b54` and
`0xfffffff00adb9a44`. The 24B119 imports resolve to
`0xfffffff00ae046fc` and `0xfffffff00ae045ec`. The selector-17 body then
tests a fixed global flag and conditionally performs a fixed developer-mode
notification. No CoreTrust address, parsed byte-range target, or user-
controlled callback edge appears in either selector.

The live MiPhone probe still returns `0xe00002e2` (`kIOReturnNotPrivileged`)
for every tested AMFI service type from 0 through 31 and finds no
`AppleMobileFileIntegrityUserClient` instance. Therefore the fixed state-write
behavior is a static policy lead, not a confirmed user-reachable vulnerability
or a CoreTrust primitive. The CoreTrust result remains negative: no
independently reachable parser input, writer for a fixed dispatch record, or
CoreTrust memory-corruption path was demonstrated on iOS 27.0.1 / 24A446.

## 24A446 authenticated-call recheck — 2026-11-20

The standalone 24A446 CoreTrust image was rechecked at every authenticated
indirect branch in `__TEXT_EXEC.__text`. The image has ten non-stub
`blraa`/`braa` sites in parser and record-processing code, plus two local
wrapper imports at `0xfffffff0094f1e28` and `0xfffffff0094f1e4c`.

The callback at `0xfffffff0094e8908` is loaded from the caller's stack, but
the four direct callers examined pass an in-kext callback. The call sites at
`0xfffffff0094e8f60` and `0xfffffff0094ea4c4` load a method from the record
returned by `0xfffffff0094eb6dc`. That lookup scans fixed CoreTrust tables at
`0xfffffff007f69ae0` and `0xfffffff007f699a0`, matches caller data against
fixed entries, and returns a table address. It does not copy a caller-supplied
function pointer into the returned record.

The method call at `0xfffffff0094e95b8` authenticates the function pointer at
object offset `0x38` with a modifier derived from the same object address.
The object comes from the preceding authenticated fixed-table method. Before
the call, the code checks the object ranges, record ranges, and arithmetic
results. This is a PAC-protected object dispatch, not an unchecked indirect
call target.

The stack-growth calls at `0xfffffff0094e94e0`, `0xfffffff0094ebd48`, and
`0xfffffff0094ebf9c` load authenticated imports from fixed GOT slots. Their
inputs pass overflow, alignment, and maximum-size checks before the stack
pointer changes. The calls at `0xfffffff0094ef8e8`, `0xfffffff0094efd20`, and
`0xfffffff0094f05f4` select among fixed in-kext functions at
`0xfffffff0094eb978`, `0xfffffff0094ebb84`, and
`0xfffffff0094ebe78`, authenticate the selected address with the constant
`0xb240`, and call it only after null and record-shape checks.

The two wrapper imports load slots at `0xfffffff00af36168` and
`0xfffffff00af36170`, authenticate with the fixed modifier `0xe4fe`, and
return zero when the slot is empty. The available 24B119 kernelcache resolves
the corresponding current-branch slots to fixed CoreTrust targets; no
attacker-controlled writer or external direct branch into these wrappers was
found. The complete 24A446, 24B119, and 24C5037i kernelcaches all resolve the
same fixed-slot ownership pattern.

This closes the remaining authenticated-call leads as static non-findings.
The device-side reachability result is unchanged: on MiPhone's iOS 27.0.1 /
24A446 build, every tested `AppleMobileFileIntegrity` service type from 0
through 31 returned `0xe00002e2`, and the candidate AMFI/misagent XPC services
rejected the sandbox connection before method dispatch. No device-side
CoreTrust memory corruption, signature bypass, kernel read/write primitive, or
new reachable callback path was demonstrated.

## Live amfid parser campaign — 2026-11-20

The installed uid-501 helper exercised the real root `amfid` code-signature
path on iOS 27.0.1 / 24A446. The targeted malformed-SuperBlob set covered the
control, empty, count, count2, bad-offset, bad-length, slots, truncation,
type-count, and no-identifier variants. Each reached the ordinary invalid
signature result (`errno=85`); none loaded as a library or produced an unusual
loader result.

A further bounded run executed 10,000 distinct mutations with seed
`0x24a446`. The helper reported `loaded/unusual surfaced: 0`. `amfid` remained
present after the campaign, the device stayed connected and booted on build
24A446, and the helper process was not left running. This is live parser-path
coverage, not proof that every CoreTrust branch was reached and not evidence
of a vulnerability. It adds no confirmed CoreTrust finding, signature bypass,
daemon crash, kernel read/write primitive, or credential transition.

## Corrected AMFI-to-CoreTrust external-call audit — 2026-11-20

The earlier statement that the AMFI fileset had no CoreTrust target was too
strong. That statement came from a direct-branch scan and did not account for
authenticated GOT imports. A base-correct recheck of the declared arm64e
chained-fixup metadata was run against the 24B119 kernelcache using the
verified kernel-cache base `0xfffffff007004000`. The walk covered 520,407
declared fixup entries and found nine AMFI `__auth_got` slots that resolve into
the CoreTrust range:

```
slot                  resolved CoreTrust target
0xfffffff007e91cb0    0xfffffff00952736c
0xfffffff007e91cb8    0xfffffff009527738
0xfffffff007e91cc0    0xfffffff00952775c
0xfffffff007e91cc8    0xfffffff009526ce4
0xfffffff007e91cd0    0xfffffff009527388
0xfffffff007e91cd8    0xfffffff0095274f4
0xfffffff007e91ce0    0xfffffff009526bd4
0xfffffff007e91ce8    0xfffffff009527a2c
0xfffffff007e91cf0    0xfffffff009524eb4
```

The imports are reached through the fixed AMFI authenticated stubs at
`0xfffffff008f31f4c` through `0xfffffff008f31fcc`. The direct AMFI caller
sites are:

```
CoreTrust target       AMFI call site       AMFI function start
0xfffffff00952736c     0xfffffff008f22660  0xfffffff008f22534
0xfffffff009527738     0xfffffff008f227c8  0xfffffff008f226fc
0xfffffff00952775c     0xfffffff008f224c8  0xfffffff008f22478
0xfffffff009526ce4     0xfffffff008f22654  0xfffffff008f22534
0xfffffff009527388     0xfffffff008f227f4  0xfffffff008f226fc
0xfffffff0095274f4     0xfffffff008f22818  0xfffffff008f226fc
0xfffffff009526bd4     0xfffffff008f14028  0xfffffff008f13fc0
0xfffffff009527a2c     0xfffffff008f1ad80  0xfffffff008f1ad48
0xfffffff009524eb4     0xfffffff008f228d0  0xfffffff008f22858
```

This corrects the reachability wording: there are real kernel-internal
AMFI-to-CoreTrust calls, but they are authenticated imports rather than direct
branches into the CoreTrust image. The traced callers still do not yield a
confirmed vulnerability. `0x8f22534` rejects null and wrapping pointer/length
pairs and caps its auxiliary pair count at four before calling
`0x9526ce4`; `0x8f226fc` checks the flag, null, and overflow invariants before
its three parser/object calls; `0x8f22858` checks the input span and validates
the returned length relation; and `0x8f14524` bounds the 32-bit allocation
before the wrapper at `0x9526bd4`. The CoreTrust target at `0x952775c` writes
only to the local output slots supplied by `0x8f22478` in the traced path.

The large AMFI parent at `0x8f16938` constructs local descriptor records and
passes them to these checked callers, but it has no direct caller or AMFI
fixup reference in the inspected image. Its external entry path remains
unresolved. That is a reachability gap, not evidence of attacker control.
No unchecked callback, out-of-bounds write, use-after-free, signature bypass,
kernel read/write sink, or device-confirmed failure was found in this corrected
call graph.

The whole 24B119 kernelcache was then scanned for both direct `b`/`bl` edges
and decoded chained-fixup pointer references to `0xfffffff008f16938`. The scan
covered 821,234 branch instructions across 3,010 fileset sections and found
zero direct callers and zero decoded pointer references. The parent is
therefore not established as an externally entered AMFI function in this
artifact. Its local descriptor construction remains useful for checking the
callee invariants, but it does not currently provide an attacker-controlled
entry path.

### Focused length-boundary check

The suspicious parent transformation at `0xfffffff008f17424` loads a
big-endian 32-bit length, applies `rev`, and subtracts eight before calling
`0xfffffff008f22534`. A focused boundary model covered semantic lengths
`0`, `1`, `7`, `8`, `9`, `0x100`, and `0xffffffff`. Values below eight become
wrapped 64-bit lengths. The caller's `cmn`/`b.lo` check rejects those values
because the pointer-plus-length addition carries. Length eight becomes zero;
larger tested values produce non-wrapping spans. The subsequent auxiliary
record count is capped at four, and each of the four 16-byte records checks
for null pointers and pointer-plus-length carry before the record is copied to
the local stack. This closes the only concrete arithmetic-boundary lead in
the otherwise unreachable parent; it does not establish an OOB read or write.

## 27.3 beta CoreTrust re-audit — 2026-11-20

The actual 24C5037i kernelcache was audited with the same fixup and caller
checks used for 24B119. Its kernel-cache base is
`0xfffffff007004000`, and its chained-fixup walk contains 519,464 declared
entries. CoreTrust is at
`0xfffffff0095e7bf0`–`0xfffffff0095f8cc4`; its `__text` size is `0xaed4`,
the same as 24B119. The AMFI `__auth_got` table again has nine slots that
resolve into CoreTrust:

```
0xfffffff007eb4650 -> 0xfffffff0095ed92c
0xfffffff007eb4658 -> 0xfffffff0095edcf8
0xfffffff007eb4660 -> 0xfffffff0095edd1c
0xfffffff007eb4668 -> 0xfffffff0095ed2a4
0xfffffff007eb4670 -> 0xfffffff0095ed948
0xfffffff007eb4678 -> 0xfffffff0095edab4
0xfffffff007eb4680 -> 0xfffffff0095ed194
0xfffffff007eb4688 -> 0xfffffff0095edfec
0xfffffff007eb4690 -> 0xfffffff0095eb474
```

The nine imports are called through the 16-byte AMFI authenticated stubs at
`0xfffffff008ff5ff8` through `0xfffffff008ff6078`. Their direct call sites
are `0xfffffff008fe670c`, `0xfffffff008fe6874`,
`0xfffffff008fe6574`, `0xfffffff008fe6700`,
`0xfffffff008fd80a8`, `0xfffffff008fe68a0`,
`0xfffffff008fe68c4`, `0xfffffff008fdee28`, and
`0xfffffff008fe697c`. A source-section-only branch scan found zero external
direct branches into the CoreTrust `__text` range. The authenticated imports
are the real AMFI-to-CoreTrust edges in this build.

The 24B119-to-24C5037i CoreTrust function comparison found 138 `bti c`
functions in each image. Every paired function retained the same mnemonic
sequence. The byte differences are predominantly address materialization and
relinked data references. The only non-address-materialization changes in
CoreTrust `__text` are the two stores in the 16-instruction initializer at
24B119 `0xfffffff009526508` / 24C5037i `0xfffffff0095ecac8`:

```
24B119       str x0, [x8, #0x148]     24C5037i       str x0, [x8, #0x9d8]
24B119       str x0, [x8, #0x150]     24C5037i       str x0, [x8, #0x9e0]
```

The surrounding instructions are the same two helper calls and the same
registration sequence. These are global-object field relocations, not a new
parser branch or a new memory-safety operation. The CoreTrust `__data` and
authenticated pointer differences likewise follow the relinked global layout.

The nine AMFI caller functions were compared by slot. All nine retain the
same control-flow and pointer-check structure. The byte-level differences are
global object, string, and data offsets in slots 0, 1, 3, 4, 5, 6, and 7;
slots 2 and 8 have no remaining semantic operand difference after branch and
address normalization. In particular, the caller beginning at 24B119
`0xfffffff008f1ad48` and 24C5037i `0xfffffff008fdedf0` retains the same
pointer checks, authenticated dispatch, linked-record traversal, and list
update sequence; its global object offsets move from `0x7f8`/`0x7e8` to
`0xa08`/`0x9f8` as part of the same layout change. The
24B119-to-24C5037i guard-delta scan found zero functions with newly added
unsigned bounds guards or other candidate guard signals.

For context, the older 24A446-to-24C5037i comparison identifies the already
known bounded-record fix in the CoreTrust function at 24C5037i
`0xfffffff0095f13cc`: it initializes a record-list counter, increments it,
and rejects a traversal after 16 records with `cmp w28, #0x10; b.ne`.
The same 16-record cap is already present in 24B119 at
`0xfffffff00952ae0c`. Therefore this is not a beta-only regression or a new
lead; it is a defensive change carried forward from 24B119.

This re-audit removes the stale “no 27.3 bytes” limitation and closes the
27.3 beta comparison lead. It found no beta-only unchecked callback, changed
length arithmetic, new out-of-bounds write, use-after-free, signature bypass,
or kernel read/write primitive. Device-side validation remains unavailable
until MiPhone is visible to `devicectl`; no device result is being inferred
from this static comparison.

## CoreTrust two-function patch closure — 2026-11-20

The complete three-build comparison was extended to the actual 24A446,
24B119, and 24C5037i decompressed kernelcaches. CoreTrust has 138 function
bodies in this comparison. The only A-to-B body changes are:

| A-side function | B/C-side function | Change | Security interpretation |
| --- | --- | --- | --- |
| `0xfffffff0094ee77c` | `0xfffffff009528a9c` / `0xfffffff0095ef05c` | A stores parsed `length + 1`; B/C clamp the parsed length to `0xf` before the increment | bounded-length hardening; no direct copy uses the field without a later record/index check |
| `0xfffffff0094f0ae8` | `0xfffffff00952ae0c` / `0xfffffff0095f13cc` | B/C reject the chain after 16 records | bounded-record/list hardening; the A-side path still has per-record pointer and `0x130`-byte span checks |

The first change is not an unchecked write by itself. Its output field is at
record offset `0xc8`. The only identified CoreTrust consumer compares that
field against the current record index and returns an error when the index is
outside the declared count. It does not use the parsed value as a raw copy
length.

The second change does not produce the suspected duplicate-node cycle. Before
inserting a matched node, the A-side routine walks the output list and returns
`0x80008001` when the candidate is already present. The principal local caller
builds its source records through `0xfffffff0094f0874` with a count of four,
then passes the resulting chain to the changed routine. A separate short
wrapper at `0xfffffff0094f0e3c` reaches the same routine from a CoreTrust list
lookup, but the current static evidence does not establish that an untrusted
caller can supply a chain longer than the new 16-record ceiling.

The result is a real version delta and a worthwhile historical denial-of-service
lead in 24A446, not a confirmed memory-corruption vulnerability. No OOB read or
write, UAF, controllable indirect call, signature bypass, or kernel read/write
primitive was established in the static review. At the time of this static
closure, no new device-side result was being inferred; the live recheck below
records the later MiPhone result.

## Live CoreTrust/AMFI recheck — 2026-11-20

MiPhone became available and paired during this continuation. The existing
`SPBY Helper` (`com.sptm-lab.SPBYHelper2`) was launched without reinstalling
it. The control input reached the real `amfid` path and returned the ordinary
invalid-signature result `errno=85`.

A fresh deterministic batch of 3,000 SuperBlob mutations with seed `0x54321`
returned:

```text
amfid fuzz: 3000 mutation(s), seed 0x54321
  loaded/unusual surfaced: 0
```

A second control request after the batch again returned `errno=85`. No daemon
crash, hang, abnormal loader result, signature acceptance, UID change, or
kernel read/write observation surfaced. This is additional live parser-path
coverage on the current iOS 27.0.1 / 24A446 device; it does not prove that the
specific 16-record CoreTrust path was reached, and it does not turn the static
24A446 hardening lead into a confirmed vulnerability.
