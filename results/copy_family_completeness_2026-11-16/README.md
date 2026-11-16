# Copy-primitive family — completeness verification (2026-11-16)

Host-only. No device claim. Companion evidence for `docs/GREY_AREAS.md`
G5/G13/G14/G15/G16 and `results/copy_family_enumeration_2026-11-15.md`.

**Question answered:** the enumeration (`results/copy_family_enumeration_2026-11-15.md`)
lists the kernel↔user copy primitives and claims *no member was missed*. That claim
rested on inspecting the wrappers, not on the **call graph of the leaf engines** —
i.e. it did not exclude a caller that reaches an engine *directly*, bypassing the
traced wrapper. This pass closes that gap.

## 1. Method

`bl_callers_24A446.json` (precomputed `bl`-target → call-site index, 232 503
entries) is queried for every copyio **engine** and **wrapper**
(`com.apple.kernel` copyio vectors). A direct caller of an engine that is *not*
inside its wrapper would be an app-reachable copy site the family enumeration did
not count.

## 2. Result — every bulk engine has exactly one caller, its wrapper

| engine | addr | direct callers | caller is |
|---|---|---:|---|
| `copyin` bulk | `0xfffffff00a1f49e0` | 1 | `0xa3ad014` (inside wrapper `0xa3acec0`) |
| `copyout` bulk | `0xfffffff00a1f4bb4` | 1 | `0xa3adbe8` (inside wrapper `0xa3ada3c`) |
| `copyinstr` | `0xfffffff00a1f4ca8` | 1 | `0xa3ad9dc` (inside wrapper `0xa3ad8b0`) |
| fuword | `0xfffffff00a1f4ae8` | 1 | wrapper `0xa3ad14c` |
| fuword-atomic | `0xfffffff00a1f4b10` | 1 | wrapper `0xa3ad298` |
| suword | `0xfffffff00a1f4b70` | 1 | wrapper `0xa3ad518` |
| suword64 | `0xfffffff00a1f4b94` | 1 | wrapper `0xa3ad6e4` |
| fuword64 | `0xfffffff00a1f4b48` | **2** | wrapper `0xa3ad3cc` + `0xa3bd538` |

Wrapper caller counts (the app-reachable surface): `copyin` **420**, `copyout`
**550**, `copyinstr` **44**, fuword 3, fuword-atomic 1, fuword64 12, suword 4,
suword64 4.

**The single deviation is benign.** The extra `fuword64` caller `0xa3bd538` is a
page-metadata walk — `lsr x9,x1,#0xa; and #0xffffffff0; ldrh w8,[table+x9];
and #0x3ff; cmp w8,#0x1b` then `fuword64(x1+0x1b8, sp+8)` and return
`*sp+8 != 0`. It is a **fixed 8-byte** user read with no length parameter, so it
cannot be a bulk copy: the enumeration's "the other 5 members are fixed 4/8-byte
single accesses" already covers it.

## 3. Conclusion

No bulk copy primitive bypasses the three traced wrappers. The variable-length
surface is exactly `copyin` (420) + `copyout` (550) + `copyinstr` (44); every
fixed-width member is a single 4/8-byte access. The family enumeration's
completeness claim is therefore **[O]** (call-graph-verified), not an inference
from wrapper inspection.

Evidence: `engine_callers.json`. No uid-0, no kernel read/write primitive;
standing gate unchanged (`target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501).
