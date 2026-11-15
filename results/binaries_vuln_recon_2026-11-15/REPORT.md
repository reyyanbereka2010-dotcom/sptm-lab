# Binary vuln recon — 24A446 / 24B119 / 24C5037i / SPTM 27.3 (2026-11-15) [O]

Scope: static diff of the on-disk binaries — `sptm_27.0.1.bin` ↔ `sptm_27.2.bin`
↔ `results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin`, and the
decompressed kernelcaches `kernel-24A446` ↔ `kernel-24B119` ↔ `kernel-24C5037i`
(67,403,776 / 67,698,688 / 68,681,728 bytes). Grades: [O] measured in the
binaries, [I] inferred, [D] needs device.

## Verdict matrix by requested class

| Class | Finding | Grade | Where |
|---|---|---|---|
| **Sandbox escape** | App-reachable root parsers (amfid pkd, coresymbolicationd, DDI services) measured parseable but give **no privilege change**: "root *visibility*, not root *execution*" | [O] | STATUS ~§97, §amfid-input-path |
| **Sandbox escape** | `com.apple.security.sandbox` kext: **42 fix-shaped guard additions in 27.3 absent on 24A446 and 24B119** — sandbox hardening that post-dates the test device's train (candidates, not verdicts) | [O] candidates | §New-below, `kds_a446_c5037i.json` |
| **OOB (kernel)** | CVE-2026-112507 `ipc_port_request` OOB write: consumer side real on 24A446, bounds check added in 27.2; producer pin still open | [O] / [D] | `docs/GREY_AREAS.md` G2, STATUS §143 |
| **OOB (kernel) — NEW** | **AGXG14P off-by-one tightened only in 27.3**: at `0xfffffff0082014fc` (24A446) the table-index bound `cmp w8,w11; b.lo` accepts `idx == count` before `ldr x10,[x8,w11,uxtw #3]` — one entry past the table; 27.3-beta changes the guard to `b.ls` (rejects `==`). 24B119 is identical to 24A446 here (not among its 33 candidates) → **unpatched on both 24A446 and 24B119** | [O] bound change; [I] reachability | this report, §AGX |
| **GPU OOB** | AGXG14P: 1 new bound (above). AppleH11ANEInterface: 306 A446→27.3 candidates (vs 217 to 27.2) — 27.3 hardens the ANE surface further. IOMobileGraphicsFamily-DCP: 31 new guard candidates. All candidates need manual confirmation before being called bugs | [O] candidates | `kext_delta_scan_a446_c5037i.{json,stdout.txt}` |
| **GPU OOB — closed leads** | AppleCLCD2 scalar+struct sweep surface: CLOSED pending §323 device run; IMF sel-15, JPEG/AVE content-fuzz: 0 drift; IOSurface 112477: closed as write lead; AGX/IOSurface/DART app-reachable surface: 4 services, all probed | [O] | `docs/OPERATIONAL_TRUTH.md`, STATUS §314–§323 |
| **UAF** | `ipc_port_request` producer-under-test (112507) is the live UAF-family lead; IOSurface 112477 UAF-candidate closed (Fix = NotReady byte flag; no app-reachable door); `ipc_port_request_grow` free-list splice retired (similarity 1.0 both builds) | [O]/[D] | STATUS §143.3–143.4, results §221 |
| **kern rw** | **NONE on 24A446 [O]** — standing verdict unchanged; app-reachable IOKit surface exhausted (0 primitives); decmpfs CVE-2026-113910 read-only sidecar only; §323 `clcd2`/`bringup` built, device-disconnected | [O] | STATUS §323, `results/kernel_read/README.md` |
| **kern rw — patched?** | 27.2/27.3 add **no** new app-reachable primitive per this scan; every added guard in the app-reachable four closes a 24A446 door (AGX off-by-one included) — i.e. the newer trains are *harder*, not easier | [O]/[I] | this report |

## G2 — binary lock-discipline verification of `ipc_entry_grow_table` (24A446)

Decisive test from `docs/GREY_AREAS.md` G2, now **executed** on
`kernel-24A446.decompressed` at A `0xfffffff00a203eb4` (492 instructions;
B `0xfffffff00a243e44`, similarity 1.0):

1. **One lock scope for the whole rescan.** Entry marks the writer
   (`mrs x23,tpidr_el1; str x23,[x0,#0x60]` at `0xa204070`), takes the space
   lock (`bl 0xfffffff00a24f5a8`), and only releases symmetrically
   (`str xzr,[x0,#0x60]` + paired release at `0xa2043fc`/`0xa204524`).
2. **Every `ie_request`-slot write is inside that scope**: the bulk fill
   (`0xa2042xx` region, +0xc slots) and the tail copy
   (`ldr w8,[x28,#0xc]; str w8,[x25,#0xc]` at `0xa20425c→0xa204260`).
3. **Live entries never receive a raw stale copy**: for live entries the
   rescan calls the request-rebind helpers (`bl 0xfffffff00a206018` /
   `0xfffffff00a205ea8` at `0xa204218`/`0xa20424c`, args = PAC-auth'd old
   object via `autda x16,x17(#0xf444<<48)` + NEW index) which return valid
   request indices; only free-list links are raw-copied, and an entry carrying
   a freelist link cannot simultaneously read as live (the §143.4 ordering
   argument: type bits cleared before `ie_next` written; `ie_request` set
   before live).
4. Residual [D]: the free→live interleave mid-rescan still rests on the
   §143.4 write-ordering proof rather than a schedule replay; the `ipc1race`
   oracle measures it on device. G2 verdict: producer **not** shown to fire;
   stays `docs/GREY_AREAS.md` "under test", no flip.

## G3 — closed: 27.3 DT removed the TLBI-verify opt-in [O]

Both halves of the decisive test ran:

- **DT:** `lab/dt/27.3/dtree.dtree.json` contains **0** verify/tlbi property
  instances anywhere in the tree; 27.2 has 3 (the `/device-tree/arm-io/sgx`
  node: `verify-gmmu-tlbis-at-sync=1`, `reg=0x204017038`, `bit=16`).
- **SPTM binary:** `sptm_24C5037i.bin` still contains the full opt-in
  machinery — including the error string "verify-gmmu-tlbis-at-sync is
  enabled but gmmu-tlbi-verification-reg is not set" — so the property
  names are **not renamed**; enablement is still DT-conditional.

⇒ The "knobs renamed" branch is closed; **knobs removed from the 27.3-beta DT**
is the measured branch, the verify leg cannot be on for the 27.3-beta device
(the attacker does not control the boot DT), and H4 closes 27.2-equal for app
attack surface. Residual [D]: confirm on a 27.3-beta device
(`pymobiledevice3` IODeviceTree read) that no other node sets it —
per the `DT_knob_state` report's packaging-drift caveat.

## The AGXG14P off-by-one — full evidence

Function `0xfffffff0082014fc` (24A446, `bti c` entry, 166 instructions in the
aligned pair; 27.3 counterpart `0xfffffff0082316b4`, ratio 0.994):

```text
24A446                                    24C5037i (27.3 beta)
ldrb    w11, [x1]                         ldrb    w11, [x1]
ldr     w8,  [x3, #0x48]                  ldr     w8,  [x3, #0x48]
cmp     w8, w11                           cmp     w8, w11
b.lo    → bail                            b.ls    → bail      ; the fix
ldr     x8,  [x3, #0x40]                  ldr     x8,  [x3, #0x40]
ldr     x10, [x8, w11, uxtw #3]           ldr     x10, [x8, w11, uxtw #3]
```

* `w11` is a caller-supplied index byte (arg `x1`), `x3+0x48` the table count.
* `b.lo` (24A446) branches only when `count < idx` — so `idx == count` is
  **accepted**, and the following `ldr x10,[x8,w11,uxtw #3]` reads **one
  8-byte entry past the table** [O].
* 27.3 tightens the guard to `b.ls`, rejecting `idx == count` [O]. 24B119's
  candidate set (33 entries) does not include this function — the tightening
  is 27.3-only [O].
* Context (both builds): `x0+0x1518` is range-checked `< 0xdf` right before,
  and the whole body is classic AGX client-entry shape (PAC-auth'd table walk
  with the `0xf444<<48`/`0xc8a2<<48` modifiers). Impact grading: an 8-byte
  over-read at index==count of an AGX-resident table [I]; whether app-reachable
  (AGXAccelerator **is** one of the four app-openable services [O]) depends on
  which selector reaches this function — mapping `0xfffffff0082014fc` into the
  AGX `externalMethod` dispatch surface is the named next decisive step [D].

## Method

`lab/kc/kext_delta_scan.py` (A↔B mnemonic-normalised signature alignment,
guard-shape rules incl. the tbz/tbnz + flag-store corrections fixed in
`results/scanner_fp_fn_recheck_2026-11-10`) run twice with B = 24B119 and
B = 24C5037i:
`results/binaries_vuln_recon_2026-11-15/kds_a446_b119.{json,stdout.txt}` and
`kext_delta_scan_a446_c5037i.{json,stdout.txt}`. A-side VAs are common to both
scans (same A binary), so the C5037i-only set per kext is a set-difference of
candidate `a_va`s. 255/255 kexts compared in both runs.

Caveat (repo rule): a candidate flags fix-*shaped* code added in the newer
build; it is a lead until manually read, not a verdict. The one read above
(AGX) is confirmed at instruction level; the rest are unverified leads by
default.

## Reproduce

```sh
./venv/bin/python lab/kc/kext_delta_scan_24C5037i.py --top 400 \
  --json results/binaries_vuln_recon_2026-11-15/kext_delta_scan_a446_c5037i.json
./venv/bin/python lab/kc/func_dump.py ~/sptm-resources/lab/kc/kernel-24A446.decompressed \
  0xfffffff0082014fc --len 800
```

## Follow-up (same day) — AGX off-by-one severity raised: read **and write** through the OOB pointer

Reading the whole function (`0xfffffff0082014fc`..`0xfffffff008201790`) rather
than the guard neighborhood shows the out-of-range entry is dereferenced twice,
not once:

```text
0x8201530  ldr  x10, [x8, w11, uxtw #3]   ; x10 = table[idx]  (OOB when idx==count)
0x8201534  ldr  w8,  [x10, #0x14]         ; READ  through x10
0x820177c  str  w8,  [x10, #8]            ; WRITE through x10  (4 bytes)
```

`x10` is loaded once and never reloaded, so both accesses hit the same entry.
The 27.3 fix (`b.lo`→`b.ls`) therefore closes a **write-through-OOB-pointer**,
not a bare over-read. Graded in `STATUS.md` §328: write-primitive candidate
**[D]** (needs reachability + control of the 8 bytes after the table); the OOB
value is consumed only as a `tst` bit-mask, so it is not a read oracle, and an
unmapped `x10` is a plain crash.

Named next step unchanged and now decisive: map vtable slot 6 of class
`vtable 0xfffffff007ca1fe0` (ctor `0xfffffff008201860`) onto an app-openable
AGXAccelerator selector.

## Follow-up 2 (same day) — AGX off-by-one **closed as latent**: class is statically orphaned

Four whole-image scans over `kernel-24A446.decompressed` (top-level kernel +
all fileset kexts) resolve the §329 reachability question (full record:
`STATUS.md` §330):

1. **Slot corrected.** The ctor `0x8201860` stamps vtable `0xfffffff007ca1fe0`
   (`adrp x16,#0x7ca1000; add #0xfd0; add #0x10`). The buggy method
   `0x82014fc` is at `+0x20` → **slot 4**, not slot 6.
2. **Each method pointer is stored in exactly one place** — inside the vtable
   block: ctor `0x011fd860` (fileoff `0xc9de00`=`0x7ca1e00`), slot 0
   `0x011fd858` (vtable base), method `0x011fd4fc` (`0x7ca2000`). Nothing else
   in the 67 MB image holds any of them.
3. **Zero direct callers** — whole-image `bl` scan finds 0 calls to ctor
   `0x8201860` and 0 to method `0x82014fc`.
4. **The vtable block is referenced by nothing** — 0 stored rebases into
   `[0x7ca1800,0x7ca2200)`; 0 `adrp`+`add` / `adrp`+`ldr [R,#imm]` code paths
   computing `0x7ca1e00` (the entry that holds the ctor).

⇒ No static path instantiates the class or dispatches slot 4. The bug is
**latent code, not an app-reachable primitive**; regraded from *[D]
write-primitive candidate* to **[O] no static reachability**. The panic-risky
AGXAccelerator selector campaign is therefore **not justified**. Standing
verdict unchanged (kread/kwrite `NONE`).

New tooling: `lab/kc/agx_refs.py`, `lab/kc/agx_addr_refs.py`, `lab/kc/agx_bl.py`,
`lab/kc/agx_dump.py`, `lab/kc/agx_adrp_range.py`.
