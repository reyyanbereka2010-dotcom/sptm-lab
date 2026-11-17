# G2 — host lock-discipline verdict: `ipc_entry_grow_table` / `ie_request` producers (24A446)

Date: 2026-11-15  
KC: `lab/kc/kernel-24A446.decompressed` (IMAGE_BASE `0xfffffff007004000`, size 67403776)  
Prior proof: `results/verdict_ipc_port_request_24A446_2026-11-05.md` (§3–§4)  
Grey item: **G2** (CVE-2026-112507 / `ipc_port_request` producer)  
Scope: **host half only** — binary lock-discipline. No device run this session.

---

## 1. Question

Does every `ie_request` producer / the unlocked `ipc_entry_grow_table` rescan
**converge under the space lock** on 24A446 (→ G2 CLOSED as prophylactic
hardening), or is there a binary-visible non-converging producer window
(→ G2 OPEN candidate)?

---

## 2. Restated unlocked rescan site [O]

`ipc_entry_grow_table` entry **[O]** at `0xfffffff00a203eb4` (STATUS §143.3;
re-confirmed function prologue `pacibsp` / large frame).

Critical sequence re-dumped from the 24A446 KC today:

| Step | VA | Instruction / meaning |
|---|---|---|
| Arm mod markers | `0xfffffff00a204074` | `stp w26, wzr, [x0, #0x70]` → `is_low_mod = ocount`, `is_high_mod = 0` **before** unlock |
| Space unlock | `0xfffffff00a20408c` | `bl 0xfffffff00a24f5a8` — body clears owner at `[x0,#0xc]`, `stlurb` gen at `#0xa` **[O]** |
| Alloc new table | `0xfffffff00a2040a8` | `bl 0xfffffff00a244988` (kalloc path) |
| Unlocked copy loop | `0xfffffff00a204154`…`0xa204258` | per-entry: PAC-auth `ie_object` from old; `ldp w24, w23, [x8, #8]` snapshot of `ie_bits`/`ie_request`; `stp w24, w23, [x19, #8]` into new |
| Free-list header copy | `0xfffffff00a20425c` | `ldr w8, [x28, #0xc]; str w8, [x25, #0xc]` |
| Re-lock | `0xfffffff00a204318`…`0xa20433c` | ticket/`ldadda` on space+8; owner write `[x0,#0xc]` |
| Convergence check | `0xfffffff00a204358`…`0xa204360` | `ldr w19, [x0, #0x70]; cmp w19, w24; b.hs → exit` — exit only if `is_low_mod >= ocount` |
| Re-arm + unlock + reloop | `0xfffffff00a204364`…`0xa2043dc` | load `is_high_mod`; `stp w24, wzr, [x0, #0x70]`; unlock; `b 0xfffffff00a20412c` (another unlocked pass) |

So the unlocked window is real **[O]**, and the re-pass condition matches the
source-level claim in the 2026-11-05 verdict §4: any concurrent modifier that
lowers `is_low_mod` below `ocount` forces another snapshot pass.

---

## 3. Modifier → `ipc_entry_modified` → convergence [O + I]

Claim (prior §4): every writer of `entry->ie_request` either runs under the
space write lock with an in-range value, or is the unlocked rescan — and every
modifier that can race the rescan bumps `is_low_mod`/`is_high_mod`.

Fresh KC spot-check of the alloc write-back named in STATUS §143.9:

- `0xfffffff00a21bc04`: `str w8, [x28, #0xc]` — writes `ie_request` **[O]**
- Immediately after, **before** unlock:
  - `0xa21bc10`–`0xa21bc1c`: compare index vs `[x20,#0x70]` / possibly `str` lower `is_low_mod`
  - `0xa21bc20`–`0xa21bc2c`: compare vs `[x20,#0x74]` / possibly `str` higher `is_high_mod`
- Then `0xfffffff00a21bc34`: `bl 0xfffffff00a24f5a8` (space unlock)

That is the inlined `ipc_entry_modified` protocol on the only alloc write-back
site previously enumerated **[O]**. Combined with the grower's pre-unlock
`is_low_mod = ocount` arm and post-relock `is_low_mod < ocount → reloop`
check, a torn unlocked snapshot cannot be the final published table **[I]** —
the next pass overwrites the changed range from a fresh snapshot; the loop
exits only on a pass with no intervening modification.

Producer table (unchanged from prior §3; reaffirmed, not re-grepped this
session) **[O quoted]**:

| Writer | Lock | Value | Converges? |
|---|---|---|---|
| `ipc_entry_claim` / `ipc_entry_alloc_name` | space-write | `IE_REQ_NONE` | yes |
| `ipc_right_request_cancel` / `_alloc` | space-write + port | `NONE` / `new_request` from alloc | yes (in-range) |
| `ipc_entry_grow_table` rescan | **space UNLOCKED** | `osnap_request` | yes — §2 reloop |

No binary-visible non-converging producer window was observed in this re-check.

---

## 4. Consumer sites still OOB-shaped (context only) [O]

Re-confirmed the 24A446 discarded-bound consumers (same pins as prior verdict):

| Site | VA | Shape re-seen today |
|---|---|---|
| `ipc_port_request_type` | `0xfffffff00a214fe4` entry; index use `0xa215020` | `ubfiz x9,x2,#4,#0x20; ldr x8,[x8,x9]` — **no bound** |
| `ipc_port_request_cancel` | `0xfffffff00a215050` | `csel x10,xzr,x12,hi` then `ldr`/`str` via **raw** `x12` at `0xa2150e0`–`0xa2150ec` |
| `ipc_port_request_sparm` | `0xfffffff00a214eac` | entry `cbz w2` then PAC decode of `ip_requests` (unchecked index path as prior) |
| `ipc_port_request_alloc` | `0xfffffff00a21475c` | entry matches prior pin |

These establish the *consumer* defect class Apple gated in 27.2. They do **not**
by themselves open G2: G2's OPEN branch requires a producer that can leave a
live out-of-range `ie_request`. Host lock-discipline says that producer does
not exist as a non-converging path **[I from §2–§3]**.

---

## 5. Host vs device halves (clean separation)

| Half | What it answers | This session |
|---|---|---|
| **Host lock-discipline** | Does a non-converging `ie_request` producer exist in the 24A446 binary? | **No** — §4 proof still holds under re-dump → G2 host **CLOSED** (prophylactic hardening) |
| **§142.6 / `necpfuzz` reachability** | Was NECP TLV the 112507 mechanism / a write primitive? | Already settled elsewhere: §144.3 retracted the OOB-store claim; §145.1 on-device `necpfuzz` = no write; §291.63 = no `necpfuzz` battery arm. **Not this bee's device work.** |
| `ipc1race` (optional falsifier) | Stress the unlocked rescan on device | Prior device runs survived (quoted STATUS §145.2 / prior verdict §5); **not re-run** here. Host close does not depend on a new fire. |

Host can close the binary producer question. Device `necpfuzz` is **not** the
remaining decisive leg for G2's lock-discipline branch.

---

## 6. Grade

**CLOSED (host)** — every observed `ie_request` modifier participates in the
`is_low_mod`/`is_high_mod` protocol; the unlocked `ipc_entry_grow_table` rescan
reloops until a clean pass. 27.2's consumer `b.hi`→`brk` is defence-in-depth
relative to this producer invariant. No claim of a hardware hit rate; no new
device measurement.

---

VERDICT: CLOSED (host) — ipc_entry_grow_table unlocked rescan converges under space lock; no non-converging ie_request producer in 24A446 binary; G2 prophylactic-hardening  
DEVICE_HALF: not-required
