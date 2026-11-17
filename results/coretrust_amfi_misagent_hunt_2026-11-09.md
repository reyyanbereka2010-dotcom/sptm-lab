# CoreTrust / AMFI / misagent static hunt — 2026-11-09

## Executive result

No confirmed memory-corruption vulnerability, CoreTrust bypass, or kernel read/write primitive was found in the iPhone14,6 iOS 27.2.1 (24B156) artifacts reviewed.

The strongest leads are authorization/reachability candidates in privileged IPC, not demonstrated exploits:

1. `misagent` exposes `Migrate` without a visible entitlement check in the immediate handler. It can update migration state and invoke the migration routine. This becomes a security issue only if an unentitled sandbox client can look up `com.apple.misagent` and reach the generic dispatcher.
2. `amfid` has read-only `getSEPStateWithReply:` and `getStagedProfileWithReply:` methods with no visible entitlement check. These are possible information-disclosure candidates, pending connection-policy verification.
3. Several XPC data/array inputs are passed to Foundation/MIS parsers without a local maximum-size check. Static evidence supports resource-exhaustion/DoS testing only; it does not support an OOB or code-execution claim.

## Patch-versus-feature verdict

- `com.apple.kext.CoreTrust`: benign rebuild/layout delta, high confidence. The 24A446→24B156 code comparison normalized identically across 139 function bodies; the reported size change is data/layout movement rather than a new security fix or regression.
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

## Next inspection targets

1. Verify sandbox reachability of `com.apple.misagent`, `com.apple.amfi.xpc`, and `com.apple.amfi.nsxpc` with a read-only lookup/error probe on the authorized test device.
2. Trace `MISAgentClient` methods reached by `Migrate`, `addMonotonicTimeOffset:cdHash:error:`, and `addRTCResetCountOffset:cdHash:error:` in `libmis`.
3. Extract and decompile the new `MIAppReplacementOperation` and `MIClientConnection` methods, especially `_ValidateMIAllowedSPIEntitlement`, `prepareReplacementOfApp:byApp:extensionBundleIDs:`, and state-file serialization/deserialization.
4. Confirm the actual launchd/sandbox policy for the AMFI Mach and NSXPC services before treating the read-only methods as disclosures.
5. Keep CoreTrust work focused on external callers/userclients and parser-to-object lifetime transitions; the current parser-only evidence is defensive, not exploit evidence.
