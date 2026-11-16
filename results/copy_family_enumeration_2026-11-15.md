# Copy-primitive family — fully enumerated (2026-11-15)

Host-only. No device claim. Companion evidence for `docs/GREY_AREAS.md` G5/G13/G14.

Question answered: **is there any kernel↔user copy primitive the G5/G13/G14 hunts
did not trace?** No. The family has exactly **three** variable-length members
(`copyin`, `copyout`, `copyinstr`); every other member is a fixed 4- or 8-byte
single access.

## 1. The engines (leaf `copyio` helpers)

| engine | width | shape (order of ops) | role |
|---|---|---|---|
| `0x…a1f49e0` | N (loop over `cmp x2,#0x100`) | `ldp [x0]; stp [x1]` | **copyin** bulk |
| `0x…a1f4bb4` | N (loop over `cmp x2,#0x100`) | `ldp [x0]; stp [x1]` | **copyout** bulk |
| `0x…a1f4ca8` | N (NUL-bounded, `cmp x2,#8`) | byte scan (`mov x12,#0x0101…`) | **copyinstr** |
| `0x…a1f4ae8` | **4 B** | `ldr w8,[x0]; str w8,[x1]` | fuword (read 4 B from user) |
| `0x…a1f4b48` | **8 B** | `ldr x8,[x0]; str x8,[x1]` | fuword64 |
| `0x…a1f4b10` | **4 B** | `ldxr w8,[x0]; cmp` | atomic 4 B user read |
| `0x…a1f4b70` | **4 B** | `str w0,[x1]` | suword (write 4 B to user) |
| `0x…a1f4b94` | **8 B** | `str x0,[x1]` | suword64 |

## 2. The wrappers (caller of each engine)

| wrapper | engine | direct callers |
|---|---|---|
| `0x…a3acec0` **copyin** | `0x…a1f49e0` | 420 |
| `0x…a3ada3c` **copyout** | `0x…a1f4bb4` | 550 |
| `0x…a3ad8b0` **copyinstr** | `0x…a1f4ca8` | 44 |
| `0x…a3ad14c` (fuword) | `0x…a1f4ae8` | 3 |
| `0x…a3ad298` (fuword atomic) | `0x…a1f4b10` | 1 |
| `0x…a3ad3cc` (fuword64) | `0x…a1f4b48` | 12 |
| `0x…a3ad518` (suword) | `0x…a1f4b70` | 4 |
| `0x…a3ad6e4` (suword64) | `0x…a1f4b94` | 4 |

Direction (confirmed from the wrappers): both bulk wrappers do user-range
validation on one arg and call the kernel-address validator `0x…a3ad080` on the
other — `copyin` validates **x0** as user (`cmp x19,[x8,#0x10]` / `adds x10,x19,x20`
wrap / `cmp x10,[x8,#0x18]`), so `x1` is the kernel **destination**; `copyout`
validates **x1** (`cmp x21,[x8,#0x10]` …), so `x0` is the kernel **source**. Both
use `x2` = len. This matches the standard
`copyin(uaddr, kaddr, len)` / `copyout(kaddr, uaddr, len)` signatures.

## 3. Conclusion

* **Only the 3 bulk engines are variable-length**, and all three are traced:
  `copyin` (G5, 420 sites), `copyout` (G13, 550 sites), `copyinstr`
  (NUL-terminated, 4-arg with `lencopied`; caller-bounded by construction).
* The other 5 are **fixed 4/8-byte** single accesses at a user-validated
  address — no length parameter, no bulk surface.
* So no copy primitive was missed by the undersized-alloc (write/read) or
  uninitialised-stack hunts.

## 4. The non-alloc destinations (why they are not overflows)

Of the 420 `copyin` sites, 371 have no allocator identity (the rest are G5's 49);
of the 550 `copyout` sites, 513 have none (the rest are G13's 37). Surveying them
by classification: the kernel buffer is loaded from memory (`x=mem`, i.e. an
interior / per-CPU / global object pointer), returned by a call (`callret`), or
computed (`def`) — not a fresh allocation, so there is no allocation size to
compare. Spot-checking the `x1=imm const=0xc8a2` / `0xb208`-style entries shows
they are **not literal addresses**: they are top-byte **tag constants** from a
`movk xN, #0xc8a2, lsl #48` interior-pointer fixup, e.g. at
`0x…a790a14 movk x1,#0xc8a2,lsl#48` feeding `0x…a790a1c bl copyin`, where the
length is `w23 = w25<<2` and `w25` is a per-CPU element count **clamped** by
`ldr w9,[x0,#0xe4]; cmp w8,w9; …str w9,[x22]` (so the copy cannot exceed the
count). The tracker's `xN=imm` label there is a tracking artifact of the
top-byte fixup, not a fixed-buffer copy.

**Honest limit:** the non-alloc survey is by classification plus targeted
spot-checks (~10 sites read in disassembly), not exhaustive disassembly of all
~880 non-alloc sites; and a no-allocator-identity site has no size to check
statically. It is a scoping result (these are not fresh allocations), not a
per-site proof.

No uid-0, no kernel read/write primitive; standing gate unchanged (`target proof:
CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).

## 5. Completeness, call-graph-verified (2026-11-16) — [O]

The claim above ("no copy primitive was missed") rested on inspecting the
*wrappers*. It is now verified at the **engine** level, so a caller that reaches
an engine *directly* — bypassing the traced wrapper — cannot hide. Querying
`bl_callers_24A446.json` for every copyio engine: each of the three
**variable-length** engines has **exactly one** caller, and it is inside its
wrapper (`copyin`-engine `0xa1f49e0` <- `0xa3ad014`; `copyout`-engine `0xa1f4bb4`
<- `0xa3adbe8`; `copyinstr`-engine `0xa1f4ca8` <- `0xa3ad9dc`). The fixed-width
engines likewise have one caller (their wrapper) apiece, with a single exception:
`fuword64` also has a second caller at `0xa3bd538`, a **page-metadata walk**
(`ldrh [pmap-table]; cmp #0x1b` then a fixed 8-byte `fuword64`) — a fixed 8-byte
read with no length parameter, already covered by "the other 5 are fixed 4/8-byte
single accesses" (§3). So the variable-length surface is exactly `copyin` (420) +
`copyout` (550) + `copyinstr` (44); no bulk copy bypasses the traced wrappers.
Evidence: `results/copy_family_completeness_2026-11-16/`.
