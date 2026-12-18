<!--
[INPUT]:  two standalone arm64e kext images, host-only static read:
          A = .analysis/27.2.1_24B156/kexts_a446/com.apple.kext.CoreTrust
              (build 24A446, iOS 27.0.1, version 207.0.5.0.0; 147992 B;
               sha256 5cb0fd8ef386702ff29934073f2a0c15a638acd58988c2908f4c46bb128f527d)
          B = .analysis/27.2.1_24B156/kexts/com.apple.kext.CoreTrust
              (build 24B156, iOS 27.2.1, version 207.40.4.0.0; 147992 B;
               sha256 fc278b22d3eb6a18e49fc1dcb089cce1e5df067487ec2a5de297c450eb67d593)
          Decodes LC_FUNCTION_STARTS per side, disassembles __TEXT_EXEC.__text
          with capstone 5.0.7 (arm64, LE) via ~/pwnenv/bin/python, canonicalises
          every body (PC-relative / adrp-fed addresses resolved to
          `<seg>.<sect>+<offset>` or `fn#<ordinal>[+delta]`; registers renumbered
          by first appearance), then aligns the two change sets with a
          byte-level section-content alignment of __TEXT.__const. Cross-checked
          by (a) an independent encoding-diff census with a minimal local
          adrp-tracking relocation model and (b) re-extracting
          com.apple.kext.CoreTrust from
          lab/kc/27.0.1/24A446__iPhone17,5 and lab/kc/27.2.1/24B156__iPhone17,5
          kernelcaches (lab/kc/kcfileset.py, lab/kc/funcstarts.py).
          Re-checks the pre-existing claim of
          results/coretrust_patchdiff_reconfirm_24A446_2026-12-11.md and the
          diff artifact
          .analysis/27.2.1_24B156/diff/a446_to_b156(_verified)_2026-11-22/.../com.apple.kext.CoreTrust.md.
[OUTPUT]: From-scratch enumeration of EVERY changed procedure between 24A446 and
          24B156: the complete change set is THREE functions, not two. It adds
          fn[55] `0xfffffff0094ebb84 -> 0xfffffff009525ea4` (same size, one
          instruction: `cmp x25, #0x400` -> `#0x7fd`) to the two size-changed
          functions the prior report listed (fn[92], fn[115]). Per-change bodies,
          the artifact-only tail (136 pairs), the __TEXT.__const and
          __TEXT_EXEC.__auth_stubs deltas, and the kernelcache rebasing of the
          guard-diff candidate.
[POS]:    Falsification receipt for the "exactly two changed functions" claim on
          the 24A446 -> 24B156 axis. It sits above the raw scanners: it neither
          re-ranks guards nor adds a detector; it decides whether the previously
          reported change set is complete. It is the same axis as
          results/coretrust_patchdiff_reconfirm_24A446_2026-12-11.md and
          contradicts its section 1 ("No other function body changes").
-->

# CoreTrust — full changed-function enumeration, 24A446 (27.0.1) → 24B156 (27.2.1)

Host-only static analysis. No device, no network, no runtime claim. Do not commit.
Axis polarity: **A = 24A446 = iOS 27.0.1 (older)**; **B = 24B156 = iOS 27.2.1 (newer)**.
Every change below is present in B and absent in A.

Target: `com.apple.kext.CoreTrust`, the standalone kext extracted from each
kernelcache (same file size 147992 B on both sides; only `__text` and `__const`
differ in layout).

---

## 0. Verdict up front

`[O]` **The change set is THREE functions, not two.** The claim under test —
"exactly two changed functions; no other function body changes" — is
**falsified**. The third change is a **same-size** function:

| # | A (kext VA) | B (kext VA) | A→B | one-line change |
|---|---|---|---|---|
| fn[55] | `0xfffffff0094ebb84` | `0xfffffff009525ea4` | 656 B → 656 B | `cmp x25, #0x400` → `cmp x25, #0x7fd` |
| fn[92] | `0xfffffff0094ee77c` | `0xfffffff009528a9c` | 204 B → 208 B | adds `min(len,0xf)` clamp |
| fn[115] | `0xfffffff0094f0ae8` | `0xfffffff00952ae0c` | 492 B → 504 B | adds a 0x10 linked-record walk cap |

fn[92] and fn[115] are the prior report's "fn1" and "fn2". **fn[55] is new**
and was missed because it changes no symbol size; a size/symbol-level differ
cannot see it.

---

## 1. Inputs and identity (`[O]`)

| quantity | A = 24A446 | B = 24B156 |
|---|---|---|
| version string | `207.0.5.0.0` | `207.40.4.0.0` |
| file size | 147992 B | 147992 B |
| sha256 | `5cb0fd8e…128f527d` | `fc278b22…0eb67d593` |
| `__TEXT_EXEC.__text` VA | `0xfffffff0094e7310` | `0xfffffff009521630` |
| `__text` size | `0xaec4` = 44740 B | `0xaed4` = 44756 B |
| `__text` file offset | `0xc000` | `0xc000` |
| `__TEXT.__const` VA / size | `0xfffffff007770560` / `0x8f08` | `0xfffffff007778470` / `0x8f18` |
| `__TEXT_EXEC.__auth_stubs` VA / size | `0xfffffff0094f21d4` / `0x220` | `0xfffffff00952c504` / `0x220` |
| LC_FUNCTION_STARTS count | **139** | **139** |

`[O]` `__text` grows by exactly `+0x10`, fully accounted for by fn[92] (`+4`) and
fn[115] (`+12`). fn[55] is size-neutral, so the section total is consistent with
both "two size-changed" and a hidden third same-size change — the totals alone
cannot decide it. Function counts are equal (139 = 139), so order-wise alignment
by index is exact; no function was inserted or deleted.

`[I]` The two kext files are the same build as their kernelcache counterparts:
`lab/kc` re-extraction shows the CoreTrust `__text` decodes to the identical
function table and the identical changed constants on each side (§7).

---

## 2. Method

1. **Decode** `LC_FUNCTION_STARTS` (`0x26`) per side → 139 start VAs each.
2. **Disassemble** each function body from `__text` with capstone 5.0.7.
3. **Canonicalise** every body (`canon_body`):
   - resolve each PC-relative target (`adrp`, `adr`, `b`/`bl`/`b.cond`,
     `cbz`/`cbnz`, `tbz`/`tbnz`, `ldr`-literal) to its absolute target, then map
     it to `<seg>.<sect>+<offset>`, or to `fn#<ordinal>[+delta]` when it lands
     inside `__text`;
   - resolve `add/sub` immediates and memory displacements whose base register
     was materialised by a tracked `adrp`/`adr`;
   - preserve small non-address immediates verbatim (this is what keeps a bare
     `cmp x25, #0x400` visible);
   - renumber registers by first appearance (so compiler register-allocation
     drift does not count as a change).
4. **Absorb the `__const` relayout** by a byte-level alignment of the `__const`
   contents (difflib equal blocks). A reference whose B offset maps back to the
   A offset through an equal block is unchanged; only the two insertions in §5
   are genuine, so the ~20 functions that merely re-point at shifted `__const`
   constants drop out.
5. **Cross-check** with two independent paths: an encoding-diff census over the
   same-size pairs using only local `adrp` tracking (no body tokens), and the
   kernelcache re-extraction in §7.

Relevant script: the temp-dir driver `ct_enum4.py` (canon, loose/strict,
content alignment); `crosscheck.py` (census + kernelcache). Reproducer in §8.

---

## 3. The complete change set (`[O]`)

### 3.1 fn[55] — same size, one immediate (NEW; missed by the prior report)

```
A fn[55] 0xfffffff0094ebb84  656 B / 164 insns   file offset 0x10874
B fn[55] 0xfffffff009525ea4  656 B / 164 insns   file offset 0x10874
```
The single differing instruction, at the *same* file offset `0x1097c` in both
images:

```
A 0xfffffff0094ebc8c  3f0310f1  cmp  x25, #0x400
B 0xfffffff009525fac  3ff71ff1  cmp  x25, #0x7fd
```
`[O]` Raw encodings: A `0xf110033f` (SUBS xzr, x25, #imm12=0x400), B
`0xf11ff73f` (SUBS xzr, x25, #imm12=0x7fd). Both `shift=0`, `Rn=25`, `Rd=31`.
This is a compile-time immediate, not a relocation: it cannot be produced by the
relink (the linker never rewrites a `cmp #imm`). `[O]` Immediate surroundings
match byte-for-byte on both sides:

```
A 0xfffffff0094ebc88 19e77ad3  lsl x25, x24, #6      | B identical
A 0xfffffff0094ebc8c 3f0310f1  cmp x25, #0x400       | B cmp x25, #0x7fd   <<<
A 0xfffffff0094ebc90 c3020054  b.lo #0x…4ebce8       | B b.lo #0x…526008
A 0xfffffff0094ebcdc 080d8252  mov w8, #0x1068       | B identical
A 0xfffffff0094ebce0 3f0308eb  cmp x25, x8           | B identical
```

`[O]` Why it is genuine: `x25 = x24 << 6`, so `cmp x25, #0x400` with a following
`b.lo` selects the slow path for `x24 < 16`; B's `cmp x25, #0x7fd` selects it for
`x24 ≤ 31`. `[I]` The predicate is an entry-count/size-class threshold that moved
from 16 to 32. `[O]` fn[55] is bracketed by fn[54] (`0xfffffff0094ebac0`,
byte-identical A↔B) and fn[56] (`0xfffffff0094ebe14`, relocation-only), so the
pairing cannot be off by one. `[I]` The change has no obvious safety direction;
it is reported as an observed constant delta, nothing more.

### 3.2 fn[92] — the prior report's "fn1" (size-changed)

```
A fn[92] 0xfffffff0094ee77c  204 B / 51 insns   file offset 0x1346c
B fn[92] 0xfffffff009528a9c  208 B / 52 insns   file offset 0x1346c
```
```
A 0xfffffff0094ee7fc  080500b1  adds x8, x8, #1     ; carry-only overflow test
A 0xfffffff0094ee800  22020054  b.hs #0x…4ee844
B 0xfffffff009528b1c  1f3d00f1  cmp  x8, #0xf
B 0xfffffff009528b20  e90180d2  mov  x9, #0xf
B 0xfffffff009528b24  0831899a  csel x8, x8, x9, lo ; min(len, 0xf)
B 0xfffffff009528b28  08050091  add  x8, x8, #1
```
`[O]` B clamps the parsed length to `0xf` before the `+1`. Consistent with the
prior report's description; not the subject of this falsification.

### 3.3 fn[115] — the prior report's "fn2" (size-changed; kernelcache candidate)

```
A fn[115] 0xfffffff0094f0ae8  492 B / 123 insns   file offset 0x157d8
B fn[115] 0xfffffff00952ae0c  504 B / 126 insns   file offset 0x157dc
```
```
B 0xfffffff00952ae6c  mov w28, #1                     ; new record counter
B 0xfffffff00952af74  add x28, x28, #1
B 0xfffffff00952af78  cmp x28, #0x10
B 0xfffffff00952af7c  b.ne #0x…52ae74                 ; walk cap = 16
```
`[O]` B introduces a counter `w28` initialised to 1 and a `cmp x28, #0x10` walk
limit on the linked-record traversal, plus `ccmp`-based restructuring of the
region checks. Consistent with the prior report's "≤ 16 records" reading.

---

## 4. Artifact-only pairs (`[O]`)

Aligning all 139 function pairs by index and diffing the canonical bodies:

| class | count |
|---|---|
| (i) size-changed real delta | **2** (fn[92], fn[115]) |
| (ii) same-size real delta | **1** (fn[55]) |
| (iii) register-rename-only artifact | **0** |
| (iv) relocation-only artifact | **136** |

`[O]` Zero register-rename artifacts: a direct operand scan (mnemonic + raw
register names, immediates ignored) over all same-size pairs reports **0** pairs
with a register difference. The two builds allocate registers identically for
every unchanged function — expected for a build that changed only a handful of
source lines.

`[O]` Every raw byte difference in the 136 artifact pairs is confined to
PC-relative fields (`adrp`/`adr`/`b`/`bl`/`cbz`/`cbnz`/`tbz`/`tbnz`/`ldr`-literal
targets) and to `add`/memory immediates fed by a tracked `adrp`. The independent
encoding-diff census (§2 step 5) over the same-size pairs flags exactly **one**
unexplained instruction in the whole kext — fn[55]'s `cmp x25, #0x400/0x7fd`.

`[O]` Note on `__text` growth: the report attribute `+0x10` to fn[92]+fn[115].
That is correct; fn[55] contributes nothing to size, which is exactly why a
size-delta view reports "two".

---

## 5. `__TEXT.__const` delta (`[O]`)

`0x8f08 → 0x8f18` = **+0x10 bytes**, but it is **two** insertions, not one
16-byte entry:

| # | A offset | bytes inserted into B | interpretation |
|---|---|---|---|
| 1 | `__const+0x7e85` | `2a 86 48 86 f7 63 64 08 07` (9 B) | DER OID `1.2.840.113635.100.8.7` added to the OID/algorithm string pool, between `…100.8.5` and `…549.1.1.11` |
| 2 | `__const+0x7f2c` | `00 00 00 00 00 00 00` (7 B) | extends an existing zero-fill region before the `0xAA` padding |

`[O]` A byte-level diff of the two `__const` blobs finds exactly these two
non-equal blocks (`0x7e85` insert, `0x7f2c` insert) and **no** other content
change; every other `__const` byte is identical, only shifted. `[I]` The prior
report's single "16-byte entry at `__const+0x7e86`" is an approximation: the real
shape is 9 B (an Apple OID) plus 7 B (zero fill) at two separate offsets, summing
to the observed `+0x10`. This is data, not code; it does not add a changed
function. `[O]` It does, however, cause ~20 functions to re-point at shifted
`__const` offsets — a relocation, correctly folded out in §4.

---

## 6. `__TEXT_EXEC.__auth_stubs` (`[O]`)

Both sides are `0x220` = 544 B = 136 instructions, and both decompile to the
identical stub shape: 34 groups of `adrp x17, <data page>; add x17, x17, #imm;
ldr x17, [x17]; braa x17, x17`. `[O]` 68 of 136 encodings differ, and **all 68**
are `adrp`/`add`-x17 address materialisations for the shifted data segment (the
`adrp` pages move from `0xfffffff007f6a000` to `0xfffffff007f77000`). `[O]`
No `ldr`, no `braa`, and no mnemonic differs — `__auth_stubs` carries **no code
change**, only relink.

---

## 7. Kernelcache-level correspondence (`[O]`)

`[O]` Re-extracting `com.apple.kext.CoreTrust` from the two fileset kernelcaches
(`lab/kc/27.0.1/24A446__iPhone17,5` and `lab/kc/27.2.1/24B156__iPhone17,5`)
reproduces the same 139-function table and the same three changed bodies, in the
kernelcache's own VA space:

| function | A kc VA (24A446) | B kc VA (24B156) |
|---|---|---|
| fn[55] | `0xfffffff009b6cc44` (`cmp x25,#0x400`) | `0xfffffff009bac6a4` (`cmp x25,#0x7fd`) |
| fn[92] | `0xfffffff009b6f83c` (size 204) | `0xfffffff009baf29c` (size 208) |
| fn[115] | `0xfffffff009b71ba8` (size 492) | `0xfffffff009bb160c` (size 504) |

`[O]` **The guard-diff candidate is fn[115], rebased.** The candidate in
`root16e/findings/data/guarddiff_CoreTrust_24A446_24B156.json`
(`a_va 0xfffffff009b71ba8 -> b_va 0xfffffff009bb160c`, `nA=123 nB=126`) is exactly
fn[115] of each kernelcache entry:

```
24A446: 0xfffffff009b71ba8 = kext fn[115] 0xfffffff0094f0ae8 + 0x6810c0
24B156: 0xfffffff009bb160c = kext fn[115] 0xfffffff00952ae0c + 0x686800
```
`[O]` The rebase constant **0x6810c0 on 24A446** is confirmed independently:
kernelcache CoreTrust `__text` VA `0xfffffff009b683d0` minus standalone kext
`__text` VA `0xfffffff0094e7310` = `0x6810c0` (the two sides differ because the
standalone kext carries its own VA space). `[O]` The 24A446 body at
`0xfffffff009b71ba8` and the 24B156 body at `0xfffffff009bb160c` are byte-identical
to the standalone fn[115] bodies of the same side (`MATCH` over the full body).
`[I]` The guard-diff surfaced fn[115] only (it is the only change with a branch
guard); it did not surface fn[92] (a `csel`, no branch) or fn[55] (an immediate
`cmp`, no added guard).

`[O]` Provenance: the standalone kexts are the **same builds** as their
kernelcache counterparts, not a mismatched pair (contra the parenthetical in
`results/coretrust_23E254_24A446_reverify_2026-12-11.md` line 13–16). Evidence:
per-function size tables match one-for-one (139 each; fn[55]=656, fn[92]=204/208,
fn[115]=492/504 on both views), and the discriminating constant agrees side by
side (`kexts_a446` fn[55] `#0x400` == kernelcache-24A446 `#0x400`; `kexts` fn[55]
`#0x7fd` == kernelcache-24B156 `#0x7fd`).

---

## 8. Reproducer (host-only)

Run from the repo root with `~/pwnenv/bin/python`. A fns 139, B fns 139;
reports size-changed fn[92]/fn[115] and the one same-size real delta fn[55].

```python
import struct, sys
sys.path.insert(0, "lab/kc")
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from kext_pair_verify import segments                    # Mach-O LC_SEGMENT_64
A = ".analysis/27.2.1_24B156/kexts_a446/com.apple.kext.CoreTrust"
B = ".analysis/27.2.1_24B156/kexts/com.apple.kext.CoreTrust"
MD = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN); MD.detail = True
ISR, ISS, ISM, MASK = 1, 2, 3, (1 << 64) - 1
PCREL = set("b bl cbz cbnz adr adrp".split()) | {           # + b.cond / tbz / tbnz
    "b.eq","b.ne","b.cs","b.cc","b.hs","b.lo","b.mi","b.pl","b.vs","b.vc",
    "b.hi","b.ls","b.ge","b.lt","b.gt","b.le","b.al","tbz","tbnz"}

def sections(d):
    off, out = 32, []
    for _ in range(struct.unpack_from("<I", d, 16)[0]):
        cmd, sz = struct.unpack_from("<II", d, off)
        if cmd == 0x19:
            so = off + 72
            for _j in range(struct.unpack_from("<I", d, off + 64)[0]):
                out.append((d[so:so+16].rstrip(b"\0").decode(),
                            *struct.unpack_from("<QQ", d, so + 32),
                            struct.unpack_from("<I", d, so + 48)[0])); so += 80
        off += sz
    return out

def sect(d, name):
    return next((a, z, fo) for sn, a, z, fo in sections(d) if sn == name)

def starts(d):
    off, do, ds = 32, None, None
    for _ in range(struct.unpack_from("<I", d, 16)[0]):
        cmd, sz = struct.unpack_from("<II", d, off)
        if cmd == 0x26: do, ds = struct.unpack_from("<II", d, off + 8)
        off += sz
    base, out, cur, p = segments(d)[0][0], [], 0, do    # LC_FUNCTION_STARTS
    while p < do + ds:
        v, sh = 0, 0
        while True:
            x = d[p]; p += 1; v |= (x & 0x7f) << sh
            if not x & 0x80: break
            sh += 7
        if v == 0: break
        cur += v; out.append(base + cur)
    return out

def body(d, t, st, i):
    a = st[i]; nx = st[i+1] if i+1 < len(st) else t[0] + t[1]
    return d[t[2]+(a-t[0]): t[2]+(a-t[0])+(nx-a)], a, nx - a

def reloc(ins, known):                                   # is this encoding a relink?
    m, ops = ins.mnemonic, ins.operands
    if m in PCREL: return True
    if m in ("ldr","ldrsw","prfm") and len(ops)==2 and ops[1].type==ISS: return True
    if m in ("add","sub") and len(ops)==3 and ops[1].type==ISR and ops[2].type==ISS:
        return ops[1].reg in known
    if m.startswith(("ldr","ldur","str","stur","ldp","stp")):
        b = next((o.mem.base for o in ops if o.type == ISM), None)
        return b is not None and b in known
    return False

def track(known, ins):
    m, ops = ins.mnemonic, ins.operands
    d = ops[0].reg if ops and ops[0].type == ISR else None
    if m in ("adrp","adr") and len(ops)==2 and ops[1].type==ISS:
        known[ops[0].reg] = ops[1].imm & MASK
    elif m in ("add","sub") and len(ops)==3 and ops[1].type==ISR \
            and ops[2].type==ISS and ops[1].reg in known:
        known[ops[0].reg] = (known[ops[1].reg] + ops[2].imm) & MASK
    elif m == "mov" and len(ops)==2 and ops[1].type==ISR and ops[1].reg in known \
            and d is not None:
        known[d] = known[ops[1].reg]
    elif d is not None:
        known.pop(d, None)

dA, dB = open(A, "rb").read(), open(B, "rb").read()
tA, tB, sA, sB = sect(dA, "__text"), sect(dB, "__text"), starts(dA), starts(dB)
print("A fns", len(sA), "B fns", len(sB))
for i in range(min(len(sA), len(sB))):
    ba, va, na = body(dA, tA, sA, i); bb, vb, nb = body(dB, tB, sB, i)
    if na != nb:
        print(f"fn[{i}] SIZE   A {va:#x} {na}B -> B {vb:#x} {nb}B"); continue
    ka, kb, bad = {}, {}, []
    for x, y in zip(MD.disasm(ba, va), MD.disasm(bb, vb)):
        if x.bytes != y.bytes and not (reloc(x, ka) and reloc(y, kb)):
            bad.append((x, y))
        track(ka, x); track(kb, y)
    if bad:
        print(f"fn[{i}] SAME   A {va:#x} -> B {vb:#x}")
        for x, y in bad:
            print(f"       A {x.address:#x} {x.mnemonic} {x.op_str} ({x.bytes.hex()})"
                  f" | B {y.address:#x} {y.mnemonic} {y.op_str} ({y.bytes.hex()})")
```

Observed output:

```
A fns 139 B fns 139
fn[55] SAME   A 0xfffffff0094ebb84 -> B 0xfffffff009525ea4
       A 0xfffffff0094ebc8c cmp x25, #0x400 (3f0310f1) | B 0xfffffff009525fac cmp x25, #0x7fd (3ff71ff1)
fn[92] SIZE   A 0xfffffff0094ee77c 204B -> B 0xfffffff009528a9c 208B
fn[115] SIZE   A 0xfffffff0094f0ae8 492B -> B 0xfffffff00952ae0c 504B
```

---

## 9. Six-line summary

1. The 24A446 → 24B156 CoreTrust change set is **THREE** functions, not two; the "exactly two" claim is falsified.
2. New: **fn[55]** `0xfffffff0094ebb84 → 0xfffffff009525ea4`, size-neutral, one instruction `cmp x25, #0x400` → `cmp x25, #0x7fd` (file offset `0x1097c`, encodings `0xf110033f` → `0xf11ff73f`).
3. Known: **fn[92]** `0xfffffff0094ee77c → 0xfffffff009528a9c` (204→208 B, adds `min(len,0xf)` clamp) and **fn[115]** `0xfffffff0094f0ae8 → 0xfffffff00952ae0c` (492→504 B, adds a 0x10 walk cap).
4. Remaining **136/139** pairs are artifact-only: 0 register-rename, 136 relocation-only; every raw byte difference is a PC-relative/adrp-fed field.
5. Supporting data: `__TEXT.__const` `+0x10` = two insertions (9 B OID `1.2.840.113635.100.8.7` at `+0x7e85`, 7 B zeros at `+0x7f2c`); `__auth_stubs` has no code change.
6. The guard-diff candidate `0xfffffff009b71ba8 → 0xfffffff009bb160c` is fn[115] rebased (kernelcache = kext VA + `0x6810c0` on 24A446); fn[55] and fn[92] carry no added branch guard, so the guard-diff could not surface them.
