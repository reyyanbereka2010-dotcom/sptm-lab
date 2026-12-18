<!--
[INPUT]:  T8140 (iPhone17,5) kernelcaches A=24A446 27.0.1, B=24B156 27.2.1,
           C=24C5058a 27.3 beta; T8140 24B156 SPTM/TXM/SEP extraction;
           T8140 24A446/24B156 AMFI and CoreTrust kexts; prior receipts
           results/coretrust_full_enum_24A446_24B156_2026-12-11.md,
           results/coretrust_27.3b_check_*, results/deep_diff/*, the
           A-side Exclaves callback receipt
           /private/tmp/exclaves_stats_callback_A.asm, and the 2026-12-17
           direct-USB rerun receipts
           results/exclaves_indicator_rerun_24A446_2026-12-17.txt,
           results/exclaves_rerun_24A446_2026-12-17/*, and the target
           SpringBoard entitlement pull
           results/springboard_target_24A446_probe_2026-12-17.txt
[OUTPUT]: Static audit verdict for CoreTrust, AMFI/trustcache/TXM trustcache
           paths, and the Secure Exclaves CVE candidates in T8140. It also
           records bounded AiPhone selector probes and the 24B156
           SensorAccess/SpringBoard/CheckerBoard caller-chain evidence plus the
           target 24A446 SpringBoard entitlement pull. The selector-0x1e
           kernel heap-overflow candidate
           (CVE-2026-145396) and the distinct selector-0x21 permission issue
           (CVE-2026-145421) are recorded; arbitrary kernel R/W is not
           established; no memory-corruption bug is found in CoreTrust or
           trustcache/TXM. A host-only A/B/C regression oracle and remediation
           invariants are recorded for the Exclaves allocation-width fix.
[POS]:    Dated report for the T8140 CoreTrust/trustcache/Secure Exclaves
          static audit of 2026-12-16, with bounded AiPhone runtime evidence
          and the 2026-12-17 direct-USB rerun.
-->

# T8140 CoreTrust / trustcache / Secure Exclaves static audit (2026-12-16)

Host-side static analysis plus bounded runtime checks on the authorized AiPhone.
The runtime checks used a zero-argument baseline, a selector-specific null-data/
no-count replay, one exact oversized-count request, and the documented
selector-0x21 API plus raw zero-payload comparison (including the 2026-12-17
direct-USB rerun). No state-changing request was sent.
Evidence labels: `[O]` observed in the named artifact; `[I]` inferred from observed
code/data; `[U]` unverified or blocked.

## 0. Verdict up front

`[O]` **CoreTrust (24A446 -> 24B156): exactly 3 changed functions; 24B156 -> 24C5058a: 0 changed functions.**
All three changes are validation/resource-hardening deltas, not memory-corruption
fixes:

| function | A = 24A446 kernelcache VA (file off) | B = 24B156 kernelcache VA (file off) | delta |
|---|---|---|---|
| fn[55] | `0xfffffff009b6cc44` (`0x2b68c44`) | `0xfffffff009bac6a4` (`0x2ba86a4`) | `cmp x25, #0x400` -> `#0x7fd` (threshold 16 -> 32 entries) |
| fn[92] | `0xfffffff009b6f83c` (`0x2b6b83c`) | `0xfffffff009baf29c` (`0x2bab29c`) | adds `min(len, 0xf)` clamp before `+1` |
| fn[115] | `0xfffffff009b71ba8` (`0x2b6dba8`) | `0xfffffff009bb160c` (`0x2bad60c`) | adds a 0x10-step linked-record walk cap |

`[O]` **No memory-corruption bug was found in the T8140 CoreTrust delta or in
the audited AMFI -> kernel trustcache -> TXM trustcache query/load/unload paths.**
The trustcache query path accepts an unvalidated caller length from AMFI selector 6,
but the TXM side never uses it as an array index or copy length for a store; it is
only a read-only hash compare bound with per-version minimum-length gating.

`[O]` **One Secure Exclaves kernel heap-overflow candidate was observed in
T8140 24A446 and is fixed in 24B156 and 24C5058a:** mach trap #88
(`exclaves_stats`), selector `0x1e`, 32-bit allocation truncation
(`lsl w20, w19, #8`) paired with a 64-bit/low-32-bit worker loop.
`[I]` This is the strongest candidate for **CVE-2026-145396** (integer overflow,
improved input validation) and is directly userland-invocable, without a prior
kernel read/write primitive to trigger the corruption, by any process that passes the
`com.apple.private.exclaves.stats-server` gate.
`[I]` The static evidence establishes a linear kernel heap corruption, not an
arbitrary kernel read/write primitive.

`[U]` **CVE-2026-145402** (memory corruption, improved memory handling) is not
yet pinned to a concrete changed function. The inspected Exclaves/AMFI/SEP
candidates do not show a clear bounds/memory-corruption fix matching it.

`[O]` **CVE-2026-145421 candidate:** the 27.3 / `24C5058a`
`_exclaves_ctl_trap` adds a selector-`0x21` handler (`0xfffffff00ac42744`,
length check `0x18`) and a guard for
`com.apple.private.exclaves.indicator_min_on_time` at `0xac4200c`. A and B do
not implement selector `0x21`: their jump tables cover selectors `0x01..0x20`
only, and an authorized selector-`0x21` call reaches
`KERN_INVALID_ARGUMENT (4)` without dispatching a handler. The documented
`_exclaves_indicator_min_on_time` wrapper in both A (`0x237e59abc`) and B
(`0x23c46babc`) passes selector `0x12` (`w1 = 0x12000000`, `w4 = 0x20`), which
is already gated by `indicator_min_on_time`. In 24B156, the SensorAccess
method `-[SensorAccessIndicator getRemainingTimeThrowsAndReturnError:]` calls
that wrapper with the documented three-output ABI, and its
CheckerBoard/SpringBoard callers carry the
`com.apple.private.exclaves.indicator_min_on_time` entitlement. The corrected
documented call on `24A446`, including the 2026-12-17 direct-USB rerun,
returned `KERN_DENIED (53)` with zero outputs for this unentitled uid-501 app;
the raw selector-`0x21` zero-payload comparison also returned `ret=53` at the
pre-dispatch generic check, not at an implemented state-bearing handler.
`[I]` The selector-`0x21` diff is therefore not an unguarded selector path on
A/B, and its attribution to CVE-2026-145421 remains an inference; target A is
not shown vulnerable via selector `0x21`. Neither probe establishes privileged
operation reachability or arbitrary kernel R/W.

`[U]` Callback provenance, entitlement holders on 27.0.1, and the exact
advisory-to-function attribution remain unverified. The bounded runtime result
is recorded in section 4.6. It does not validate the overflow count or the
runtime-fixed callback.

---

## 1. Artifacts and identity

### 1.1 T8140 kernelcaches (`com.apple.kernel` + embedded kexts)

| build | label | path | sha256 |
|---|---|---|---|
| 27.0.1 24A446 | A | `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5` | `15bf13577c6e8c3d4f10b95d93a8315a8a80027fd9b25a94951570b719bace25` |
| 27.2.1 24B156 | B | `lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5` | `de8b6ffd267ba1a1fee706ff553a86ad8f914e180851362dd28687983bf7d8b9` |
| 27.3b 24C5058a | C | `lab/kc/24C5037i/24C5058a__iPhone17,5/kernelcache.release.iPhone17,5` | `640cfdfad86067dbfa4bbf6c3b60192af9d9ba64aaf1a5f3507d228490412bc8` |

For A/B core-kernel VAs, `file offset = VA - 0xfffffff007004000`; kext VAs are
mapped through their embedded filesets. All final findings below use these
T8140 files. T8110 (`iPhone14,6`) artifacts are not used as T8140 evidence.

### 1.2 Firmware provenance caveats

- `[O]` T8140 24B156 firmware extracted under `/private/tmp/sptm-sep-audit/Firmware/`:
  - `sptm.t8140.release.im4p` decodes to `4500fb68d7232865abf03c04bf1455c69c1983730a90f20dd0fd1bd71db983ca` (1,212,448 B), build string `SPTM-820.40.24|2026-10-03:14:50:35.671934`.
  - `txm.iphoneos.release.im4p` decodes to `664ec04c89b0b2d6e81638b773e8551d999155bc7edb7382f2b3ecdd4f75461e` (557,088 B), `TrustedExecutionMonitor_Guarded-217.0.2`.
  - `[O]` the 24B156 TXM payload is byte-identical to the T8110 24B156 TXM payload present in `.analysis/27.2.1_24B156/extracted/24B156__iPhone14,6/Firmware/txm.iphoneos.release`.
  - SEP: `sep-firmware.v59.RELEASE.im4p` and `sep-patches.v59.im4p` are encrypted (AES-CBC with device-GID-wrapped keybags); SEP internals are `[U]`.
- `[U]` **T8140 24A446 SPTM/TXM firmware is absent from the workspace.**
  `/path/to/sptm-resources/sptm_27.0.1.im4p` and `txm_27.0.1.im4p` decode to
  `92f1f932...` (1,196,064 B) and `e0589318...` (557,088 B), which are byte-identical to the
  `iPhone14,6` (T8110) 24A446 extraction (`sptm-27.0.1/24A446__iPhone14,6/Firmware/`). Their
  T8140 provenance is unverified; TXM 27.0.1 conclusions are therefore qualified `[U]`.
- `[O]` The 27.0.1 SPTM report `reports/SPTM_diff_27.0.1_24A446_vs_27.3_beta_24C5037i.md`
  compares `92f1f932...` (T8110 27.0.1) with `caee8447...` (T8140 27.3b) and is a
  cross-device comparison, not T8140-to-T8140 evidence.

---

## 2. CoreTrust audit

### 2.1 Evidence

The authoritative host-only enumeration is
`results/coretrust_full_enum_24A446_24B156_2026-12-11.md` (139 functions per side,
aligned by index), cross-checked against the embedded T8140 kernelcache kexts:

- `[O]` A -> B deltas:
  - fn[55] same-size single immediate:
    - A standalone kext VA `0xfffffff0094ebb84`, file offset `0x10874`; instruction `0xfffffff0094ebc8c` at file offset `0x1097c`: `cmp x25, #0x400` encoding `0xf110033f`.
    - B standalone kext VA `0xfffffff009525ea4`, file offset `0x10874`; instruction `0xfffffff009525fac`: `cmp x25, #0x7fd` encoding `0xf11ff73f`.
    - `x25 = x24 << 6`; the following `b.lo` slow-path predicate moves from entry count `<16` to `<=31`. `[I]` size-class/entry-count threshold change; no obvious memory-safety direction.
  - fn[92]: adds `min(x8, 0xf)` via `cmp x8,#0xf; mov x9,#0xf; csel x8,x8,x9,lo` before `add x8,x8,#1` (B VA `0xfffffff009528b1c..0xfffffff009528b28`). `[I]` clamps parsed length/record count to 15 before an increment; validation hardening, not memory corruption.
  - fn[115]: adds record counter `w28 = 1`, `add x28,x28,#1`, `cmp x28,#0x10`, `b.ne` walk loop (B VA `0xfffffff00952ae6c`, `0xfffffff00952af74..0xfffffff00952af7c`). `[I]` bounds a linked-record traversal to at most 16 iterations; resource-exhaustion hardening, not memory corruption.
- `[O]` B -> C canonical function diff is **0 changed functions**.
- `[O]` CoreTrust has no register-indexed addressing in the audited functions and no
  uid-501 entry to fn1/fn2; prior verdict stands: no OOB store, no kernel read/write.

### 2.2 Reachability and xzone impact

`[U]` Exact attacker-controlled input path from crafted CMS/certificate/trust-object
data into fn[55]/fn[92]/fn[115] is not fully proven; CoreTrust kext symbols are
stripped and caller-side contract mapping is incomplete. Even if reached, the three
deltas do not introduce or fix a memory-corruption primitive.

`[I]` xzone-malloc impact: none from CoreTrust. There is no observed OOB
read/write primitive to analyze against typed buckets, zero-on-free, externalized
metadata, PAC-signed free-list links, guard pages, or MTE policy.

---

## 3. AMFI / core-kernel trustcache / TXM trustcache audit

### 3.1 AMFI user client and selector surface (T8140 24A446)

- `[O]` AMFI kext fileset: `__TEXT_EXEC` VA `0xfffffff0091f53a0`, file offset `0x21f13a0`; `externalMethod` VA `0xfffffff0091f55c8` (file offset `0x21f15c8`).
- `[O]` Selector dispatch table VA `0xfffffff0080bcf58`, selectors `0..0x11`, entry stride `0x18`:
  - selectors `2`/`7` (`loadTrustCache`) gated by `com.apple.private.amfi.can-load-trust-cache`;
  - selector `5` gated by `com.apple.private.amfi.can-load-cdhash`;
  - selector `6` (`isCdhashInTrustCache`) has no AMFI entitlement check in the dispatch path.
- `[O]` AMFI `copyBytesFromInputArguments` VA `0xfffffff0091f6098`: descriptor path up to `0x10000000` bytes; inline path uses `structureInputSize` at `[args+0x38]` up to `0x10000000`, accepts 0; kernel buffer allocated with a length-sized allocation, copies exactly the caller length, and passes buffer+length onward.
- `[O]` AMFI `Info.plist` for personality `AppleMobileFileIntegrity` (kernelcache around file offset `0x4517ebb`) has `IOUserClientClass = AppleMobileFileIntegrityUserClient` and **no `IOUserClientEntitlements` / inline entitlements key**. Sandbox profile data contains `AppleMobileFileIntegrityUserClient` (kernelcache file offsets `0xc01b33`, `0xcfdc5b`, in the region associated with `amfid`/platform profiles).
- `[U]` Whether an ordinary sandboxed uid-501 process can open the AMFI user client depends on runtime sandbox/IOKit policy; no runtime check was performed. Selector 6 is expected to be reachable by processes whose sandbox permits that class (e.g., `amfid`-style platform profiles), but this is not runtime-verified.

### 3.2 Kernel trustcache query path (A -> B -> C)

- `[O]` T8140 core-kernel trustcache functions:
  - A: `unload_trust_cache` `0xfffffff00b131b14` (file `0x412db14`), `load_trust_cache` `0xfffffff00b131c68` (file `0x412dc68`), `load_trust_cache_with_type` `0xfffffff00b131ce4` (file `0x412dce4`), `txm_load_trust_cache` `0xfffffff00b131f78` (file `0x412df78`), legacy loader `0xfffffff00b132134` panics, query `0xfffffff00b1321a0` (file `0x412e1a0`), hardcoded helper `0xfffffff00b132258`.
  - B: query `0xfffffff00b17bcb0` (file `0x4177cb0`), `load_trust_cache_with_type` `0xfffffff00b17b7f4` (file `0x41777f4`), `txm_load_trust_cache` `0xfffffff00b17ba88` (file `0x4177a88`), kernel TXM dispatcher helper `0xfffffff00b17daf0` (file `0x4179af0`), kernel-side TXM wrapper `0xfffffff00b17b4b0` (file `0x41774b0`), helper `0xfffffff00b17c664`.
  - C: query `0xfffffff00b1ddc5c`; query-path behavior remains identical to A/B.
- `[O]` AMFI selector 6 query path: A handler `0xfffffff0091f5a60` -> kernel query `0xfffffff00b1321a0`; B handler `0xfffffff009232450` -> kernel query `0xfffffff00b17bcb0`; C handler `0xfffffff00926f190` -> `0xfffffff00b1ddc5c`. Query types 1/2/3 are chosen by scalar-input presence.
- `[O]` The kernel query consumes the caller-supplied length without enforcing a fixed trustcache length in the kernel wrapper; length is forwarded into the TXM selector `0xe` RPC.
- `[O]` B `load_trust_cache_with_type` `0xfffffff00b17b7f4` validates pointer/length overflow, gates selectors `3..0x1b` by table entry field `+0x10` and entitlement `com.apple.private.pmap.load-trust-cache`, rejects without entitlement with error `0x35`, allows selectors `0xd`/`0xe` per init flags, and panics on overflow diagnostics (`"overflow on the img4 object..."`, `"overflow on the ext manifest..."`). B `txm_load_trust_cache` `0xfffffff00b17ba88` copies two caller buffers, validates via `0xb17e320`, builds the 5-argument selector `0xc` call, expects 3 return words and status byte `0x23`, and frees buffers.

### 3.3 TXM side (24B156 T8140-valid TXM payload; 27.0.1 TXM qualification)

- `[O]` TXM 24B156 selector dispatcher: `w16 = selector - 1`; rejects `> 0x37` with `0xa1`; jump table at `0xfffffff01703b684` relative to `0xfffffff01703b208`.
  - selector `0xc` -> `0xfffffff01703b350`, which masks `arg0` to 8 bits and calls `0xfffffff01703ba28`.
  - selector `0xd` -> `0xfffffff01703b4a8`; selector `0xe` -> `0xfffffff01703b2e8`; selector `0xf` -> `0xfffffff01703b3b0`.
- `[O]` Load handler `0xfffffff01703ba28` validates both length round-ups (`0x4000`) against overflow, NULL pointers, `ptr + rounded_len` carry, and page alignment (`ptr & 0x3fff`), builds `{ptr, roundup(len), len}` descriptors, and calls `0xfffffff017036364(type, desc1, desc2)`.
- `[O]` Load core `0xfffffff017036364` validates descriptors, type `3..0x1b`, checks `com.apple.private.pmap.load-trust-cache`, checks init flag `[ctx+1] bit0`, validates the second buffer length and calls `0xfffffff017042d04`, which chains manifest parser `0x41990`, blob validator `0x42b1c` -> `0x423e0`, parse setup `0x426c8`/`0x42618`, and safe lock-free list insertion `0x425e0`. Status byte handling distinguishes `0x20` special status and errors with code 3.
- `[O]` Blob validator `0x423e0` dispatches version parsers:
  - v0 `0x41f60`: length >= `0x18`, count at `[x0+0x14]`, size = `count*0x14 + 0x18` (64-bit `umull`), success `0x43`;
  - v1 `0x42084`: `count*0x16 + 0x18`, success `0x45`;
  - v2 `0x42218`: `count*0x18 + 0x18`, success `0x47`;
  - v3 `0x41c40`: length >= `0x19`, class byte `[x0+0x14]` in `{2,4}`, count at `[x0+0x15]`, size = `count*(0x22 or 0x32) + 0x19`, success `0x49`.
  - `[O]` No integer overflow found in any version length calculation; undersized buffers are rejected.
- `[O]` Query path selector `0xe` wrapper `0xfffffff01703b2e8`:
  - if `len == 0`, substitutes `0x14`; if `ptr == NULL`, returns error;
  - `cmn ptr, len; b.hs` traps via `0x39af4(0x19)` on pointer+length overflow;
  - calls query dispatcher `0xfffffff0170428a4` (`0xfffffff0170427e8` in the older 27.0.1-derived layout).
- `[O]` Query dispatcher `0x428a4`: type 0 -> `0x427dc`; type 1 -> `0x4273c(x0+0x10)` then retry `x0+0x18`; type 2 -> `0x4273c(*(x0+0x20))`; type 3 -> `0x4273c(*(x0+0x20)+8)`; invalid type returns `0x12110`. Walker `0x4273c` skips byte `[node+9] & 1`, requires node fields `[+0x10]`/`[+0x18]` not both zero, and calls matcher `0x4249c(node->[+0x18], hash, len, out)`.
- `[O]` Matcher `0x4249c`: version dispatch v0 -> `0x41fb4`, v1 -> `0x420dc`, v2 -> `0x42270`, v3 -> `0x41cc0`; v0 requires `len > 0x13`; v1/v2 require `len >= 0x14`; v3 has its own class-dependent minimum. The caller length controls only read-only hash comparison and minimum gating; it is not used for a memory store. No OOB read/write was found.
- `[O]` Unload handler `0xfffffff017036720`: checks init flag `[ctx+0x2d8] bit0` or `com.apple.private.unload-trust-cache` entitlement; checks `[ctx+1] bit0`; rejects `*[ctx+0x158]+0x48 bit0` with error `0x29`; calls `0x42eb8(ctx+0x70, desc, &out)`; `0x42eb8` requires node type byte `[+8] >= 2`, sets node byte `[+9] = 1`, returns node pointer; safe.
- `[O]` Module insertion `0x42ba4`: validates buffer via `0x42b1c`, rejects duplicates via `0x42618`, checks per-type flag bytes (`+8`, `+9`, `+0xa`, `+0x10`, `+0x20` fields), and inserts with `0x425e0`; no OOB observed.
- `[O]` Unresolved calls: TXM `__exc` literal handler pointers at `0xfffffff01707c890`/`0xfffffff01707c898` are runtime-fixed and UDF in file; no runtime validation.

### 3.4 27.0.1 TXM comparison (T8110-sourced, `[U]` T8140)

- `[O]` For the available 27.0.1-derived TXM payload `e0589318...` vs 24B156 `664ec04c...`:
  - both have 1091 `pacibsp`-started functions;
  - selector `0xe` wrapper at `0x3b2e8` is instruction-identical;
  - `0x3ba28`, `0x36364`, `0x3bb44`, `0x3bc54`, `0x3b350` differ only in stack/relocation/call-target encodings (as previously mapped), not logic;
  - trustcache-range functions from `0x42324` (A) map to `0x423e0` (B) with a uniform `-0xbc` shift and are byte-identical in the mapped regions (validator `0x42324` vs `0x423e0` equals; load `0x42c48` vs `0x42d04` equals; module insert `0x42ae8` vs `0x42ba4` equals).
- `[U]` The 27.0.1 TXM bytes are from the T8110 24A446 extraction; T8140 24A446 TXM is absent. The logic equivalence is observed only for that payload.

### 3.5 AMFI DER-entitlement guard delta (A -> B)

- `[O]` T8140 AMFI DER-entitlement guard: A `0xfffffff0091ff2bc` -> B `0xfffffff00923bcac` (kext-relative/file offset `0x9f1c` inside `__TEXT_EXEC.__text`); B adds DER extraction calls (`0x925cc2c`/`0x925cc1c` in the older mapping) and log strings:
  - `"AMFI: DER entitlement extraction failure in no entitlement check."`
  - `"AMFI: DER entitlements present in no entitlement check. (length: %ld, ptr: %s)"`
- `[I]` This closes a DER-entitlement bypass of the "no entitlements expected" authorization check; it is an authorization hardening change, not a memory-corruption fix.

### 3.6 xzone-malloc impact (trustcache paths)

`[I]` None. The trustcache parser/validator/query/load/unload code has no observed
OOB store or attacker-controlled indexed access. For the observed Exclaves overflow
separately, xzone-malloc hardening is analyzed in section 4.

---

## 4. Secure Exclaves CVE assessment

### 4.1 CVE-2026-145396 candidate: mach trap #88 (`exclaves_stats`) selector `0x1e`

`[O]` T8140 A (24A446):
- `exclaves_stats` handler `0xfffffff00aba8e5c` (file offset `0x3ba4e5c`).
- selector `0x1e` block at `0xfffffff00aba9390..0xfffffff00aba9404`:
  - `arg2` request pointer checked; 0x20-byte copyin via `0xfffffff00ad52dcc`.
  - `com.apple.service.StatsServer` lookup via `0xfffffff00abb4f3c`.
  - **`0xfffffff00aba93cc`: `lsl w20, w19, #8`** — 32-bit truncation of `count << 8` for allocation size `x20`.
  - allocation via `0xfffffff00abe7938(0xfffffff007e83530, x20, 4, 0)`.
  - full 64-bit count `x19` (`ldp`/stack value) passed as arg3 to wrapper `0xfffffff00abb8710`; worker `0xfffffff00abba48c` at **`0xfffffff00abba528`: `ubfiz x26, x2, #8, #0x20`** uses the low 32 bits shifted by 8 as the record span; loop advances destination by `0x100` per record.
- `[I]` For `count = 0x01000001`, allocation size truncates to `0x100` bytes while the worker still processes `0x01000001` records (16,777,217 iterations), producing a large kernel heap out-of-bounds write past the allocation. (More generally any count >= `0x01000000` makes `count << 8` overflow 32 bits.)

Write destination and payload provenance:

- `[O]` The A worker at `0xfffffff00abba48c` derives the record span at
  `0xfffffff00abba528` with `ubfiz x26, x2, #8, #0x20`. The per-record
  destination is formed from the allocation-relative state `x19 + x25`;
  the destination descriptor is stored at `0xfffffff00abba568`. The worker
  advances by `0x100` at `0xfffffff00abba59c` and compares the record counter
  at `0xfffffff00abba5a4`. No attacker-controlled absolute destination was
  observed.
- `[O]` The record builder reaches an indirect `blraa` at
  `0xfffffff00abd9460`. Its target is formed through
  `0xfffffff00b7a0604` (A file offset `0x479c604`), whose shipped static bytes
  are zero. The actual runtime-fixed callback is therefore not recoverable from
  the static image.
- `[O]` The saved callback receipt shows additional kernel-side state
  preparation and indirect `blraa` dispatch, but does not identify the runtime
  callback that supplies the builder's record value.
- `[I]` The visible worker path supports an allocation-relative linear heap
  corruption classification. It does not establish an attacker-selected
  destination or arbitrary kernel R/W.
- `[U]` The exact record-value writer and its influence from caller-controlled
  data remain unresolved. The payload cannot be classified as fully
  kernel-generated, and attacker control of the callback output has not been
  demonstrated.

Scope separation:

- `[O]` The confirmed candidate in this section is the kernel mach trap
  `#88` (`exclaves_stats`), not a `mmaintenanced` service path.
- `[U]` A separate `processStatsBuffer` observation is not attributed to this
  overflow. Its exact write provenance and user-controlled influence were not
  resolved, so it does not establish arbitrary kernel R/W.

`[O]` T8140 B (24B156) and C (24C5058a) fix:
- B handler `0xfffffff00abed12c` (file offset `0x3be912c`); selector `0x1e` block `0xfffffff00abed640..0xfffffff00abed6f0`:
  - `0xfffffff00abed658`: `lsr x8, x19, #0x20; cbnz` — high 32 bits of count must be zero.
  - `0xfffffff00abed660..0xfffffff00abed670`: range check `count ∈ [1, 0xffffffff]`.
  - null checks on request/output pointers and 0x20-byte copyin via `0xfffffff00ad99ec8`.
  - **`0xfffffff00abed6b4`: `lsl x21, x23, #8`** — 64-bit allocation size; worker via `0xfffffff00abfcdb0` -> `0xfffffff00abfece8` uses the same `ubfiz x26, x2, #8, #0x20` loop, now bounded by validated count and matching allocation.
- C handler `0xfffffff00ac41f00` (file offset `0x3c3df00`); selector `0x1e` block `0xfffffff00ac42424..0xfffffff00ac424a0` retains B's checks; `0xfffffff00ac424a0`: `lsl x20, x19, #8` (64-bit).
- `[O]` Selector `0x1f` uses 16-byte records and `ubfiz x20, x19, #4, #0x20`; allocation and loop bounds match there, so the truncation mismatch is specific to selector `0x1e`.

Reachability:
- `[O]` The entry point is mach trap #88, invoked directly from userland with the mach-trap ABI; selectors `0x1d..0x1f` require proc bit `0x1d` or the entitlement `com.apple.private.exclaves.stats-server` when global config byte bit 5 is set; the config byte is `0xff` in on-disk A (`0xfffffff007dccaa4`), B (`0xfffffff007dd8aa4`), and C (`0xfffffff007df0bc4`), so the entitlement gate is enforced unless runtime boot code clears it (`[U]`).
- `[I]` A process holding `com.apple.private.exclaves.stats-server` (or already having the cached task bit) reaches the vulnerable path directly; no prior kernel read/write primitive is required to invoke it.
- `[U]` Which binary/process on 27.0.1 holds that entitlement could not be checked without a decrypted rootfs/entitlement database. Whether this is exactly CVE-2026-145396 is an inference from the arithmetic and the identical B/C fix shape; the advisory text does not name the function.

xzone-malloc impact (`[I]`):
- The vulnerable allocation is a typed kernel allocation (`kalloc_type` type descriptor `0xfffffff007e83530` in A; B allocation type descriptor `0xfffffff007e8f628` in the fixed build).
- Under xzone malloc typed buckets, zero-on-free, externalized metadata, and PAC-signed free-list links do not stop a linear overflow from an in-use buffer; the overflow can corrupt adjacent allocations in the same typed bucket and likely panic. Guard pages and type isolation constrain cross-type exploitation; the linear write is not converted into an arbitrary read/write by the allocator hardening. Runtime behavior and exploitability are unverified `[U]`.

### 4.2 CVE-2026-145402 and other Secure Exclaves deltas

- `[O]` `exclaves_frame_bank_deposit` changes A `0xfffffff00ace785c` -> B `0xfffffff00ad2d5bc` -> C `0xfffffff00ad85b38`: B/C add a frame-mint lookup (`0xad4c328(frame, session, count)`), an early-return dedup path with object flag `0x1000000`, and a lock-release/retry loop (`w20 = 0x80`) around per-frame validation `0xad37f30`.
- `[I]` This is feature/dedup plus lock-contention retry; not evidenced as a bounds/memory-corruption fix. Reachability of the caller path (`IOMemoryMap::vmethod_23` at `0xb389b9c` / `0xb38bc3c` / `0xb38eac0` -> `0xacdd05c` -> conditional `0xad2d5bc` when flags bit `0x20` set) from userland IOKit mapping is `[U]`.
- `[O]` T8140 kernel A->B Exclaves/Tightbeam changes are listed in `/private/tmp/sptm-sep-audit/changed_A_B.json` (18 entries), `changed_B_C.json` (25), `changed_A_C.json` (37). Reviewed entries: `abed12c` (exclaves.c error string relocation), `ac294cc` (graphics_nofootprint string relocation), `ac17764` (vtable pointer relocation), `ad2d5bc` (B->C offset changes), `abc372c` (large reordering with entitlement/vtable calls), plus `exclaves_stats` A/B/C delta described above.
- `[O]` SEP-related kext A->B deltas inspected in T8140 kexts: `AppleSEPManager` analytics version/len acceptance; `ApplePearlSEPDriver` unpacked raw frames feature; `AppleSEPCredentialManager` device-info validation and wait timeout; `AppleSEPKeyStore` device-state DER cache size guard string; `ExclavesAudioKext` no function-level delta. None is a clear Secure Exclaves memory-corruption fix `[I]`.
- `[O]` SEP firmware is encrypted; no SEP application/trustcache logic was inspectable `[U]`.
- `[U]` CVE-2026-145402 remains unattributed; it may be a change in a separate Exclaves component or runtime-conditional path not matched by static string/function scans.

### 4.3 CVE-2026-145421: selector-0x21 permission restriction

`[O]` Fix-first mapping on T8140:

- A `24A446` `_exclaves_ctl_trap` is at
  `0xfffffff00aba8e5c` (file offset `0x3ba4e5c`). Its jump table at
  `0xabaa31c` has 32 entries and the bounds check `sub w16,w22,#1;
  cmp w16,#0x1f; b.hi` accepts selectors `0x01..0x20` only. Selector `0x21`
  first calls the generic type-4 permission check at `0xabaa39c`; even if that
  passes, it is out of range and returns `KERN_INVALID_ARGUMENT (4)` without
  dispatching a handler.
- B `24B156` `_exclaves_ctl_trap` is at
  `0xfffffff00abed12c` (file offset `0x3be912c`). Its jump table at
  `0xabee61c` and `cmp w16,#0x1f` bound likewise accept selectors
  `0x01..0x20` only; selector `0x21` is not implemented.
- C `24C5058a` `_exclaves_ctl_trap` is at
  `0xfffffff00ac41f00` (file offset `0x3c3df00`). Its jump table at
  `0xac43484` has 33 entries (`cmp w16,#0x20`); selector `0x21` has offset
  `+0x5d8` to handler `0xfffffff00ac42744`, which validates a non-null input
  and length `0x18`. Selector `0x21` also reaches `0xfffffff00ac4200c`, which
  tests configuration bit 4 and requires
  `com.apple.private.exclaves.indicator_min_on_time`; the unauthorized branch
  returns `0x8000000`.
- `[O]` Userland wrapper check (shared-cache images, build-level): the
  `_exclaves_indicator_min_on_time` implementation at `0x237e59abc` (A) and
  `0x23c46babc` (B) sets `w1 = 0x12000000` (selector `0x12`) and `w4 = 0x20`,
  then calls the mach-trap stub. It does not use selector `0x21`. Selector
  `0x12` already routes to the `indicator_min_on_time` permission check in A
  and B.

`[I]` The 27.3 diff adds a newly guarded selector-`0x21` handler; it is not an
observed unguarded state-bearing selector on A/B. The exact
advisory-to-function attribution for CVE-2026-145421 remains inferred because
the matching 27.3 SDK source and an unguarded vulnerable build are unavailable.

`[O]` 24B156 caller-chain and entitlement evidence (build-level):

- `-[SensorAccessIndicator getRemainingTimeThrowsAndReturnError:]` in the
  24B156 SensorAccess image (`0x2aa3b82e0`, implementation block
  `0x2aa3b82f8`; extracted from the 24B156 iPhone14,6 dyld shared cache) calls
  `0x2b002eca0` and branches on a zero result, then at `0x2aa3b83d8` calls
  shared-cache stub `0x2b00b8480` (`_exclaves_indicator_min_on_time`) with
  `w0=0`, `x1=0`, and `x2/x3/x4` pointing to local outputs. That matches the
  documented probe ABI. The 24A446 and 24B156 SensorAccess images differ
  (sha256 `7c0272822b86ea933b239a1cfcd22f8958028fcfa5a4aece6c63e048bc2b1582`
  vs `c79e24d7bc946f1b50b4acf92a5208f12f9ce9783aaa4fbc2851d42389c51e8a`);
  both import `_exclaves_indicator_min_on_time` and `_exclaves_device_state`.
- The 24B156 rootfs CheckerBoard binary contains
  `CBSensorAccessMinimumOnTimeProvider`; at `0x100016cd8` it loads the bound
  `_OBJC_CLASS_$_SensorAccessIndicator` from GOT `0x1000b2130`, and at
  `0x100016c98` the method calls selector
  `getRemainingTimeThrowsAndReturnError:` at `0x100016d08` through
  `__objc_stubs` `0x100073140` -> `_objc_msgSend` (`__auth_got` `0x1000b1500`)
  -> selref `0x1000be4e0` -> cstring `0x10008cdb4`. Its diagnostic string at
  file offset `0x97adf` states the MOT path likely fails from a missing
  `com.apple.private.exclaves.indicator_min_on_time` entitlement.
- The 24B156 rootfs entitlement blobs contain
  `com.apple.private.exclaves.indicator_min_on_time = true` for both
  CheckerBoard (`application-identifier = com.apple.CheckerBoard`) and
  SpringBoard (`application-identifier = com.apple.springboard`, plus
  `com.apple.private.exclaves.conclave-host = true`). The 24B156 SpringBoard
  glyph cache has `SBSensorAccessMinimumOnTimeProvider` methods
  `+[SBSensorAccessMinimumOnTimeProvider _remainingTimeToSatisfyMinimumOnTimeForIndicators:error:]`
  at `0x226b37c00` and
  `-[SBSensorAccessMinimumOnTimeProvider remainingTimeToSatisfyMinimumOnTimeForIndicators:error:]`
  at `0x226b42890`.
- Target SpringBoard entitlement observation: the `24A446` device's
  `/System/Library/CoreServices/SpringBoard.app/SpringBoard` (pulled read-only
  via helper; 139,712 B, sha256 `85dfb1b3...d7ffaee`) carries
  `com.apple.private.exclaves.indicator_min_on_time = true` and
  `com.apple.private.exclaves.conclave-host = true`, and lacks
  `com.apple.private.exclaves.kernel-domain` and `get-task-allow`. A 24A446
  dispatch recheck shows selector `0x20` checks cached bit `0x1b` plus
  `indicator_min_on_time`, while selector `0x21` uses generic type-4
  (`0xabaa39c`) requiring bit `0x19` or `kernel-domain`; 24C5058a sends both
  `0x20` and `0x21` through the `indicator_min_on_time` check. Target
  SpringBoard's own runtime selector-0x21 result is unmeasured. Receipt:
  `results/springboard_target_24A446_probe_2026-12-17.txt`.
- Caveat: the SensorAccess/SpringBoard implementation images come from
  24B156/24A446 iPhone14,6 shared caches, not a T8140-specific cache; the
  caller-code tie is build-level (`[I]` for T8140 code identity). The 24B156
  CheckerBoard/SpringBoard entitlements are observed in the 24B156 rootfs; the
  target 24A446 SpringBoard entitlement is observed directly from the live
  device's pulled executable.

`[O]` The authorized AiPhone is T8140 `24A446` / iOS `27.0.1`. The corrected
`ksysfuzz indicator` command called the exported API with `MACH_PORT_NULL`,
zero flags, and three local `uint64_t` outputs. Both the initial probe and
the 2026-12-17 direct-USB rerun (`iproxy` + `devicectl`, no AirBridge)
returned `ret=53 errno=0` (`KERN_DENIED`) with all outputs zero, and the
helper stayed launched. The rerun also ran `ksysfuzz indicator-raw` once
(`trap=88`, `args=0,0x21000000,0,0,0,0,0,0`, zero payload), which returned
`ret=53 errno=0`; it is comparison-only, not the documented wrapper ABI.
Pre/post `ksysfuzz status` stayed `calls=0 ok=0 err=0 oob=0 weak_overrun=0
userfault=0`; `journal 5` stayed at the single baseline record
`seq=0 ph=6 n=646(_exclaves_ctl_trap) pat=0 decl=0 wrote=0`; `hits 10` stayed
header-only; `id` stayed uid=501 and `uname -a` was unchanged. The app's
SecTask view showed no Exclaves indicator or stats-server entitlement. This is
a safe permission/argument-shape and non-mutation result, not a demonstration
that the state-bearing selector-`0x21` operation is reachable or exploitable.
Receipts: `results/exclaves_indicator_probe_24A446_2026-12-17.txt`,
`results/exclaves_indicator_rerun_24A446_2026-12-17.txt`, and pulled logs in
`results/exclaves_rerun_24A446_2026-12-17/`.

`[U]` The exact 27.3 entitled process owning
`com.apple.private.exclaves.indicator_min_on_time` remains unavailable.
No arbitrary kernel read/write is established.

### 4.4 Hypothesis: "one of the SECVEs is attainable without kernel read/write"

`[I]` Supported for the candidate mapped to CVE-2026-145396 (`exclaves_stats` mach trap #88 selector `0x1e`): the path is a direct userland mach trap and the integer overflow itself produces kernel heap corruption without needing a pre-existing kernel read/write primitive, provided the caller passes the entitlement gate. This does not require SPTM/SEP access and is observable entirely in the T8140 kernelcache. The result is not an established arbitrary kernel R/W primitive because the destination is allocation-derived and the runtime-fixed record writer is unresolved. `[U]` for CVE-2026-145402 and for any exploitation claim beyond static reachability.

---

### 4.5 Defensive conversion: regression oracle and remediation invariants

- `[O]` The host-only checker
  `lab/kc/exclaves_stats_regression.py` verifies the named T8140 A/B/C
  instruction shapes. It confirms the A-build 32-bit allocation shift and
  worker geometry, then confirms the B/C high-half count rejection and
  64-bit allocation shift. It enforces the `t8140` fileset identity guard.
- `[I]` The remediation invariant is one checked count through the full path:
  reject zero, reject a nonzero high 32-bit half, and reject any
  `count * 0x100` multiplication that cannot be represented in the allocation
  size type before allocation or record processing.
- `[I]` Pass the validated count to the worker unchanged. Derive both the
  allocation size and the loop bound from that validated count. Abort before
  the callback or record write when validation or allocation fails.
- `[I]` Preserve the entitlement/proc-bit gate and typed allocation. These
  controls limit reachability and allocator impact, but they do not replace
  checked arithmetic.
- `[U]` The checker proves static regression shape only. It does not prove
  runtime entitlement ownership, callback provenance, or broad device behavior.

The reproducible command is:

```sh
~/pwnenv/bin/python lab/kc/exclaves_stats_regression.py
```

---

### 4.6 Bounded 24A446 runtime probes

- `[O]` The authorized device reported `RELEASE_ARM64_T8140 iPhone17,5`,
  `kern.osversion: 24A446`, and `uid=501`. The helper entitlement output did not
  list `com.apple.private.exclaves.stats-server`.
- `[O]` The zero-argument baseline used mach trap #88 once:
  `calls=1 ok=1 err=0 oob=0`, with journal record
  `seq=0 ph=6 n=646(_exclaves_ctl_trap) pat=0 decl=0 wrote=0` and eight
  zero arguments.
- `[O]` The selector-specific replay staged one 104-byte record with
  `seq=0 ph=6 n=646(_exclaves_ctl_trap) pat=0 decl=0 wrote=0`,
  `args[0]=0`, `args[1]=0x1e000000`, and `args[2..7]=0`. This is a
  null-data/no-count probe for selector `0x1e`; it did not use the oversized
  count `0x01000001`.
- `[O]` The replay journal contained one committed record with the same
  selector-shaped arguments. `ksysfuzz hits 3` returned only its header with
  no hit row. The helper remained reachable after relaunch, and `id` still
  reported uid 501.
- `[O]` The original 425,984-byte journal image was reconstructed from the
  recorded baseline layout and restored. A post-restore read reported one
  all-zero baseline record and `ksysfuzz status` reported no running campaign.
- `[O]` The rebuilt helper launched through AirBridge with the stale ANE
  entitlement removed at build time. AirBridge reported `status=launched`,
  transport `direct`, and the app log reported SSH listening on port 2224.
- `[O]` Before the exact test, `ksysfuzz journal` still showed only the one
  baseline record. `ksysfuzz status` showed `running=0`, `calls=0`, `oob=0`,
  and `weak_overrun=0`.
- `[O]` The exact one-shot command was:
  `ksysfuzz exclaves 0x01000001`. It sent trap `88`, selector word
  `0x1e000000`, a zeroed 32-byte request, valid local auxiliary pointers, and
  `count=0x01000001`. The durable receipt is
  `results/exclaves_stats_probe_24A446_2026-12-16.txt`.
- `[O]` The receipt recorded:
  `PRE trap=88 selector=0x1e count=0x1000001 ... request=32x00`
  followed by `POST ret=53 errno=0`. The iPhoneOS SDK defines return value 53
  as `KERN_DENIED` (“Denied by security policy”).
- `[O]` After the request, the helper remained reachable. AirBridge still
  reported `status=launched`; SSH still reported `uid=501`; the journal still
  had one baseline record; `ksysfuzz status` still showed zero calls and zero
  OOB/weak hits; and `ksysfuzz hits 10` returned no hit row.
- `[I]` The oversized request was rejected by a security-policy gate before
  this helper could demonstrate allocation or worker execution. This is
  consistent with the missing `com.apple.private.exclaves.stats-server`
  entitlement, but the exact kernel branch was not traced.
- `[O]` No helper termination, device reboot, panic receipt, or userland OOB
  oracle was observed during this one-shot test.
- `[U]` The device result does not establish vulnerable-path reachability,
  safety of the overflow path, callback provenance, record-value control, or
  exploitability. A helper carrying the required private entitlement is still
  needed for that runtime question.
- `[O]` The corrected selector-`0x21` API probe and its 2026-12-17 direct-USB
  rerun are recorded in
  `results/exclaves_indicator_probe_24A446_2026-12-17.txt` and
  `results/exclaves_indicator_rerun_24A446_2026-12-17.txt`. Both used the
  documented `exclaves_indicator_min_on_time()` ABI, returned `ret=53
  errno=0`, and left the helper reachable at uid=501. The rerun additionally
  repeated the raw selector-`0x21` zero-payload comparison (`ret=53 errno=0`)
  and verified pre/post `status`/`journal`/`hits` unchanged, with no reboot,
  panic, helper termination, or OOB oracle observed. This does not establish
  privileged or state-bearing operation reachability.

---

## 5. Observed checks and reproducers

- CoreTrust:
  - `results/coretrust_full_enum_24A446_24B156_2026-12-11.md` (139 functions, 3 changes A->B, 0 B->C).
  - T8140 kernelcache kext re-extraction confirmed the same function deltas (`lab/kc/kcfileset.py`, `lab/kc/funcstarts.py` as used in the prior report).
  - CoreTrust standalone kext A/B/C extraction and diff outputs in `/private/tmp/ct_diff_abc3.py` and `/private/tmp/ct_diff_abc3.out`.
- AMFI/trustcache/TXM:
  - T8140 A AMFI dispatch and selector code disassembled with `/tmp/dump_kext.py A AppleMobileFileIntegrity <VA> <count>`.
  - T8140 A/B core trustcache paths disassembled with `/tmp/kdis.py t8140a|t8140b <VA> <count>`.
  - TXM 24B156 disassembly with `/tmp/txm_dis.py` against `/private/tmp/zero-txm/txm_24B156.macho`.
  - TXM selector `0xc`/`0xe` and trustcache validator/matcher/walker/load/unload raw capstone verified; zword outputs at `/tmp/txm_*.txt`.
  - AMFI selector 6 path mapped via AMFI externalMethod and kernel query VAs; no runtime invocation performed.
- Secure Exclaves:
  - 24B156 caller-chain evidence: the 24B156 SensorAccess glyph-cache image
    `-[SensorAccessIndicator getRemainingTimeThrowsAndReturnError:]` at
    `0x2aa3b82e0` (implementation block `0x2aa3b82f8`) calls
    `_exclaves_indicator_min_on_time` stub `0x2b00b8480` at `0x2aa3b83d8`
    with `w0=0`, `x1=0`, and `x2/x3/x4` local outputs; the 24B156 rootfs
    CheckerBoard method at `0x100016c98` calls selector
    `getRemainingTimeThrowsAndReturnError:` via `0x100016d08` ->
    `__objc_stubs` `0x100073140` -> selref `0x1000be4e0` -> cstring
    `0x10008cdb4`, and its `0x97adf` string names the missing
    `com.apple.private.exclaves.indicator_min_on_time` entitlement.
    24B156 rootfs CheckerBoard and SpringBoard entitlement blobs carry
    `com.apple.private.exclaves.indicator_min_on_time = true`; the 24B156
    SpringBoard glyph cache has
    `SBSensorAccessMinimumOnTimeProvider` at `0x226b37c00`/`0x226b42890`.
  - 2026-12-17 direct-USB rerun (`iproxy` + `devicectl`, no AirBridge):
    `results/exclaves_indicator_rerun_24A446_2026-12-17.txt` and
    `results/exclaves_rerun_24A446_2026-12-17/` record the documented
    `ksysfuzz indicator` API probe, raw selector-`0x21` zero-payload
    comparison, pre/post status/journal/hits checks, identity checks, and
    pulled on-device receipts.
  - A/B/C `exclaves_stats` selector `0x1e` raw instructions verified at A `0xaba93cc`, `0xabba528`; B `0xabed658..0xabed6b4`; C `0xac424a0`.
  - A-side worker/builder geometry and callback dispatch checked against
    `/private/tmp/exclaves_stats_callback_A.asm`; the builder's runtime-fixed
    callback target remains unresolved.
  - T8140 kernel A->B->C Exclaves diffs in `/private/tmp/sptm-sep-audit/changed_*.json` and `diff_*` files.
  - T8140 24B156 SPTM/TXM decodes under `/private/tmp/sptm-sep-audit/dec/`; SEP images encrypted.
   - Authorized AiPhone bounded receipt: T8140 `iPhone17,5`, 24A446,
     uid 501; zero-argument baseline; selector `0x1e` null-data/no-count replay;
     exact `count=0x01000001` request returned `KERN_DENIED (53)`; journal stayed
     at baseline. Raw receipt:
     `results/exclaves_stats_probe_24A446_2026-12-16.txt`.

## 6. Unresolved inputs / limitations

1. No broad runtime testing was performed. The bounded AiPhone probes are
   limited to the Section 4.6 stats baseline, selector-specific null-data/
   no-count replay, one exact oversized-count request, and the Section 4.3
   selector-0x21 documented API and raw zero-payload comparison. All returned
   `KERN_DENIED (53)` for the unentitled uid-501 helper; privileged-path
   reachability is unproven.
2. T8140 24A446 SPTM/TXM firmware is not present; 27.0.1 TXM analysis relies on a
   T8110-identical payload (`[U]` for T8140). 24B156 TXM is T8140-extracted and valid.
3. T8140 kext/kernel symbols are stripped; naming relies on string xrefs, local XNU
   source, and T8110 semantic matching. `zword` decompilation of large functions has
   opaque branches; raw capstone was used for the key paths.
4. AMFI selector 6 reachability from an ordinary sandboxed uid-501 process depends on
   runtime sandbox/IOKit policy; not validated.
5. Which 27.0.1 process holds `com.apple.private.exclaves.stats-server` could not be
   determined without a decrypted rootfs/DSC entitlement table.
6. CVE-2026-145402 mapping to a concrete changed function remains `[U]`.
7. TXM `__exc` literal handler pointers at runtime-fixed addresses are UDF in file and
   were not resolved.
8. The Exclaves record-builder callback at `0xfffffff00abd9460` resolves through
   `0xfffffff00b7a0604` (`0x479c604` file offset), whose static bytes are zero.
   Exact record-value provenance and any caller-controlled influence remain `[U]`;
   arbitrary kernel R/W is therefore not established.
9. The 24B156 SensorAccess/SpringBoard implementation evidence comes from
   iPhone14,6 dyld shared caches, so the T8140 code-identity tie is build-level
   (`[I]`). The 24B156 rootfs entitlement checks and the 24A446 target
   SpringBoard executable entitlement pull are observed; SpringBoard's own
   runtime selector-0x21 result was not observable from the uid-501 helper.
