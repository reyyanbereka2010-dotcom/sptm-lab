<!--
[INPUT]: lab/kc/kernel-24A446.decompressed (sha256 pinned), the
        AppleSEPKeyStore kext dispatch (switch + 169-entry relative jump
        table 0x9174d30), blob->OSData helper 0x915c5a8, TLV parsers
        0x915c6b8/0x915c7a4, output copyout helper 0x915c8b8, entitlement
        probe 0x9167f90, op-policy 0x916bca8/0x916beb0, flag cache
        0x916adcc, and the 24A446 on-device selector sweep.
[OUTPUT]: kext/class/entry addresses; full 169-selector gate table (grouped
          by identical signature; entry VA = 0x9174d30+(sel-1)*4); consumer
          dataflow with every input-derived bound site; ranking + next test.
[POS]: supersedes the selector-0/1/16 question of
       results/applekeystore_sizeflow_2026-11-25.md; standalone full table in
       results/_aks_selector_table_24A446.md; raw facts in
       results/_aks_cfg_census_24A446.json + _aks_deep_table_24A446.json.
-->

# AppleKeyStore user-client deep dive — iOS 27.0.1 build 24A446 (iPhone14,6)

Pinned: `lab/kc/kernel-24A446.decompressed` sha256 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`. All VAs unslid static. Host-only except the quoted device sweep. Tooling: `lab/kc/aks_deep_table.py`, `aks_cfg_census.py`, `aks_flags_gates.py`, `aks_entmap.py`, `aks_group.py`, `aks_table_gen.py`, `aks_dump_fn.py`, `aks_blk.py`, `aks_callers2/3.py`, `aks_fnscan.py`.

## (a) Kext / class / entry points

- Kext **`com.apple.driver.AppleSEPKeyStore`** (`kext_callers.kext_regions`); `__TEXT_EXEC,__text` @ `0xfffffff00915bfa0` size `0x407bc`; 1058 functions (LC_FUNCTION_STARTS).
- Class **`AppleKeyStoreUserClient`** (symbols.json: `vtable for AppleKeyStoreUserClient` @ `0xfffffff007ed2a58`, `gMetaClass` @ `0xfffffff00af04ed0`; siblings `AppleKeyStore`, `AppleKeyStoreCommand`, `AppleKeyStoreTest(Client)`).
- `AppleKeyStoreUserClient::externalMethod` (IOUserClient2022 2-arg override) @ **`0xfffffff00917619c`** — validates nothing per-selector itself; runs action `0x916c70c` via object `this+0x110` `vtable+0xe8` (IOCommandGate::runAction-shaped). Action → **selector dispatcher `0xfffffff00916c778`**.
- Dispatcher: `subs w28,w1,#1`; `cmp w28,#0xa8`; relative int32 jump table @ **`0xfffffff009174d30`** (`ldrsw x16,[x17,x16,lsl#2]; adr x17,#0x916c868; add; br`), 169 entries (sel 1..0xa9); sel 0 pre-table @ `0x916c978`. Dispatcher fn extent `[0x916c778,0x9174d30)`; common epilogue `0x9174130` (`mov x0,x24; retab`). Args in `x19`, client in `x22`.

## (b) Full selector table

Per-selector dispatch-table entry VA = `0x9174d30 + (sel-1)*4` (mechanical; table below gives the handler VA). Columns: shape = the only per-selector arg checks (scalar counts; `+0x28`/`+0x50`); **structureInputSize is never compared** (variable-equivalent; the IOKit allocation of exactly that size is the bound); f0.N = entitlement-cache bit tested in path; ent = inline `bl 0x9167f90` string check; op = opcode passed to policy `0x916bca8`; I/O: BLOB consumes structureInput, OUT writes structureOutput (via copyout helper).

```
sels        handler VA        | shape            | bit   | ent | op | I/O
0           0x916c978         | -                | -     | -   | -  | -      (calls this+0xd8 obj vtable+0x2c0; device: returns 0)
1           0x916eae8         | -                | -     | -   | -  | -
2           0x916efdc         | si==6, so==1     | -     | escrow.create | 2 | -
3           0x916e9c8         | si==1            | f0.4  | -   | 3  | BLOB/OUT (TLV count==3 -> 3 OSData -> 0x918fd54)
4           0x916ee10         | si==1            | f0.4  | -   | 4  | -
5           0x916ee80         | si==4            | -     | -   | -  | -
6           0x916e948         | so==1            | f0.15 | -   | -  | BLOB
7           0x916ed6c         | si==1, so==1     | -     | -   | 7  | -
8           0x916e448         | si==1            | f0.14 | -   | -  | -      (also scalar predicate @0x170bd8; else 0xe00002e2)
9           0x916e5a0         | si==3            | f0.4  | -   | 9  | -
10          0x916e5e0         | si==2, so.hi1    | f0.3,f0.4 | - | 0xa | BLOB/OUT
11          0x916e6d8         | si==2            | f0.3,f0.4 | - | 0xb | BLOB/OUT
12          0x916e374         | si==3            | f0.4  | -   | 0xc | -
13          0x916f020         | si==1            | f0.4  | -   | 0xd | -
14          0x916e570         | si==1, so==1     | -     | -   | -  | -      (NotFound path 0xe00002f0 @0x17115c)
15          0x916e120         | si==0xb          | f0.4  | -   | 0xf | OUT
16          0x916e558         | -                | f0.4  | -   | -  | -
17          0x916e990         | si==1            | -     | -   | -  | OUT
18          0x916e7fc         | si==3            | f0.4  | -   | 0x12 | -
19          0x916f0b4         | -                | -     | obliterate-d-key | - | -
20          0x916df8c         | si==2            | f0.4  | -   | 0x14 | OUT
21-22       0x916cc28         | -                | -     | -   | -  | OUT
23          0x916ea0c         | si==1            | -     | device.uuid | 0x17 | OUT
24          0x916f144         | si==4            | -     | devicebackup | 0x18 | BLOB/OUT
25,28-29,47,59-62,99,102-103,134,136,158,163-168 -> 0x917287c | REJECT: immediate 0xe00002c2
26-27,100-101 -> 0x91717d0 | tail-call 0x9192e80 (verified: no blob use; reads only +0x20/+0x28/+0x50)
30          0x916f700         | si==3            | -     | config.set{,.user_uuid,.bind_kek_to_kb,.inactivity_reboot,.escrow_period} | 0x1e | -
31          0x916f2a8         | si==1            | -     | -   | 0x1f | OUT
32          0x916e440         | si==1            | f0.14 | -   | -  | -
33          0x916eec4         | si==4            | f0.4  | -   | 0x21 | -
34          0x916e3b0         | si==2            | f0.14 | -   | 0x22 | -
35          0x916e988         | si==1            | -     | -   | -  | OUT
36          0x916ec90         | si==1            | f0.14 | -   | 0x24 | -
37          0x916e8d4         | -                | f0.14 | -   | -  | -
38          0x916eba4         | si==4            | -     | auth-token | 0x26 | OUT
39          0x916de70         | si==2, so.hi1    | -     | auth-token | 0x27 | BLOB
40          0x916e830         | si==2            | -     | -   | 0x28 | BLOB
41          0x916d6b0         | -                | -     | fdr-access | - | BLOB/OUT
42          0x916eb68         | si==1            | -     | device.verify | 0x2a | -
43          0x916dc3c         | si==1            | f0.1,f0.2 | - | 0x2b | BLOB/OUT
44          0x916e478         | si==2, so==1     | f0.10 | device.remote-session | 0x2c | BLOB
45-46,48,52,56,64,109,116,148,161 -> 0x916c874 | si==3 | f0.10 | device.remote-session | - | OUT
49          0x916ff20         | si==2            | f0.10 | device.remote-session | 0x31 | BLOB/OUT
50          0x916f860         | si==3            | f0.10 | device.remote-session | 0x32 | BLOB/OUT (TLV count==2 -> two (ptr,len))
51          0x916d990         | si==1            | f0.14 | -   | 0x33 | -
53          0x916f4cc         | si==1            | -     | stash.persist | 0x35 | -
54          0x9174130         | -                | -     | -   | -  | -      (jump entry = common epilogue; returns w24=0xe00002e6)
55          0x916d324         | si==1            | f0.4  | -   | 0x37 | -
57          0x916e158         | si==1            | f0.10 | device.remote-session | 0x39 | BLOB/OUT
58          0x916fda4         | si==1            | f0.10 | device.remote-session | 0x3a | BLOB
63          0x9170004         | si==4            | -     | -   | 0x3f | BLOB
65          0x916ef94         | si==2            | -     | -   | -  | BLOB (TLV)
66          0x916f43c         | -                | f0.4  | -   | -  | -
67          0x916f370         | si==3            | -     | -   | 0x43 | BLOB
68          0x916e18c         | si==1            | (tst f0,#0x30) | device.uuid | 0x44 | BLOB/OUT (TLV count==1; element len==0x10 enforced @0x916e288)
69,140      0x916ca9c         | si==3            | f0.4  | -   | -  | -
70          0x916ec54         | si==3            | f0.4  | -   | 0x46 | -
71          0x91701cc         | si==1            | f0.4  | -   | 0x47 | -
72          0x916fdd0         | si==4            | f0.4  | -   | 0x48 | OUT
73          0x9170224         | si==1            | f0.4  | -   | 0x49 | -
74-79,84-85 0x916c9c8         | -                | -     | -   | -  | BLOB/OUT via tail-callee 0x9175108 @0x916ca20 (ent filevault; blob x3, out x3)
80          0x916d588         | si==1            | -     | absinthe | - | BLOB/OUT (TLV)
81          0x916d7c8         | si==1            | -     | absinthe | - | BLOB/OUT (TLV)
82          0x916d744         | si==1            | f0.4  | -   | -  | -
83          0x916dd38         | si==2            | f0.4  | aux.auth | 0x53 | -
86          0x916fed4         | si==3            | -     | opts | -  | -
87          0x916f638         | -                | f0.4  | -   | -  | BLOB
88          0x916da04         | si==1            | f0.4  | -   | 0x58 | BLOB
89          0x916fa68         | si==1            | f0.4  | -   | 0x59 | OUT
90          0x916f550         | si==1            | f0.4  | -   | 0x5a | OUT
91          0x916d530         | si==1            | f0.4  | -   | 0x5b | -
92,157      0x916ca24         | -                | f0.4  | -   | -  | -
93          0x91703bc         | si==1            | -     | -   | 0x5d | BLOB/OUT
94          0x916d0f4         | si==1            | f0.4  | -   | 0x5e | -
95          0x916fe80         | -                | f0.4  | -   | 0x5f | -
96          0x9170580         | si==3            | f0.4  | -   | 0x60 | BLOB (TLV)
97          0x916f5bc         | si==1            | f0.4  | -   | 0x61 | OUT
98          0x916dd94         | si==1            | f0.4  | -   | 0x62 | BLOB (TLV)
104         0x917080c         | si==1            | f0.4  | fairplay (@0x76cc539) | - | BLOB
105         0x91700d0         | si==3            | f0.4  | -   | 0x69 | -
106,156     0x916cc94         | si==1            | f0.11 | -   | -  | -
107         0x916dabc         | so==1            | f0.4  | -   | 0x6b | -
108         0x916df38         | si==1            | f0.4  | -   | -  | BLOB
110         0x916fb78         | si==2            | -     | -   | -  | BLOB/OUT (TLV)
111         0x916d944         | -                | -     | -   | -  | BLOB (TLV; element len==0x10 checked @0x18f7b4)
112         0x9170280         | -                | -     | -   | -  | BLOB/OUT (TLV)
113         0x916db88         | si==3            | -     | devicebackup | - | BLOB/OUT (cold block 0x171828: TLV count, scalar reads)
114         0x916d1e4         | -                | f0.4  | -   | -  | BLOB
115         0x9170948         | -                | f0.4  | -   | -  | -
117         0x917068c         | si==4            | f0.4  | -   | 0x75 | BLOB (TLV)
118         0x916d2e0         | si==2, so==1     | f0.4  | -   | 0x76 | BLOB/OUT
119         0x916d664         | -                | f0.4  | -   | -  | BLOB (TLV)
120         0x916fce8         | si==1            | f0.4  | -   | 0x78 | BLOB (TLV)
121         0x916ce54         | si==1            | f0.4  | -   | 0x79 | -
122         0x916d380         | si==1            | f0.4  | -   | 0x7a | -
123,154     0x916cb60         | si==1            | f0.4  | -   | -  | BLOB
124         0x916f32c         | si==1            | f0.4  | -   | 0x7c | BLOB/OUT (TLV)
125         0x916d3f8         | -                | f0.4  | -   | -  | OUT
126         0x916d010         | si==6            | f0.4  | -   | 0x7e | -
127         0x9170774         | -                | f0.4  | -   | -  | BLOB (TLV)
128         0x916fbc0         | si==1            | -     | device | -  | BLOB/OUT
129         0x917010c         | si==1            | f0.3  | -   | 0x81 | BLOB/OUT
130         0x916d8a4         | si==2            | f0.3  | -   | -  | BLOB/OUT
131         0x916d080         | si==1, so==1     | f0.3  | -   | 0x83 | -
132         0x916d26c         | si==1            | f0.3  | -   | 0x84 | OUT
133         0x91704c4         | si==3            | f0.4  | -   | 0x85 | -
135         0x91702c0         | si==2            | -     | bak | -  | BLOB/OUT
137         0x917046c         | -                | f0.4  | -   | -  | -
138         0x916cec4         | si==1            | f0.4  | memento | 0x8a | -
139         0x916fad4         | si==1            | f0.4  | memento | 0x8b | OUT
141         0x916fe0c         | si==1            | f0.4  | -   | 0x8d | -
142         0x916cdd4         | si==1            | f0.4  | info | 0x8e | OUT
143         0x916ccf4         | si==1, so==1     | f0.4  | -   | 0x8f | BLOB
144         0x916d15c         | -                | f0.4  | -   | -  | BLOB
145         0x916db1c         | si==1            | f0.4  | -   | 0x91 | -
146         0x9170718         | si==1            | f0.4  | -   | -  | OUT
147         0x916fcb4         | -                | f0.4  | -   | -  | -
149         0x916e048         | -                | f0.4  | -   | -  | -
150         0x9170900         | -                | -     | dsme_access | - | OUT via tail-callee 0x91949c0 @0x17093c (out helper + stack OSData)
151         0x916ecf0         | si==1            | f0.4  | -   | -  | -
152         0x916d054         | -                | f0.4  | -   | -  | OUT
153         0x916f204         | si==1            | f0.4  | domain.select | - | BLOB (TLV)
155         0x916d438         | si==3            | f0.12 | -   | 0x9b | OUT
159         0x916cf30         | si==3            | -     | icsc_srp | 0x9f | OUT
160         0x916f0e0         | si==1            | -     | enable_cache_flow | 0xa0 | -
162         0x91709b8         | si==1            | f0.10 | device.remote-session | 0xa2 | -
169         0x916e0b8         | -                | f0.4  | -   | -  | OUT
```
Notes: shape column = cmp value with mismatch-branch (reject/err); `so.hi1` = `cmp #1; b.hi`. f0.N = entitlement-cache bit tested in the path (both polarities occur; typical verdict: `tbnz f0.N → proceed`, else 0xe00002c1 — verified for sel 3 @0x1721fc). ent/op/bit columns derive from dispatcher-region sites only; ent attributions were spot-verified by reading the cstring at the site. Sel 104's row shows fairplay (the generator grabbed the neighbouring log string; direct read @0x170810-0x17081c gives `0x76cc539='com.apple.keystore.fairplay'`). Totals: 55 selectors consume structureInput (47 mapped to in-dispatcher blob-helper calls + sels 74-79/84-85 via 0x9175108); output path used by 64 selectors (55 in-dispatcher + 8 via 0x9175108 + sel 150 via 0x91949c0).

## (c) structure-input consumers — what happens to the bytes

Caller struct → `0x915c5a8(args)`:
- **OOL** (`args+0x40` descriptor non-null, `cbz x0 → inline path`): `desc->vtable+0xe8(map, w1=0x1000=kIOMapReadOnly)`, then mapping obj `+0x78`(addr) `+0x88`(len) → `OSData::withBytes(addr,len)` (`bl 0x919cb1c` → `0xfffffff00a8be478`). Descriptor length is the memory descriptor's own length (offset 0), not the caller's declared 0x1000 (per descriptor recheck).
- **Inline**: `w1=[args+0x38] (structureInputSize)`; `cbz → null`; `x0=[args+0x30]` → `OSData::withBytes(ptr,size)` — allocation and copy both exactly the declared size. **No fixed destination exists, so there is no missing bound here.**
- **TLV parsers** (used by the TLV consumers): `0x915c6b8` = `[u32 count][(u32 len, payload pad4) …]` walk, returns count or 0; checks each entry header ≤ end, `len ≤ L` (L = OSData getLength @obj+0xc), payload end ≤ end (0x915c704-0x915c784). `0x915c7a4(obj,idx)` = `idx < count` (0x915c820) then same per-entry checks, returns `OSData::withBytes(payload_i,len_i)` (a fresh bounded copy). Huge counts exit at the first out-of-range entry — no unbounded loop. Both verified instruction-level.
- **Handler use**: handlers pass the OSData (or `getBytesNoCopy vtable+0xd8` + `getLength vtable+0xa0` pairs) into SEP command builders. Sampled builders validate expected lengths (sel 68: TLV count==1 and element len==0x10 `cmp w0,#0x10; b.ne` @0x916e288; sel 111/110 family: same 0x10 check @0x18f7b4/0x18f424, fail on mismatch) before use.
- **Output copyout** (`0x915c8b8(srcOSData,args)`): picks declared = `+0x60` (or `+0x70` if OOL out desc); if declared < src.getLength() → log `"buffer size %d too small for data size %d"` (`0x76c88b2`) + rc `0xe00002db`; else sets `args->size = src.len` and copies: inline `args->structureOutput ← src.bytes` via GOT thunk `0x919cfcc` (`0xfffffff007ed6268`, memcpy-shaped); OOL: out-desc `+0xd8/+0xd0(0,src,len)/+0xe0`. **Copy length = source object length (kernel-chosen); caller-declared size is only a lower-bound gate.**

Trust audit — every input-derived value and its bound:
| site | value from input | use | validated |
|---|---|---|---|
| 0x915c670-0x919cb1c | structureInputSize | OSData alloc+copy len | yes: allocation==len |
| 0x915c6b8 | count / per-entry len | loop bound / stride | yes: len≤L, ends≤D+L (0x915c748,0x915c764,0x915c778) |
| 0x915c7a4 | idx(const), count, len | element walk → OSData copy | yes: idx<count (0x915c820), len≤L (0x915c844), end≤D+L (0x915c864) |
| 0x915c8b8 | src.getLength() | copyout len | copy ≤ declared (gate first); source len internal |
| 0x171828 (sel113) / 0x1718a0 (sel3) | blob (ptr,len) | vtable getters → 0x177390 / 0x1721b8 | len = blob len; no arithmetic on caller values |

**No app-reachable, input-derived size/count/index was found used before validation to bound a copy, offset walk, or loop. No kernel pointer is copied to the attacker's buffer with an attacker-chosen length; the only copyout source is the kernel-side OSData (or stack OSData, sel 150), whose length is internal.**

## Device evidence (24A446, uid 501, no entitlements; results/_selsweep_all_24A446_2026-11-27.txt)

sel 0/1: `0` for all shapes incl. 8 KB OOL (handlers read no args); sel 7: `0` @ si=1 st=8 so=1 sos=8; sel 3/4: `0xe00002c1` (f0.4='keystore.device' missing) — earlier bad-shape runs gave 0xe00002c2; sel 5/6: `0xe00002c1`; sel 8: `0xe00002e2` (43 shapes; f0.14/f0.4+scalar predicate); sel 9: `0xe00002e2`. All consistent with the static gates above.

## (d) Ranking + best next on-device test

1. **sel 96** — best single candidate: app-reachable shape (si==3), TLV blob consumer, op 0x60, and its SEP command builder is the least-audited part (below the validated entry). 
2. **sel 111/110/112 family** (0x18fxxx builders) — same shape; element-len checked at entry, builder internals unproven.
3. **sel 50** — TLV count==2 → two (ptr,len) into a command builder; gated by f0.10/ent string. 4. sel 3 (TLV==3 → 3 OSData @0x918fd54) richest but needs 'keystore.device'. 5. Output leak path: closed (source-length copy).

Best next ON-DEVICE test: service `AppleKeyStore` (open type 0); selectors **96, 111, 112, 110, 98, 40, 63, 65, 67, 87, 93, 104, 108, 119, 127, 144, 153, 128**, each:
payload inline (`si` per table) with structureInput = TLV: `[u32 count=1][u32 len=0x10][16B pattern]` (+pad4); variants count=2/3 and hostile `[count=2][len=0x1000]` (must not crash; expect 0xc2).
sizes: (a) st=64 sos=0x4000, (b) st=64 sos=0x10 (expect `0xe00002db` = reached the copyout, handler ran), (c) OOL st=8192.
read: return code + output bytes; keys: `0` success (inspect output for disclosure), `0xe00002db` reached copyout (escalate), `0xc1/0x2e2/0xc2` still gated.

VERDICT: NO-ISSUE-FOUND for the app-reachable structureInput surface (blob→OSData is size-accurate; TLV count/len/ends bounds-checked; copyout length internal). Residual OPEN (not bugs): SEP command-builder internals past sampled entry blocks (sels 96/110/111/112/50/3/74-85); on-device reachability measured only for sels 0-9. Report: /path/to/sptm-lab/results/sub_aks_deep_2026-11-28.md
