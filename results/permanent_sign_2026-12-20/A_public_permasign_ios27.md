<!--
[INPUT]: public repos, release notes, Apple security notes and news posts fetched
         2026-12-20 (GitHub API + raw README/diffs, NVD, support.apple.com).
[OUTPUT]: candidate list for permanent (no 7-day expiry, unlimited count)
          app installation on non-jailbroken iOS 27.0.1 (24A446), each with
          its claimed build range, mechanism, evidence, and verdict.
[POS]: lead write-up for the "permanent signing" question only. Does NOT touch
       the kernel-R/W or sandbox-escape lanes.
-->

# Public permasigning on iOS 27.0.1 (24A446) — December 2026

Target: iPhone 16e (`iPhone17,5`, A18 / `t8140`), iOS 27.0.1 (24A446, released
2026-09-28), non-jailbroken, free Apple ID available. Date of research:
2026-12-20.

**Verdict: no public method is *verified* to give permanent, unlimited-count
installation on 27.0.1 (24A446).** There is one concrete claim (a hobby fork of
TrollStore that extends the 2023 CoreTrust multi-signer bug to 26.6.1 and 27.x)
but it ships no binary, publishes no test report, and changes no exploit code.
Treat it as **[U]**, and expect it to fail until someone shows it running.

Labels: **[O]** observed in a fetched artifact, **[I]** inferred, **[U]**
unverified.

---

## 1. What "permasigning" needs

TrollStore-style permanence rests on one bug: CoreTrust accepts a CMS
signature blob with *two* SignerInfo entries (one self-signed, one copying an
App Store identity), so a fake-signed binary is treated as App Store-signed.
That is **CVE-2023-41991**, fixed in iOS 16.7 and iPadOS 16.7 (and the 17.0.1
line) — NVD text: *"A certificate validation issue was addressed... may be able
to bypass signature validation"* [O, NVD API 2026-12-20]. Apple's fix means any
permasign tool on 17.0.1+ needs either (a) a new CoreTrust signing bug, or
(b) a jailbreak that lets a root helper register apps directly.

No post-17.0 CoreTrust *code-signing* bug has been published as of 2026-12-20.
Official TrollStore's own README still says 17.0.1+ *"will NEVER be supported
(unless a third CoreTrust bug is discovered, which is unlikely)"* [O], and
contemporary guides (libshortcut.com, iospack.com, myiosjailbreak.com "State of
Jailbreaking — December 2026") repeat that TrollStore is frozen at 17.0 and that
"TrollStore for iOS 26/27" sites are fake [O]. The only new code-signing CVE in
the window, **CVE-2026-43813**, is in **CloudAttestation** (not CoreTrust),
fixed in iOS 26.6 (2026-07-27) [O, support.apple.com/en-us/128066], so 27.0.1
already carries the fix and no permasign tool is built on it [I].

---

## 2. Candidates

### 2.1 TrollStore (official) — opa334/TrollStore

- **Claimed range:** 14.0 beta 2 – 16.6.1, 16.7 RC (20H18), 17.0 only [O, README].
- **Latest:** 2.1.1 (2026-04-01); no release since, no iOS 18/26/27 entry [O].
- **How:** CVE-2023-41991 CMS SignerInfo bypass via `Exploits/fastPathSign`.
- **On 27.0.1 (24A446):** does not run — the bug it needs is patched [O README
  claim, I mechanism].

### 2.2 embabyty/TrollStore27 (fork) — the only explicit 27.x claim

- **Repo:** github.com/embabyty/TrollStore27, branch `ios27`, created
  2026-09-10, 1 star, 5 forks, **0 releases, 0 tags, 0 issues, 0 artifacts** [O,
  GitHub API].
- **Claimed range (README):** adds `26.6.1 (23G82)` and `27.0 RC - 27.x
  (24A-24Z)`; says installable by sideloading `TrollInstallerX27.ipa` or
  `TrollHelper_iOS27.ipa` **"from Releases"** via AltStore/SideStore [O]. The
  Releases page is empty, so those IPAs do not actually exist to download [O].
- **What changed vs upstream (6 commits, 2026-09-10):**
  - `Shared/TSUtil.m`: new branches set `EXPLOIT_TYPE_CMS_SIGNERINFO_V1` for
    builds `23G82*` and for `strncmp(os_build,"24A",3)>=0 && <= "24Z"` [O diff].
  - `TrollInstallerX/.../Device.swift`: `isOnCoreTrustSupportedVersion` when
    build starts `23G82` or the 3-char prefix is in `24A`..`24Z` [O].
    For `24A446` the prefix is `24A` → the app **classifies 24A446 as supported**
    (the range also matches 24B/24C builds) [O].
  - New `doCoreTrustInstall()`: runs a bundled `trollstorehelper` as root via
    `run_binary_root` (`install-trollstore`, `register-user-persistence-helper`),
    relying on `com.apple.private.persona-mgmt` + platform-application
    entitlements carried by the bypass-signed installer [O diff].
  - `TrollInstallerX/build.sh`: signs the installer executable with `fastPathSign
    --entitlements ents.plist` (i.e. CVE-2023-41991), ad-hoc signs dylibs [O].
- **Key weakness:** `Exploits/fastPathSign/src/coretrust_bug.c`,
  `coretrust_bug.h`, `codesign.m`, `Templates/DERTemplate.h` are **byte-for-byte
  identical to upstream `main`** (diff checked 2026-12-20) [O]. No new bug was
  found; the fork simply assumes the 2023 CMS-SignerInfo bug is alive again on
  26.6.1/27.x. The README still says "16.7.x ... and 17.0.1 - 26.x ... are not
  supported" elsewhere, and gives no write-up of why 27 would differ [O].
- **Expected behaviour on 24A446 [I]:** first install attempt goes through
  AltStore/SideStore (free Apple ID, 7-day signature) — so the installer itself
  launches for 7 days; when it spawns the bypass-signed helper as root, CoreTrust
  on 27.0.1 must accept a CMS blob whose App Store CodeDirectory TeamID was
  rewritten by `apply_coretrust_bypass`. If CoreTrust's post-17.0.1 validation
  stands, the helper fails to launch (AMFI/CoreTrust reject) and the install
  errors out. Nothing in the repo tests this.
- **On 27.0.1 (24A446):** **[U] — untested claim; no binary, no field report,
  no exploit change.** Most likely does not work.

### 2.3 klogaraa/TrollStore27 — copy of 2.2

- Created 2026-12-17, 0 stars, 1 fork (`axelmunoz106-prog/TrollStore2`) [O API].
- README **identical** to embabyty's; only extra commits are CI tweaks
  (`ci: use macos-13 runner`, `ci: back to macos-latest`) [O diff].
- Its only CI run, "Build IPAs" at 2026-12-17 15:43Z, **failed** (previous two
  cancelled) [O, Actions API]. Still 0 releases, so no `TrollInstallerX27.ipa`
  anywhere [O].
- This is the repo the task named as "claims iOS 27 support". The claim exists
  only as README text.

### 2.4 TrollStore Lite (jailbreak-only, but see PR #967)

- `TrollStoreLite/control`: *"TrollStore for jailbroken iOS"*, depends `ldid` [O].
- **PR opa334/TrollStore#967** ("Fix app registration on iOS 27 (error 181)",
  acg7878, opened 2026-11-16, still **open**) says: on iOS 27 every install
  fails with error 181 "Failed to add app to icon cache" because iOS 27's `lsd`
  refuses `-[LSApplicationWorkspace registerApplicationDictionary:]`
  ("Use InstallCoordination..."); the patch falls back to a newer SPI
  (`registerContainerizedApplicationWithInfoDictionaries:...`) and the author
  tested on **iOS 27.0.1 arm64e, TrollStore Lite 2.1.1** — install then succeeds
  [O PR body].
- So at least one person has TrollStore's helper working on 27.0.1 [I]; the PR
  does not say how the root helper got onto the device (jailbreak vs. the
  fork's CoreTrust path) [U]. Not applicable to a non-jailbroken iPhone 16e.

### 2.5 Liter8 (jailbreak route)

- `Xplo8E/Liter8`: **tethered** iOS 27 jailbreak, **iPhone 11 (n104ap) only**,
  boots only from pwn DFU with a Mac each boot; supported table lists
  27.0.1 `24A446` = "run"; ships TrollStore Lite [O README].
- Not for `iPhone17,5`; no jailbreak for A18/A19 on iOS 27 exists yet [I].

### 2.6 Certificate-based "TrollStore alternatives" (not permasigning)

All sign with a certificate, so they are neither permanent nor unlimited:

| Tool | Mechanism | Limits | 27.0.1 |
|---|---|---|---|
| Scarlet | shared enterprise cert, installs from Safari | stops on cert revoke; Scarlet says iOS 14–26, iOS 27 only "reported" [O] | [U], revocable |
| ESign / Feather | on-device signer with P12 / free Apple ID | 7 days + 3-app cap for free ID; paid cert 1 yr [O] | works as a signer, not permasign [I] |
| KravaSign | paid UDID P12 / cert | annual, revoke warranties; Apple revokes often [O] | signer only [I] |
| AltStore / SideStore / Sideloadly | your Apple ID, server refresh | 7 days, 3 apps, computer/NFC for setup | works, still 7-day |

- Scarlet advertises a "permanent signing" option; no artifact explains it, so
  [U] (libshortcut.com flags it as unverified) [O snippet].
- **Nugget / GoldenNugget** (leminlimez, GoldenNugget-Team) only apply
  backup/restore tweaks (SpringBoard customisation); GoldenNugget claims iOS 26.2–27.x
  but it is **not** an app installer [O]. Not a permasign answer.

---

## 3. What to test next (cheapest path to a real answer)

1. Build `embabyty/TrollStore27@ios27` locally on the Mac (`make` then
   `TrollInstallerX/build.sh`); the fork's CI never produced an IPA.
2. Install `TrollInstallerX27.ipa` with a free Apple ID (7-day) on the 16e.
3. Press "Install TrollStore". Outcome is binary:
   - helper launches as root → CoreTrust on 24A446 still accepts the
     multi-signer blob → the fork is right and official TrollStore is behind;
   - helper fails / error 181 / crash on launch → the 2023 bug is genuinely dead
     on 27.x and only a new CoreTrust bug or a jailbreak can change that.
4. If step 3 succeeds, expect the persistence-helper/registration failure from
   PR #967 (error 181) and carry that patch.

## 4. Evidence index

- github.com/opa334/TrollStore (README, releases, PR #967)
  - API: repo `opa334/TrollStore`, `/releases`, `/pulls/967`
- github.com/embabyty/TrollStore27 (branch `ios27`, commits 023d71e210,
  34bb5e765d, f206db194f, 0bbd6b6ae8; `git tree`, `actions/runs`)
- github.com/klogaraa/TrollStore27 (created 2026-12-17; CI run 079a425b failed;
  README identical to embabyty)
- Raw: `Exploits/fastPathSign/src/coretrust_bug.c`, `TrollInstallerX/build.sh`,
  `TrollInstallerX/TrollInstallerX/Installer/Installation.swift` (doCoreTrustInstall),
  `TrollInstallerX/TrollInstallerX/Models/Device.swift`, `Shared/TSUtil.m`
- NVD `CVE-2023-41991` (fixed iOS 16.7 / 17.0.1)
- support.apple.com/en-us/128066 (iOS 26.6 security notes, CVE-2026-43813,
  CloudAttestation)
- github.com/Xplo8E/Liter8 (README, supported-firmware table)
- github.com/acg7878/TrollStore (branch `iOS27-registration-fix`, b415644c)
- scarletios.com "How to Sideload Apps on iOS 26 and iOS 27 Without Jailbreak"
  (2026-11-02); libshortcut.com "Install IPA Permanently With TrollStore"
  (updated 2026-10); iospack.com/apps/trollstore; myiosjailbreak.com
  "State of Jailbreaking — December 2026"
- kravasign.com ("repo-installer" pricing/revoke terms)
