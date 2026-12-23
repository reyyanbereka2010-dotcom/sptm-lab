<!--
[INPUT]: target = iPhone 16e (iPhone17,5, t8140) iOS 27.0.1 (24A446); comparison
         images 24B156 (27.2.1) and 24C5058a (27.3 beta) in lab/kc/. Sources read:
         STATUS.md (2026-12-17); root16e/leads.md (rows 1-33, esp. 13, 15, 24,
         32, 33); results/coretrust_full_enum_24A446_24B156_2026-12-11.md;
         results/coretrust_trustcache_secure_exclaves_t8140_audit_2026-12-16.md;
         results/coretrust_amfi_misagent_hunt_2026-11-09.md (all sections
         2026-11-09 to 2026-11-20); results/coretrust_27.3b_check_24A446_vs_24C5058a.txt;
         results/coretrust_27.3b_check_24B156_vs_24C5058a.txt;
         results/springboard_control_gate_recheck_24A446_2026-12-17.txt;
         results/springboard_injection_2026-12-09.md;
         root16e/findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md;
         results/patchdiff_landscape_24A446_24B156_2026-12-11.md;
         results/app_surface_16e_2026-12-09/daemons.txt. No device command was run.
[OUTPUT]: (1) the exact check a permasign bypass would have to clear on 24A446;
          (2) whether any 24A446 bug is live and reachable from an unentitled
          uid-501 app, and whether it reaches the signing decision; (3) the
          single missing primitive and the concrete next experiments
          (binaries/daemons/symbols). Newer-build CoreTrust/AMFI/installd
          deltas were searched for an exploitable fix signal.
[POS]:    Dated feasibility report for the permasign question (TrollStore-class
          permanent signing on 24A446). It consumes existing receipts and adds
          no new runtime result and no primitive claim; it does not modify
          STATUS.md, root16e/leads.md, or any other file.
-->

# sptm-lab permasign feasibility on iPhone 16e / 24A446 — 2026-12-20

Target: iPhone 16e `iPhone17,5`, t8140 (A18), iOS 27.0.1 build **24A446**.
Comparison images: 24B156 (27.2.1), 24C5058a (27.3 beta), 24C5037i.
All facts are static properties of the named repo artifacts unless marked as a
device receipt. Labels: `[O]` observed in the cited artifact, `[I]` inferred
from observed code/data, `[U]` unverified or blocked.

---

## 0. Verdict up front

`[O]` **The repository contains no permasign path and no artifact that has ever
been evaluated against the permasign question.** A search of `results/coretrust*.md`
for `signer`, `multi-signer`, `TrollStore`, `permasign`, `permanent` returns zero
hits: every CoreTrust/AMFI receipt is memory-safety-, guard-delta-, or
reachability-shaped. The CMS/provisioning-profile *semantics* of the signature
check have never been read.

`[O]` **24A446 CoreTrust is the current code, not a pre-fix build.** It differs
from 24B156 in exactly three functions (fn[55], fn[92], fn[115]) — a move of
one `cmp` immediate, a `min(len,0xf)` clamp, and a 16-record walk cap — and is
identical modulo relocation to 24C5058a (0 changed functions). `[O]` AMFI
24A446→24B156 has one changed function with three added null tests and one new
DER-entitlement extraction in the "no entitlement check" routine. None of these
is a signature-acceptance change.

`[O]` **Every signing-side context is closed from uid 501 on 24A446**: AMFI
user client open = `0xe00002e2` for service types 0..31; `amfid` reachable by
name but every crafted CMS mutation returns `errno=85` with amfid's PID
unchanged; `com.apple.misagent`, `com.apple.amfi.xpc`, `com.apple.amfi.nsxpc`
XPC connections return `Connection invalid`; `task_for_pid` = `kr=0x5`;
`posix_spawn` = EPERM; `setuid(0)` = EPERM; no kernel read/write backend.

`[I]` **The lab cannot build a permasign path from the current evidence.** The
single missing primitive is a **uid-501-reachable kernel write** (an arbitrary
or controlled write, or a heap corruption that survives to one). With it the
signing decision is patchable in memory; without it the only other route is a
pure CoreTrust logic bypass, which the newer-build diffs do not exhibit and the
repo has not yet looked for.

---

## 1. What a permasign needs, and which exact check could be bypassed

A permanently signed app (no 7-day expiry, no 3-app limit) has to clear three
gates in order. Only the first two are signature *checks*; the third is a
profile fact.

| gate | where | what it enforces | state on 24A446 |
|---|---|---|---|
| G1 signature acceptance | AMFI `vnode_check_signature` → in-kernel CoreTrust CT evaluation (`AMFI: '%s' does not pass CT evaluation`, `... Unrecoverable CT signature issue`, `... has no CMS blob?` / `is adhoc signed.`, `... V2/V1 hash agility validation failed`) — strings in `root16e/findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md` §8 | the CMS/PKCS#7 signature verifies against Apple's code-signing root (or the cdhash is in the kernel trust cache); the entitlements are authorised by the signature/profile | no acceptance bug demonstrated; in-kernel parser is the surface, not amfid `[O]` |
| G1' trust-cache path | AMFI user-client selectors 2/7 (load trust cache), 4 (flush, ungated), 5 (load cdhash, gated), 6 (query, ungated) — dispatch table 24A446 fileset `0xfffffff0080bcf58`, stride 0x18 `[O]` | a cdhash inserted into the kernel trust cache runs without CMS | user client not openable from uid 501 `[O]`; mutators gated by `com.apple.private.amfi.can-load-trust-cache` / `can-load-cdhash` `[O]` |
| G2 "no entitlement" gate | AMFI routine 24A446 fileset VA `0xfffffff0091ff2bc` → 24B156 `0xfffffff00923bcac` `[O]` | a binary that declares no entitlements must carry none | 24A446 extracts **XML only**; 24B156 adds a DER pass (`AMFI: DER entitlements present in no entitlement check.`) `[O]`; sits on the local-signing path (AKS/protected-data/`allow3rdParty` gated) `[I]` |
| G3 install acceptance / expiry | `installd` (`com.apple.mobile.installd`, user `_installd`) and `mobile_installation_proxy` (`com.apple.mobile.installation_proxy`, user `mobile`) — both in `results/app_surface_16e_2026-12-09/daemons.txt` `[O]` | installs the bundle; the 7-day expiry and 3-app limit are properties of a **free provisioning profile** (the lab's own helper: `JBApp/README.md` "A free Apple ID signs the app for 7 days" `[O]`), not a CoreTrust check | an unexpired, non-free-profile signature accepted at G1 would not carry those limits `[I]`; the install gate itself has not been measured on 24A446 `[U]` |

`[I]` **The exact check to bypass for a TrollStore-class permasign is G1 —
CoreTrust's CMS signer/chain validation inside the in-kernel AMFI CT evaluation.**
A crafted CMS that passes G1 while carrying entitlements the profile does not
grant yields an app that `installd` accepts as signed and that never expires.
On a stock device G2 is the narrower annex: on 24A446 it is blind to DER-only
entitlements, but the path it guards is the local-signing path, which the
device's AKS gate disables `[I]`.

`[U]` The repo does **not** name the 24A446 CoreTrust function that iterates
CMS signers, nor the one that checks entitlements against the profile. The
only AMFI→CoreTrust edges that have been mapped are the nine authenticated
`__auth_got` imports of the 24B119 image (`0xfffffff007e91cb0` ..
`0xfffffff007e91cf0` → CoreTrust `0xfffffff00952736c`, `0xfffffff009527738`,
`0xfffffff00952775c`, `0xfffffff009526ce4`, `0xfffffff009527388`,
`0xfffffff0095274f4`, `0xfffffff009526bd4`, `0xfffffff009527a2c`,
`0xfffffff009524eb4`; AMFI callers `0xfffffff008f22534`, `0xfffffff008f226fc`,
`0xfffffff008f22478`, `0xfffffff008f22858`, `0xfffffff008f13fc0`,
`0xfffffff008f1ad48`) — all read as parser/record-builder calls, not as the
signer-chain verdict.

---

## 2. Is anything live and reachable from an unentitled uid-501 app on 24A446?

`[O]` **Live on 24A446** (fix lands in a later build), from `root16e/leads.md`
and the 2026-12-16 audit, with unentitled reachability:

| item | fix build | unentitled uid-501 reachability | signature-check impact |
|---|---|---|---|
| ANE `processInputBufferMappingInfo` OOB read+write (CVE-2026-84595) | 24B156 | app-openable user client `[O]` | none; count overflow ends in the success-path cleanup walk → deterministic panic, not a primitive `[O]` |
| HID/SPU caps-table OOB read (row 20) | 24B119 | readers `0xfffffff00a0e4eec`/`0xfffffff00a0e5150` confirmed, but descriptor delivery from uid 501 is gated `[O]` | none; read-only, no leak channel established |
| Secure Exclaves `exclaves_stats` sel 0x1e count truncation (CVE-2026-145396) | 24B156 | mach trap #88; helper gets `KERN_DENIED (53)` without `com.apple.private.exclaves.stats-server` `[O]` | none directly; it is the only live linear kernel heap overflow, gated by an entitlement |
| Secure Exclaves sel 0x21 (CVE-2026-145421) | C only | `KERN_DENIED`; not implemented on A/B `[O]` | none |
| AppleHIDTransportFIFO unbounded receive length (row 30) | 24C5058a | internal multitouch transport (`mtp`), external reach `[I]` | none |
| IOUSBHostFamily BOS platform-capability over-read (row 28) | 24C5058a | attacker-controlled over physical USB `[O]` | none; 1..16-byte kernel heap read |
| AppleSPURose 1-byte over-read (row 29) | 24C5037i | firmware/RTKit packet path, no user client `[O]` | none |
| airlift (row 25) / calzip (row 26) | 24B156 | sandbox escapes; calzip on-device sink live `[O]`, airlift on-device `[U]` | none; no kernel write, no entitlement |
| CoreMedia bytestream XPC escape (row 14) | 27.2 | sandbox-boundary read `[O]` | none |

`[O]` **Nothing live on 24A446 bypasses a code-signing check.** The two
signing kexts gained **zero** added unsigned bounds 24A446→24B156
(`com.apple.driver.AppleMobileFileIntegrity` 917→917 functions, 1 changed
candidate, 0 added bounds; `com.apple.kext.CoreTrust` 139→139, 1 candidate,
0 added bounds — `results/springboard_injection_2026-12-09.md` §4.1.1 and
`results/16e_guard_diff_24A446_to_24B156.json`).

`[I]` Answer to (2): *live* bugs exist on 24A446 and several are reachable
from an unentitled uid-501 app, but **none reaches G1/G2**, and the only one
that produces a kernel write is the entitlement-gated Exclaves overflow. So
"a bug is live and reachable" is true; "a live reachable bug gives permasign"
is not.

---

## 3. Newer-build patch-diff search for an exploitable CoreTrust/AMFI fix

`[O]` The fix-oracle search is empty for signing:

- CoreTrust 24A446→24B156: 3 changed functions, 136 relocation-only pairs.
  fn[55] `0xfffffff009b6cc44`→`0xfffffff009bac6a4` (`cmp x25,#0x400`→`#0x7fd`);
  fn[92] `0xfffffff009b6f83c`→`0xfffffff009baf29c` (`min(len,0xf)` clamp);
  fn[115] `0xfffffff009b71ba8`→`0xfffffff009bb160c` (16-record walk cap).
  `results/coretrust_full_enum_24A446_24B156_2026-12-11.md` §3;
  `results/coretrust_trustcache_secure_exclaves_t8140_audit_2026-12-16.md` §2.1.
- CoreTrust 24B156→24C5058a: `IDENTICAL-MODULO-RELOC`, 0 residual
  (`results/coretrust_27.3b_check_24B156_vs_24C5058a.txt`).
- CoreTrust 24A446 vs 24C5058a: the same three functions are flagged
  (`results/coretrust_27.3b_check_24A446_vs_24C5058a.txt`), i.e. 27.3b carries
  the 24B156 shapes; there is no later-than-24A446 signature-acceptance fix
  to mine.
- AMFI 24A446→24B156: one changed function (`0xfffffff0091ff2bc` →
  `0xfffffff00923bcac`, 35→60 ins), additions are three null tests plus the
  DER extraction pass (G2 above). No added bound, no added store.
- `results/patchdiff_landscape_24A446_24B156_2026-12-11.md` §4: across the
  whole 24A446→24B156 kext delta no added unsigned bound wraps an indexed
  load/store in the sandbox-reachable cluster.

`[I]` The absence of a signing-kext fix in 24B156/24C5058a means either the
logic is correct as written (so a permasign bypass would have to be in
*userland*: `amfid`, `libmis`, `CoreTrust.framework`, `installd` /
`mobile_installation_proxy`, `misagent`) or a defect is still unfixed in 27.3.
The repo has not diffed those userland components for 24B156/24C5058a: the only
userspace evidence is build-level (dyld shared cache, e.g. SensorAccess/
SpringBoard in the 2026-12-16 audit §4.3) `[O]`. The 2026-11-09 hunt's
`misagent`/`amfid`/`installd` conclusions were authored on 24B156 iPhone14,6
and are static leads: `misagent Migrate` has no visible entitlement check in
the handler; `amfid` `getSEPStateWithReply:`/`getStagedProfileWithReply:` have
no visible entitlement check; `installd`/MobileInstallation gained an
app-replacement feature surface (checks for superseded-application, same-persona,
extension-pair shape, self-replacement, HomeKit, MobileInstallation SPI) `[O]`.

---

## 4. The single missing primitive

`[I]` **An unentitled uid-501 kernel write.** One controlled write closes the
problem: patch the AMFI `vnode_check_signature` verdict, the parsed
entitlement record for the caller, the caller's `ucred`/`task` port policy, or
the trust-cache list — after which an app signed with any certificate (or none)
is accepted and persists. The repo today has read-only bugs (two kernel OOB
reads, plus a userspace sandbox read), two panics (ANE, IOUSBHost), and one
linear heap overflow that needs an entitlement (Exclaves). No controlled write.

Two routes to that primitive, in the order the evidence supports them:

1. **Obtain an entitlement-bearing execution context** (`com.apple.private.exclaves.stats-server`,
   or proc cached bit `0x1d`) → CVE-2026-145396 is live on 24A446 and needs no
   prior kernel R/W. The static geometry is fixed: `count=0x01000001`
   → allocation `lsl w20,w19,#8` truncates to `0x100` bytes while the worker
   `0xfffffff00abba528: ubfiz x26,x2,#8,#0x20` processes `0x01000001` records
   at a `0x100` stride (`results/coretrust_trustcache_secure_exclaves_t8140_audit_2026-12-16.md`
   §4.1). Destination is allocation-relative, so it is a linear corruption, not
   yet an arbitrary write; the record-writer callback (`blraa` at
   `0xfffffff00abd9460`, slot `0xfffffff00b7a0604`) is runtime-fixed and its
   value provenance is unresolved `[U]`.
2. **Find a new memory-corruption bug in an unentitled surface** — the cheapest
   current candidates are the AMFI user client (if its IOKit open could be
   made to succeed) and the sandbox reachability of `installd`/`misagent`.

---

## 5. Concrete next experiments

Ordered by decisiveness per cost. None is destructive; E1–E2 need no device.

**E1 — CoreTrust CMS signer/entitlement semantic audit on 24A446 (host-only).**
The repo has never read G1 as a logic check. Resolve the 24A446 AMFI→CoreTrust
`__auth_got` slots with the fixup walk used for 24B119 (base
`0xfffffff007004000`, `lab/kc/` fixup tooling + `lab/kc/kext_pair_verify.py`),
then read the CoreTrust targets behind the AMFI callers (24B119:
`0xfffffff008f22534`, `0xfffffff008f226fc`, `0xfffffff008f22478`,
`0xfffffff008f22858`, and parent `0xfffffff008f16938`, which has no direct
caller/pointer reference yet) and answer four questions, function address by
function address:

- does the routine iterate **all** CMS `SignerInfo`s and require every
  signer's certificate chain to reach Apple's root, or only the first;
- is the entitlement dictionary validated against the **embedded provisioning
  profile** (`DER` form) before being trusted;
- which branch/string is the accept/reject verdict (`AMFI: '%s' does not pass
  CT evaluation`, `... Unrecoverable CT signature issue`, `... has no CMS blob?`,
  `... is adhoc signed.`, `V2/V1 hash agility validation failed`,
  `callout out to amfid for %s %s, return %d valid: %d isApple: %d`);
- does the AMFI `check_no_entitlements` caller chain (`0xfffffff0091ff2bc` on
  24A446) gate local signing on a stock device (AKS / protected-data /
  `allow3rdParty`).

Oracle for the static reading: the existing `amfid` harness
(`JBApp/ExploitCore.swift`, `AmfidProbe`) already returns `errno=85` for a
control blob and ran 3,000 SuperBlob mutations with no acceptance
(`coretrust_amfi_misagent_hunt_2026-11-09.md` "Live CoreTrust/AMFI recheck").
A TrollStore-shaped fixture (two signers: one Apple-signed profile+CMS, one
self-signed; DER-only entitlements) loaded through `dlopen`/exec exercises the
real in-kernel path, not amfid.

**E2 — installd install-path measurement on 24A446 (device, non-destructive).**
From the uid-501 helper, drive `mobile_installation_proxy`
(`com.apple.mobile.installation_proxy`, user `mobile`) / `_installd`
(`com.apple.mobile.installd`) against a re-signed copy of `VTDraw` in three
variants — no `embedded.mobileprovision`, expired profile, current free profile
— and record the installd error codes (the repo's existing datapoint is
`0xe8008015` "A valid provisioning profile for this executable was not
provided", `results/ipa_decrypt_24A446_2026-12-15/REPORT.md`). This is the only
measurement of G3 on the target: which check enforces expiry/3-app, and whether
the reject happens in installd or in AMFI. Symbols: `installd`'s XPC names,
`MobileInstallation` SPI, `_ValidateMIAllowedSPIEntitlement`.

**E3 — AMFI user-client open: try the sandbox side, not new types.**
Types 0..31 are exhausted (`0xe00002e2`). Read `com.apple.security.sandbox`
around kernelcache file offsets `0xc01b33` and `0xcfdc5b` (the
`AppleMobileFileIntegrityUserClient` profile text, 2026-12-16 audit §3.1) and
identify which profile allows the open. If a reachable profile exists, the
ungated selectors 16/17 (`AMFICompleteSecurityBootMode`, `AMFIUpdateDeviceState`)
and the ungated 4/6 become live; note selector 16's kernel helper writes a u32
to fixed `0xfffffff00ae40654` (24B119 helper `0xfffffff00a7c79e4`), selector 17
reads global `0xfffffff007e7fabc` and can fire the developer-mode notification
`0xfffffff008edb4b0`. Selectors 2/7 are the trust-cache loader and stay
entitlement-gated in the handler (`copyClientEntitlement`), but the handler is
where a bug would be — its `copyBytesFromInputArguments` cap and the denylist
descriptor-sized allocation (no 256 MiB cap, selector 9) are the only candidates
already spotted.

**E4 — Exclaves entitlement holder enumeration.**
Find which 27.0.1 process carries `com.apple.private.exclaves.stats-server`
(needs the decrypted rootfs entitlement table; 24B156 rootfs blobs were read in
the 2026-12-16 audit §4.3, so the same pull on 24A446 is the missing piece).
Mach trap 88 is called in-process, so the holder's entitlement helps the helper
only if that process proxies the request or exposes a writable entry. Also test
whether any uid-501-reachable path sets the cached proc bit `0x1d` that
substitutes for the entitlement. Runtime receipt: `ksysfuzz exclaves 0x01000001`
already exists and returns `KERN_DENIED` from the unentitled helper.

**E5 — Userland signing diff that has never been run (host-only, needs images).**
Obtain the 24B156 / 24C5058a rootfs or dyld shared cache and diff `amfid`,
`libmis.dylib`, `CoreTrust.framework`, `installd`, `mobile_installation_proxy`,
and `misagent` against 24A446. This is the remaining place a signing fix could
hide (2026-12-09 `springboard_injection` §6 item 1 and §5.4). Specifically check
the `misagent Migrate` handler (no visible entitlement check; XPC connection
refused from uid 501 — measure with a different sandbox context) and the
`amfid` read-only methods, neither of which is a signature check but both of
which are the unentitled/validated surface.

**E6 — Cap the read-side candidates as leak, not write.**
HID caps readers `0xfffffff00a0e4eec`/`0xfffffff00a0e5150` (records[0x30],
no count check) if a capsule descriptor can be delivered to uid 501; USB BOS
finder `0xfffffff00a6287cc` (17-byte over-read, attacker-controlled over
physical USB). Both are reads; neither reaches G1.

---

## 6. Six-line summary

1. No permasign path exists in the repo; the CMS/provisioning-profile semantics of the signature check have never been audited.
2. The check a TrollStore-class permasign would clear is G1: CoreTrust's CMS signer/chain validation inside AMFI's in-kernel `vnode_check_signature` CT evaluation; G2 (the "no entitlement" gate at `0xfffffff0091ff2bc`, XML-only on 24A446) is the annex; the 7-day/3-app limit is a free-profile property, not a CoreTrust check.
3. 24A446 CoreTrust is current code: 3 hardening-only deltas to 24B156, identical modulo reloc to 24C5058a; AMFI's only change is three null tests plus the DER pass; the newer-build diff holds no exploitable signing fix.
4. Live and unentitled-reachable bugs on 24A446 exist (ANE OOB → panic; HID caps read, gated; USB BOS read), but none reaches the signing decision; the one kernel heap overflow (`exclaves_stats` sel 0x1e) is entitlement-gated (`KERN_DENIED 53`).
5. The single missing primitive is an unentitled uid-501 kernel write; the shortest route is an entitlement-bearing context for the Exclaves overflow, the alternative is a fresh memory-corruption bug in the AMFI user client or an install daemon.
6. Next: E1 CoreTrust CMS-signer semantic audit (24A446 AMFI→CoreTrust `__auth_got` imports, AMFI callers rebased from 24B119 `0xfffffff008f22534`/`0x8f226fc`/`0x8f22858`/`0x8f16938`), E2 installd install-variant measurement, E3 AMFI user-client sandbox-profile read at `0xc01b33`/`0xcfdc5b`, E4 stats-server entitlement holder, E5 userland `amfid`/`libmis`/`installd`/`misagent` diff.
