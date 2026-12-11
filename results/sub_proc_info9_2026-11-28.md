<!--
[INPUT]: pinned 24A446 and 24B156 kernelcaches, the existing 24A446
        proc_info call-number 9 device receipts, and the local syscall
        disassembly/recheck outputs.
[OUTPUT]: records the fixed-record caller-space overwrite contract and
          separates it from kernel disclosure and arbitrary kernel R/W.
[POS]: host-only and prior-device-evidence reconciliation for the proc_info
       ABI-footgun lead. It does not provide a trigger or exploit path.
-->

# proc_info (BSD syscall 336) callnum 9 on 24A446 — output-buffer behaviour and the device over-write

2026-11-28 (host clock during pass: Fri 2026-11-27 20:38 CST). Target: iPhone14,6 (A15), iOS 27.0.1
build 24A446 (Darwin 27.0.0 / xnu-13432.2.10~2). Kernel:
`/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed` (arm64e, no LC_SYMTAB,
chained fixups). All VAs un-slid static; every excerpt first-hand from repo tools run in
`/path/to/sptm-lab`. Recheck script: `lab/tmp_work/proc9_recheck_24A446_24B156.py`.

## (a) Handler and callnum-9 sub-handler

`~/pwnenv/bin/python lab/kc/sysent_locate.py lab/kc/kernel-24A446.decompressed 336` →
`sysent table VA 0xfffffff007c252d0 fileoff 0xc212d0, 558 records; syscall 336: handler
0xfffffff00a7ea2d4 narg=6 arg_bytes=28 flags=1`. The 12,771-name symbols file names exactly that
address `proc_info` (no internal sub-handler names exist; `getrusage` 0xfffffff00a754754 and
`proc_info_extended_id` 0xfffffff00a7efedc are the only related entries). Chain: handler
0xfffffff00a7ea2d4 → dispatcher `proc_info_internal` 0xfffffff00a7ea318 → callnum-9 case stub
**0xfffffff00a7ea720** → worker (`proc_pid_rusage`) 0xfffffff00a7ec664 → leaf (`proc_get_rusage`)
0xfffffff00a7566a4 → `copyout` 0xfffffff00a3ada3c. callnum 9 = PROC_INFO_CALL_PIDRUSAGE (0x9),
`proc_info_private.h:287`. Dispatch, first-hand (jump table @ 0xfffffff00a7ea848, adr base 0x…a35c):

```
0xfffffff00a7ea338: sub w16,w8,#1          0xfffffff00a7ea33c: cmp w16,#0x13          0xfffffff00a7ea340: b.hi #0xfffffff00a7ea7f8   ; 1..20 else EINVAL(0x16)
0xfffffff00a7ea358: ldrsw x16,[x17,x16,lsl #2]         0xfffffff00a7ea35c: adr x17,#0xfffffff00a7ea35c
0xfffffff00a7ea360: add x16,x17,x16        0xfffffff00a7ea364: br x16
```
callnum 9 → 0xfffffff00a7ea720 (spot-checks 1→0x…a368, 8→0x…a604, 10→0x…a6f0, 20→0x…a398 agree).

## (b) How the write length is computed; the exact exceedance condition

The 6th argument (buffersize) is loaded once and then never used on this path:

```
0xfffffff00a7ea2f4: ldr w7, [x1, #0x28]        ; buffersize (arg 6)  <-- loaded ...
0xfffffff00a7ea720: bti j                  0xfffffff00a7ea724: mov x0,x1 (pid)      0xfffffff00a7ea728: mov x1,x4 (flavor)
0xfffffff00a7ea72c: mov x2,x6 (buffer)     0xfffffff00a7ea730..a740: frame teardown
0xfffffff00a7ea744: b #0xfffffff00a7ec664      ; ... w7 never referenced again
```

Census (`proc9_recheck…py`, x7/w7 token regex over dispatcher 0xfffffff00a7ea318–0xfffffff00a7ea848,
worker 0xfffffff00a7ec664–0xfffffff00a7ec714, leaf 0xfffffff00a7566a4–0xfffffff00a756784, gather
0xfffffff00a756360–0xfffffff00a7566a4): x7/w7 only in *other* case stubs (c1 `mov x3,x7` @0x…a378;
c19 `mov x21,x7` @0x…a750; c18 `cmp w7,#0x20` @0x…a7bc) — none in the callnum-9 chain.

```
0xfffffff00a7566cc:  cmp w1, #6                 ; flavor <= 6, else EINVAL
0xfffffff00a7566d4:  adrp x8, #0xfffffff007027000
0xfffffff00a7566d8:  add x8, x8, #0x7c8         ; size table @ 0xfffffff0070277c8
0xfffffff00a7566dc:  ldr x19, [x8, w1, uxtw #3] ; len = table[flavor]  (the only size)
0xfffffff00a7566e0:  ldr x8, [x0, #0x5f0]       ; x8 = p->p_ru
0xfffffff00a756708:  mov x2, x19                ; copyout length
0xfffffff00a756720:  b #0xfffffff00a3ada3c      ; copyout(src, user buffer, len)
```

Table, raw file bytes: `0x60 0x90 0xa0 0xe8 0x128 0x130 0x1d0` = 96/144/160/232/296/304/464 =
sizeof(rusage_info_v0..v6). Only other bound in the chain: copyout's `cmp x19,#0x4000000` (64 MB)
@0xfffffff00a3ada84..8c. **Exceedance condition: `buffersize(caller) < table[flavor]`, flavor 0..6**
(flavor > 6 → EINVAL before any write). Declared size and table value are never compared or
combined: declared 16 + flavor 6 → 464 written (448 past), ret 0; declared 0 → the whole record
lands outside the declared region; buffersize can neither shrink nor grow the write.

## (c) What the excess bytes are — kernel-origin, fully defined

Two disjoint copyout sources; the source register decides it:
- Cached-exit path: `add x0, x8, #0x90` @0xfffffff00a756700, x8 = [proc+0x5f0] = `p->p_ru`
  (`struct rusage_superset *`, `proc_internal.h:417`; `ri` at +0x90 per `resource.h:432`:
  `struct rusage ru; rusage_info_current ri;`). Kernel-heap per-process record.
- Live-gather path (`p_ru == NULL`; the device self-query lands here): `bl 0xfffffff00a756360`
  (gather_rusage_info) @0xfffffff00a75673c, then `add x0, sp, #8` @0xfffffff00a756744 → copyout
  from the kernel stack @0xfffffff00a756750.

`gather_rusage_info` zeroes [0,0x1d0)=464 B first (`movi v0.2d,#0`; `stp q0,q0,[x1,#0x1b0]` …
`str q0,[x1]` @0xfffffff00a756384..c0), and the leaf runs `str xzr,[sp,#0x60]` (ri_proc_exit_abstime
= 0) — every byte of every flavor window is defined before copyout. The excess is the tail of the
queried process's rusage_info_vN record: ri_uuid, user/system times, wakeups, pageins,
wired/resident/phys_footprint, abstimes, (v3+) child stats, qos times, diskio, billed/serviced,
cycles/instructions, energy, footprints — counters and timestamps, no pointers by construction.
Device evidence agrees: no `0xffff…` in the tail, marker spray absent, 0 canary bytes left in the
window. Deciding instructions if contested: 0xfffffff00a756700 (heap src), 0x…a75673c +
0x…a756744 (stack src), plus the zeroing block.

## (d) Steerability

- Destination base: caller-chosen (x6→x2); copyout resolves it in the caller's own pmap — kernel
  VA or another task's memory cannot be targeted (EFAULT). Offset: always 0 (single copyout).
- Amount: quantised — flavor selects 1 of 7 fixed lengths (96..464); buffersize ignored.
- Target pid: gated — worker runs `mov w1,#9; mov w3,#1; bl #0xfffffff00a7ed178` @0xfffffff00a7ec6ac..b8
  = proc_security_policy(…, PIDRUSAGE, flavor, CHECK_SAME_USER) (`proc_info.c:3866`); disassembly at
  0xfffffff00a7ed178 shows the uid compare `cmp w20,w22 / b.ne` @0x…d23c..40 and fallback priv
  checks `mov w1,#0x3ea` (1002 = PRIV_GLOBAL_PROC_INFO, `priv.h:82`) @0x…d26c — same-uid (or
  privileged) only; runs before any write (nonzero return aborts @0xfffffff00a7ec6c0).

Net: a bounded, defined, kernel-sourced copy of same-UID-process rusage data to an attacker-chosen
user address, or an approved-privilege query of another process; offset pinned 0, length quantised,
no kernel destination, no value control.

## (e) Prior device measurements and reconciliation

From `results/proc_info_callnum9_oversize_2026-11-27.md`, `results/sizeprobe_2026-11-27.md`,
`results/sub_tooling_audit_2026-11-27.md`, `results/g14_kernel_surface_recheck_2026-11-23.md`:

- 2026-11-23 KFuzz write-direction cell: 1,392 calls incl. proc_info → `wrote=0`, "clean negative".
- 2026-11-27 corrected KFuzz, proc phase: 960 calls → **9 OVER-DECLARED hits, all 336/callnum=9**
  (seq=665: declared=16 wrote_max=464, args=9,4a4,6,0,1042e8080,10,0,0).
- 2026-11-27 raw bridge (`spby_proc_info_raw`): 2916 calls (9 callnums × 6 pids × 18 flavors × 3
  sizes) → **17 over-writes, all callnum=9**, ret=0, firstPast=16, repeatable; 15/17 self; sizes
  144 (flavor 1), 296 (f4), 464 (f6).
- 2026-11-27 sizeprobe: positive control fired every batch — "proc_info(callnum=9) ret=0: wrote
  448 B past declared=16 marker-in-tail=no"; getentropy negative control clean; one
  `necp_match_policy` hit ruled out as probe-model error.
- provenance: marker spray absent; 0 canary bytes left in kernel-written window; no `0xffff…`.

Reconciliation: the harness defects cannot manufacture these hits. The 768-hit sysctl FP
(harness's own 16-byte staging write vs pristine fill) is sysctl-specific, and the proc corpus
stages nothing into the measured buffer; the raw bridge saw the same bytes with a different
oracle; the empty-file "1 records" fix is display-only; the phase gate (OVER-DECLARED disabled
for sysctl/attr/proc) explains the 2026-11-23 `wrote=0` — a false-negative mechanism, cannot
create false positives. Independent corroboration from the on-disk corpus: `kfz_gen_proc`
(`JBApp/KFuzz.c:1015`) is 12 callnums × 20 flavors × sizes {0,16,256,4096} = 960 calls (recorded
count), and with the binary's table the flagged set is exactly 6 (declared=16, flavors 1..6) + 3
(declared=256, flavors 4,5,6 = 296/304/464 > 256) = **9 hits**; declared=4096/0 can never flag.
Recorded byte counts (464/296/144; 464−16=448) equal the table exactly. Caveats: (i) the device
revision that ran is not in the tree — both repo copies of `JBApp/KFuzz.c` (mtime 19:32, after the
10:59 report) show the pre-fix gate at `KFuzz.c:887`, no g_snap, and the raw-bridge source is
absent, so the 9-hit receipt is reproducible only from the docs; (ii) the 2/17 non-self hits' pid
identities were not preserved (same-uid inferred); (iii) the first receipt's "flavor 0,1 → 144"
disagrees with table[0]=96 — trust the binary.

## Comparison build 24B156

The task's path `/path/to/sptm-resources/lab/kc/.analysis/27.2.1_24B156/kernel-24B156`
**does not exist** (no `.analysis` under `sptm-resources/lab/kc/`). The comparison kernel that
exists: `/path/to/sptm-lab/.analysis/27.2.1_24B156/kernel-24B156.decompressed`.
First-hand: callnum 9 → stub 0xfffffff00a82e2f8 (same three MOVs, no w7, `b 0xfffffff00a83023c`);
leaf 0xfffffff00a799cf4, same `ldr x19,[x8,w1,uxtw #3]`, table @0xfffffff007027890 =
`0x60 0x90 0xa0 0xe8 0x128 0x130 0x1d0`; copyout 0xfffffff00a3ee690. Matches the recorded NOT-FIXED
verdict (`results/sub_proc_info_272_check.md`: identical modulo relocations).

## Verdict

Real, reproducible, app-observable as an over-write — but bounded (≤464 B), fully defined
(zeroed+filled), same-uid only, confined to the caller's own address space; the excess bytes are
exactly the rusage tail the same call returns in full when asked (libproc passes buffersize=0 on
this callnum). No kernel pointers, no uninitialised bytes, no cross-uid data, no kernel-side
write, no value/offset control: not a disclosure of anything the caller cannot obtain, not
primitive-adjacent. A robustness/ABI footgun (a caller trusting buffersize can have ≤448 B of its
own memory past the declared region overwritten), worth a defensive fix — forward the size, clamp
copyout — with no chain value.

**The one device test that settles it** (raw syscall 336; libproc cannot reach callnum 9 — it
hard-codes callnum 2):

1. mmap 4 RW pages; mprotect page 4 PROT_NONE; buf = (page-3 end − 0x200). Prefill buf[0,0x1000)
   and buf2[0,0x1000) with 0xAA.
2. `syscall(336, 9, getpid(), 6, 0, buf, 16)` → expect ret=0 and exactly [buf, buf+464) changed;
   buf[464] and beyond still 0xAA.
3. Immediately repeat with buffersize=464 into buf2. Assert buf[0:16]==buf2[0:16] (ri_uuid),
   buf[0x50]==buf2[0x50] (ri_proc_start_abstime, stable), buf[0x58]==0 (ri_proc_exit_abstime,
   zeroed for a live process), and no 8-byte lane in buf[16:464) holds a `0xffff…` pointer or a
   fresh xattr-sprayed marker. A match proves the excess equals the same call's own record (zero
   incremental disclosure); any mismatch would be the only signature of uninitialised-memory leakage.
4. Boundedness: place buf so buf+464 crosses into the PROT_NONE page → expect EFAULT (or partial
   write + EFAULT) and a dead guard page — a plain bounded copyout of table[flavor].
5. Controls: flavor=7 → EINVAL, nothing written; callnum=9 with a different-uid pid → EPERM,
   nothing written. Keep pid=self; avoid callnums 5/7 (mutating).

VERDICT: HARMLESS — report: /path/to/sptm-lab/results/sub_proc_info9_2026-11-28.md
