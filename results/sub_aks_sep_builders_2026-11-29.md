<!--
[INPUT]: lab/kc/kernel-24A446.decompressed (pinned; sha256 786677a1…409e71 per
        sub_aks_deep_2026-11-28.md), AppleSEPKeyStore dispatcher 0x916c778,
        jump table 0x9174d30, builders behind sels 96/110/111/112/50/3/74-85.
[OUTPUT]: handler->builder traces, builder VAs + extents, per-(ptr,len) constraint
          audit, entitlement gates, ranking, residual unaudited list.
[POS]: completes the RESIDUAL "SEP command builders" item of
       results/sub_aks_deep_2026-11-28.md; corrects two of its rows.
-->

# AppleKeyStore SEP command builders — selectors 96 / 110 / 111 / 112 / 50 / 3 / 74–85
Static audit of the 24A446 kernelcache (iPhone14,6, iOS 27.0.1). All VAs unslid. Tooling: capstone 5 via `~/pwnenv/bin/python`, own dumps under `~/.hermes/cache/scratch/aksb/`. Extents = LC_FUNCTION_STARTS deltas. Vtable: `+0xd8` = getBytesNoCopy, `+0xa0` = getLength (re-observed this pass). Every claim below cites an address read this pass unless marked otherwise.

## 0. Shared plumbing (verified this pass)
- Every builder ends in the same submit core: thunk `0x91767e0` loads `pacia(0x9161030)`; builder calls `x19(0, w1=OP, x2=&struct)`.
  `0x9161030` (0x98) wraps `{pacda,pacia(0x916545c),x0,w1,x2}` and calls `0x919c97c` → kernel `0xa98002c` (OSObject marshal). Trampoline `0x916545c` (0x1c) → **`0x9165478` (0xeec) = SEP command submit**; op→descriptor via `0x179d84(op)` (table `0x7ed3170`, stride 0x50, max op 0x61). `0x9165478` internals NOT audited (residual, see §9).
- Command OPs observed: sel96 → 0x4a (`0x91798f4`), sel110/111/112 → 0x50 (`0x9199260`), sel50 → 0x28 (`0x9197500`), sel3 → 2 (`0x9195204`). (w1 to 0x9161030; distinct from the per-selector policy op.)
- Key lookup helper `0x918f5d0` (0x174): 16-byte key compare `0x919d13c` (→kernel 0xa8fe644) vs `record+8`; used by 110/111/112; exact-length keys only.
- (ptr,len) sources are only two kinds: (a) fresh blob copies `0x915c5a8`/TLV elements `0x915c7a4` (alloc==len, prior report); (b) `0x9189900` (0x134) — copies the two caller scalars as a read-only-mapped **user** range into a kernel OSData (`0x919cf1c`→`0xa283d68` current-thread task; factory `0x919c9ec`→`0xa99ad70`; map `+0xe8` w1=0x1000; then `0x919cb1c`=OSData::withBytes → kernel 0xa8be478).

## 1. sel 96 — handler 0x9170580 (si==3, so==0) → builder **0x918f0f4** (0x140)
- Gates: `mov w9,#0x11; bic w8,w9,w8; cbnz → 0x172d08` @0x91705a4-0x91705ac ⇒ requires f0 bits {0x1,0x10}. Bit4 = `com.apple.keystore.device` (setter 0x916aee4 ← 0x76cbaa9); bit0 set @0x916bb94-0x916bba0 from probe `0x919c92c(client,"root")` (`cinc …,eq`). Then policy op 0x60 via `0x916bca8` (w2=scalarInput[0]) @0x91705c0; on result 0/-10 requires f0.4 else 0xe00002e2 (@0x172658). Then blob→OSData, TLV count≥1, elem0=`0x915c7a4(blob,0)` @0x9170604; release blob; scalars[1],[2] → `0x9189900` @0x917063c; builder @0x917065c.
- Builder constraints: elem0 non-null (`cbz x4` @0x918f120) and **elem len == 0x10 enforced before any use**: `cmp x23,#0; ccmp w0,#0x10,#0,ne; b.ne` @0x918f174-0x918f17c; the elem length handed on is the constant 0x10 (w7=0x10 @0x918f1ec). Scalar-OSData pair = its own getBytesNoCopy/getLength (x25/w5 @0x918f184-0x918f1c0; null → 0). Struct: [sp+0x68]=scalars ptr, [sp+0x70]=its len, [sp+0x78]=elem ptr, [sp+0x80]=0x10 (`0x1797e8` extent 0x198; op 0x4a).
- Nothing input-derived is used before validation; no length arithmetic. **Sound.** Same builder also called from 0x174968 **sel117** path (out of scope, noted).

## 2. sel 110 — handler 0x916fb78 (si==2 | si==3) → builder **0x918f3a8** (0x228)
- Gates: f0 bits {0x1,0x10} required @0x916fb80-0x916fb8c (else 0xe00002c1 via 0x1710f0). si==2 → 0x171e84 (so==0; w24=0); si==3 → so==0, w24=(scalarInput[2]!=0) @0x916fba4-0x916fbb8 → 0x171e90. TLV count==1 required (b.ne 0x17247c @0x171ea4-0x171ea8). elem0 + scalars[0],[1]→`0x9189900`; builder @0x171f04.
- Builder: elem len==0x10 → w26 (`cmp w0,#0x10; cset w26,eq` @0x918f424-0x918f428); gate `(x24!=0)&w26==1` else fail 0xe00002c2 @0x918f4ac-0x918f4c0; 16-byte elem used ONLY as lookup key into `0x918f5d0` @0x918f4c4; record→(ptr,len) via `0x919bacc` @0x918f4e0; struct: (rec ptr/len = [sp+0x98]/[sp+0xa0]), (scalar ptr/len = x7/w25 → [sp+0xa8]/[sp+0xb0]) via executor **0x919917c** (0x15c, op 0x50). Lengths = object getLength / record parser output. **Sound.**

## 3. sel 111 — handler 0x916d944 → builder **0x918f744** (0x160)
- Gates: f0 {0x1,0x10} @0x916d948-0x916d954 (else 0xe00002c1). TLV count==1 @0x916d960-0x916d970. elem0 @0x17343c; release; builder @0x173478.
- Builder: `cmp w0,#0x10; cset w8,eq` @0x918f7b4; gate `cbz x21` + `cbz w8` → fail @0x918f7f0-0x918f7f4; elem = 16-byte key to 0x918f5d0; record pair via 0x919bacc @0x918f814; executor 0x919917c with w3=2, second pair = (0,0). **Sound.**

## 4. sel 112 — handler 0x9170280 → builder **0x918f990** (0xfc) → inner **0x918f8a4** (0xec)
- No f0 / string gate read in handler (0x9170280-0x91702a0) nor cold block 0x1728e8-0x17295c; must be app-reachable shape-wise (TLV count==1, elem0==0x10). Only check on elem: `cmp x23,#0; ccmp w0,#0x10,#0,ne; b.ne` @0x918fa24-0x918fa2c; key→lookup @0x918fa40; record pair via 0x919bacc; executor 0x919917c (w3=3) @0x918f924; **command-returned pair** (kernel/command layer, zero-init @0x918f8d0) wrapped by OSData::withBytes `0x919cb1c` @0x918f93c and returned for `0x915c8b8` copyout. **Sound at the layer read**; terminal executor 0x179520 unaudited.

## 5. sel 50 — handler 0x916f860 (si==3, so==0) → builder **0x9197470** (0x114)
- Gate: f0 bit 0x400 (f0.10) `tbnz w8,#0xa` else inline ent `com.apple.keystore.device.remote-session` (0x76cc182) @0x916f888; fail → 0xe00002c1 @0x916f8ac. Policy op 0x32 @0x916f8cc. TLV count==2 required @0x916f8ec-0x916f8f4; elem0→x23, elem1→x22; scalars[1],[2] taken as 32-bit values (w26/w25 @0x916f8bc-0x916f8c0).
- Builder: two pairs, each `(getBytesNoCopy, getLength)` of its own fresh element OSData: elem0 @0x916f950-0x916f9a0; elem1 @0x916f9a4-0x916f9f0; stored [sp+0x80]/[sp+0x88] (elem0) and [sp+0x90]/[sp+0x98] (elem1); op 0x28 (`mov w1,#0x28` @0x9197500); out pair via [sp+0xa0]/[sp+0xa8]. No explicit length cap, but lengths are the copies' own getLength — not attacker-arithmetic. **Sound.**

## 6. sel 3 — handler 0x916e9c8 (si==1, so==0) → builder **0x9195194** (0xec)
- **Correction to sub_aks_deep_2026-11-28.md**: sel3 drives the single-pair builder, not 0x918fd54. Path: 0x916e9e8 → cold 0x1718a0 (blob getters x25/x26 @0x1718ac-0x1718f0) → 0x1721b8: policy op 3 (w2=scalarInput[0]) @0x1721d0; result check + **f0.4 required** (`tbnz w8,#4` @0x1721fc) else 0xe00002c1 @0x172200 → builder call @0x172998. The TLV-count==3 → `0x918fd54` (0xb3c) block at 0x172840/0x174424 is reached via `0x172824 ← 0x916efc8`, i.e. **sel65's handler 0x916ef94** (verified source-branch scan), and via 0x9191680. 
- Builder 0x9195194: struct [sp+0x70]=blob ptr, [sp+0x78]=blob len (both from the same OSData), op 2 (`mov w1,#2` @0x9195204), out pair → OSData→copyout @0x1729cc-0x172a10. **Sound.** (0x918fd54 belongs to the sel65 path; only call-site read this pass — marked residual.)

## 7. sels 74–85 — handler block 0x916c9c8 → builder **0x9175108** (0xf84)
- 0x916c9c8: canary check, reload x0=client, x1=args, x2=sel-key, x3=handler-args, `b 0x9175108` @0x916ca20. Gate: ent `com.apple.keystore.filevault` (0x76cc917) via `0x9167f90` @0x917514c; fail → 0xe00002c1 (w20-9 @0x9175158). Switch on w26: cases 0x4a(74)@0x175884, 0x4b(75)@0x1751b0, 0x4c(76)@0x175b4c, 0x4d(77)@0x175644, 0x4e(78)@0x175a74, 0x4f(79)@0x1753e4, 0x54(84)@0x175c54, 0x55(85)@0x17578c.
- Per-case input + shape + 16-byte checks (all read):
  - 74: si==2, so==0; scalars[0],[1]→0x9189900; parse; `cmp w8,#0x10; b.ne` @0x17596c; → **0x9190be0** (0x18c) @0x175994.
  - 75: si==3, so==0; if scalarInput[2] bit1 → ent `com.apple.keystore.domain.select` (0x76cc77c) gated @0x1751d0-0x1751e4; scalars[0],[1]; tail not read (residual).
  - 76: si==3, so==0; scalars[1],[2]; `cmp w8,#0x10` @0x175c24; → **0x9190e04** (0x168) @0x175c48.
  - 77: si==2, so==0; scalars[0],[1]; `cmp w8,#0x10` @0x175734; → **0x9190f6c** (0x1c0) @0x17576c.
  - 78: si==1, so==1; blob; → **0x919112c** (0xcc) @0x175b30.
  - 79: si==1, so==0; blob; `cmp w8,#0x10` @0x1754c0; → 0x919112c @0x1754d8.
  - 84: si==4, so==0; scalars[2],[3]; parsed value 0x14/0x15 additionally requires f0.13 (@0x175d50-0x175d60); → **0x918c3d8** (0x444) @0x175d8c.
  - 85: si==0, so==0; blob; → **0x9191474** (0xe4) @0x175858.
- Parse chain helpers (read): `0x919ccdc`→corecrypto `0xa16154c` (DER-ish cursor walk; identity per prior session); `0x919b25c` copies a parsed field with **`cmp w8,#0x18; b.hi` fail before `memcpy(dst=x20,len=x8)`** @0x919b298-0x919b2a8 (dst slot [x29-0x88].. is exactly 0x18); `0x9189408` writes (ptr,len=end-start) pairs; `0x919a5ac` writes (8-byte val, len, 16B payload). All fail-closed (`cbz w0`).
- **Sound as read**; terminals of 74-85 are executors `0x1982e4 / 0x198730 / 0x198d94 / 0x179520` — NOT audited (residual).

## 8. Entitlement gating (app reachability)
| sel | gate (verified site) | app-reachable? |
|---|---|---|
| 96 | f0&0x11 (bits0+4); +policy 0x60 + f0.4 fallback | No |
| 110 | f0&0x11 @0x916fb80 | No |
| 111 | f0&0x11 @0x916d948 | No |
| 112 | none found in read path | **Possibly yes** |
| 50 | f0.10 or `device.remote-session` @0x916f888 | No |
| 3 | f0.4 @0x1721fc (+policy 3 + scalar predicate) | No (device: 0xe00002c1) |
| 74-85 | `keystore.filevault` @0x917514c (+75: domain.select; 84: f0.13) | No |
Bits: f0.4=`com.apple.keystore.device` (0x916aee4); f0.10=`…device.remote-session` (0x916f888); f0.0 = root-probe `0x919c92c(…,"root")` setter 0x916bb94 (semantics of bit0 probe UNVERIFIED beyond the string).

## 9. Ranking + residual (not bugs)
1. **sel112** — no gate found; 16-byte keyed; executor 0x179520 unread. Highest residual interest.
2. **74-85** — big surface; cases 75/78 tails + 4 executors unread; parse helpers bounded/fail-closed as read.
3. **sel50 / sel96 / 110 / 111 / 3** — read end-to-end (handler→builder→executor→submit); sound; no unvalidated (ptr,len) use found.
Residual unaudited: `0x9165478` SEP submit; corecrypto `0xa16154c` (prior-session only); `0x918fd54` internals (sel65 path); executor bodies `0x1982e4/0x198730/0x198d94/0x179520`; sel75/78 tails.
Corrections: prior report's sel3 row ("TLV==3 → 0x918fd54") is sel65's; prior bit column missed the 0x11 mask on 96/110/111.

VERDICT: NO-ISSUE-FOUND (builders re-validate every input-derived length before use; residual = final SEP marshalling + 4 executors not instruction-audited). Report: /path/to/sptm-lab/results/sub_aks_sep_builders_2026-11-29.md
