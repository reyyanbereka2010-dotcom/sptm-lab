# Kernel-CVE reconciliation matrix — iOS 27.2 Kernel bucket vs lab corpus

> **CORRECTION 2026-11-24 (authoritative re-extraction from the live advisory).**
> This matrix was built from `reports/apple_ios_27.2_security_content.snapshot.txt`,
> which is an **incomplete capture**: it drops two CVE IDs that the live page at
> https://support.apple.com/en-us/149230 does list. Re-parsed from the live page,
> the Kernel bucket is **13 entries carrying 17 CVE IDs**, in these pairs:
>
> 112576 · 112606 · **65350 + 112679** · 112517 · **113987 + 112516** ·
> 112514 · 112507 · **84495 + 112474** · 112698 · 112501 · 112476 ·
> 112665 · **112624 + 112522**
>
> Missing from the snapshot and therefore from every list derived from it:
> **CVE-2026-113987** (Wang Yu, Aswin Kumar Gokulakannan — UAF, "unexpected
> system termination", paired with 112516) and **CVE-2026-112522** (Eliya M.,
> Viacheslav Radiukov, Tristan Madani, Robert Tran — privacy bypass, paired with
> 112624). Both have had **zero** examination in this lab, not because they were
> ruled out but because they were never on the list.
>
> An earlier draft of this file claimed "113987 appears nowhere" — that was an
> artifact of the same truncated snapshot, not a fact about the advisory.
> Use `results/kernel_cve_list_authoritative_2026-11-24.json` as the list of
> record from now on.

Date: 2026-11-24 · Target build: 24A446 (iOS 27.0.1, iPhone14,6/A15); fixed reference: 24B119/24B156 (iOS 27.2).
Work: read-only synthesis of existing artifacts. **No primitive is claimed anywhere in this document.**

## 0. Method, sources, status scale

**Advisory of record:** `reports/apple_ios_27.2_security_content.snapshot.txt` (the 27.2 security notes). The main body contains **13 `### Kernel` entries**; one of them (`### Kernel` under "Additional recognition", line 1561) is an acknowledgements block, not a CVE entry. The 13 CVE-bearing entries list **15 CVE IDs**, because two entries carry two CVEs each:
- entry at line 655 lists **CVE-2026-65350 + CVE-2026-112679**;
- entry at line 707 lists **CVE-2026-84495 + CVE-2026-112474**.

This matrix therefore has **one row per CVE (15 rows)**, not 13 — merging would misstate per-CVE status.

**Correction to the tasking brief:** the brief lists a "113987 UAF" CVE. **No CVE-2026-113987 appears in the snapshot or anywhere in the corpus** (`grep` over `results/ reports/ docs/ 'kern rw'/ research_notes/` = 0 hits; the only two repo files containing the digit string `113987` are instruction-diff scratch files under `lab/tmp_work/`, i.e. hex/count noise). The Kernel UAF entry with no counterpart in the brief is **CVE-2026-112516** (snapshot line 685, greenbynox + anon, "unexpected system termination"), which this matrix carries.

**Lab corpus cited below (short names):**
- **S** = `reports/apple_ios_27.2_security_content.snapshot.txt` (line refs)
- **DR** = `results/unresolved_delta_review_27_0_1_vs_27_2_2026-11-16.md` (§A/C/D rows)
- **HS** = `results/cve_hypothesis_status_2026-11-11.md`
- **CM** = `results/cve_2026_84495_candidate_matrix_2026-11-10.md`
- **CT** = `results/scanner_eval_2026-11-10/candidate_triage.csv` (425 data rows; lab prose cites the 426-row delta set)
- **KR** = `results/kern_rw_static_100_least_to_most_2026-11-14.md` (row # refs)
- **GA** = `docs/GREY_AREAS.md` (G-item refs)
- **PT** = `reports/cve_priority_triage_27.0.1.md`; **IX** = `reports/IOS27.2_advisory_crossref.md`
- **474** = `results/cve_2026_112474_2026-11-11.md`
- **STATUS** = `STATUS.md` (line refs)

**Status scale (strict):**
- **closed** — an artifact records an explicit disposition that rules the item out (negative / excluded / contradicted / retracted) for the app-reachable model or for the CVE's own tested hypothesis.
- **open** — examined, with a live residual: unlocalized site, `[I]`-grade attribution, or a named untested path.
- **open — partial** — examined only at cluster/group level (a hypothesis line or a group re-check), never pinned per CVE.
- **never examined** — the CVE appears only in inventory lists / review-debt group rows; no artifact attempts localization, a bug-class hypothesis, or a test.

**Standing claim boundary (unchanged by this matrix):** `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE` (DR §E; HS "Consolidated conclusion"); 425-row reconciliation mass = 151 unresolved / 147 eliminated / 125 deprioritized / 2 plausible at the CSV baseline, and the consolidated final verdict is 182 unresolved / 87 escalated / 124 deprioritized / 31 eliminated / 2 plausible (HS 78–93, CM §12).

## 1. Matrix — 15 kernel-bucket CVEs

| # | CVE | Impact wording (advisory, verbatim) | Credit | Lab status | Artifact justifying the status | What would be needed to close |
|---|-----|------------------------------------|--------|-----------|-------------------------------|-------------------------------|
| 1 | CVE-2026-112576 (S:643) | "An app may be able to cause unexpected changes to copy-on-write memory" — memory integrity; improved handling of COW pages | Pedro Pinho | **open** — examined, unlocalized | PT line 60 (re-derived matcher: delta is additive; no named check on an app-reachable store); CM §3.3+§4.2 (10 VM rows inseparable; macOS control names `_vm_object_get_locked_copy`, `_vm_fault_need_copy_on_read`, `_vm_page_push_to_copy`); CT lines 11-13/71-72/87-88/97-98/101 ("VM/COW cluster", verdict unresolved); HS unresolved row (line 47); KR rows #38-44/#61-63; DR C1 (line 53) | Symbols/DWARF or XNU 13432.42.x source for the stripped iOS core kernel, to separate the 10 VM rows per function; then a decision on whether the COW state change has a memory-effect a caller can steer. macOS control functions give the candidate names but not iOS per-row identity. |
| 2 | CVE-2026-112606 (S:653) | "An app may be able to cause unexpected system termination" — type confusion; improved memory handling | Wang Yu | **open** — examined (screened), unlocalized | PT line 61 ("as 112576; no additive type-tag check on an app-reachable store; skywalk `pkt_pflags` wrap checks pre-existing, only log strings new"); STATUS 5422-5439, 5534-5536, 5574-5575; DR C5 | Site localization with symbols/source; check the confused consumer's app reachability. Type confusion is the classic r/w enabler, so this is a high-value unlocalized row. |
| 3 | CVE-2026-65350 (S:663) | "An app may be able to cause unexpected system termination or corrupt kernel memory" — UAF; improved memory management | Nebula Security (@nebusecurity); Tim Michaud (@TimGMichaud) of Aginor.ai; Xinru Chi of Pangu Lab | **open — partial** (cluster only) | PT line 62 ("only core-kernel deferral machinery is the multicast IGMP/MLD deferred teardown … free path `*_domifdetach` → interface-detach, not uid-501-triggerable"); STATUS §4 re-check 7872-7885 (NEGATIVE [O/I]); HS group row (52); DR C5 | XNU source to pin which function the fix touches and to separate 65350 from 112514/112517/112679; a non-app trigger test for the timer/leave interleaving; freed-object control check. |
| 4 | CVE-2026-112679 (S:665) | (same block as 65350) | Billy Jheng Bing Jhong and Pan Zhenpeng (@Peterpan0927) of STAR Labs SG Pte. Ltd. | **open — partial** (cluster only) | PT line 63 ("as 65350"); 474 §2 note (lines 141-144: STAR Labs UAFs cannot be separated from binaries alone); STATUS 13398-13399 (112474-vs-112679 attribution not provable); DR C5 | Same as 65350; source/DWARF to split the STAR Labs UAF fixes per CVE. |
| 5 | CVE-2026-112517 (S:675) | "An app may be able to cause unexpected system termination or corrupt kernel memory" — UAF ("use after free"); improved memory management | Pasquale Scola; Wout van der Ploeg; John Lussier; Cem Onat Karagun; anon | **open — partial** (one cluster line; later subsumed) | PT line 257 ("112514/112517 → multicast IGMP/MLD cluster"); STATUS §4 scope title (7872) lists 112517; no 112517-specific artifact exists; DR C5 | Per-CVE function pin (symbols/source). 112517 was grouped into the multicast hypothesis and then the fix-revealed delta was re-homed to 112514 ([I]); it was never separately assigned, tested, or excluded. |
| 6 | CVE-2026-112516 (S:685) | "An app may be able to cause unexpected system termination" — UAF; improved memory management | greenbynox; an anonymous researcher | **never examined** | Only inventory/group listings exist: `results/cve_2026_84495_2026-11-10.md` lines 54-56 and 121-123 (list + shared-UAF observation); `results/kernwrite_rerank_2026-11-05.md` lines 30-34 (class bucket); DR C5 (line 57, review debt); HS line 52 (group row) | First triage at all: localize the fix in the A/B core-kernel delta, classify, assess reachability. Requires symbols/source. Nothing exists today — this is a silent coverage assumption. |
| 7 | CVE-2026-112514 (S:695) | "An attacker may be able to cause unexpected system termination or corrupt kernel memory" — UAF; improved memory management | Marc Newlin of SkySafe; STAR Labs; greenbynox | **open** — examined; attribution `[I]`; app branch negative | DR §A6 (line 34: IGMP/MLD deferred-release restructure [O]; reclaim typed-zone gated; 4.7M-op negative stands); HS advisory re-homing 207-220; STATUS 13893-13900; PT line 257 | XNU source to confirm the IGMP/MLD restructure is 112514's fix; a privileged/network-facing (interface detach) reach test — the app-reachable path is already negative. |
| 8 | CVE-2026-112507 (S:705) | "An app may be able to cause unexpected system termination or write kernel memory" — OOB write; improved bounds checking | Tim Michaud (@TimGMichaud) of Aginor.ai | **closed** — examined; ruled out as entry point (residual scoped) | GA G2 (176-241: lock-discipline [O] + `necpfuzz` + `ipc1race` all negative; verdict: prophylactic hardening / second stage); GA G6 (382-398: §142.6 OOB store retracted/CLOSED); STATUS §143-145 (5760-5775, 5884-5963); DR §A3 (line 31); KR #100 ("BEST static kwrite SHAPE; unfired; 27.2 brk"); `reports/DUPER_CVES_CROSSWALK_20261104.md` 28-33 (external fork reconciled) | Keep closed. Residual is explicitly scoped: A's consumers still dereference the raw index, so a *separate* `ie_request`-corrupting primitive would turn it into an OOB r/w — a post-corruption amplifier only, never an entry point (GA G2). |
| 9 | CVE-2026-84495 (S:715) | "An app may be able to cause unexpected system termination or write kernel memory" — UAF; improved memory management | Wang Yu | **open** — examined deeply; site unlocalized | CM (whole report; §12.1 final counts: no exact site; both "plausible" rows later source-excluded); HS unresolved row (line 44); `results/cve_2026_84495_attribution_audit_2026-11-11.md`; DR §A4 (line 32: fix-revealed delta; exact A-side UAF is hypothesis; no device repro); `docs/DEVICE_TEST_84495.md`; DR §D (line 67) | XNU 13432.42.x source / KDK DWARF for the iOS core kernel to convert the `[I]` attributions into a function; or accept as unpinned (watch for public PoC/credit). The tty_ptmx and workqueue candidates are both named but neither is provably this CVE. |
| 10 | CVE-2026-112474 (S:717) | (same block as 84495) | Billy Jheng Bing Jhong and Pan Zhenpeng (@Peterpan0927) of STAR Labs SG Pte. Ltd. | **open** — examined deeply; attribution unprovable | 474 (whole: §2 workqueue UAF statically confirmed on both OSes; §4 sandbox reachability negative); HS contradicted row (35) + unresolved row (45); DR §A4/A6; STATUS 13398-13399 | Source to split STAR Labs UAFs per CVE; a less-restricted device test of `wdqrace` (flavor-12 on foreign pids is sandbox-stubbed); ptmx path needs a non-sandboxed `open("/dev/ptmx")` (EPERM here). |
| 11 | CVE-2026-112698 (S:727) | "An app may be able to cause unexpected system termination" — "improved memory handling" | STAR Labs; OpenAI | **never examined** | Only inventory/group listings: CM §4 list (lines 257-259); DR C5 (line 57); HS line 52 | Initial triage/localization; needs symbols. Lifetime-shaped wording in the same credit cluster as the STAR Labs UAFs — should not stay unexamined. |
| 12 | CVE-2026-112501 (S:737) | "An app may be able to cause unexpected system termination" — race condition; improved state handling | Cem Onat Karagun | **never examined** | Only the SPTM-matching screen (IX line 26: "closest in mechanism …, but Apple's stated impact is termination-only" — a rejection as *our* defect, not an examination of 112501); plus inventory lists; DR C5 | Initial triage; race-class localization. |
| 13 | CVE-2026-112476 (S:747) | "An app may be able to cause unexpected system termination" — OOB read; improved bounds checking | Arnold Cartagena; Matt Suiche (@msuiche) of Tolmo | **closed** — examined, localized, deprioritized | HS Supported row (line 25: `_m_sum16`/`_m_adj_sum16` endpoint/chain checks; "read-bounds hardening, not evidence of a general kernel read or write primitive"); CT lines 239/279 (attribution CVE-2026-112476, deprioritized); CM §3.2/§4; KR #83 | Closed; no action (bounded read-bounds class, no chain value claimed). |
| 14 | CVE-2026-112665 (S:757) | "An app may be able to determine kernel memory layout" — info disclosure; improved state management | Will Estes | **open** — examined (screening only); unlocalized | HS unresolved row (line 51); `results/iohid_caps_oob_exact_pair_2026-11-10.md` 107-110 ("still has no localized function or caller; must not be relabeled as 112665"); DR C4 (line 56); STATUS 10056-10058; `results/defensive_unpatched_audit_27.2_2026-11-14.md` 114-122 | A dedicated search of the core-kernel delta for a layout/state-management disclosure fix (symbols/source), or an external writeup naming it. **This is the leak half of a chain** and has had no localization attempt beyond the IOHID-pair disambiguation. |
| 15 | CVE-2026-112624 (S:767) | "An app may be able to bypass Privacy preferences" — improved checks | Jerry L. Knot | **never examined** | Only inventory lists: DR C5 (line 57); CM §4 list. (One numeric false positive in `results/race_online_2026-11-04.txt` — a timestamp containing the digit run "112624" — is not a reference.) | Initial triage; lowest priority unless the privacy bypass crosses a kernel boundary. |

## 2. Gaps — unexamined / only-partially-examined, ranked

Ranking = residual chain value (advisory impact class × surface class, tempered by examination depth). "Write/corrupt kernel memory" ≥ type confusion ≥ COW/integrity ≥ layout leak ≥ operation-only/DoS ≥ privacy.

1. **CVE-2026-84495 (+112474)** — advertised "write kernel memory" UAFs; the single most chain-worthy pair in the bucket. Deepest-examined entry in the corpus, yet **no CVE→function pin exists**: the only two ownership-shaped candidates were source-excluded, the remaining 87 "escalated" + 182 "unresolved" rows are unattributed, and both named re-homings (tty_ptmx `[I]`; `_fill_procworkqueue`/`_workq_exit` statically confirmed but CVE-identity unprovable) are negative or unproven on-device. The exact 84495 site could still be any of the unattributed rows. *Needed: XNU source/KDK DWARF for the iOS core kernel; else accept as unpinned.*
2. **CVE-2026-112517** — UAF explicitly credited as able to "corrupt kernel memory"; coverage is a single cluster-hypothesis line that was later re-homed to 112514, leaving 112517 with no site, no test, no exclusion. Highest-impact near-uncovered item.
3. **CVE-2026-112514** — "corrupt kernel memory" UAF; fix delta is real `[O]` but the CVE attribution is `[I]` and only the app-reachable branch was falsified; the privileged interface-detach path was never tested.
4. **CVE-2026-65350 + CVE-2026-112679** — "corrupt kernel memory" UAFs; cluster-level negative `[O/I]` only; per-CVE function assignment never proven (STAR Labs UAFs cannot even be separated from each other with the stripped image).
5. **CVE-2026-112606** — type confusion (classic r/w enabler); only screened for bound-constant/type-tag deltas; unlocalized, carried as C5 review debt.
6. **CVE-2026-112576** — COW/memory-integrity; the 10 VM/COW rows are explicitly declared inseparable per function, so no row can be attributed or excluded. "Unexpected changes to copy-on-write memory" is write-adjacent and should not be treated as covered.
7. **CVE-2026-112665** — "determine kernel memory layout" — the KASLR/layout leak that is the lab's own stated chain prerequisite (GA G1 OPEN branch; HS G8). Explicitly unlocalized; the only related work was disambiguating it *away* from the IOHID caps pair. No search for its actual fix appears anywhere.
8. **CVE-2026-112516** — UAF, complete silence: zero localization, zero hypothesis, zero test. The clearest case of a CVE the lab has silently assumed is covered (it never was).
9. **CVE-2026-112698** — "improved memory handling" from the STAR Labs/OpenAI credit cluster; never examined. Lifetime-shaped wording deserves at least a triage.
10. **CVE-2026-112501** — race condition; never examined (only a rejection as *our* SPTM defect).
11. **CVE-2026-112624** — privacy bypass; never examined; lowest memory-corruption signal.

**Structural gap (the umbrella finding):** 87 escalated + 182 unresolved A446→B119 core-kernel rows remain unattributed to any CVE (HS 78-93; CM §12). The never-examined CVEs (112516, 112698, 112501, 112624) and the unlocalized partials (112517, 112606, 112576, 112665) all live inside that mass. Until the image is symbolicated (or source-matched), none of these can be closed per CVE from binaries alone — the blocker named in every relevant artifact is `com.apple.kernel` stripped (`nsyms=0`) (CM §7; `results/defensive_unpatched_audit_27.2_2026-11-14.md` 114-122).

**Closed for contrast (do not re-open without new evidence):** CVE-2026-112507 (entry-point branch closed, residual = amplifier only) and CVE-2026-112476 (localized read-bounds). Out of bucket but adjacent: CVE-2026-112477 (IOSurface kext; the `results/iosurface_112477_krw_attempt_2026-11-24.md` six-route closure is about that kext entry, not a Kernel CVE) and CVE-2026-112515 (IOHIDFamily kext entry).

## 3. Notes

- All statuses above are **coverage dispositions**, not exploitability claims; no kread/kwrite is asserted for any CVE, and the standing readiness record (`kread backend: NONE`, `kwrite backend: NONE`) is unchanged.
- Row order follows the snapshot; the two multi-CVE entries are kept adjacent so the 13-entry structure remains visible.
- The "Additional recognition → Kernel" block (S:1561-1563) names STAR Labs, Dhiyanesh Selvaraj, and Tristan Madani with no CVE and is not an entry.
