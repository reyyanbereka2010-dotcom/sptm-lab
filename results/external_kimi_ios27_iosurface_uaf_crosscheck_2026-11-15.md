# External cross-check — `Kimi-2011/ios27-iosurface-uaf` vs. the local 24A446 corpus

**Date:** 2026-11-15 · **Target:** MiPhone, iPhone14,6 (`A15`/T8110), iOS 27.0.1 (`24A446`)
· **KC:** `lab/kc/kernel-24A446.decompressed` (`IMAGE_BASE 0xfffffff007004000`).
**Method:** repo read + local re-disassembly (`lab/kc/ipc_port_request_table_scan.py`,
`lab/kc/dis_va.py`) + Apple Platform Security doc. Host-only; no device run.

**Repo reviewed:** `https://github.com/Kimi-2011/ios27-iosurface-uaf` (cloned to
`/path/to/sptm-resources/ios27-iosurface-uaf`). It is an iOS 27.0.1
**iPhone18,2 (iPhone 17 Pro Max, A19)** kernel-surface study with a large `out/`
corpus and ~40 harness PoCs.

## Bottom line

**The repo does not advance the kern-rw fork.** It is an independent, less-deep
run over the *same* 27.0.1→27.2 diff corpus, and it lands on the *same* two
things we already hold: (1) the IOSurface notify UAF (`CVE-2026-112477`), and
(2) the Mach-IPC `ipc_port_request` OOB write (`CVE-2026-112507`) — for which its
OOB-write **function is byte-for-byte ours**. Its own final report states the same
conclusion we reached: the app-sandbox-reachable kernel surface is hardened to
"no usable memory-corruption primitive."

The one genuinely new datum is a **hardware** distinction, not a bug: Kimi's A19
has Memory Integrity Enforcement (MTE/EMTE); our A15 does not. That is now settled
(§2) — and it is **immaterial** to exploitability because the 112477 sinks are
PAC-hardened regardless of MTE.

## 1. Their headline = our bug, and we are deeper

Kimi's main report (`out/RESEARCH-IOSURFACE-UAF.md`) is **CVE-2026-112477**: an
`IOSurfaceRootUserClient` freed while a registry node (`node+0x58`) still points
at it; a later walk derefs `[owner+0xd8]` and, on their A19, panics with
**"Kernel tag check fault"** 4/4; 27.2 fixes it with a `[client+0xf1]` sticky
"detached" flag. Their root cause, offsets, and fix boundary match ours exactly.

We already hold this bug and went further:

* allocator/zone resolution — the client is `kalloc_type`, per-call-site
  descriptor `0x807a100`, size `0x148`; the node descriptor `0x8079d80`, size
  `0x60` (`results/iosurface_112477_allocator_resolution_2026-11-10.md`);
* the teardown-does-not-purge **invariant** and the deterministic panic
  (2026-11-07 18:57:35, `far=0x8` in `lck_mtx_lock` via a late AGXG14P→IOGPU walk)
  (`results/iosurface_notify_lifetime_verdict_2026-11-10.md` §2);
* the sink analysis: even with a **fully attacker-reclaimed** `0x148` client the
  delivery callback reaches only (a) `lck_mtx_lock([client+0xd8])` — a
  conditional 4-byte store of a **non-attacker** per-CPU token — and (b) a
  **PAC-hardened** `[client+0x108+idx*8]` read whose failure is `brk`, not control
  (§3). Kimi has not resolved the allocator, the purge-path, or the PAC sinks; it
  simply concludes (correctly) "not a chain."

## 2. MTE / MIE — settled: A19 only, A15 has none [O]

Apple Platform Security ("Operating system integrity", 2026-01-28) is explicit:
**"Memory Integrity Enforcement (MIE) ... available on A19 and M5 processors or
later," built on Enhanced Memory Tagging Extension (EMTE) in synchronous mode.**
A15-A18 (and M1/M2-M4) are **not** in that set. Corroboration on our side: the
24A446 kernelcache contains the `FEAT_MTE*` feature-name strings but **no
"tag check fault" panic-report path**, and no tag-check-fault panic appears
anywhere in our crash archives (only `Kernel data abort`).

**Consequence:** Kimi's *panic type* is A19-specific. On A15 the 112477 stale
deref is **not** a tag-check fault — it is an ordinary `Kernel data abort`
(observed: `far=0x8`, `[client+0xd8]==0`). This confirms our DoS verdict was
reached by the right mechanism, not a tag-fault artifact.

**Why the A15/A19 difference does not matter:** the absence of MTE only removes a
*fault*, not a *primitive*. The 112477 sinks are PAC-hardened (`autda`/`xpacd`
with the slot address as modifier, `brk #0xc472` on mismatch), so a silent UAF
still yields no read, leak, or controlled write. This is the same conclusion as
the prior §3 verdict, now with the MTE question closed.

## 3. Their "new" OOB write **is** our `0xa21475c` [O]

`out/KERNEL-OOB-WRITE.md` presents an app-reachable kernel OOB write,
**CVE-2026-112507**, at 27.0.1 `0xab6b660` (208 B). That is our
`ipc_port_request_alloc` site `0xfffffff00a21475c` (52 insns ≈ 208 B). Same
prologue, same body, same constants:

| Kimi 27.0.1 `0xab6b660` | ours 24A446 `0xfffffff00a21475c` |
|---|---|
| `ldrb w8,[x0,#1]; tst w8,#7` | `ldrb w8,[x0,#1]; tst w8,#7` |
| `ldr x16,[x17,#0x68]!` | `ldr x16,[x17,#0x68]!` |
| `movk x17,#0xb9dc,lsl#48; autda x16,x17` | `movk x17,#0xb9dc,lsl#48; autda x16,x17` |
| `lsl x11,x8,#4; add x12,x11,#0x10` | `lsl x11,x8,#4; add x11,x11,#0x10` |
| `add x13,x9,x8,lsl#4` (slot[count]) | `add x12,x9,x8,lsl#4` (slot[count]) |
| `cmp x12,x10; csel x10,xzr,x13,hi` | `cmp x11,x10; csel x10,xzr,x12,hi` |
| `ldr w11,[x10,#8]; str w11,[x9,#8]; str w1,[x10,#8]; orr x9,x3,x2; str x9,[x13]` | `ldr w11,[x10,#8]; str w11,[x9,#8]; str w1,[x10,#8]; orr x9,x3,x2; str x9,[x12]` |

They located **one** site; our `ipc_port_request_table_scan.py` fingerprints the
whole family — **10** functions (score 5-8) across
`0xa21475c / 0xa21482c / 0xa215050 / 0xa21493c / 0xa214eac / 0xa214fe4 /
0xa215e24 / 0xa218f00 / 0xa22323c / 0xa227478`. And **G2 is already CLOSED**
(`docs/GREY_AREAS.md`): host lock-discipline shows every `ie_request` producer
converges under the space lock; the device oracle survived 120 fresh grow windows
(§324/§332); the index must arrive from a *prior* corruption this build does not
supply. Kimi likewise reached "reachability undetermined." **No new site, no new
producer.**

## 4. Their flagged "unaudited" surfaces are already closed here

`out/S2-NOW.md` §4.5 marks M2Scaler reclaim/refcount as unaudited, and P4 marks
AppleCLCD2/IOMobileFrameBuffer as unaudited. Locally both have verdicts:
`results/scalertear_recheck_2026-11-09.md` / `scaler_teardown_delta_*` (M2Scaler)
and `results/clcd_imf_setup_2026-11-08.md`,
`results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md`,
`results/dcp_guard_uaf_exploitability_recheck_2026-11-09.md`,
`results/imf_sel15_closed_2026-11-05.md` (CLCD2/DCP/IMF). Their AppleH16ANE /
AGXAcceleratorG18P findings are **A19-specific** (H16 ANE, G18P GPU) and do not
map to our A15 (H14-family ANE, G14P GPU; our AGXG14P off-by-one closed latent,
§328/§330/§331).

## 5. Verdict

```
external repo Kimi-2011/ios27-iosurface-uaf
  what it adds   : nothing to the kern-rw fork
  overlap        : 112477 (ours; DoS, closed) + 112507 (ours; G2 CLOSED;
                   its OOB-write fn == our 0xa21475c)
  only new datum : A19 has MIE/EMTE, A15 does not [O] — immaterial
                   (112477 sinks are PAC-hardened regardless)
  convergence    : both repos independently conclude no usable app-reachable
                   kernel memory-corruption primitive on 27.0.1/24A446
```

The live kernel window is **27.0.1 → 27.2 only** (27.0 = 27.0.1 kernel; 27.0.1 has
zero published CVEs) — the same window both teams mine, and both come back empty.

## 6. Files

* Cloned repo: `/path/to/sptm-resources/ios27-iosurface-uaf/`
  (`out/RESEARCH-IOSURFACE-UAF.md`, `out/CHAIN-DESIGN.md`,
  `out/KERNEL-OOB-WRITE.md`, `out/S2-NOW.md`, `out/INTEL.md`,
  `out/DEVICE-SURFACE.md`, `harness/israce/main-repro.m`).
* Local: `results/iosurface_notify_lifetime_verdict_2026-11-10.md`,
  `results/iosurface_112477_allocator_resolution_2026-11-10.md`,
  `results/g2_ipc_grow_table_lock_verdict_2026-11-15.md`,
  `lab/kc/ipc_port_request_table_scan.py`, `lab/kc/dis_va.py`.

## 7. Where this leaves the fork — concrete next-move options

Because the in-window surface is exhausted (G1/G2 CLOSED) and this repo adds no
target, the only direction with prospect is a **bug outside the 27.0.1→27.2 diff**
(the class Calif.io used for their 27.0.1 device). Named, bounded first steps, in
order of preferability:

1. **Post-window audit of app-reachable entries** — the four no-entitlement
   callable user clients on our A15 (`svcscan`: `AppleCLCD2`, `AppleJPEGDriver`,
   `AppleKeyStore`, `AppleM2ScalerCSCDriver`) plus the Mach-trap/syscall surface.
   M2Scaler has **no `IOExternalMethodDispatch` table** (verified here:
   `method_table.py` → `tables found: 0`); it is `switch`-dispatched, and its
   sel-11 (no-input success) entry is not yet decoded locally.
2. **112507 producer, non-race hypothesis** — G2's residual: test whether a
   single-shot Mach-trap (`mach_port_request_notification` /
   `mach_port_set_protected_send_port`) can originate an out-of-range
   `ie_request` index, rather than the closed `ipc_entry_grow_table` race.
3. **112477 sink re-model** — challenge the PAC-hardened-sink conclusion against
   the `lck_mtx_lock([client+0xd8])` slow path in the MTE-absent case. Low
   prospect per `iosurface_notify_lifetime_verdict_2026-11-10.md` §3.

No path here is guaranteed; each is a campaign, not a switch.
