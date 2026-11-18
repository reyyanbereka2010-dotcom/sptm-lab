# IOHIDFamily caps-table sibling sweep — 4/6 sites still unguarded in 27.2

> **Corrected 2026-11-18 — see
> `iohid_caps_false_positive_check_2026-11-18.md`.** Denominator is **8**, not
> 6: `0x9a0cc28`/`0x9a0cd14` were missed because the `mov w?,#0x14` constant is
> hoisted above this scanner's 6-instruction window (A-side re-pins:
> `0x9a14aa0` @ site `0x9a14c68`, `0x9a14e98` @ site `0x9a1506c`). The
> headline is also inverted in meaning: the four sites still WRAP-ONLY in
> 27.2/27.3 are the four that already bound `w2` against the record count, so
> "unguarded" here does not mean "vulnerable". Only the two fixed-offset
> `record[1]` readers were genuinely defective pre-27.2, and those are the two
> this sweep already counted as fixed.

**Re-pin of** `defensive_unpatched_audit_27.2_2026-11-14.md` §6 item 1 (audit
§2.1, the duper-cves [E] claim: "IOHID 4/6 caps-table lookup sites still
unchecked in both 24A435 and 24B115"). Read-only host disassembly of the local
`lab/kc/kernel-24A446.decompressed` and `lab/kc/kernel-24B119.decompressed`.
No device run.

## Method

`lab/tmp_work/iohid_sibling_sweep2.py` (in scratch): disassembles
`com.apple.iokit.IOHIDFamily` `__TEXT_EXEC.__text` in both builds, finds every
site where a `mov w?, #0x14` constant feeds a `smull`/`mul` (the ×0x14
element-stride computation of the caps-table lookup), and classifies each site
against the fix shape added by 24B119 to the two known 112515 twins
(STATUS §149.1): `ldr w9,[x20,#0x40]` (array count) + `cmp` + `b.ge`
→ zero-out. Ground truth: the sweep re-detects both fixed twins
(B `0x9a4475c`/`0x9a449d8`) as the only BOUND sites.

The detector keys on the exact compiler encoding observed in the twins:
`ldr x9,[x20,#0x38]` (array base) → `mov w10,#0x14` → `smull x8,w8,w10`
→ `add x8,x8,#8` → 32-bit wrap check (`cmp x8,w8,sxtw`) → poison `csel`
(`movk x16,#0x2bad,lsl #48`) → `ldr w8,[x10]`. The wrap check is NOT a bound
(it only detects 32-bit index overflow).

## Result — the [E] claim is confirmed as [O] on our builds

| build | sites | BOUND (count-checked) | WRAP-ONLY (no count bound) |
|---|---:|---:|---:|
| A 24A446 | 6 | **0** | **6** |
| B 24B119 | 6 | **2** (the fixed 112515 twins) | **4** |

A-side site functions (fn → site): `0x9a07178`→`0x9a07320`,
`0x9a07504`→`0x9a076b4` (the two twins at `0x9a078ec`/`0x9a07b50` are the
other two), plus `0x9a14b00`→`0x9a14cf0`, `0x9a14ef8`→`0x9a1512c` — all six
unguarded in A.

B-side site functions: fixed twins `0x9a4475c`→`0x9a447c4`, `0x9a449d8`→
`0x9a44a40`; **still unguarded**: `0x9a43fe8`→`0x9a44190`,
`0x9a44374`→`0x9a44528`, `0x9a51970`→`0x9a51b38`, `0x9a51d68`→`0x9a51f3c`.

## Character of the four open siblings (B side)

- All four check the parsed-descriptor object magic `[x19] == 0x68696420`
  (`"hid "`) — same object family as the fixed twins; the caps index is
  kernel-descriptor data, not a user-passed scalar.
- `fn 0x9a43fe8` is a **chained** shape: its caps index is itself loaded
  through an unguarded ×0x28-stride array read (`ldp w10,w11,[x25,#0x44]` →
  `add ×5/lsl ×3` → poison-csel `ldr`), so the OOB window is two lookups deep.
- All six sites are **loads** (`ldr`); no store participates. Disclosure
  vector: the read u32 returned through the caller's out-structure.
- Call topology: every sibling chain funnels through `0x9a96cbc` →
  `0x9a96b00`, which has **no direct callers and no pointer/vtable reference
  found anywhere in the kernelcache** (the KC's pointer slots carry unapplied
  chained-fixup encodings — `word & 0xFFFFFFFF` + `IOS_BASE` is the repo's
  decoding (kdk_kext_vtables.py), and a full-file scan with it found no
  reference; `dyld_info -fixups` yields nothing on the container). `0x9a96b00`
  dispatches through a PAC-signed vtable slot (`[adrp 0x8033528] +0x78`,
  `blraa`) — the same +0x78 slot-offset pattern as the entitlement-gated
  `initWithDescriptor` path (§149.2), i.e. the cluster hangs off the same
  descriptor-consumer dispatch.

## Reachability (unchanged from §149.3, restated for the siblings)

The descriptor producers are entitlement-gated on the live device [O §149.3]:
`IOHIDDevice` open = `0xe00002e2` (NotPermitted — `HIDDeviceAccessEntitlement`
check at `copyClientEntitlement`), `IOHIDUserDevice` requires
`com.apple.developer.hid.virtual.device`. An attacker-controlled report
descriptor therefore cannot be installed from uid 501, and real-device
descriptors come from providers (firmware/external hardware), not userspace.
The siblings inherit this gate: no non-gated producer of an
`IOHIDElementContainer`/`IOHIDDeviceElementContainer` descriptor object was
found in this pass. **Whether any non-gated producer exists remains the open
reachability question — it is the difference between a latent read bug and a
reachable one.**

## Disposition

- **Confirmed bug (read class) in 24A446:** the two 112515 twin sites [O —
  both fixed in B119 with the count bound].
- **Open in 27.2 [O]:** 4 of 6 caps-table lookup sites remain count-unchecked
  (`WRAP-ONLY`) in 24B119. The duper-cves sibling claim is **confirmed on our
  builds**, upgraded [E]→[O].
- **Hypothesis (not claimed):** that a uid-501-reachable producer exists for
  the descriptor objects, and that the index is attacker-controllable to any
  useful range. Neither is evidenced. Disclosure is a 4-byte read whose index
  is kernel data.
- **No KRW label — none evidenced.** Read-only shape; no store, no controlled
  allocation, no free.

`kread backend: NONE`, `kwrite backend: NONE`, `target proof: CLOSED` —
unchanged.

Receipts: `lab/tmp_work/iohid_sibling_sweep2.out` (full windows, scratch);
this file is the committed record.
