# Sub-CVE strict triage — CVE-2026-112516 / -112698 / -112501 / -112624

**Date:** 2026-11-27 · **Scope of scan:** `results/ reports/ docs/` (94,949 files, 37.0 GB), plus strict-pattern spot checks of the rest of the repo.

**Trigger:** an earlier triage step ran `grep -rl "<6-digit CVE number>" results/ reports/ docs/` and reported absurd coverage counts (1846 / 1037 / 887 / 1256 files). Those counts are almost entirely substring false positives — a bare 6-digit run also matches hex/decimal dumps, telemetry counters, float timings and 64-bit addresses.

**Verdict up front:**

- **Corrected strict counts: 4 / 4 / 5 / 4 files** — and every one of those files is an *inventory or status artifact*, not an analysis.
- **No local analysis exists for any of the four CVEs.** No fix localization, no named subsystem, no hypothesis test, no device run, nothing closed. A clean "no local analysis exists" for all four.
- Under the standing filter ("if its a DOS then forget it we only need vulns that will help get to kernel or a write/read"): **all four are out** — three are DoS-worded ("unexpected system termination"); 112624 is a privacy bypass with no kernel read/write signal.

---

## 1. Loose vs strict counts (corrected)

| CVE | loose `grep -rl "<digits>"` | strict `grep -rl "CVE-2026-<digits>"` | loose-only | FP share (loose-only/loose) |
|---|---:|---:|---:|---:|
| CVE-2026-112516 | 1847 | **4** | 1843 | 99.8% |
| CVE-2026-112698 | 1037 | **4** | 1033 | 99.6% |
| CVE-2026-112501 | 887 | **5** | 882 | 99.4% |
| CVE-2026-112624 | 1256 | **4** | 1252 | 99.7% |

Earlier report said 1846 / 1037 / 887 / 1256. Three reproduce **exactly**; 112516 differs by +1 (tree churn between runs — `results/BUG_INVENTORY_2026-11-27.md` (08:35) and `results/cve_112665_leakfix_search_2026-11-27.md` (08:42) were both written today and contain the bare number; the delta is immaterial — strict result is 4 either way).

**Tooling cross-validation (not one grep's word):**

- ripgrep 15.2 full scan — ~9 s per number.
- Literal BSD `grep -rl` full scan, parallelised via `xargs -P` — **112516=1847, 112698=1037, 112501=887, 112624=1256, with byte-identical file sets to rg on all four patterns** (`comm` diff empty), and the strict union (all four strict patterns in one literal-grep scan) = **5 files**, exactly the §3 set. A *serial* run of the naive command was observed still executing after **20+ minutes** on this tree — the naive approach is not just wrong, it is impractical.
- Variant-spelling scan (`CVE[-_ ]?2026[^0-9]{0,3}<digits>`, case-insensitive, digit boundary): still 4/4/5/4 — no references hide under other spellings.
- Repo-wide strict scan outside the three dirs ('kern rw', `research_notes`, `lab`, `.analysis`, …): **0 genuine hits**. The only extras were this task's own scratch script and one dangling `.git/lost-found` blob — a pre-correction copy of the 11-24 matrix, same "never examined" verdict.
- Digit-boundary collision check (`CVE-2026-<digits>[0-9]`): none — no longer-CVE-ID substring traps.

**Scope caveats:** loose + strict counts cover `results/ reports/ docs/`; other top-level dirs were checked with the strict pattern only; bare-number middle-tier review (§4) was restricted to the three dirs.

## 2. Concrete demonstration — what the loose matches actually were

The mechanism: a 6-digit CVE number is a short digit run; any decimal **address, wait-event id, counter or float** contains it. The tree is full of those: ~75k `.ips` crash/telemetry reports, 6.6k `.ndjson`, lab logs, sweep JSONs. Verified by byte-offset extraction (`extract_fp_contexts.py`):

| CVE | File (sample) | Actual matched content | What it is |
|---|---|---|---|
| 112516 | `results/crashpull_2026-11-18/Retired/panic-full-2026-11-17-072702.0002.ips` | `"waitEvent":[1,1384863112516914507]` | thread wait-event id (`...312516...`) |
| 112516 | `.../devruns/amb/panics_post/Analytics-2026-11-18-180004.000.ips.ca.synced` (×167 devrun copies) | `"first_value_jse_idle_time":43112516` | analytics perf counter |
| 112698 | `results/crashpull_2026-11-18b/panic-full-2026-11-18-141238.0002.ips` | `"waitEvent":[1,11269817941706247763]` | wait-event id |
| 112698 | `results/krw_deep_2026-11-24/mem_write_sweep-fixed.json` | `"site": 18446744005161126984` | 64-bit address, serialized as decimal |
| 112501 | `results/crashpull_2026-11-18b/panic-full-2026-11-18-141444.0002.ips` | `"waitEvent":[1,11250176210862418903]` | wait-event id |
| 112501 | `results/krw_probe_2026-11-11a/live_battery.log` | `owner: destroy-with-requests loops=1112501` | loop counter |
| 112624 | `results/crash_pulls_2026-11-12/panic-full-2026-11-11-230525.0002.ips` | `"lastRunTime":50866.024112624997` | float uptime |
| 112624 | `results/race_online_2026-11-04.txt` | `"ts_fire":48099.244112624998` | float timestamp in report JSON |
| 112624 | `results/autonomous_root_5h_20261104_210435.log` | `sleep=0.10564062499906868` | float timing |

Loose-only composition: 112516 = 1667 `.ips` + 167 `.synced` + 9 `.md`; 112698 = 1024 `.ips` + 7 `.md` + 2 `.json`; 112501 = 873 `.ips` + 6 `.md` + 2 `.log` + 1 `.out`; 112624 = 1242 `.ips` + 7 `.md` + 1 `.log` + 1 `.out` + 1 `.txt`. I.e. **90–97% of loose hits are raw device telemetry**, and — importantly — **most of the remaining text files are NOT false positives**: they are genuine CVE references that write the bare number without the `CVE-2026-` prefix. Strict matching alone therefore undercounts genuine references (~9–10 reviewable text files per number vs 4–5 strict).

## 3. Strict tier — the only files that actually spell "CVE-2026-…"

| CVE | Strict files (and nothing else) |
|---|---|
| 112516 (4) | `reports/apple_ios_27.2_security_content.snapshot.txt` · `results/kernel_cve_list_authoritative_2026-11-24.json` · `results/kernel_cve_matrix_2026-11-24.md` · `results/unattributed_fixes_hunt_2026-11-25.md` |
| 112698 (4) | same four as 112516 |
| 112501 (5) | same four + `reports/IOS27.2_advisory_crossref.md` |
| 112624 (4) | same four as 112516 |

None of these is an analysis: the snapshot is Apple's advisory text; the JSON is the authoritative CVE list; the matrix and unattributed-fixes-hunt are reconciliation inventories; advisory_crossref uses 112501 only to *reject* it as a match for this lab's SPTM/DART defect.

## 4. Middle tier — unprefixed but genuine references (still not analysis)

Text-file references found by bare-number review (`tools/cve_scan_strict.sh --bare`), by CVE:

- **112516:** `reports/IOS27.2_advisory_crossref.md` L28 · `results/BUG_INVENTORY_2026-11-27.md` L80 · `results/PROGRESS_MAP_2026-11-25.md` L59 · `results/cve_112665_leakfix_search_2026-11-27.md` L13 · `results/cve_2026_84495_2026-11-10.md` L54,56,122,281 · `results/cve_2026_84495_candidate_matrix_2026-11-10.md` L258,275 · `results/cve_hypothesis_status_2026-11-11.md` L52 · `results/kernwrite_rerank_2026-11-05.md` L31 · `results/unresolved_delta_review_27_0_1_vs_27_2_2026-11-16.md` L57
- **112698:** advisory_crossref L28 · BUG_INVENTORY L81 · cve_112665 L14 · cve_2026_84495 L54,56 · candidate_matrix L258 · cve_hypothesis_status L52 · unresolved_delta_review L57
- **112501:** advisory_crossref L26 · BUG_INVENTORY L82 · cve_112665 L15 · cve_2026_84495 L55,56 · candidate_matrix L258 · cve_hypothesis_status L52 · unresolved_delta_review L57
- **112624:** advisory_crossref L28 · BUG_INVENTORY L83 · cve_112665 L16 · cve_2026_84495 L55,56 · candidate_matrix L259 · cve_hypothesis_status L52 · unresolved_delta_review L57

Every one is a list row, a status row, or a rejection note. No such file localizes a fix, names a function or subsystem for the CVE, or reports a test.

## 5. Ground truth (authoritative local source)

From `results/kernel_cve_list_authoritative_2026-11-24.json` (iOS 27.2 Kernel bucket, 13 entries / 17 CVEs) + description lines from `reports/apple_ios_27.2_security_content.snapshot.txt`:

| CVE | Entry / pairing | Impact (verbatim, authoritative JSON) | Advisory description (snapshot) | Credits (verbatim) |
|---|---|---|---|---|
| 112516 | entry 5, paired with 113987 | "An app may be able to cause unexpected system termination" | "A use-after-free issue was addressed with improved memory management." | greenbynox, an anonymous researcher |
| 112698 | entry 9 | "An app may be able to cause unexpected system termination" | "The issue was addressed with improved memory handling." | Billy Jheng Bing Jhong and Pan Zhenpeng (@Peterpan0927) of STAR Labs SG Pte. Ltd., OpenAI |
| 112501 | entry 10 | "An app may be able to cause unexpected system termination" | "A race condition was addressed with improved state handling." | Cem Onat Karagun |
| 112624 | entry 13, paired with 112522 | "An app may be able to bypass Privacy preferences" | "This issue was addressed with improved checks." | Jerry L. Knot |

(Pairs' credits, for completeness: 113987 → Wang Yu, Aswin Kumar Gokulakannan; 112522 → Eliya M., Viacheslav Radiukov, Tristan Madani (Talence Security), Robert Tran.)

## 6. Coverage assessment — what the corpus actually says per CVE

**CVE-2026-112516 — no local analysis exists.** The strongest thing in the corpus is a *candidate* raised in `unattributed_fixes_hunt_2026-11-25.md` (L173–193): the D6 AppleH11ANEInterface refcount/lifetime overhaul as the best app-reachable lifetime fix with no closed CVE, secondary D5 IGMP/MLD (greenbynox is co-credited on 112514 and 112516). Both are `[I]`-grade, neither proven. `PROGRESS_MAP` L59 records it as the one kernel CVE still unattributed. Matrix row 6 (L67): "never examined … zero localization, zero hypothesis, zero test."

**CVE-2026-112698 — no local analysis exists.** Matrix row 11 (L72): "never examined", only inventory listings; "improved memory handling" from the STAR Labs/OpenAI cluster "should not stay unexamined." `unattributed_fixes_hunt`: **could not** uniquely attribute it to any delta. No subsystem named, no hypothesis, no test.

**CVE-2026-112501 — no local analysis exists.** The only substantive mention is `IOS27.2_advisory_crossref.md` L26: closest to the lab's SPTM/DART Dekker race *in mechanism*, but "termination-only — it does not match a stale-DMA-translation window whose expected payoff is kernel memory read/write" → rejected as a correspondence with *our* defect. It has never been examined as itself.

**CVE-2026-112624 — no local analysis exists.** Matrix row 15 (L76): "lowest priority unless the privacy bypass crosses a kernel boundary"; `BUG_INVENTORY` L83: "lowest memory-corruption signal"; screen table (cve_112665 doc L16): "No — no memory-corruption signal." Its only non-inventory "reference" was a numeric FP (race_online timestamp, §2).

## 7. Classification under the standing filter

Standing filter (verbatim): *"if its a DOS then forget it we only need vulns that will help get to kernel or a write/read."*

| CVE | Classification | Driving wording |
|---|---|---|
| 112516 | **(b) DoS-only / not useful** | "An app may be able to cause unexpected system termination" (UAF-class description, but termination-worded impact = DoS per the filter) |
| 112698 | **(b) DoS-only / not useful** | "An app may be able to cause unexpected system termination" |
| 112501 | **(b) DoS-only / not useful** | "An app may be able to cause unexpected system termination" |
| 112624 | **(b) not useful for this goal (not DoS)** | "An app may be able to bypass Privacy preferences" — no memory-corruption or kernel-boundary signal; only possibly a chain auxiliary, it does not itself get to the kernel or a read/write |

Cross-check: `results/cve_112665_leakfix_search_2026-11-27.md` reached the same disposition independently ("all out under the stated filter"); the RW-relevant kernel CVE in this advisory is **112665** (layout disclosure — the read/leak half), not any of these four.

Caveat stated plainly: these are Apple's stated impacts, and Apple sometimes words a memory-corruption bug as "termination". The stated impact wording is the only reliable classifier available locally; if the DoS-exclusion rule were ever relaxed, 112516 (UAF) is the first candidate to revisit.

## 8. Explicitly still unexamined

1. **All four CVEs:** fix localization in the 24A446→24B119 core-kernel delta — never attempted.
2. **All four:** any hypothesis test or device experiment — none exists.
3. **112516:** the D6-ANE / D5-IGMP hypotheses — raised, untested, `[I]`-grade only.
4. **Structural blocker:** `com.apple.kernel` is stripped (`nsyms=0`); 87 escalated + 182 unresolved reconciliation rows remain unattributed — the four CVEs live inside that mass and cannot be closed per CVE without symbols/source.
5. **This scan's own gaps:** bare-number review restricted to `results/ reports/ docs/` (other dirs strict-only); substring search cannot find oblique references (a CVE discussed without its number); binary file bodies were not content-searched; `.git` internals not analysed (one dangling pre-correction matrix copy excepted).
6. Serial literal-`grep` re-verification: **done** — all four loose counts and the strict union (5 files) confirmed by literal BSD `grep -rl`, with identical file sets to rg. No pending verification remains for the counts in this report.

## 9. Corrected tooling (the fix)

**`tools/cve_scan_strict.sh`** (new, tested):

```
tools/cve_scan_strict.sh [--scope "<dirs>"] [--bare] <digits> [<digits> ...]
```

- **strict count** uses `CVE-2026-<digits>\b` (digit boundary; collision-checked) — this is the only sound "coverage" query.
- `--bare` prints the loose-only *reviewable text* files (telemetry `.ips`/`.synced`/binaries excluded) with their matching lines — the middle-tier review queue, so unprefixed references aren't silently lost.
- Verified output: 112516 → strict 4, loose 1847; 112624 → strict 4, loose 1256 (files as in §1/§3).

**Rule going forward: never cite a bare-digit count as coverage evidence. The coverage unit is (strict match list) + (middle-tier review).**

## Appendix — reproduction artifacts

- Workspace: `.zwork/sub_cve_strict_2026-11-27/` — `loose_*.lst`, `strict_*.lst`, `grep_full_*.lst` (literal-grep runs), `attribute.py`, `attribute_summary.json`, `loose_match_lines.tsv`, `extract_fp_contexts.py`, `validate_grep.sh`.
- Counts reproduced with: `rg -l --no-messages -uuu -a "CVE-2026-<n>\b" results reports docs` (strict) and `rg -l --no-messages -uuu -a -F "<n>" results reports docs` (loose); literal grep: `find results reports docs -type f -print0 | xargs -0 -P 12 -n 400 grep -l -F "<pattern>"`.
