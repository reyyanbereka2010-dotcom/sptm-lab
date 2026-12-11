# Sub-audit: FN/FP correctness of the test tooling + positive-control inventory

Date: 2026-11-27
Scope: every detector that contributed a verdict to the kernel-RW negative
(device tools in `JBApp/NECPProbe.swift`, `KFuzz.c`; static scanners in `lab/kc/`).
Method: source read + line-level citations; one scanner re-run
(`sockopt_handler_scan.py`, re-ran read-only, reproduced 14,026 — output kept at
`~/.hermes/cache/scratch/toolaudit/sockopt_scan_out.txt`); XNU source cross-checks
against `~/sptm-resources/lab/tmp_work/xnu-12377.121.6` and `xnu-main`.
Everything marked **UNVERIFIED** needs the device (or a raw log that was never
kept) to settle; nothing in this section was fabricated.

App sources under `~/.hermes/cache/scratch/spby_verify/src_heap/JBApp/` were read
only (another workstream is editing them; line numbers as of this audit).

---

## 1. Master table

| # | Tool | What it actually detects (the oracle) | Positive control? | Main FALSE-NEGATIVE mechanism | Main FALSE-POSITIVE mechanism |
|---|------|----------------------------------------|-------------------|-------------------------------|-------------------------------|
| 1 | `socksweep` | Kernel write past caller-declared `optlen` on getsockopt, via 0xAA tail canary in a 512-B buffer | **No** | Discovery accepts only options that answer a 4-byte all-zero getsockopt on an *unconnected* socket; EINVAL/EFAULT returns are discarded → the entire "needs a specific buffer shape/content/state" class is never canary-tested. Discovery is getsockopt-only, so set-only options never enter the setsockopt size sweep either. Canary rungs stop at declared=511 (`guard L < BUFSZ`); phase 3 is a crash test only. | Low, but the checker also flags `r==0 && len>L` (reported size larger than declared) even when no byte past L changed — a handler that clamps its copy but reports the true size would be flagged. Zero occurrences observed. |
| 2 | `cmsgsweep` | Kernel write past caller-declared `msg_controllen` (0xAA tail canary); hostile `cmsg_len` is crash-only | **No** | The only cmsg-bearing message is sent once *before* the loop; the re-arm (line 347) sends `data` with `send()`, a plain data message with **no control data**. Any iteration that follows a re-arm cannot have kernel cmsg-writing to detect. PKTINFO re-arm (line 408) `sendto(fd,…nil,0)` on an unconnected socket is likely EDESTADDRREQ (UNVERIFIED). Net: the "clean on 50 sizes" is at best the L=0 rung on each of 3 paths. Coverage: no TCP, no connected sockets, 1 cmsg type per path. | Basically none observed; the hostile-len phase has no oracle at all (absence of panic ≠ absence of corruption). |
| 3 | `leakhunt` | Marker provenance (16-B marker sprayed via xattr, freed; scan all copy-out buffers) + past-length canary on sysctl/proc_pidinfo/getfsstat/getattrlist | **No** | **Structural FN that actually occurred**: proc_info routed through libproc `proc_pidinfo`, which hard-codes callnum=2 (`libproc.c:101-105`; `PROC_INFO_CALL_PIDINFO=0x2`), so the callnum=9 (PIDRUSAGE) bug was unreachable. Past-length check keys on *returned* length (`i in returned..<cap`), so a kernel that writes past declared AND updates the length is skipped; `if r <= 0 { break }` drops the callnum=9 shape entirely. Marker spray = one allocator route, 8 sizes × 12 files — no evidence it lands where copied-out structs come from. | Low: marker is a fixed literal never passed as an argument; xattr *values* don't echo in getattrlist/sysctl outputs. |
| 4 | `sysctlprobe` | Same past-declared canary oracle, walked over **2-component** MIBs: `top 0..10 × name 0..300`, declared=8, 4096-B buffer; 364 existing nodes | **No (independent firing never demonstrated)** | Only 2-level MIBs — `kern.proc.*` (4-level), `kern.procargs2`, `net.*` subtrees are not walked at all; names >300 missed; single declared rung (8); `guard r == 0` skips error returns; read direction only. | None credible: the canary check treats any deviation past declared as a kernel write, which is exactly the bug. |
| 5 | `procprobe` | Past-declared canary + marker + canary-inside-tail on **raw** proc_info callnum=9 (the `spby_proc_info_raw` bridge, syscall 336) | **Yes** — it is itself the worked positive: detector fired (17 over-writes / 144·296·464 B per flavour, ret=0), independently corroborated by the corrected KFuzz oracle (9 proc hits) | Final version is narrowed: callnum pinned to 9, pid=self, flavours {0,1,4,6}, sizes {16,64,256} — the wider 2916-call sweep's raw receipts were not preserved (only the summary in the results doc). | None observed. `canaryInside` counts 0xAA bytes in kernel data — informational, not an oracle (kernel structs may legitimately contain 0xAA). |
| 6 | `KFuzz` structured phases (sysctl/attr/proc), post-fix | "Wrote past the declared length" — watermark vs **post-staging snapshot**, measured on the buffer the length argument bounds (q=2 for sysctl) | **Partial** — the corrected oracle fired 9 true proc_info hits (callnum=9). But see FN: the fix was applied to sysctl only | **Residual FN (verified this audit)**: for `getattrlist` (kinds `{1,1,1,3,2}`) the first P_PTR is the *path* (index 0) and for `fgetattrlist` it is the *alist* (index 1 = `g_data[0]`); the guard `args[q] == g_data[b]` can therefore never hold → **PH_ATTR can never emit OVER-DECLARED**, even after the fix. The length arg (args[3]) bounds the attribute buffer (args[2] = `g_data[2]`), which is never measured. Same bug class as the fixed sysctl 768 case; second instance unfixed. Also `c->declared > 0` excludes declared=0 rungs (a write into a 0-declared buffer — the maximal instance — is missed unless it trips guards). | The 768-hit FP (staging write measured against pristine fill) — fixed by the snapshot (`g_snap`), verified in code. Residual: `kfz_tally` counts ret>=0 as ok (fine); guard trips are re-run-confirmed (`kfz_confirm_oob`) before counting — a genuine FP filter. |
| 7 | `KFuzz` `one`/`rand` | Guard-region over-writes (head/tail of the 8 KiB data region), userfault counter, crash | **No** (error-path-only by construction) | **Coverage FN, measured**: `ksysfuzz one 105` → 15,030,913 calls, **ok=0**, EBADF=6,642,126, EFAULT=1,744,765, other=6,644,022, EINVAL=0, EPERM=0. Uniform-random atoms (`kfz_gen_next` PH_ONE, line ~1152) over a hostile pool: half the fd atoms are dead (`kfz_fd_atom`), the rest split file-fd (ENOTSOCK) vs socket; level atoms never include SOL_SOCKET (0xffff) and optval/optlen atoms are nearly all hostile → a *successful* setsockopt is essentially unattainable. Error paths only; a clean one/rand verdict is near-vacuous. | None for the modes as designed; the ≥768-style FP class is avoided because declared=0 (no weak rung). |
| 8 | `ksysfuzz hits` readout (ssh side) | Non-empty hit records in the `.hits` file | N/A (readout) | Fixed: counts non-empty rows; empty file now prints `0 records (no hits)` | **Reported FP, fixed**: `omittingEmptySubsequences:false` made an empty file into "1 records". Fix present at `SSHServer.swift` ~8960-8968. |
| 9 | `byteidx_corpus_scan.py` | Unconstrained byte-load used as an indexed-access index within 10 insns, corpus-wide | **Yes** — rediscovers the verified APFS site; I confirmed the record in the artifact (`results/byteidx_corpus_scan_2026-11-27.jsonl`, 135 records; `0xfffffff009ff315c` ldr / `…3164` str, index x8) | WINDOW=10 insns; register-indexed accesses only (by design); shape not provenance; a byte index masked/conditioned outside the 10-insn window is lost; skips regions ≤ 0x1000. | Switch-dispatch tables and self-built permutation tables (known classes, documented); hits need caller/gating triage. That duty was delegated (see #11, #12) — one of which failed validation. |
| 10 | `taint_index_scan.py` | Same shape + intra-procedural taint ("index derived from an argument") | **No — validation FAILED** (`apfs_validation_site_found=False`); output artifact not even kept | Call-boundary taint reset: `bl` clobbers x0..x18, kernel objects typically arrive via an accessor call, so the register that feeds the real index is untainted → the known bug is missed (exactly why validation failed). Also: `and`/`ubfx` on any tainted reg is treated as a full bounds check (masking to a table's range is not a bounds check); `cmp xN,xM` untaints even when the compare result does not reject. | Loads from tainted bases propagate taint broadly, so the noise level is high in principle; unquantifiable because the run's jsonl was not preserved. |
| 11 | `sockopt_handler_scan.py` | Functions reading ≥3 distinct displacements {0x08,0x10,0x18,0x20} from one base register (`sockopt` struct shape) | **No** — no known-good handler was used to validate it | The shape is not unique to sockopt: any struct with fields at those offsets matches. Handlers that spill/reload the `sopt` pointer, read fewer than 3 fields, or access via multiple bases are missed (per-base counting). Does not restrict to option-dispatch machinery (network kexts). | **Severe, measured (re-run today): 14,026 candidates, 12,634 distinct function starts; 10,764 (76.7%) are `sp`-based** (ordinary stack locals at 0x08/0x10/0x18/0x20) + 78 `fp`. The list head is `com.apple.kec.pthread` stack frames. No ranking, no filtering — unusable as delivered; contributed zero usable coverage to the sockopt surface (which then rested on `socksweep` alone). |
| 12 | `find_str_refs.py` | ADRP+ADD (adjacent pair, same reg) reference to a target string in a Mach-O DSO | **No explicit re-validation** — and it produced a false zero | **Historical FN "code references: 0" on a genuinely referenced string**: the first version accepted only `immlo=0` ADRPs (top byte == 0x90); fixed to the field test (`bit31==1 && bits[28:24]==0b10000`; comment at `find_str_refs.py:79-81`, method note `results/cg_type5_patch_status_2026-11-27.md:103-106`). Residual limits: only ADRP+**adjacent** ADD pairs (any intervening insn, or ADR short form, or GOT/literal-pool reference is invisible); symbol naming falls back to `?` when `llvm-objdump --syms` fails. A printed `0` is a lower bound, never "unused". | Only the ×75%-of-ADRPs undercount (fixed). |
| 13 | `leakfix_filter.py` | "Build B adds ≥2 `stur[bh]? wzr,[x29,#-0x…]`" among the delta matcher's candidates (uninitialised-disclosure fix shape) | **No** | Signature is narrow in the regex (misses `str xzr`, `stp xzr,xzr`, `memset`-shaped clears, non-x29 frames) and only inspects `added_store` of *paired* candidates — a fix in a function the matcher didn't pair, or in the stripped core kernel, is invisible. The one hit found was a **pairing artifact** (mnemonic-multiset key paired an 85-insn PAC initialiser with an unrelated 1273-insn function, ratio 0.05 — `results/cve_112665_leakfix_search_2026-11-27.md:36-52`). | The pairing heuristic yields FPs by construction (demonstrated); any large rewrite that zeroes its own frame matches. |

---

## 2. Ranked by blast radius of a false negative

(the question: how much would an FN in this tool have hurt the conclusions drawn from it)

1. **KFuzz structured phases (post-fix)** — this is the instrument that declared the
   BSD/syscall plane negative. Its corrected oracle still cannot see over-declared
   writes in the **ATTR phase at all** (verified code path, §3.6), and excludes
   declared=0 rungs. The `attr: 0 weak_overrun` line is *partially vacuous*, and it
   sits in the same table as the real proc finding — the exact "negative only worth
   as much as the detector" situation.
2. **leakhunt** — produced "no leak observed" verdicts on the surfaces (sysctl/proc)
   it was built for, and the structural FN *actually occurred* (callnum=9 miss);
   with no positive control its silence carries near-zero information. Redeemed only
   as far as `procprobe` (which probes the same class with a working oracle) says 0.
3. **socksweep** — billed as "the strongest form of negative this lab can currently
   produce for this surface" (top-ranked app-reachable candidate). The discovery
   filter excludes the shape/content-sensitive class (see §3.1) and there is no
   positive control; an FN here = the entire remaining hope for this surface is
   silently skipped. The 327,720/357/0-canary numbers stand as *conditional*.
4. **cmsgsweep** — same class of conclusion; the re-arm flaw likely leaves ~19/20
   (SCM_RIGHTS) and ~14/15 (PKTINFO) canary rungs vacuous, and the hostile phase is
   crash-only. "Control-message surface swept clean" is much weaker than it reads.
5. **ksysfuzz `one`/`rand`** — 15M calls with ok=0; a "clean" from these modes is
   "tested nothing" (though at least it was recognised in time; the socksweep doc
   already debunked the setsockopt claim for 20k calls; the 15M number makes it
   conclusive).
6. **sysctlprobe / procprobe (narrow repro)** — secondary claims; sysctlprobe has no
   independent firing control and only covers 2-level MIBs; procprobe is the family's
   positive control but its final form is narrow.
7. **byteidx_corpus_scan** — ranking tool with a genuine positive control; FN classes
   bounded (window/shape) and documented; used to pick candidates, not to declare
   negatives.
8. **taint_index_scan** — unvalidated (failed its own acceptance test) and artifact
   not kept; any result derived from it is unsupported. Currently moot (it did not
   feed conclusions), destructive if ever quoted as coverage.
9. **sockopt_handler_scan** — produced 14,026 unusable hits and no artifact; its
   "coverage" of the sockopt surface is zero, which *redirects* the FN risk onto
   socksweep (#3). As a detector it neither contributed nor misled.
10. **find_str_refs / leakfix_filter** — localised lookups (one string, one fix
    shape); both have real FN/FP modes, but a wrong answer here costs a cycle, not a
    conclusion. Still worth the one-line fixes below.

---

## 3. Per-tool detail

### 3.1 socksweep (`NECPProbe.swift:124-251`)

Oracle: phase 2 — for each discovered (level, opt), call `getsockopt` with declared
length `L` into a 512-B buffer pre-filled `0xAA` (first `L` bytes seeded `0x5A`);
any change at index ≥ L is a violation; additionally flags `r==0 && len>L`.
Phase 3 — `setsockopt` size sweep 0…65536, every call fsynced to
`Documents/socksweep_journal.txt` **before** it runs (so a panic names the culprit).

Reported numbers (`results/socksweep_2026-11-27.md:40-55`): 4 sockets × 81,930
combos = **327,720** (8193 optnames × 10 levels per socket — arithmetic checks out);
**357 supported options** (union across sockets; per-socket 108+85+124+100 = 417 — the
doc doesn't state the union/sum relationship, minor); **0 canary violations**.

FN mechanisms (verified in code):
- **Discovery filter** (lines 169-173): records an option only if `r==0` or errno ∉
  {EOPNOTSUPP, ENOPROTOOPT, **EINVAL, EFAULT**}. An option whose getsockopt requires
  a specific declared length or buffer content (e.g. the NECP resolver-sig option
  0x1120 requires `optlen == 16` exactly — see `NECPProbe.swift:5-8`), or a specific
  socket state, is dropped here and **never canary-tested nor size-swept**. EFAULT
  in particular is exactly the symptom of a handler copying out *more* than the
  4-byte probe (copyout crossing the allocation edge) — i.e. the bug class itself is
  filtered as "not supported".
- Discovery is **getsockopt-only**, but its result set drives the **setsockopt**
  sweep (line 225) — a set-only option that getsockopt rejects with EINVAL is never
  size-swept at all.
- Phase 2's declared lengths stop at 511: `guard L < BUFSZ` (line 182) silently
  skips SIZES entries 512/1024/4096 — 26 rungs run, not the 29 the result doc claims.
- Phase 3 is explicitly a crash test (doc lines 59-61) — a silent heap corruption
  that survives remains invisible.

FP mechanism: `r==0 && len>L` flags a "declared-size inflation" as an over-write
even with `wroteBeyond < 0` (a real getsockopt should set `*optlen` ≤ buffer size, so
defensible — but it is a second, weaker oracle riding the same flag). Zero hits, so
no observed FP.

Positive control: **none** — the canary checker never fired during the run, and no
demonstration exists that it *would* fire. Cheapest control: reuse the already-proven
bug from procprobe — inside `SockSweep.run`, before leaving, call
`spby_proc_info_raw(9, getpid(), 6, 0, canaryBuf, 16)` on a buffer pre-filled 0xAA
and assert the same comparison reports `firstChanged == 16`; that proves the
checker fires on a known over-write *in the same build*, after which silence on the
swept options means something. (One on-device run, no new infrastructure; the
bridge and the bug both already exist.)

Judgment on "how much the discovery filter undermines the negative": materially for
one class, cosmetically for the rest. The sweep is strong evidence about options that
answer a 4-byte zero-blob getsockopt on an unconnected socket (417 option-socket
pairs) and about crash-freedom of the setsockopt copies it reached. It is **not**
evidence about options requiring shape/content/state — which is precisely where a
bounds bug hides. The honest summary is "no over-write among the discoverable
options", not "the socket-option surface is clean". How many options fell in the
EINVAL bucket cannot be quantified: no raw discovery log was retained
(**UNVERIFIED**).

### 3.2 cmsgsweep (`NECPProbe.swift:267-453`)

Oracle: same canary on `recvmsg` (`msg_controllen = L` vs 512-B 0xAA buffer), on
three paths (SCM_RIGHTS socketpair, IPv4/IPv6 loopback UDP PKTINFO); hostile
`cmsg_len` send sweep journaled (crash test only).

FN mechanisms (verified in code):
- **The re-arm never re-attaches the control message.** The single cmsg-bearing
  `sendmsg` happens once before the loop (line 309-319). The loop's only re-arm
  (line 347) is `send(a, data, 32, 0)` — a plain send. So at most the first
  iteration (L=0) ever had kernel cmsg-writing in front of the checker; every later
  iteration either sees nothing (EAGAIN) or a plain message. "Clean on 20 sizes" is
  therefore compatible with "nothing was tested at sizes ≥ 1". (Kernel
  message-consumption semantics at L=0 — UNVERIFIED on device; the design flaw holds
  regardless.)
- PKTINFO re-arm (line 408) `sendto(fd, [0x55], 1, 0, nil, 0)` on a bound-but-
  unconnected socket — expected EDESTADDRREQ, so its later rungs are likely dead
  too (**UNVERIFIED**; the journal should contain the `resend …` lines —
  recommend pulling `Documents/cmsgsweep_journal.txt` next device session; absence
  of resends would disprove this).
- Coverage: one cmsg type per path; no TCP; no connected socket; no SCM_CREDS
  receive test (only send-side hostile len).
- Part 3 detects only panics — a kernel that silently mis-parses a hostile
  `cmsg_len` is invisible.

FP mechanism: none observed; part 3's absence-of-panic result is vacuous, not false
positive.

Positive control: **none**. Cheapest control: (a) assert per-iteration that
`got > 0` **and** that a cmsghdr is present (`CMSG_FIRSTHDR`-walk with a large
controllen) while re-arming with a fresh `sendmsg` each iteration — the assertion
itself proves the test is exercising cmsg-writing; (b) run the canary comparator
over the proc_info callnum=9 over-write (shared control, as §3.1).

### 3.3 leakhunt (`NECPProbe.swift:474-622`)

Oracle: (1) marker provenance — 16-B marker `LKMRK7f31d0c4e9a2` sprayed as xattr
value on 8 sizes × 12 files, freed via `unlink`, then five copy-out surfaces are
scanned for the marker; (2) past-length canary on sysctl KERN_PROC_ALL / KERN_PROCARGS2
and proc_pidinfo caps.

FN mechanisms:
- **The documented, actual FN**: proc_info is routed through libproc's
  `proc_pidinfo` (`c_proc_pidinfo`, `SSHServer.swift:332-333`). XNU's libproc
  hard-codes the call number: `__proc_info(PROC_INFO_CALL_PIDINFO, …)`
  (`xnu-12377.121.6/libsyscall/wrappers/libproc/libproc.c:101-105`;
  `PROC_INFO_CALL_PIDINFO = 0x2`, `bsd/sys/proc_info_private.h:280` — same shape in
  `xnu-main`). The bug is in **callnum=9 (`PROC_INFO_CALL_PIDRUSAGE`, line 287)**,
  which no libproc entry point issues *with a length* — `proc_pid_rusage()` passes
  `buffersize=0` (`libproc.c:138-141`). leakhunt therefore could not have found it
  by construction. Not a tuning failure — a structural one.
- Past-length semantics: the check is `for i in returned..<cap` — bytes inside the
  kernel-claimed length are trusted; if a bug writes past declared *and* reports the
  larger length, it is skipped. `if r <= 0 { break }` drops success-typed returns of
  0 (the callnum=9 signature: writes and returns 0).
- Marker pipeline is unproven: nothing verifies the marker survives (or is ever
  reachable) in the allocation the copy-out reads from. A real leak from a
  non-xattr-derived slab would show "NO marker".

FP mechanisms: low (fixed literal, never an argument; xattr values don't echo into
these outputs). One theoretical: any future probe argument/env containing the marker
would self-hit; not the case today.

Positive control: **none** — nothing demonstrates the detector can ever fire. Cheapest
honest control: unit-test `findMarker` (trivial, not sufficient), plus an end-to-end
route through a *known* stale-content copy-out if one is ever available (the lab's
decmpfs stale-read is the nearest candidate; feasibility UNVERIFIED). Without that,
an absent-marker result means "no evidence", not "no leak" — say it that way in
conclusions.

### 3.4 sysctlprobe (`NECPProbe.swift:640-687`)

Oracle: hand-walk `top 0..10 × name 0..300` (2-component MIBs only), size-query
each, then call with canary 0xAA buffer and declared=8; flag any byte ≥8 changed.

FN mechanisms: 2-level coverage only — `kern.proc.all` (`[1,14,0,0]`),
`kern.procargs2`, `net.inet.*`, `kern.*` names >300 are structurally invisible
(the KFuzz sysctl phase covers `[1..8, leaf 0..47]` 2-level nodes plus staging —
roughly the same locus); single declared rung; error returns skipped. This makes
"364 nodes walked" a statement about the 2-level namespace, not "all sysctl nodes".

FP mechanisms: none credible (a write past declared is a write past declared).

Positive control: none internally; it is cross-checked against the corrected KFuzz
sysctl phase (both said 0; both share the canary technique). The shared technique's
positive control is procprobe's callnum=9 firing — cite that pairing explicitly
whenever sysctlprobe's 0 is quoted, or the two zeros look like two independent
instruments when they are one technique used twice.

### 3.5 procprobe (`NECPProbe.swift:701-746`)

Oracle: raw `spby_proc_info_raw(9, self, flavour, 0, buf, declared)` on an 8-KiB
0xAA buffer; reports bytes written past declared; marker + canary-inside-tail
provenance checks.

This is the lab's **worked positive control** and should be labelled as such:
- It fires repeatably (144 B flavours 0/1, 296 B flavour 4, 464 B flavour 6;
  `ret=0`), and the corrected KFuzz oracle independently flagged the same bug
  (9 proc hits) — two instruments agreeing on a positive.
- Severity adjudication (low, self-info, no uninitialised bytes, no kernel pointers)
  is in `results/proc_info_callnum9_oversize_2026-11-27.md`. Cross-check worth
  keeping: XNU's own `proc_pid_rusage()` passes buffersize=0 to the same callnum —
  consistent with "ignores buffersize" being quasi-contractual there (not an excuse
  for returning 0, but it informs severity).
- FN caveats of the *final* repro: callnum pinned to 9, pid=self only, 4 of 18
  flavours, 3 sizes. The wider exploratory sweep (9 callnums × 6 pids × 18 flavours ×
  3 sizes = 2916 calls → 17 hits, all callnum=9) is summarised but its receipts
  weren't kept — keep them next time.

### 3.6 KFuzz structured phases — including the worked examples (a)(b)(c) + the new coverage FN

All in `~/.hermes/cache/scratch/spby_verify/src_heap/JBApp/KFuzz.c` (line refs current).

**Worked example (a) — FALSE NEGATIVE, fixed.** The over-declared oracle was gated
`((c->phase == PH_SWEEP || c->phase == PH_IOCTL) && c->declared > 0)` — sysctl,
attrlist and proc_info could never report "wrote past the length it was handed".
Now (line ~905): `… || PH_SYSCTL || PH_ATTR || PH_PROC) && c->declared > 0`, with an
in-code NOTE. This is the canonical demonstration for the report: a whole bug class
was invisible on three phases for the whole campaign (nothing — no `ok` or crash
signal would have revealed it; only a true bug firing would have).

**Worked example (b) — FALSE POSITIVE, fixed.** Once enabled, sysctl reported 768
OVER-DECLARED hits: the oracle measured `wm` of the **MIB buffer** (`kfz_first_ptr`
= args[0]) while `oldlenp` (args[3]) bounds `oldp` (args[2]); `kfz_prefill` stages
`memset(mib,0,16)`; the watermark was computed against the *pristine fill pattern*,
so the harness's own 16-B staging write was counted as a kernel write. Arithmetic:
2 declared rungs (4, 8) × 48 leaves × 8 namespace bases = **exactly 768**. Fixes:
`g_snap` post-staging snapshot (`kfz_bufs_check`, ~lines 315-340) + `q = 2` for
sysctl (line ~916-918). Independent instrument (sysctlprobe: 364 nodes, declared=8)
said 0 — agreement restored at `weak_overrun=0`.

**Worked example (c) — FALSE POSITIVE (reporting), fixed.** `ksysfuzz hits` split
with `omittingEmptySubsequences:false` so an empty log displayed as "1 records".
Current code (`SSHServer.swift` ~8960-8968) counts only non-empty rows and prints
`0 records (no hits)` for an empty file.

**New: residual FN in the "corrected" oracle — the ATTR phase still cannot fire
(verified this audit).** The equality precondition
`(uint64_t)c->args[q] == (uint64_t)g_data[b]` with `q = kfz_first_ptr(...)`:
- sysctl (kinds `{1,3,1,1,1,3}`): first P_PTR = 0; overridden to `q=2` (oldp) — works.
- proc_info (kinds `{2,2,2,5,1,3}`): first P_PTR = 4 (buffer = `g_data[0]`) — works
  (this is how the 9 hits fired).
- ioctl: gen stages `args[2]=g_data[2]` for the start-place rung — works.
- **getattrlist (kinds `{1,1,1,3,2}`): first P_PTR = 0 = the path string** — never
  equals `g_data[0]`; the buffer the size argument actually bounds is args[2].
  **fgetattrlist (`{4,1,1,3,2}`): first P_PTR = 1 = alist (`g_data[0]`); the check
  reads `g_data[1]`** — never equal. Either way the branch is dead: **PH_ATTR can
  never emit OVER-DECLARED**, so the campaign line `attr: 1536 calls, ok=320,
  weak_overrun=0` is not evidence for the leak class on getattrlist/fgetattrlist.
  This is the *same wrong-argument bug* as the fixed 768 case, fixed for sysctl and
  left in place for attr (one-line fix: `if (c->phase == PH_SYSCTL || c->phase ==
  PH_ATTR) q = 2;`).
- Also `c->declared > 0` still excludes declared=0 rungs — writing into a *zero*-
  length declared buffer (the maximal instance; e.g. callnum=9 at declared=0 writes
  144) is invisible unless it trips the whole-region guard.

**New: coverage FN of the `one`/`rand` modes (evidence from this session,
mechanism re-verified in code).** `ksysfuzz one 105` (setsockopt; table line
`KFuzzSyscalls.h:119` = `{ "setsockopt", 5, {4,2,2,1,3,0,0,0}, 2 }`) against the
corrected harness: **15,030,913 calls, ok=0, err=15,030,913 — EFAULT=1,744,765
(11.6%), EBADF=6,642,126 (44.2%), other=6,644,022 (44.2%), EINVAL=0, EPERM=0.** Not
one successful call. Mechanism: PH_ONE draws a *uniform random atom per argument*
(`kfz_gen_next`, ~line 1152-1169) from pools designed to be hostile —
`kfz_fd_atom` (lines 484-499) = {−1, 0x7fffffff, `fd_scratch`(file), `fd_null`(file),
`sp0`(AF_UNIX socket), `sp1`(AF_UNIX socket), 0x1_0000_0000, 0xffff…f0}; levels from
`k_int_atoms` (14 values, SOL_SOCKET=0xffff absent); `P_PTR` 6/8 hostile; `P_SIZE`
14 values. The joint probability of all five arguments being simultaneously valid
for any option is negligible — and `EINVAL=0` shows calls almost always die
(EBADF/ENOTSOCK/EFAULT) before the option dispatch's own validation even runs.
- Precision correction to earlier reporting: it is **not** true that "every
  generated call used fd=−1". The pool supplies real descriptors; ~44% EBADF, ~44%
  "other" (file-fd → ENOTSOCK etc.), ~12% EFAULT. The failure is joint validity,
  not a single bad atom. State it that way.
- **Recommendation (adopt as a rule)**: any `one <N>` / `rand` verdict must carry a
  coverage precondition — **ok > 0** — or it is "tested nothing". Row 13 of
  `lab/kc/device_campaign.py` (`oracle="fuzz"`) should surface `ok=0` as
  `NO COVERAGE (not a negative)` rather than CLEAN.
- Distinction to record: for setsockopt the coverage gap was filled, but only
  partially, by `socksweep` (real sockets, systematic level/optname, valid optvals
  for the discovered set — 327,720 combos). Both instruments' limits compose: neither
  proves anything about set-only/shape-sensitive options.

KFuzz FP controls worth crediting: `kfz_confirm_oob` re-runs a guard trip with
benign placement before counting it (lines ~812-838), and the per-buffer watermark
design ("one argument's write can never be mis-attributed to another argument's
buffer") — both born of the 768 incident.

### 3.7 Static scanners

- **byteidx_corpus_scan.py**: validated — the artifact contains the APFS purgeable
  site (`results/byteidx_corpus_scan_2026-11-27.jsonl`: `0xfffffff009ff315c` ldr,
  `0xfffffff009ff3164` str, index x8; 135 records). Keep this as the lab's example
  of a scanner that passed its control. FN bounds: 10-insn window, register-indexed
  only, shape-not-provenance (triage of switch/permutation FPs remains manual).
- **taint_index_scan.py**: **validation FAILED** — `apfs_validation_site_found=False`.
  Root cause (verified logic): `bl` clobbers taint, so an index derived from an
  accessor-returned object (the normal kernel idiom — and the APFS case) is never
  tainted; additionally `and/ubfx` masking is treated as a full bounds check, and
  `cmp xN,xM` untaints unconditionally. No output artifact was kept, which is itself
  a process gap: an unvalidated scanner's run should be preserved or deleted with a
  note. Do not quote any output from it as coverage.
- **sockopt_handler_scan.py**: reproduced today — **14,026 candidates; 12,634
  function starts; 10,764 (76.7%) base=`sp` + 78 `fp`** (stack locals, not a
  `sockopt` struct; e.g. first hits are `com.apple.kec.pthread` stack frames). No
  validation target, no ranking, no filter on kext relevance. Usability: zero —
  it neither proved nor disproved anything about the sockopt surface; add at
  minimum a base∉{sp,x29} filter, a network-kext restriction, and a known-good
  validation site before it can be trusted.
- **find_str_refs.py**: historical false zero documented (ADR `immlo` filter bug →
  "code references: 0" on a genuinely referenced string; fixed to the field test at
  lines 79-90 per the code comment and `cg_type5_patch_status_2026-11-27.md:103-106`).
  Residual: ADRP+adjacent-ADD only; ADR form, non-adjacent pairs, GOT/indirect
  refs invisible; `--syms` fallback prints `?`. Treat a printed 0 as a lower bound.
- **leakfix_filter.py**: the single candidate was a diff-pairing artifact
  (85-insn PAC initialiser paired with an unrelated 1273-insn function, ratio 0.05
  — `results/cve_112665_leakfix_search_2026-11-27.md:36-52`). The underlying
  matcher's mnemonic-multiset pairing will both FP (this case) and FN (a genuine fix
  whose function pairs badly, or a fix shape outside the ≥2-`stur wzr` regex —
  `str xzr`/`stp xzr,xzr`/`memset` all missed), and the core kernel (stripped) is
  outside its reach entirely. Its "no signature found" is a statement about this one
  heuristic, not about the fix's existence — the doc already says this; keep it.

---

## 4. Cross-cutting recommendations (cheapest-first)

1. **An oracle is only trusted with a fired control in the same build run.** Add a
   `selftest` stage to the device app that runs the canary comparator over the
   proc_info callnum=9 over-write (known-good) and reports PASS/FAIL before/after
   every sweep. One build, ~20 lines, covers socksweep/cmsgsweep/leakhunt/attr
   checker credibility in one stroke.
2. Fix the two one-line KFuzz residuals: `q=2` for PH_ATTR; reconsider the
   `declared > 0` gate (now that the snapshot exists, declared=0 rungs are
   measurable and are the strongest instance of the bug class). Re-run the attr and
   proc phases afterwards and re-state the campaign table.
3. Apply the **ok>0 coverage precondition** to every `one`/`rand` verdict (and
   surface per-errno buckets in the receipt). `device_campaign.py` row 13 should
   classify `ok=0` as NO-COVERAGE, not CLEAN.
4. Preserve raw logs as artifacts whenever a numeric claim enters a result doc:
   socksweep discovery log (EINVAL counts), cmsgsweep journal (the `resend` lines
   settle §3.2), procprobe sweep receipts, taint scan jsonl-or-delete.
5. Re-arm cmsgsweep properly (fresh `sendmsg` per iteration + per-iteration
   `got>0`/cmsghdr-present assertion) before its negative is quoted again.
6. State instrument-pairing honestly: "KFuzz sysctl=0 and sysctlprobe=0" is one
   technique used twice plus one shared positive control (proc callnum=9) — not
   three independent instruments.
