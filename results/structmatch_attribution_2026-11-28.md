<!--
[INPUT]: depends on the cached binary fingerprints (/tmp/structmatch_binary.json,
         structmatch.py Phases 1-2), the xnu source tree at
         sptm-resources/lab/tmp_work/xnu-12377.121.6, the verified
         A446-vs-B156 kernel delta report, the B156 kernelcache at
         .analysis/27.2.1_24B156/verified_extract/24B156__iPhone14,6/, and the
         taint-candidate addresses from the cdevsw front receipt.
[OUTPUT]: records the completed structural matching pipeline (cstring table,
          reference scan, source parser, overlap matching, validation),
          the panic-suffix normalization finding, the validated known-pair
          table, the B156 delta-cstring localization (26/63 referenced,
          25/63 neighborhood-voted into A446 functions), and the corrections
          it makes to two earlier taint-candidate labels.
[POS]: analysis receipt for the structural matching front. It performs no
       device interaction and claims no kernel primitive; it is the
       symbolization layer over the closed taint and delta fronts.
-->

# Structural function matching + B156 delta attribution (2026-11-28)

**Target:** com.apple.kernel, iOS 27.0.1 `24A446` (iPhone14,6) vs `24B156`.
Source tree: `sptm-resources/lab/tmp_work/xnu-12377.121.6` (1222 .c files
after pruning tests/tools/dot-dirs). All work host-side; no device interaction.

## 1. Core implementation

### 1.1 Pipeline (three tools, all in lab/kc)

| tool | role | scale |
|---|---|---|
| `structmatch.py` | Phase 1-2: cstring table (16868), adrp+add/ldr reference scan over 20878 functions | cached to /tmp/structmatch_binary.json |
| `structmatch2.py` | Phase 3-5: source literal extraction, overlap matching, probes, attribution | 2015 source functions, 7003 matches |
| `structmatch_delta.py` | B156 delta-cstring localization: cstring VAs in B156, single-pass add-imm12 index over __TEXT_EXEC, per-string adrp+add reference lookup, A446 neighborhood voting | 26/63 added strings referenced, 25/63 voted |

### 1.2 The blocking finding: panic-suffix concatenation

Source literals did not compare equal to binary cstrings because assertion and
panic macros concatenate ` @%s:%d` onto the literal at compile time:
source `panic("KNOTE() called concurrently on knote %p", kn)` produces the
binary string `KNOTE() called concurrently on knote %p @%s:%d`. Every
assertion-style string therefore matched as a *prefix* only. The fix is
`match_key()` — strip a trailing ` @%s:%d` on both sides before comparing.
This one change moved extraction from 989 to 2015 source functions and
matches from 4430 to 7003.

### 1.3 Parser rewrite

The first Phase 3 parser was O(n²) per file: false function candidates
(`switch (x)`, `if (...) {`) each triggered an unbounded brace scan to EOF
when comments unbalanced the depth counter. structmatch2.py replaces it with
a single linear depth pass per file (comment-stripped), plus an early-out
that skips files with no binary-key literal hits (855 of 1222 skipped). Full
run: under 2 s, vs >500 s (killed) before.

### 1.4 Validation — 8 known pairs, all score 1.0

| source | binary | score |
|---|---|---|
| knote_post (kern_event.c:637) | 0xfffffff00a71c5f0 | 1.0 |
| knote_lock_ctx_find (kern_event.c:471) | 0xfffffff00a71e8d8 | 1.0 |
| kalloc_type_create_zone_for_size (kalloc.c:1322) | 0xfffffff00aa6d19c | 1.0 |
| bpf_release_d (bpf.c:776) | 0xfffffff00a45d640 (+2 more) | 1.0 |
| igi_free (igmp.c:606) | 0xfffffff00a5b297c | 1.0 (4/4 strings) |
| rtrequest_common_locked (route.c:1435) | 0xfffffff00a4bced8 | 1.0 |
| mac_policy_register (mac_base.c:453) | 0xfffffff00aa3894c | 1.0 |
| sched_edge_pset_cumulative_count_incr (sched_clutch.c:1223) | 0xfffffff00a262e00 | 1.0 |

Cross-tool consistency: the B156 delta votes (an independent path — string
reference scan in the B156 image) landed on 0xfffffff00a5b297c (`igi_free`),
0xfffffff00a4bced8 (`rtrequest_common_locked`), and the bpf cluster — exactly
the functions structmatch2 matched at 1.0. Two independent derivations agree.

## 2. B156 delta attribution

63 cstrings were added in B156's com.apple.kernel. 26 are referenced by
B156 `__TEXT_EXEC` code (adrp+add confirmed); 25 carry an A446 neighborhood
vote. Anchored rows (the vote function is independently identified by its own
name strings) vs proximity rows (window votes only, weaker):

Anchored:
- `%s: d_from/d_to detach pending error %d` -> bpf.c cluster (`bpf_release_d`/`bpf_setup`)
- `%s: mbuf %p len (%u) < off+len (%u+%u) @%s:%d` -> nx/pkt filter path (votes 0xa7bf54c, `sosend`-adjacent)
- `_inm->inm_dtlecnt != 0`, `_dtlecnt != 0` -> `igi_free`/`igi_remref` (igmp.c), mld6.c cluster
- `ifnet_detach failed: %d @%s:%d` -> `ipsec_nexus_ifattach` (if_ipsec.c:1772)
- `rt_setgate`, `size <= sdl->sdl_alen` -> route.c cluster (`rtrequest_common_locked` votes; the sdl_alen function itself has no A446 counterpart — new B156 check)
- `iptap != NULL`, `pktap != NULL` -> iptap.c/pktap.c cluster

Proximity-only (no source match in A446 — B156-new code or unresolvable):
`com.apple.private.verified-jit-mode` (0xa24b804 area), `com.apple.security.cs.debugger`
(0xa278210 area — AMFI policy evaluation), `VM entry %p lock shared lock overflow`
(0xaa795b8 area — VM map), `nx_netif_filter_pkt_to_*` (0xa895d70), `size <= sdl->sdl_alen`
(0xa4bab0c), iBoot DRAM-size assertions (0xaa7a7ec/0xa3aa454 boot paths),
`necp_set_socket_resolver_signature_from_parameters` (0xa560d44, zero votes — fully new).

37 of 63 added strings have no reference found: mostly the digit-table log
strings, build-path strings (`/Library/Caches/com.apple.xbs/...`), and
strings referenced from data tables rather than adrp+add. The source tree
predates B156: a text search confirms the networking strings
(`d_from detach pending error`, `rejecting AF_LINK gateway`) do not exist in
xnu-12377.121.6, so source-side attribution of those rows is impossible —
only the binary neighborhood identifies them.

## 3. Corrections to earlier taint-candidate labels

The window-vote pass contradicts two labels carried since the cdevsw front:

| address | earlier label (memory/§805-§814) | this tool says | confidence |
|---|---|---|---|
| 0xa262e00 | flag-bitmap cluster | **CONFIRMED** `sched_edge_pset_cumulative_count_incr` — its own panic string is in the function | exact (own strings + probe 1.0) |
| 0xa25a6d8 | EVFILT_PROC/SIGNAL kevent registration | containing fn 0xa25a6a0..0xa25a808 has no strings; nearest string-anchored neighbors are `processor_wait_for_start`/`processor_boot`/`processor_doshutdown` (osfmk/kern/processor.c + machine.c) | proximity only — the kevent label needs re-verification against the audit JSON paths |
| 0xa4492e4 | kalloc_type_impl zone-index bookkeeping | containing fn 0xa4492e4..0xa449770 has no strings; neighbors are `remove_watcher`/`is_ignored_directory`/`add_fsevent` (bsd/vfs/vfs_fsevents.c) | proximity only — the kalloc_type label is likely wrong |

All three remain bounded-by-analysis candidates; the correction changes
*where* they live, not the closed verdict (0 unbounded stores).

## 2. Classification

```text
structural matcher built:          YES — validated on 8/8 known pairs at 1.0
cross-tool consistency:            YES — B156 votes agree with A446 matches
B156 delta strings localized:      26/63 referenced, 25/63 voted
taint-candidate label corrections: 1 confirmed, 2 flagged for re-verification
kernel R/W primitive:              NOT DEMONSTRATED (unchanged — this front is analysis-only)
```

## 3. Taste self-check

- Every probe score, vote count, and address is tool output re-printed here,
  not memory.
- The anchored/proximity split is explicit; nothing proximity-derived is
  stated as fact.
- The two contradicting earlier labels are flagged as *flagged*, not silently
  overwritten — the audit JSON paths should confirm or refute before the
  next STATUS note treats them as settled.
- No device was touched; no build or install happened this front.

## 4. Suggestions for improvement

1. Re-verify 0xa25a6d8/0xa4492e4 against `/tmp/ioctl_taint_fo2.json` recorded
   paths — the audit's own dispatch chains decide which label survives.
2. Phase 2 rescan with literal-pool `ldr x, [pc-rel]` support would lift the
   5778/20878 function coverage and attribute the no-strings functions.
3. The 37 unreferenced delta strings need a data-reference pass (os_log
   tables, `__kalloc_var`) rather than adrp+add.

