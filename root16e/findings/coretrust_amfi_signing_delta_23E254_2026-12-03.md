# CoreTrust / AMFI signing hunt — iPhone 16e, iOS 26.4.1 (23E254)

Date: 2026-12-03
Target (fixed): iPhone 16e `iPhone17,5`, t8140, iOS 26.4.1, build **23E254**, Darwin 25.4.0, arm64e.
Kernel static base: `KB = 0xfffffff007004000`. Analysis host: uid 501 via the on-device helper
(`lab/spby_remote.py --host 127.0.0.1`); device access verified uid/euid 501.

Goal: a concrete CoreTrust / AMFI / code-signing **logic** defect on 23E254 that bypasses a
signature / entitlement / trust-cache check, with on-device evidence, and note whether it chains
toward kernel R/W or privilege gain.

Method: newer-build differential analysis. A validation check or bounds fix that a later build
adds and 23E254 lacks is a defect present in 23E254. Builds on disk (all `iPhone17,5`):

| label      | build   | meaning                    | signing kexts vs 23E254                                   |
|------------|---------|----------------------------|-----------------------------------------------------------|
| target     | 23E254  | 26.4.1                     | —                                                         |
| 26.4.2     | 23E261  | 26.4.2                     | CoreTrust/AMFI/sandbox **byte-identical** (sim 1.0000)     |
| 26.5       | 23F77   | 26.5                       | CoreTrust byte-identical; AMFI +0x20c text, 8 paired, 2 added, **no new strings** |
| 26.6       | 23G71   | 26.6                       | CoreTrust byte-identical; AMFI 4 paired + 2 added          |
| 26.6.1     | 23G83   | 26.6.1                     | AMFI 1123 strings (no cert/entitlement-restriction strings) |
| 27.0.1     | 24A446  | 27.0.1                     | CoreTrust +0xe4c text (102 paired); AMFI 898→917 fns, +0x258c |
| 27.2.1     | 24B156  | 27.2.1                     | AMFI 1154 strings                                          |
| **missing**| 23F84   | 26.5.2                     | reported CoreTrust/AMFI/sandbox refresh — **not on disk**  |
| **missing**| 23Hxx   | 26.7.x                     | iOS fix window for CVE-2026-112652 — **not on disk**       |

All device probes were non-destructive (read/reachability only). No reboot/flash/restore.
Everything left uncommitted.

---

## 1. Static result — kernel signing kexts

### 1.1 CoreTrust kext is unchanged through 26.6 [FACT]
`com.apple.kext.CoreTrust` is **byte-identical** 23E254 → 26.4.2 (23E261), → 26.5 (23F77), and
→ 26.6 (23G71): 0 changed functions, `__text` identical. It changes only against 27.0.1
(funcs 131→139, `__text` 0xa078→0xaec4). No kernel CoreTrust fix exists in 26.4.2 / 26.5 / 26.6.

### 1.2 AMFI kext changes in 26.5/26.6 are cosmetic [FACT]
23E254→26.6 (23G71): funcs 898→900, `__text` +0x20c; 8 paired changed, 2 added. A full string
diff shows **no new validation or entitlement strings** — only build metadata
(`ACMKernelTransport.cpp` XBS paths, `Mar 5 2026` vs `Apr 23 2026`, `com.apple.bluetoothd`).
The changed 360-insn function `0xfffffff008ec8ca8` is the AMFI init routine (boot-args/config
globals); the extra `bl` is not a new bounds gate.

### 1.3 AMFI entitlement-gate set is unchanged through 27.2.1 [FACT]
The target's AMFI already contains every entitlement string used by 27.0.1/27.2.1
(`com.apple.private.amfi.can-load-trust-cache`, `can-load-cdhash`, `can-check-trust-cache`,
`can-execute-cdhash`, `can-set-denylist`, `developer-mode-control`, `garbage-collect-profiles`,
`com.apple.private.playgrounds-local-signing-allowed`, …). The only string added in 27.x is
`com.apple.amfi.developer_mode_state` (a new developer-mode state feature).
The dispatch surface is therefore stable; the target is not missing an entitlement gate that
27.x gained.

### 1.4 AMFI cert/entitlement hardening appears between 26.6.1 and 27.0.1 [FACT]
New 27.x AMFI strings absent from 26.6.1 and from 23E254 (raw dumps in
`data/str_amfi_23E254.txt`, `data/str_amfi_27.0.1.txt`):
`"AMFI cert overrun\n"`, `"AMFI gave us too many certs\n"`, `"Bad AMFI Detached Certs size"`,
`%s: input too large: %llu`, `%s: unexpected cd hash length: %u`,
`static IOReturn AppleMobileFileIntegrityUserClient::copyBytesFromInputArguments(...)`,
`AMFI: Platform binary with platform identifier not in trust cache`,
`AMFI: bailing out because of restricted entitlements.`,
`Code has restricted entitlements, but the validation of its code signature failed.`,
`Unsatisfied Entitlements: %s`, `CertManager.cpp`, `OSDetachedCertificates`,
`pqc_codesigning_enabled` / `PQC code signing support compiled in`, `performCommandV3`.
This is a whole new cert-manager / detached-cert / PQC / restricted-entitlement subsystem.
The window (26.6.1 → 27.0.1) brackets the macOS 26.7.2 AMFI fix.

---

## 2. Guard-diff — 23E254 vs 27.0.1, AMFI only [FACT]

Tool: `lab/kc/kext_delta_scan.py` (unsigned-bound guard diff) restricted to
`com.apple.driver.AppleMobileFileIntegrity`. Candidate functions: **79**; with newly-added
unsigned bounds: **3** (raw JSON `data/guarddiff_amfi_23E254_24A446.json`).

| # | A (23E254)          | B (27.0.1)          | ratio | added unsigned bound |
|---|---------------------|---------------------|-------|----------------------|
| 2 | `0xfffffff008ebc3a8`| `0xfffffff0091f6098`| 0.844 | `b.hs`, `b.lo`       |
| 3 | `0xfffffff008ed40e8`| `0xfffffff00920f448`| 0.922 | `b.lo`               |
| 1 | `0xfffffff008ecb4c0`| `0xfffffff009205e88`| 0.778 | `b.hi`, `b.hi`       |

### 2.1 Candidate 2 — missing 256 MiB cap in the userclient input copy [FACT, unreachable]
`copyBytesFromInputArguments`. 27.0.1 inserts, before using the size at object+0x38 and the
result of the +0xb0 accessor:
```
mov  w8, #1 ; movk w8, #0x1000, lsl #16     ; w8 = 0x10000001 (256 MiB + 1)
cmp  w21, w8 ; b.hs <bail>                   ; size cap
...
cmp  x0,  w8 ; b.lo <continue>               ; second size cap
```
23E254 uses the size directly with **no cap**. The referenced symbol string at
`0xfffffff00764fe23` is `static IOReturn AppleMobileFileIntegrityUserClient::copyBytesFromInputArguments(IOExternalMethodArguments *, void **, IOByteCount *)`.
Reachability: this function is table-referenced (root in the static call graph; 2-insn
`bti c; b` trampoline pattern), i.e. reached only through the **AMFI userclient**
selectors (gated by `com.apple.private.amfi.can-load-trust-cache`). The userclient is denied to
uid 501 (see §4.1). Net: a real missing-bound delta in a **non-reachable** path from our context.

### 2.2 Candidate 3 — missing algorithm-index upper bound in an AMFI cert/hash routine [FACT, reachability open]
A cert/signature parse helper that builds a hash/algorithm descriptor (calls
`0x8ed2b2c`, `0x8ed3ef8`, `0x8ed3ac8`, `0x8ed39c4`; writes the algorithm id to `out+8`,
`strb w20, [x19, #8]`). 27.0.1 adds, at the tail:
```
sub w8, w20, #4
cmp w8, #0x15
b.hs <bail>          ; 27.0.1 only, requires 4 <= w20 <= 24 (0x18)
```
23E254 lacks the upper bound. The 27.0.1 error path returns `0xe00002c2`-family IOReturns.
Reachability: the routine's only static caller is a 2-insn trampoline
(`0xfffffff008ed4294: bti c; b 0xfffffff008ed40e8`), so it is **table/callback-referenced**, not
plainly caller-reachable from userland. Whether that table is the signature-validation path
(triggered by any `dlopen`/`exec` of an attacker-crafted Mach-O) or the userclient path is the
single open question that decides if this is a real bug on the target.

### 2.3 Candidate 1 — two `b.hi` bounds added in a 609-insn AMFI function [FACT]
A `0xfffffff008ecb4c0` → B `0xfffffff009205e88`, `+2 b.hi`. Same class: unsigned bounds added in
27.0.1 that 23E254 lacks. Not yet attributed to a specific subsystem; lower priority than 2/3.

> 79 total candidate functions changed between the two builds; only 3 carry a newly-added
> unsigned bound. The rest are feature/refactor churn. **These 3 are the entire "added guard"
> signal in AMFI** for the target-vs-27.0.1 comparison.

---

## 3. Security-advisory mapping [FACT unless noted]

| CVE | component | impact | fixed in | vs 26.4.1 |
|-----|-----------|--------|----------|-----------|
| CVE-2026-20624 | AMFI | injection, sensitive data | macOS Tahoe **26.3** | before target (already fixed) |
| CVE-2026-20625 | AMFI | directory-path parsing | macOS Tahoe **26.3** | before target |
| CVE-2026-28824 | AMFI | authorization / state mgmt | macOS Tahoe **26.4** | at target |
| CVE-2026-112539 | AMFI | perms → read/write protected files | macOS Tahoe **26.7.2** | **in window**; but **not listed for iOS** in the iOS 26.7.2 advisory |
| CVE-2026-112652 | Security (framework) | "bypass certificate validation", logic issue | iOS **26.7.2** | **in window**; userland, artifact missing |
| CVE-2026-65363 | Security (framework) | sandbox escape | iOS 26.7.2 | in window; userland |
| CVE-2026-43743 | kernel (race) | app-triggered unexpected termination | iOS **26.5.2** & 26.7 | in window |

Interpretation: on iOS the AMFI-specific CVE (CVE-2026-112539) is **not** in the iOS 26.7.2
advisory, so the "protected files" defect may be macOS-only. The iOS-side signing-relevant fix in
this window is the **Security-framework certificate-validation bypass CVE-2026-112652** (26.7.2).
The reported 26.5.2 (23F84) CoreTrust/AMFI/sandbox refresh coincides with CVE-2026-43743.
Neither 23F84 nor any 23Hxx (26.7.x) artifact is on disk, so the fix cannot be localized against
the target.

---

## 4. On-device evidence [FACT]

### 4.1 AMFI userclient unreachable from uid 501
- `reg AppleMobileFileIntegrity` → class present; `probe AppleMobileFileIntegrity` →
  `svc=0x6d3f open=0xe00002e2` (kIOReturnNotPrivileged).
- `probe -types AppleMobileFileIntegrity` → `t0..t7 = 0xe00002e2` (all open types denied).
- `probe AppleMobileFileIntegrityUserClient` → `svc=0` (no instance matched).
- `ioscensus 60` → 1157 IOService instances, 47 openable (AMFI not among them).
⇒ No AMFI userclient selector (including the ungated read-only sel 4/6 and the 2/7
`can-load-trust-cache` loaders) is reachable from uid 501. Candidates 1/2 in §2 are therefore
not attackable from this context.

### 4.2 amfid is reachable by name but rejects crafted signatures cleanly
- `daemons reach` → `com.apple.MobileFileIntegrity [/usr/libexec/amfid]` **REACHABLE**.
- `devicectl device info processes` → amfid PID **56** (misagent PID 200).
- Helper `amfid <mode>` (crafted arm64e MH_DYLIB whose LC_CODE_SIGNATURE SuperBlob is mutated):
  `control`, `rich`, `empty`, `count`, `count2`, `badoff`, `badlen`, `slots`, `trunc`,
  `typecount`, `noident`, `reqdepth {256,1024,4096,16384,65536}` → **all** rejected with
  `code signature invalid … (errno=85)`; **amfid PID unchanged (no crash/respawn)** after every
  mode. The kernel rejects the blob before amfid userland parses it, which is why no amfid crash
  is observable.
- `xpcsend com.apple.MobileFileIntegrity` → `Connection interrupted`; `com.apple.amfi.xpc` /
  `com.apple.misagent` → `Connection invalid`. Raw XPC sends from uid 501 do not establish a
  connection (connection-policy / audit-token gating).

### 4.3 csops surface behaves normally
- `kernleak cs5 4` → `rc=0`, deterministic 20-byte value (SHA-1 cdhash shape).
- `kernleak cs6 4` → `rc=0`, 8 zero bytes.
- `kernleak cs12 4` → `rc=-1 errno=22` (EINVAL). No leak/no OOB in the exercised shapes.

---

## 5. Verdict

**Confirmed facts.** Kernel CoreTrust is byte-identical from 23E254 through 26.6; 26.4.2 changed
no signing kext; AMFI's entitlement set is stable; the reachable AMFI userclient and the
reachable amfid path both reject attacker input cleanly on 23E254. Against 27.0.1, AMFI acquired
exactly **three** newly-added unsigned bounds in pre-existing functions that 23E254 lacks
(§2), plus a large new cert-manager / restricted-entitlement subsystem.

**Not yet proven.** No reachable signature / entitlement / trust-cache bypass on 23E254 was
demonstrated. Candidates 2/1 land in the (unreachable) userclient input path; candidate 3 is a
table-referenced cert/hash routine whose call table is unresolved. The iOS fix window artifacts
that would let a specific CVE be localized — **26.5.2 / 23F84** and **26.7.x / 23Hxx** — are not
on disk.

**Explicitly not claimed.** No offset, hash, entitlement, or runtime behavior is asserted beyond
what is recorded here with its reproducing command.

## 6. Next steps (ordered by decisiveness)

1. Obtain a 26.7.x (23Hxx) kernelcache/IPSW (and 26.5.2 / 23F84 if available) and diff AMFI +
   CoreTrust + Security framework against 23E254. This isolates CVE-2026-112652 / CVE-2026-43743
   and pins down whether candidates §2.2/§2.3 are the iOS fix.
2. Resolve the table that references `0x8ed4294` (candidate 3) — if it is the Mach-O
   signature-validation path (kernel called on `dlopen`/`exec`), candidate 3 is reachable from
   uid 501 and becomes the priority target; if it is the userclient table, close it.
3. Dump the 26.7.x **userland** `amfid` / `libmis.dylib` / `CoreTrust.framework` and diff the
   amfid XPC handlers (`getSEPStateWithReply:`, `getStagedProfileWithReply:`, `Migrate`)
   identified in `results/coretrust_amfi_misagent_hunt_2026-11-09.md` — the reachable,
   no-visible-entitlement methods.
4. Only if a reachable defect is found: build a controlled on-device trigger using the existing
   `amfid` harness (`JBApp/ExploitCore.swift`, `AmfidProbe`) or a new `JBApp/AmfiProbes.swift`
   probe with unique `cmdXxx`/case names, watching amfid PID and crash reports as the oracle.

## 7. Receipts

- Raw AMFI strings: `root16e/findings/data/str_amfi_23E254.txt`, `str_amfi_27.0.1.txt`.
- Guard-diff JSON: `root16e/findings/data/guarddiff_amfi_23E254_24A446.json`.
- Tools: `lab/kc/kext_semdiff.py`, `lab/kc/func_dump.py`, `lab/kc/kext_delta_scan.py`,
  `lab/kc/patch_hunt.py`; scratch helpers in `/tmp/amfi_diff/`
  (`amfi_disp.py`, `find_str.py`, `callers.py`, `strdump.py`).
- 23E254 AMFI externalMethod dispatch table base `0xfffffff007f3a1a8` (18 × 24-byte
  IOExternalMethodDispatch entries, PAC-signed handler pointers).

---

## 8. Correction: the reachable CMS/CT parser is in-kernel, not amfid [FACT]

Earlier working state (checkpoint open questions 1–2) assumed a malformed signature might be
routed to **amfid's userland** CMS parser, so that fuzzing amfid would exercise the PKCS#7
reader. The 23E254 AMFI kext shows the opposite: AMFI performs the "CT" (CoreTrust) evaluation
**in-kernel**, on the `vnode_check_signature` path, and parses entitlements in-kernel.

Evidence — strings in `com.apple.driver.AppleMobileFileIntegrity` (23E254), `__cstring`:

| string | VA |
|--------|----|
| `AMFI: vnode_check_signature called with platform %d` | `0xfffffff00756e9be` |
| `AMFI: '%s' does not pass CT evaluation, result: %#x` | `0xfffffff00756f471` |
| `AMFI: '%s': Unrecoverable CT signature issue, bailing out.` | `0xfffffff00756f1c5` |
| `AMFI: '%s' has no CMS blob?` / `has short cms (%u)` / `is adhoc signed.` | `0xfffffff00756f3d7`–`0xfffffff00756f421` |
| `AMFI: '%s': V2 hash agility validation failed, bailing out.` | `0xfffffff00756f4a6` |
| `AMFI: '%s': V1 hash agility validation failed, bailing out.` | `0xfffffff00756f4e3` |
| `AMFI: inconsistency in DER entitlements length: %u | %lu` | `0xfffffff007570c8d` |
| `callout out to amfid for %s %s, return %d valid: %d isApple: %d` | `0xfffffff00756fd6b` |
| `%s: unable to get amfid daemon port: %d` | `0xfffffff0075698eb` |
| `StaticPlatformPolicy<%d>: unable to verify audit token came from amfid` | `0xfffffff00756fe4a` |

Reading: the CMS digest/chain evaluation ("does not pass CT evaluation"), hash-agility handling,
and entitlement parsing are all in the AMFI kext (CoreTrust kext does the crypto). amfid is
reached only for narrower sub-cases (local signing, launch warnings, audit-token origin), not for
the standard CMS parse of a non-trust-cached Mach-O. Consequence: the attacker-controllable
parser for a `dlopen`/`exec` signature blob is **in-kernel (AMFI + CoreTrust)**, so §4.2's
"kernel rejects before amfid parses" is expected, and amfid fuzzing (checkpoint next-move 1–2)
cannot reach the CMS parser. The kernel diff is the right surface after all — but only kexts that
sit on the `vnode_check_signature` path, not the AMFI userclient.

## 9. iOS 27.2 window (24A446 → 24B156) — the real fix window [FACT]

Per the advisory map, the macOS-26.7.2 AMFI fix corresponds to iOS 27.2 (there is no iOS 26.7.x;
the line runs 26.6.2 → 27.0). The smallest on-disk window spanning it is **24A446 (27.0.1) →
24B156 (27.2.1)**. After excluding relocations, this window is surgical: **2 CoreTrust functions**
and **1 AMFI function** change, plus AMFI strings.

### 9.1 CoreTrust — a 16-level chain/depth cap is added [FACT]

Two CoreTrust functions change; everything else is relocation. Both exist in 23E254 with the
**pre-fix** body.

**(a) depth/counter routine.** 24A446 `0xfffffff009b6f83c` (len 0xcc) → 24B156
`0xfffffff009baf29c` (len 0xd0). 23E254 counterpart begins `0xfffffff009718dec` (len 0xcc).

```
pre-fix (23E254 0xfffffff009718e64 / 24A446 0xfffffff009b6f8b8):
    ldr      x8,  [sp, #8]
    adds     x8,  x8, #1
    b.hs     <brk #0x5500>          ; only a 64-bit overflow bails
    str      x8,  [x19]

fixed  (24B156 0xfffffff009baf318):
    ldr      x8,  [sp, #8]
    cmp      x8,  #0xf
    mov      x9,  #0xf
    csel     x8,  x8, x9, lo        ; clamp counter to 15
    add      x8,  x8, #1            ; reported depth max 16
    str      x8,  [x19]
```

**(b) `0x130`-stride node walk.** 24A446 `0xfffffff009b71ba8` (len 0x1ec) → 24B156
`0xfffffff009bb160c` (len 0x1f8). 23E254 counterpart begins `0xfffffff00971b07c` (len 0x1f0).

```
24B156 only:
    mov      w28, #1
    ... loop body (insert into [x22+0x120]/[x22+0x128], walk ldr x25,[x25,#0x110]) ...
    add      x28, x28, #1
    cmp      x28, #0x10             ; 16-iteration cap
    b.ne     <loop>
    mov      w8, #0x80008
    add      w0, w8, #3             ; error 0x8000b (chain too long)
```

Scan confirmation: 23E254 CoreTrust has exactly **one** `cmp <r>,#0x10 ; b.ne`
(`0xfffffff00971adc0`); 24B156 has **two** — the second (`0xfffffff009bb1778`) is the new walk
cap in (b). 23E254 therefore has no 16-cap on either routine.

### 9.2 AMFI — DER entitlements are added to the "no entitlement check" routine [FACT]

New 24B156 strings (absent from 23E254, 26.6.1 and 27.0.1):

- `AMFI: DER entitlement extraction failure in no entitlement check.` @ `0xfffffff00765b717`
- `AMFI: DER entitlements present in no entitlement check. (length: %ld, ptr: %s)` @ `0xfffffff00765b759`

The 24A446 routine `0xfffffff0091ff2bc` (35 ins) extracts **only XML** entitlements and logs the
pre-existing strings (`AMFI: Entitlement extraction failure…`, `AMFI: Entitlements present…`);
24B156 `0xfffffff00923bcac` (60 ins) adds a **second extraction pass for DER** entitlements
(calls `0xfffffff00925cc1c`/`0xfffffff00925cc2c` in addition to the XML one). 23E254 contains the
XML-only variant.

**Hypothesis (not proven on-device):** the "binary must carry no entitlements" gate missed
DER-only entitlements until 27.2. That gate sits on the local-signing path
(`AMFI: '%s': disallowing locally signed library with entitlements`), which is disabled on a
stock device (see §1.4: local signing is gated by AKS / protected-data / mobile-obliteration /
`allow3rdParty`). Not reachable from uid 501.

## 10. Guard-diff calibration (added to §2) [FACT]

The `kext_delta_scan.py` "newly-added unsigned bound" heuristic is a *filter*, not a verdict.
Calibrating its three AMFI hits (23E254→24A446) by disassembly:

- **candidate 2** — `copyBytesFromInputArguments` 256 MiB size cap. **Real added bound**, but
  in the AMFI **userclient** input path (gated; unreachable from uid 501).
- **candidate 3** — the added branch is a *widening* (`sub w8,w20,#0x1a ; cmp w8,#2 ; b.lo
  normal`, accepting algorithm IDs 0x1a/0x1b), i.e. a feature addition, not a fix.
- **candidate 1** — `+2 b.hi` inside the 609/651-insn AMFI op dispatcher; semdiff shows heavy
  churn (feature/refactor), not a planted bound.

Net: the guard-diff produced **no reachable pre-existing bound fix** on the target. Added-bound
hits must be disassembled and their direction (permissive vs restrictive) checked before being
called a fix.

## 11. Verdict (superseding §5)

**Established.** (i) The reachable signing surface on 23E254 is the in-kernel AMFI + CoreTrust
path, not userland amfid (§8). (ii) Between 27.0.1 and 27.2.1 — the iOS build matching the
macOS-26.7.2 fix — CoreTrust gained a 16-level chain/depth cap that 23E254 lacks (§9.1), and
AMFI's "no entitlement check" gate began checking DER entitlements (§9.2). (iii) The guard-diff's
AMFI "added bounds" are not reachable fixes (§10). (iv) The AMFI userclient and the amfid XPC
endpoint remain unreachable / rejecting from uid 501.

**Not proven.** No memory-safety or logic bypass on 23E254 is demonstrated. The §9 deltas are
consistent with a security fix but are (a) a DoS-style depth bound whose consequence I have not
shown, and (b) a local-signing-path entitlement gap that a stock device cannot reach. The
CoreTrust routines in §9.1 are **not** targeted by any direct `bl` from any kext and have no
data-pointer xref anywhere in the 24A446 kernelcache (whole-kernelcache BL scan and 8-byte/4-byte
pointer scan: 0 hits), so they are table/indirect-reached from CoreTrust's own evaluation code —
end-to-end reachability from a crafted `dlopen` is **unresolved**.

**Explicitly not claimed.** No offset, hash, entitlement, or runtime behavior beyond what each
line records with its reproducing command. No exploitability or severity claim for §9.

## 12. Revised next steps

1. Resolve how the §9.1 CoreTrust routines are reached (indirect). They have no `bl`/data xref;
   find the dispatch/table that holds their addresses (e.g. a CoreTrust internal jump table with
   4-byte relative entries, or an OOP vtable) — that fixes whether a crafted CMS chain reaches
   them. Then decide if the missing 16-cap is DoS-only or worse.
2. Whether §9.2's DER gap is reachable depends entirely on the local-signing gate; read the AMFI
   `check_no_entitlements` caller chain on 23E254 to confirm the gate set.
3. Keep amfid out of scope for the CMS parser (§8); if amfid is attacked at all, attack its
   narrower local-signing/launch-warning methods, not `MISValidateSignature`.

Raw evidence:
- `data/str_amfi_24A446_2701.txt`, `data/str_amfi_24B156_2721.txt` — AMFI cstrings per build.
- `data/guarddiff_coretrust_23E254_24A446.json` — CoreTrust guard-diff.
- Scratch: `ctrev.py`, `kcallers.py`, `normdiff.py` in `/tmp/amfi_diff/` (kext parse via
  `lab/kext_extract.py`, section VA map, LC_FUNCTION_STARTS via `lab/kc/funcstarts.py`).
- Whole-kernelcache BL scan + pointer scan for `0x9b6f83c`/`0x9b71ba8` (24A446): 0 hits.
