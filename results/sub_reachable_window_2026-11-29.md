<!--
[INPUT]: hash-pinned 24A446 kernelcache; IOSurface read-twice census; Apple-
        KeyStore selector table and OOL copy path; measured app reachability;
        and the bounded parser-call scan.
[OUTPUT]: records whether the validate-then-re-read pattern reaches the
          measured uid-501 app surface, separating static leads from device
          positives and arbitrary kernel R/W.
[POS]: host-only reachable-surface adjudication. It is the reachability
      companion to the IOSurface parser load census.
-->

# Reachable validate-then-re-read window hunt — iOS 27.0.1 24A446 (iPhone14,6)

Static only. Kernel `lab/kc/kernel-24A446.decompressed` sha256 `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` (matches the pinned hash of `results/sub_aks_deep_2026-11-28.md`). All VAs unslid fileset, chained-fixup base `0xfffffff007004000`.
Tooling: prior `lab/kc/dis_va.py`, `lab/kc/resolve_stub.py`, `lab/kc/kext_callers.py`, `lab/kc/funcstarts.py`; new (this audit, committed under `lab/kc/`): `reachwin_scan.py` (stub-resolve + parser-call-site scan + dispatch-root BFS per kext), `reachwin_callers.py` (reverse callers within a kext with stub resolution), `reachwin_refs.py` (data-pointer/vtable-slot check for hit functions).
References: `results/sub_read_twice_2026-11-29.md` (the IOSurface sel-10 window), `results/sub_aks_deep_2026-11-28.md` (AKS selector table/gates), `results/_selsweep_all_24A446_2026-11-27.txt` + `JBApp/SSHServer.swift:5439-5600` (sweep semantics: open types 0..7; a code is recorded iff `code != 0xe00002c2`; "cannot open" only if every type failed).

## 0. TL;DR
No reachable validate-then-re-read window exists for this app. The only app-reachable OOL consumer service (AppleKeyStore) snapshots the OOL pages into a fresh kernel `OSData` (single `memcpy`) in its blob helper `0x915c5a8`, before any handler sees a byte; it imports no `strnlen`/`OSUnserialize*` at all, and every `withCString`/`strlen` site reachable from its dispatch was verified to operate on constant or client/SEP-derived strings. Every other measured-reachable service (IOMobileFramebuffer, AppleJPEGDriver, H1xANELoadBalancer) cannot receive an OOL input at all for its reached selectors (fixed inband sizes ≤ 0x1000; the discoverable "wild" selectors in the IOMobileGraphicsFamily kext are inline-field-gated). IOSurfaceRoot sel 10 (`0x9c62ef4`) remains the only instance of the exact pattern — and it is dead for this app per the caller's on-device measurement.

## 1. Parser primitives used as scan targets (re-verified this session)
- `strnlen` = `0xa1f54a0`: `0xa1f54a8 b.mi 0xa1f5550` (len<0 → unbounded); NEON zero-scan body.
- `strlen` = `0xa1f5550`: `0xa1f555c and x1,x0,#~0xf; ... uminv` scan, returns index — found this session (prior audits had no VA for it).
- `OSString::init(strnlen 0x3fffe)` = `0xa8f1464`: `0xa8f148c mov w1,#0x3fffe; 0xa8f1490 bl 0xa1f54a0` (the sel-10 window's re-read).
- `OSString::withCString` factory = `0xa8f2414`, `OSSymbol::withCString` = `0xa8f44f8`, `OSUnserializeXML` = `0xa8f8968`/`0xa8f8680`, `OSSerializeBinary` = `0xa8f9908` (identities as in the sibling report; reused as scan targets).
- `OSData::withBytes` = `0xa8be478`: resolved from AKS stub `0x919cb1c` → slot `0x7ed6010` word `0x80110000038ba478` → `0xa8be478` (`lab/kc/resolve_stub.py`); shape = metaclass alloc + vtable+0x80 `(src,len)` call.

## 2. Reachable set and dispatch tables (enumerated)
- **AppleKeyStore** (`com.apple.driver.AppleSEPKeyStore`): custom 2-arg `externalMethod` `0x917619c`, dispatcher `0x916c778`, **169-entry relative jump table `0x9174d30` base `0x916c868` — decoded this session** (sel 3 → `0x916e9c8`, sel 112 → `0x9170280`, sel 169 → `0x916e0b8`; all match `_aks_deep_table_24A446.json`); sel 0 pre-table `0x916c978`.
- **IOMobileFramebuffer** (`com.apple.iokit.IOMobileGraphicsFamily`): 5 IOUserClient2022 tables — `n=59 @0x8032560` (the class the sweep exercised: every swept size matches this table's `structIn`, e.g. sel 5 st=0x6e0, sel 17 st=0xc0c, sel 56 st=0x9c), plus `n=4 @0x8032fb0`, `n=3 @0x803330a0`, `n=5 @0x80331e0`, `n=15 @0x80332d0`.
- **AppleJPEGDriver**: 1 table `n=10 @0x7e2f7f8` (st ∈ {0,0x58,0x1000,0xda0,0x4}).
- **H1xANELoadBalancer** (`com.apple.driver.AppleH11ANEInterface`): 7 tables (n=3/11/11/3/9/8/4). The swept class = **`0x7dcfaf8` (n=11)** — swept shapes match it exactly (sel 0 st=0x88, sel 5/6 st=0x828, sel 10 si=1, sou=0).
- **AppleCLCD2** (`com.apple.driver.AppleMobileDispH14P-DCP`): no 0x18-style table found by the census (`roots=0`); the sweep block is byte-identical to the IOMobileFramebuffer block → it is the same IOMobileFramebufferUserClient capture (inference; DCP kext supplies the node).
- **IOSurfaceRoot** (reference, dead): 120-table `@0x8077620` — wild (`structIn=0xffffffff`) sels 0,9,10,11,19,24,26,46-48,50,54,60,69-71,79,84,86,106-108,110,114.

## 3. Method + self-check
`reachwin_scan.py` per kext: resolve chained-fixup stubs (`adrp x17;add;ldr x16,[x17];braa` → slot word → `BASE+low32`; counts: AKS 163, IOMobileGraphicsFamily 181, AppleJPEGDriver 104, AppleH11ANEInterface 269 stubs), scan all `bl/b` sites, keep those whose (stub-resolved) target ∈ parser set, attribute via LC_FUNCTION_STARTS, then BFS over direct internal edges from the census/jump-table handler roots.
Self-check (reproduces the sibling report): for IOSurface it finds `0x9c62efc -> 0xa8f2414 OSString::withCString` inside the sel-10 worker `0x9c62e90` and marks it REACHABLE from the sel-10 dispatch root — the window call site is detected end-to-end.

## 4. Findings per service
### 4.1 AppleKeyStore (the only gold-verified reachable service)
- **Blob path is copy-first.** `0x915c5a8` (blob→OSData helper): `0x915c5dc mov w1,#0x1000` + `0x915c5e4 blraa [x16,#0xe8]` (IOMemoryDescriptor::map, read-only) → `0x915c600 ldr x8,[x16,#0x78]!`(getAddress) / `0x915c620 ldr x8,[x16,#0x88]!`(getLength) → `0x915c638 bl 0x919cb1c`(**OSData::withBytes** `0xa8be478`; kalloc+memcpy bounded by the mapping length) → `0x915c65c` release. The mapping never escapes; every consumer reads only the kernel copy.
- A second, identical map→getAddress→getLength→withBytes site exists in fn `0x9189900` (`0x918958`/`0x91897c`/`0x91899c`/`0x9189b4`). No other `w1=0x1000` map sites in the kext (full `__text` scan: 66,031 insns, 2 sites).
- 49 call sites of `0x915c5a8` inside the dispatcher; **sel 112** (the selector that verifiably ran, 0xe007c018) calls it first: `0x9170280 bti j; 0x917028c bl 0x915c5a8; 0x9170298 bl 0x915c6b8` (TLV count walker). Sel 0/1/7 have 0 blob sites (`_aks_deep_table` `blob_by_sel`) — they never read structure input.
- **No `strnlen`/`strlen`-on-input/`OSUnserialize*` anywhere in the kext** (79 parser-family hit sites, all memcpy/strcmp/withCString/withBytes). The withCString cluster (`0x916b2b0` ×12, `0x916b62c` ×12) and `OSSymbol` site `0x91601c8` are formatters: call sites pass constant cstrings (e.g. `0x9172b40 adrp x1,#0x76cc000; add x1,x1,#0x55; 0x9172b54 bl 0x916b2b0`; body strings at `0x76cb000+...`). The one `strlen` site `0x919abf4` takes the constant key arg (`0x919bb40 add x1,#0xf78` … `0x919bb54 bl 0x919abc0`), bounds it `cmp x2,#0x10` after the scan.
- **Conclusion: no live-page re-read; the validate-then-re-read window cannot exist on this path** (there is nothing to race — no code reads the mapping after the copy, and the copy's bound is the descriptor length).

### 4.2 IOMobileFramebuffer (IOMobileGraphicsFamily)
- Handlers that ran per sweep (0/0xbc codes): sels 3,4,5,6,7,8,12,13,14,18,19,20,25,26,28,29,31,33,49,50,51,53,56,57 → fns `0x9ac90dc,0x9ac920c,0x9ac9250,0x9ac92d8,0x9ac94ac,0x9ac9508,0x9ac9e04,0x9ac9e14,0x9ac9e90,0x9aca00c,…` (59-table).
- Scan: 16 parser-family hit sites in the kext (`0x9ada15c withCString`, `0x9adfe6c strlen`, `0x9ae1a50 OSSymbol`, strcmp/memcpy) — **none is in the direct closure of the 74 table roots** ("NOT reached from roots"); `0x9ada0d8`/`0x9add1e8` appear only as `__const` pointers `0x80370b0`/`0x8036ce8` and `0x9ae19fc` only in `__mod_init_func` (startup).
- **No OOL lane**: reached selectors' `structIn ≤ 0xc0c` (all < 0x1000) → inband only (kernel copies at IPC layer). The only wild (`0xffffffff`) entries are other classes; their handlers gate on the inline fields themselves — `0x9ac9b04`: `ldr w8,[x2,#0x38]; cmp w8,#0x48; b.ne` then uses `[x19+0x30]`; `0x9ac9b94`/`0x9ac9bf4`: `cmp …,#0x10`; `0x9ac9c84`: `[x2+0x38]`-derived. None reads `[x2+0x40]` (the OOL descriptor) → OOL calls are rejected by the handlers' own size checks (args size is 0 for OOL).

### 4.3 AppleJPEGDriver
- Reachable hits from the 10-entry table: `0x8c71bb4`/`0x8c72bc8` (called by table sels 5/7 handlers `0x8c7b6cc`/`0x8c7b734`) and `0x8c721d4` = a C++ vector-grow helper (`ldp x9,x8,[x0]; sub x22,x8,x9; asr x21,x22,#2; cmp x1,x22,asr#2` — container internals, not buffer parsing).
- The `withCString`/`strlen` clusters (`0x8c6d9b4` ×9, `0x8c753d8` ×6, `0x8c6d43c`/`0x8c6d5f4` strlen) are **not reached** from the table (callers `0x8c6c854` — itself only a `__const @0x7e2e168` pointer — and `0x8c73cc0`).
- Sizes: max `st=0x1000` (sels 4/5) → OOL impossible (`ool_input_size > 0x1000` required by `is_io_connect_method`) → inband only, no live pages.

### 4.4 H1xANELoadBalancer
- Swept table `0x7dcfaf8` sels 0,1,10 returned 0; sels 5/6 reached the handler (0xe00002f0). From those 11 roots: reachable parser hits = memcpy sites + one strlen fn `0x89b2f08` (8× `strlen`; walks `[x1+0x18]`-linked items with string names — kernel-object names, no app pointer).
- All `strnlen` fns (`0x896aa88,0x8981d24,0x89c6ef4,0x89c72d0,0x89ef5b8,0x89f2230,0x8a255e8,0x8a396b8,0x8a63294`) remain **NOT reached** from the LoadBalancer roots even with the full 7-table root set (`roots=47`) they are unreached except via other ANE classes. Sizes ≤ 0xc50 → inband only.

### 4.5 AppleCLCD2 / AppleMobileDispH14P-DCP, and the type-2 sweep family
- DCP kext: no dispatch table in the census; `roots=0` → these handlers (incl. `0x8ebb630 OSUnserializeXML` site) were **not assessed**. The sweep's AppleCLCD2 block is byte-identical to IOMobileFramebuffer's → treated as the same client capture.
- The 13 type-2 services with identical 3-value results (`AppleMesaShim`, `AppleSPUHIDDriver`, …, `AppleARMPMUPowerSensor`) are a sweep artifact (one client answering for all); not analyzed.

## 5. Gate facts backing the "no OOL lane" claims
- `is_io_connect_method` (0xa9ce880..): OOL input requires `ool_input_size > 0x1000` else `0xe00002bf`; descriptor built with `kIODirectionOut|kIOMemoryMapCopyOnWrite`; `structureInputSize` stays 0 for OOL calls (`results/sub_ool_mismatch_2026-11-28.md`, instruction-level).
- IOUserClient2022 dispatch gate `@0xa9d0774`: `0xa9d07e0 ldr x8,[x2,#0x40]` (descriptor); if non-null `0xa9d07f8 ldr x9,[x16,#0xb0]!` (descriptor **getLength**) then `0xa9d082c cmp x8,x19; b.ne err`; else `0xa9d0850 ldr w8,[x2,#0x38]` (inline size) vs required. ⇒ OOL reaches a handler only for `structIn==0xffffffff` or fixed `>0x1000` with matching length. In the reachable set only IOSurface-family has wild selectors.

## 6. Plain-app reachability + ranking
- **Reachable (no entitlement, uid-501 instrument evidence):** AppleKeyStore sels 0,1,7 (no input), **112 (input-consuming, ran)**; IOMobileFramebuffer sels 3-8,12-14,18-20,25-33,49-57 (opened type 0, handler codes incl. 0x0); AppleJPEGDriver sels 0-9 (type 0); H1xANELoadBalancer sels 0,1,5,6,10 (type 1). Per-selector entitlement gating for the last three was **not** audited (unverified).
- **Gated (verified):** AKS sels 3-6 (`f0.4` = keystore.device gate, static `0x1721fc`), 8/9 (not-permitted), 104 (fairplay), etc.; not exercises of this window anyway.
- **Ranking of closest things (none is a reachable window):**
  1. IOSurfaceRoot sel 10 (`0x9c62ef4`, re-read at `0x8f1490/0x8f14e4`) — exact pattern, **dead** for this app.
  2. AppleKeyStore sel 112 (`0x9170280`, blob at `0x915c5a8`@`0x917028c`) — OOL lane exercised on device, but copy-snapshot-first at `0x915c638`.
  3. IOMobileFramebuffer sel 5 `0x9ac9250` (st=0x6e0, ran, `0xbc`) / sel 17 `0x9ac9fb8` (st=0xc0c) — app bytes reach a running handler but only via the inband kernel copy.
  4. AppleJPEGDriver sels 4-7 (`0x8c7b698/0x8c7b6cc/0x8c7b700/0x8c7b734` → `0x8c71bb4`/`0x8c72bc8`) — same inband-only status.
  5. H1xANELoadBalancer sel 0 `0x8a037a4` — same.

## 7. Unverified / limits
- `strlcpy`/`strlcat` VAs not located (absent from the name files) → not scanned; `strlen`/`strnlen`/`withCString`/`OSUnserialize*`/`OSData::withBytes`/`memcpy` are covered.
- Direct-edge BFS is blind to purely-indirect edges; mitigated with `reachwin_refs.py` for all key hit fns (only IOMFB `0x9ada0d8`/`0x9add1e8` have `__const` references; no evidence either is an app-input parser).
- AKS descriptor uses outside the two map helpers were not exhaustively excluded (indirect calls); sel-112 on-device code taken from the caller's measurement (the sweep excerpt shows sels 0-9 only).
- AppleCLCD2/DCP handlers not assessed (no census table).
- Command log: `reachwin_scan.py` runs (IOSurface; AKS+IOMFB+JPEG+ANE; scan2.txt), `reachwin_callers.py` runs (AKS blob/withCString callers; IOMFB + JPEG hit parents), `reachwin_refs.py` runs, `resolve_stub.py 0x919cb1c/incoming veneers`, `dis_va.py` on `0x915c5a8/0x9189900/0x9170280/0x919abc0/0x8c71bb4/0x8c721d4/0x89b2f08/0xa8be478/0xa8f1464/0xa8f8968/0xa1f54a0/0xa1f5550/0xa9d0774/0x9ac9b04/0x9ac9b94/0x9ac9bf4/0x9ac9c84`, jump-table decode script.

VERDICT: NO-REACHABLE-WINDOW (closest: IOSurfaceRoot sel 10 @0x9c62ef4 — dead; among reachable: AKS sel 112 @0x9170280 whose OOL bytes are snapshot-copied at 0x915c5a8->0x915c638 before any parse) + /path/to/sptm-lab/results/sub_reachable_window_2026-11-29.md
