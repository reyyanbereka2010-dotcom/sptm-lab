# AppleCLCD2 `sel 6` type-4 divergence and IMF `sel 5` provider method — bounded

Target: `MiPhone` / `iPhone14,6` / A15 (`t8110`) / iOS 27.0.1 / build `24A446`.
Comparison build: iOS 27.2 / `24B119` (`lab/kc/kernel-24B119.decompressed`).
Device: helper `com.sptm-lab.SPBYHelper2` (`VTDraw.app`), `uid=501(mobile)`, alive over the
SSH bridge. Date: 2026-11-10.

This pass closes the two live-observed leads left open by
`results/tooling_bugs_and_live_targeting_2026-11-10.md`. It is read-only static work (capstone
5.0.7 via `venv/bin/python`, `lab/arm64_sweep.disasm_all`) plus the already-collected device
evidence. No malformed input was sent, no crash was triggered, no credential was touched.

The required five lines:

| Question | Answer |
|---|---|
| Confirmed vulnerability / patch evidence | **None new.** Both leads are *unpatched* in 24B119 (see §2), so neither is a 27.2-fixed CVE site. |
| Kernel memory corruption observed | **No.** |
| Controlled kernel write | **No.** |
| Kernel read | **No.** |
| uid 0 / jailbreak | **No.** |
| Unverified hypotheses | §4. |

---

## 1. Lead A — `AppleCLCD2` type-4 `sel 6` is benign

### 1.1 What was observed

The post-fix (type-aware) sweep saw the `sel 6` `si=3` all-ones shape return **`0xe00002e3`**
for the type-0 client and **`0x00000000`** for the type-4 client
(`results/toolfix_live_appleclcd2_type0_2026-11-10.txt` vs `..._type4_...txt`). Every other of
the 55 reached selectors was byte-for-byte identical between the two types.

### 1.2 What `sel 6` actually is

Handler = `0xfffffff009ac92d8` (IOMobileGraphicsFamily `__text`, table `0xfffffff008032560`).
The external-method argument layout is fixed by `lab/dart_mapper_client_surface.py`:
`0x20 = scalarInput`, `0x28 = scalarInputCount`, `0x30 = structureInput`, `0x38 =
structureInputSize`. So the handler's `ldr x8,[x2,#0x20]` is `args->scalarInput`, and the three
`ldr w2/w3/w4` are the **low 32 bits of scalar[0..2]** — consistent with the `si=3` shape.

```
ldr  x8,[x2,#0x20]        ; x8 = args->scalarInput
ldr  w2,[x8]             ; s0
ldr  w3,[x8,#8]          ; s1
ldr  w4,[x8,#0x10]       ; s2
str  w2,[x0,#0xf8]       ; FIXED self-offset store of s0
strb wzr,[x0,#0x100]
ldr  x0,[x0,#0xd8]       ; x0 = sub-object
... autda/... blraa [subobj->vtable + 0x590] (x1 = self, x2..x4 = s0..s2)
return (result) unless [self+0x100] set, else 0xe00002d6
```

The only store is `s0 -> [self+0xf8]`: a **fixed** kernel offset on the client object. The three
scalars then flow as ordinary arguments into a *virtual* method on the `[self+0xd8]` sub-object.

### 1.3 Why type 0 and type 4 differ

Both client types are the same user-client class reaching the same dispatch table — proven by the
identical 55-selector / 85-shape reach set and identical codes everywhere except `sel 6`. The
difference is the sub-object at `[self+0xd8]`, which is built per client type. The callee returns
`0xe00002e3` for the type-0 sub-object and success for the type-4 one.

`0xe00002e3` is **`kIOReturnNoPower`** (`System/Library/Frameworks/IOKit.framework/Headers/IOReturn.h`,
line 139) — a power-state answer, not a memory-safety answer. The type-4 client simply has a
powered sub-object where the type-0 client does not.

### 1.4 Verdict

**Benign.** Same code path, different per-type sub-object state; fixed-offset store of a scalar;
no attacker-chosen destination, index, or length anywhere in the path. Recorded as closed, not a
lead.

---

## 2. Lead B — the reachable `IMF sel 5` provider method is unpatched and bound-consistent

### 2.1 Why it was still open

`results/imf_sel5_layout_2026-11-04.md` shows `sel 5` is reachable: the worker requires
`structureInputSize == 0x6e0` exactly, then calls provider vtable `+0x5a0`. Device:
`sel 5 pre v0 -> 0x00000000` (`results/clcd_imf_setup_2026-11-08.md`). The corpus traced that
path only far enough to *open* `sel 15` (which is separately and permanently dead — DT-gated on
`/chosen:debug-enabled`, `results/imf_sel15_closed_2026-11-05.md`). The reachable 0x6e0
`CLCDTransaction` payload, parsed by provider method **`0xfffffff008ebec08`**, was never audited.

### 2.2 Static read of `0xfffffff008ebec08` (936 instructions)

The method reads the struct's own fields and computes scaled viewport rectangles:

- Entry gates: `[provider+0x5e88]` non-NULL, its `+0x320` method non-zero, `[struct+0x351]`
  bit 0, then `[provider+0x61b8]` non-NULL with `[[p+0x61b8]+0x5df1]` bit 0 → else early-exit.
- A loop bounded **`cmp x8,#4`** indexes `struct+0x9c + i*4` (mask source `struct+0x14c`) and
  `struct+0xac + i*16`, `struct+0x10c + i*16`, writing results back into the struct at
  `struct+0x432`, `struct+0x442`, `struct+0x14c`, and into stack temporaries.
- All indexed accesses observed (`[x27,x8,lsl#2]`, `[x10,x8,lsl#2]`, `[x25,x8,lsl#2]`, four
  `q`-copies at `0x8ebf4f4..0x8ebf508`) are 4-element loops whose bases are `struct+…` fixed
  offsets. The destinations are the caller's own struct copy and the stack frame.
- No attacker field is used as a pointer, as a `memcpy` length, or as an unbounded index into a
  kernel table in the reviewed extent.

### 2.3 Patch-delta check (the decisive test)

If this were a fixed bug, 27.2 would differ. It does not. Aligning the function by its unique
`mov w20,#0x58f4` (one occurrence in each image) gives A446 `0xfffffff008ebec08` ↔ B119
`0xfffffff008ef629c`. Both are **936 instructions**; after canonicalizing hex operands (drop
absolute branch/`adrp` targets, replace immediates with `H`), the two streams have **0 semantic
differences**. The only textual deltas are a uniform `+8` shift of the provider object's field and
vtable offsets (`+0x5e00→+0x5e08`, `+0x61b8→+0x61c0`, vtable `+0xc88→+0xc90`, …) — the provider
object grew by one 8-byte field between builds; the code is otherwise identical.

```
$ venv/bin/python /tmp/abnorm.py
total insns A/B: 936 936
semantic (canonical) diffs: 0
```

### 2.4 Verdict

The `sel 5` provider method is **reachable but not a 27.2-patched site**, and its reviewed extent
stays inside the caller's 0x6e0 struct, the provider object, and the stack. No attacker-chosen
destination, value, or length is materialized. Closed as a *non-candidate* (no patch signal, no
observed unbounded use), not as a proven-safe function.

---

## 3. Consolidated target state (unchanged)

```text
target proof : CLOSED
kread backend: NONE
kwrite backend: NONE
uid/euid/gid  : 501/501/501
```

---

## 4. Unverified hypotheses and gaps

1. **Lead A is bounded at the handler, not at the callee.** The `[self+0xd8]` vtable `+0x590`
   target was not resolved to a function (the vtables are not stored as plain pointers in
   IOMobileGraphicsFamily `__const` — they are chained-fixup/rebased, so a raw pointer scan finds
   nothing). The scalars reach a virtual method we did not read. This does not weaken the
   "fixed-offset store, no attacker destination" conclusion for the *handler*, but the callee's
   use of `s0..s2` is unread.
2. **Lead B is bounded on the reviewed extent (936 insns) and its immediates, not on a full
   dataflow proof.** The four sub-helpers it calls (`0x8ebe8a4`, `0x8eb9700`, `0x8ece748`,
   `0x8ecf1f8`, …) were not individually audited. They are called with the provider object and the
   caller's struct, i.e. with in-kernel copies, not with user pointers.
3. **A "reachable large struct" is not a bug.** `sel 5` accepts a 0x6e0 struct, but the size is
   pinned exactly and the parser walked is bound-consistent and unpatched. Treating "large struct,
   accepted" as a finding would be the same error the corpus already corrected for the type-0/type-4
   sweep.
4. **No new device test was justified.** Both leads resolve to *no code change between builds* or
   *no attacker-controlled sink*; a live fuzz of either would be blind (`results/krw_static_frontier_recheck_2026-11-09.md`:
   "blind device retesting is not informative").

---

## Appendix — commands

```sh
# Lead A: handler + argument-field layout
venv/bin/python /tmp/d_sel6.py                     # 0x9ac92d8 handler
grep -n scalarInput lab/dart_mapper_client_surface.py   # 0x20 = scalarInput
grep -n 0x2e3 "$(xcrun --sdk iphoneos --show-sdk-path)"/System/Library/Frameworks/IOKit.framework/Headers/IOReturn.h

# Lead B: locate + align + semantic-diff the provider method
venv/bin/python /tmp/d_ebec.py                     # 0x8ebec08
venv/bin/python /tmp/abnorm.py                     # 936/936, 0 canonical diffs (A446 vs B119)
```

New file: `results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md` (this file).
Temporary scripts `/tmp/d_sel6.py`, `/tmp/d_ebec.py`, `/tmp/d_ebec2.py`, `/tmp/scan_fn.py`,
`/tmp/abnorm.py`, `/tmp/abdiff.py` are not committed.
