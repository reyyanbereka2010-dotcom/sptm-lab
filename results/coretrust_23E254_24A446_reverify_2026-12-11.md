<!--
[INPUT]:  two T8140/iPhone17,5 raw kernelcache filesets, host-only static read:
          A = lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
              (iOS 26.4.1, older build; 297 fileset entries)
          B = lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
              (iOS 27.0.1, newer build; 300 fileset entries)
          Locates fileset entry `com.apple.kext.CoreTrust` in each, decodes
          LC_FUNCTION_STARTS (lab/kc/funcstarts.py), disassembles __text with
          capstone 5.0.7 (arm64, LE) via ~/pwnenv/bin/python.
          Depends on lab/kc/kcfileset.py, funcstarts.py, isa_mnem.py,
          kext_pair_verify.canon(); re-checks the JSON artifact at
          root16e/findings/data/guarddiff_coretrust_23E254_24A446.json.
          The standalone 24A446 kext
          .analysis/27.2.1_24B156/kexts_a446/com.apple.kext.CoreTrust (VA
          0xfffffff0094e7310) is a DIFFERENT build (24B156) and was NOT used;
          its vmaddr does not line up with the fileset pair.
[OUTPUT]: Re-derivation of the 23E254 -> 24A446 CoreTrust guard delta: per-side
          function counts and section sizes, a fresh content-based function
          alignment with a confidence ratio, a re-run of added-unsigned-bound and
          added-register-indexed-store classification restricted to high-confidence
          pairs, a hand-read of each survivor, and a verdict on whether the
          artifact's 39-candidate / 344-guard / 112-UB / 12-store headline is real.
[POS]:    Verification receipt for the CoreTrust half of the 16e "guard-diff"
          campaign. It sits one level above the raw scanners: it does not add a
          new detector, it decides whether the existing artifact's numbers are
          reproducible under a correct pairing. It refutes the artifact's
          headline and names the exact defect (positional pairing after exact-hash
          anchors) that produced it.
-->

# CoreTrust guard-diff re-derivation — 23E254 (iOS 26.4.1) → 24A446 (iOS 27.0.1)

Host-only static analysis. No device, no network, no runtime claim. Do not commit.
Axis polarity: **A = 23E254 = iOS 26.4.1 (older)**; **B = 24A446 = iOS 27.0.1 (newer)**.
Every "added" item below is present in B and absent in A, i.e. **23E254 lacks it and 24A446 has it.**

Target: fileset entry `com.apple.kext.CoreTrust` inside each raw kernelcache.

---

## 1. Reachability of the two sides (`[O]` measured)

Both filesets identify as `iPhone17,5 (t8140)` (kcimage, 297 / 300 kext entries). Same device, so the A/B diff is legal.

| quantity | A = 23E254 (26.4.1) | B = 24A446 (27.0.1) | delta |
|---|---|---|---|
| kext `base_va` | `0xfffffff00779ecc0` | `0xfffffff0078c3490` | relink |
| `__TEXT_EXEC.__text` VA | `0xfffffff009712680` | `0xfffffff009b683d0` | relink |
| `__text` size | `0xa078` = 41080 B | `0xaec4` = 44740 B | **+8.9 %** |
| `__TEXT.__const` VA / size | `0xfffffff00779f200` / `0x3be0` = 15328 B | `0xfffffff0078c39d0` / `0x8f08` = 36616 B | **+138.9 %** |
| `__DATA_CONST.__const` VA / size | `0xfffffff008055b78` / `0x3960` = 14688 B | `0xfffffff0081f6cb8` / `0x42e0` = 17120 B | +16.6 % |
| LC_FUNCTION_STARTS count | **131** | **139** | +8 |
| first / last function VA | `0xfffffff009712680` / `0xfffffff00971c67c` | `0xfffffff009b683d0` / `0xfffffff009b73218` | relink |

`[O]` The two sides are **not** wildly different in code size: `__text` grows 8.9 % and the
function count grows 131→139 (+6.1 %). `__const` nearly doubles (+139 %), but that is data, not code.
`[I]` Therefore an 8.9 % text growth **cannot** explain alignment ratios of 0.04–0.12. The low ratios
are a pairing defect, not a size mismatch. This is the first falsifier of the artifact's premise.

---

## 2. The artifact's defect, named (`[O]`)

`kext_delta_scan.py::align()` anchors pairs **only on exactly-equal normalized-body hashes** (immediates
folded, registers preserved), then pairs *positionally* inside each non-equal run (`i1+k ↔ j1+k`, leftovers
by nearest mnemonic-count). One function inserted early in B shifts every later positional pairing by one.

`[O]` Direct evidence — the artifact's first two pairs vs their true content match (folded-body ratio):

| artifact pair | artifact ratio | true best B match for the same A fn | true ratio |
|---|---|---|---|
| A `0xfffffff009712680` ↔ B `0xfffffff009b683d0` | 0.038 | B `0xfffffff009b6851c` | **0.966** |
| A `0xfffffff0097127a4` ↔ B `0xfffffff009b6851c` | 0.088 | B `0xfffffff009b68644` | **0.961** |
| A `0xfffffff0097128a0` ↔ B `0xfffffff009b68644` | 0.220 | B `0xfffffff009b68744` | **0.919** |

`[O]` The artifact paired each A function with the B function **one slot too early**: `0xfffffff009b683d0`
(A′s reported B-match at r=0.038) has **no** high-confidence counterpart (its own best A match is
`0xfffffff00971305c` at r=0.357, below the 0.6 floor) and occupies the first B slot;
A `0xfffffff009712680`′s real counterpart is the *second* B function `0xfffffff009b6851c`. Every mispaired candidate then reports "added guards" that are just
the neighbour's prologue + body. `[O]` Where the hash anchor happened to hold, the artifact paired
correctly (e.g. A `0xfffffff00971429c` ↔ B `0xfffffff009b69fb0`, r=0.876, which the fresh alignment also
recovers at r≈0.89).

`[O]` Where the artifact's 112 `added_ub` came from:

- 32 of 39 artifact pairs have `ratio < 0.6` → **109** of the 112 `added_ub`, and **all 12** `added_store`, and **313** of 344 `added_guards`.
- only 7 artifact pairs have `ratio ≥ 0.6` → 3 `added_ub`, 31 `added_guards`.

`[I]` The headline numbers are therefore carried almost entirely by the mispaired (<0.6) half.

---

## 3. Fresh content-based alignment (`[O]`)

Method: decode every function body in `__text` per side; canonicalise (immediates folded; register
numbering by first appearance, `kext_pair_verify.canon()`); score every A×B pair with
`difflib.SequenceMatcher(...).ratio()`; keep **mutual-best** pairs only (A′s best is B and B′s best is A)
above the ratio floor.

- `[O]` mutual-best pairs: **117** (folded-immediate), of which **114** have ratio ≥ 0.6;
  with `canon()` register renumbering: **112** at ratio ≥ 0.6. Minimum mutual ratio 0.357.
- `[O]` Unmatched: 131−117 = **14** A functions and 139−117 = **22** B functions, i.e. the two builds
  genuinely differ by a handful of new/removed/rewritten functions — the expected shape of a
  **major-version (26.4.1 → 27.0.1) development delta**, not a targeted security rewrite.

All classification below is restricted to these high-confidence pairs (ratio ≥ 0.6).

---

## 4. Re-run of guard classification, high-confidence pairs only (`[O]`)

Counting unit is stated per row. `added register-indexed STORE` means a store of form
`st* Rt, [Xb, Xi {, lsl/#/uxtw}]` with `Xi` a general register (the off-by-one/index shape), inside the
guarded block.

| measure | fresh result | artifact claim | factor |
|---|---|---|---|
| added unsigned-bound branches `b.(hi/lo/hs/ls/cs/cc)`, difflib insert/replace | **5** (in 4 fns) | 112 | ≈ 22× |
| added unsigned-bound branches, reorder-insensitive multiset (B \ A) | **1** | 112 | 112× |
| added `(compare + unsigned-branch)` bounds-check pairs, `canon` multiset | **39** (in 10 fns) | — | — |
| added guard branches (any family), difflib | **44** | 344 | ≈ 8× |
| added guard branches (any family), `canon` multiset | **55** | 344 | ≈ 6× |
| **added register-indexed STOREs** | **0** | 12 | 12× |
| artifact `added_store` strings actually present | all `strb/sturb … [Xb, #imm]` — **immediate offset, never indexed** | — | — |

`[O]` The three fresh bounds measures disagree (1 / 5 / 39) because the unit differs:
`b.hi #@` is identical across builds so the branch-multiset is conservative (1–5), while a
`(compare, branch)` tuple includes the compare's register operands, which shift under register
reallocation and inflate the count (39). `[I]` The honest fresh range for "genuinely-new unsigned
bounds" is **single digits to low tens**, not 112; the register-renumbering drift is visible in the
39-list itself (e.g. A `0xfffffff009713934`→B `0xfffffff009b6968c` reports `cmp Rx16,Rx17 +b.hi #@`
three times and `tbz Rw7,#I` five times — the same logical check).

`[O]` **The decisive fact:** CoreTrust never uses register-indexed addressing. Scanning all 131 (A) and
139 (B) functions of `__text`:

    A CoreTrust __text: 131 functions, 0 register-indexed mem ops (0 stores)
    B CoreTrust __text: 139 functions, 0 register-indexed mem ops (0 stores)

`[I]` A bounds-over-index write primitive is structurally impossible in this kext: there is no
`st* Rt,[Xb,Xi,lsl #k]` anywhere to be guarded. The artifact's 12 `added_store` are plain immediate-offset
byte stores (`strb w10,[x19,#0x10]`, `sturb w9,[x29,#-0x53]`, …), which is why they were never indexed.

---

## 5. Hand-read of the survivors (`[O]` measured / `[I]` interpretation)

Union of the two fresh bounding sets = 4 functions. For each: does an added unsigned bound wrap an
**indexed** memory access whose index/bound is attacker-influenced (write-primitive shape), or is it a
plain null/liveness/state gate or an overflow/range check over immediate-offset stores?

**S1. A `0xfffffff009715fb4` → B `0xfffffff009b6bf2c`** (folded r=0.913; nA=202, nB=210)
- `[O]` difflib calls the 2 insns `cmp x25, x8 ; b.hi` at B `0xfffffff009b6bfdc`/`0xfffffff009b6bfe0` "added".
- `[O]` A **already contains** `add x8, x25, x26` (A `0xfffffff00971605c`) and `cmp x25, x8 ; b.hi`
  (A `0xfffffff009716074`/`…078`). Multiset (B \ A) shows **no** new unsigned bound here.
- `[I]` **NOT a new guard** — difflib reordering artifact. Gated stores are `stp …, [sp, #imm]`.

**S2. A `0xfffffff009719fec` → B `0xfffffff009b70a8c`** (folded r=0.802 / canon 0.887; nA=94, nB=118)
- `[O]` Genuine new bound: B `0xfffffff009b70ba0` `cmp x8, #0x40` + `b.lo #0xfffffff009b70c60`.
  A does **not** contain `cmp x8, #0x40`. This is the **only** bounds pair that survives the
  reorder-insensitive multiset.
- `[O]` Gated access: `str x8, [x21, #8]` — immediate offset, and the stored value is a **constant**
  (`0x40` / `0x14` / `0x20` / `0x30` in the neighbouring arms). A status/enum field is clamped.
- `[I]` **State/value-clamp gate, not a write primitive.** No index, no attacker-driven address.

**S3. A `0xfffffff009716d24` → B `0xfffffff009b6cf38`** (folded r=0.711 / canon 0.772; nA=138, nB=160)
- `[O]` New `cmp x13, #0x10` + `b.lo` at B `0xfffffff009b6d0ac`/`0xfffffff009b6d0b0`; A lacks
  `cmp x13, #0x10`. Sits in a PAC block (`pacda`/`autda`/`xpacd`, `brk #0xc472`, indirect
  `blraa x16,x17`).
- `[O]` Gated access: `str x17, [x24]` — immediate offset; `add x9, x24, x12, lsl #4` computes a PAC
  discriminator, it does not feed a store. Whole function has **0** register-indexed mem ops.
- `[I]` **Size-class / pointer-auth gate, not a write primitive.**

**S4. A `0xfffffff00971ae24` → B `0xfffffff009b71934`** (folded r=0.703; nA=108, nB=114)
- `[O]` A already has the overflow check `mov w9,#0x130 : mul x8,x25,x9 : smulh x9,x25,x9 :
  cmp x9, x8, asr #63` (A `0xfffffff00971aeb8`…). B **adds** the region check `cmp x19, x27 ; b.hi`
  at B `0xfffffff009b719e0`/`0xfffffff009b719e4` (A lacks `cmp x19, x27`), plus pointer-range checks
  `cmp x10, x26 ; b.hi` (B `0xfffffff009b71a34`) and `cmp x23, x10 ; b.hi` (B `0xfffffff009b71a44`).
- `[O]` Gated accesses: `stp xzr, x9, [x8, #0x110]!` and `str x23, [x9]` — **immediate offsets**;
  `[x8,#0x110]!` is a pre-index by a constant, not a register index. Whole function **0** indexed ops.
- `[I]` **Integer-overflow + allocation-range checks over immediate-offset field stores, not a
  bounds-over-index write primitive.**

`[O]` Summary: **0 of the 4 survivors wrap a register-indexed memory access.** Every gated access in every
survivor is an immediate-offset (or stack) load/store; two survivors have no genuinely-new bound at all.

---

## 6. Verdict (`[I]`)

1. **The artifact's headline is an alignment artifact.** The 39 candidate pairs, 344 added guards,
   112 added unsigned bounds and 12 added stores are produced by pairing on exact-hash anchors and then
   positionally, which mispairs every function after the first insertion (the first two pairs are
   off-by-one). Content-correct pairing raises those same candidates to ratios 0.92–0.97. `added_ub`
   is inflated ≈22–112×; `added_store` is inflated 12× (none are register-indexed).

2. **No real bounds-over-index change exists on this axis.** Re-classified on 112–114 high-confidence
   pairs, added unsigned bounds collapse to **1–5** (bare branch) / up to ~39 by a register-sensitive
   `(compare,branch)` unit that is inflated by register renumbering. **Zero** added register-indexed
   stores. CoreTrust uses **no register-indexed addressing at all** on either build, so the
   write-primitive shape is structurally absent, independent of pairing.

3. **Which build lacks each guard.** All genuinely-added guards live in the *newer* build:
   - `24A446` (iOS 27.0.1) **has** them; `23E254` (iOS 26.4.1) **lacks** them.
   - The one unambiguous new bound is `cmp x8,#0x40 ; b.lo` at B `0xfffffff009b70ba0`
     (A `0xfffffff009719fec` ↔ B `0xfffffff009b70a8c`); it clamps a status field, it does not bound an index.

4. **Honest reading of the axis:** 26.4.1 → 27.0.1 is a major-version delta with normal drift
   (`__text` +8.9 %, 131→139 functions, 22 unmatched B functions). There is no security-relevant
   "added unsigned bound over an indexed access" in CoreTrust on this axis.

---

## 7. Reproducer (host-only)

```bash
cd /path/to/sptm-lab
KC_EXPECT=t8140 ~/pwnenv/bin/python - <<'PY'
import sys, re, difflib, collections
sys.path.insert(0, 'lab/kc')
import kcfileset as KF, funcstarts, isa_mnem
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from kext_pair_verify import canon
A='lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5'
B='lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'
KEXT='com.apple.kext.CoreTrust'
UB=re.compile(r"^b\.(hi|lo|hs|ls|cs|cc)\b")
MD=Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
def build(p):
    data,ks=KF.load_kernel(p); K=ks[KEXT]
    tva,tsz,tfo=next((a,s,o) for seg,sn,a,s,o in K.sections if sn=='__text')
    _,_,st=funcstarts.decode(data,KEXT); st=sorted(set(st)); out=[]
    for i,s in enumerate(st):
        en=st[i+1] if i+1<len(st) else tva+tsz
        out.append((s,canon(list(MD.disasm(K.data[tfo+(s-tva):tfo+(en-tva)],s)))))
    return out
fa=build(A); fb=build(B)
sim=lambda x,y: difflib.SequenceMatcher(None,x,y,autojunk=False).ratio()
best=[sorted(((sim(a[1],b[1]),j) for j,b in enumerate(fb)),reverse=True) for a in fa]
back=[sorted(((sim(fb[j][1],fa[i][1]),i) for i in range(len(fa))),reverse=True) for j in range(len(fb))]
pairs=[(fa[i][0],fb[best[i][0][1]][0]) for i in range(len(fa))
       if back[best[i][0][1]][0][1]==i and best[i][0][0]>=0.6]
print("A fns",len(fa),"B fns",len(fb),"high-conf pairs",len(pairs))
# multiset B\A unsigned bounds + indexed stores
tot=0
for i in range(len(fa)):
    r,j=best[i][0]
    if back[j][0][1]!=i or r<0.6: continue
    ca=collections.Counter(fa[i][1]); cb=collections.Counter(fb[j][1])
    tot+=sum(max(0,cb[k]-ca.get(k,0)) for k in cb if UB.match(k))
print("added unsigned-bound branches (multiset):",tot)
PY
```

Fresh numbers observed: `A fns 131  B fns 139  high-conf pairs 112  added unsigned-bound branches (multiset) 1`;
register-indexed stores added: `0`; kext-wide register-indexed mem ops: `0` on both builds.
