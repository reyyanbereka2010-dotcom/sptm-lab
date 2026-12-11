<!--
[INPUT]: lab/kc/kernel-24A446.decompressed (sha256 786677a1…409e71, pinned),
        on-device reachability per sub_aks_deep_2026-11-28.md; scratch tools
        ~/.hermes/cache/scratch/lt/{fn.py,dis_range.py,lt_map.py}; kernel
        bl-caller census /path/to/sptm-resources/lab/kc/bl_callers_24A446.json.
[OUTPUT]: close-vs-externalMethod lifetime path with exact instructions; the
          per-selector serialization domain (client command gate) and the
          cross-connection residual surfaces; lookup-vs-remove status.
[POS]: first object-LIFETIME pass over the AKS user client; complements the
       parser-shaped audits. All VAs unslid. Static only.
-->

# AppleKeyStore user-client lifetime / locking map — 24A446 (iPhone14,6)

Static only; no device operations. Kernel `com.apple.driver.AppleSEPKeyStore` kext + kernel text disassembly via `lab/kc/dis_va.py` and scratch scripts. `tcbsl` token: not present in the kernelcache or repo (grep: 0 hits) → that sub-question is INCONCLUSIVE (see §5).

## 1. Method-issuing path (kernel) — reference is held for the duration

`_Xio_connect_method` (MIG, `0xfffffff00a3721c8`):
- `0xa3722d4 ldr x0,[x0,#8]` → connection port; `0xa3722e0 bl 0xa36f044` = port→object lookup **that retains**; result kept in x19; dispatch via `0xa372350 bl 0xa9ce87c`; after the call returns, x19 is released: `0xa372358 cbz x19; 0xa37236c ldr x9,[x16,#0x28]!; 0xa372378 blraa x9,x16` (vtable slot +0x28).

Lookup helper `0xfffffff00a36f044` (shared by method + close):
- `0xa36f07c cmp w8,#0x27` port-type check; `0xa36f088 ldr x16,[x17,#0x50]!` authenticated kobject load;
- **retain #1**: `0xa36f0ac ldr x8,[x16,#0x20]!; 0xa36f0b8 blraa x8,x16` (vtable +0x20; shim `0xa8b7f6c` forwards with x1=0 to `[vt+0x48](obj,0)` = tag-retain shape);
- **retain #2** on `[kobj+0x20]`: `0xa36f0d8 ldr x16,[x8,#0x20]!; 0xa36f110 blraa x8,x16`;
- release of the intermediate: `0xa36f148 ldr x8,[x16,#0x28]!; 0xa36f154 blraa` (shim `0xa8b7f3c` forwards to `[vt+0x50](obj,0)` = tag-release shape); returns the retained inner object.
- Same shape in the trap entry `iokit_user_client_trap 0xfffffff00a9d02e8` (`bl 0xa36f2ac` at `0xa9d03a8`, IOUserClient metaclass check at `0xa9ce910` vs `IOUserClient::gMetaClass` `0xfffffff00adc0160`).

Dispatch wrapper `0xfffffff00a9ce774` (called from `0xa9ce87c` @ `0xa9ceae8`; slot byte 0x540 call for the class externalMethod):
- state byte `client+0x9b` selects locking; `0xa9ce7bc bl 0xa24bed8` (mode 1 = shared count) or `0xa9ce7d8 bl 0xa24b758` (mode 2 = exclusive, sets `0x80000`) on the **rw-lock at `client+0xb0`**;
- **in-flight counter**: `0xa9ce7e8 ldadd w20,w8,[x8]` (+0x9c);
- call externalMethod: `0xa9ce824 blraa` via `[vt+0x540]` = `AppleKeyStoreUserClient::externalMethod` `0xfffffff00917619c` (vtable slot 168 = byte 0x540, verified by vtable dump);
- exit `0xa9ce864 bl 0xa9c56f4`.

Completion `0xfffffff00a9c56f4`: `0xa9c5718 ldadd w9(-1),w8,[x0+0x9c]`; if it was 1 (now 0) and `[vt+0x298]` predicate true → waiter wakeup (global `0xadff558`, `0xa9c57a4 bl 0xa937204`); finally unlock `client+0xb0` via `0xa9c5804 b 0xa24ca88`.

Close path `_Xio_service_close` (`0xfffffff00a3761dc`):
- `0xa376208 ldr x0,[x0,#8]` (port); `0xa37620c bl 0xa36f044` (same **retain**); `0xa376214 bl 0xa9cd254` (close worker); after return release: `0xa376230 ldr x8,[x16,#0x28]!; 0xa37623c blraa`.
- Close worker `0xfffffff00a9cd254`: metaclass walk vs `0xfffffff00adbd0d88` (match → return success; class symbol unresolved) then vs `IOUserClient::gMetaClass` `0xfffffff00adc0160` (`0xa9cd2a0-0xa9cd2e4`); **close-once CAS** `0xa9cd2fc casalb w8,w10,[x19+0x99]` (loser → `0xa9cd3a4` logs string `0xfffffff0070b510f` = `"ignored is_io_service_close(0x%qx,%s)\n"`, verified); **exclusive lock** `0xa9cd308 bl 0xa24b758` on `client+0xb0`; counter++ `0xa9cd314 ldadd w9,w8,[x8]`; call `[vt+0x560]` = `AppleKeyStoreUserClient::clientClose` `0xfffffff00916bbc4` at `0xa9cd334`; completion `0xa9cd340 bl 0xa9c56f4` (mode 2 → unlock).

**Answer to (1)**: yes — the method path holds a +1 reference for the duration (retain `0xa36f0b8`; release `0xa372378`), and method-vs-close on the same client is additionally serialized by the shared rw-lock at `client+0xb0` (shared in dispatch `0xa9ce7d8`, exclusive in close `0xa9cd308`) plus the +0x9c in-flight counter. `AppleKeyStoreUserClient::free` (`0x916b23c`) releases the command gate (`[this+0x110]` via vt+0x28 at `0x916b25c-0x916b274`, clears it `0x916b278`) only when refcount hits 0, which a live method precludes. The instruction that would be missing if a UAF were possible: the retain `blraa` at `0xa36f0b8` (with its releases `0xa372378`/`0xa37623c`), and/or the `client+0xb0` lock acquire (`0xa9ce7d8` or `0xa9cd308`) with the `+0x9c` ldadd pair. All present. Also note the dispatcher's own liveness check: `0x916c7e0 bl 0x919cc6c` → `0xa94d848` reads `[client vt+0x298] & 1`; nonzero → reject (blocks dispatch on an inactive client).

**VERDICT for (1): NO-LIFETIME-TARGET** (close-during-externalMethod cannot fire; strongly refcounted + rw-locked).

## 2. Serialization domain — one gate per client; all selectors inside it

- `externalMethod 0x917619c`: `0x9176244 ldr x0,[x22,#0x110]` (gate); `0x9176258 ldr x9,[x16,#0xe8]!` → `runAction` (IOCommandGate vtable `0x7c314c0`, slot byte 0xe8 = `0xa97efe0`); action = pacia(`0x916c70c`), args (selector, args); `0x9176248-0x9176290`.
- `handleUserClientCommandGated 0x916c70c` → `0x916c750 bl 0x916c778` (dispatcher). bl-caller census (`bl_callers_24A446.json`): dispatcher's ONLY bl-caller is `0x916c750`; `0x916c70c` has 0 bl-callers (registered via pacia pointer); `0x917619c` 0 bl-callers (vtable slot 0x540). ⇒ every selector of a client is executed under that client's one command gate.
- Consequence: selector-vs-selector on ONE connection cannot interleave — the racer's 603k shared-connection result is clean **by construction** (gate serialization), not evidence of state safety.

Dispatcher `0x916c778` per-call provider traffic (all outside any audit so far):
- requires `[client+0xd8] != 0` (`0x916c7c0-4`); `0x916c7f0`/`0x916c7f8 ldr x16,[x0] … [vt+0x2d0]` → `0x916c81c blraa` calls `[client+0xd8]`'s `vt+0x2d0` with (provider, client) for every selector except sel 0;
- `0x916c82c bl 0x916331c(provider)`; `0x916c834 bl 0x916c5fc(client)` (check_lock_assert_deadline);
- sel 0 handler `0x916c978`: calls `[provider vt+0x2c0]` (provider, client, 0, 0) at `0x916c9b4`.
- `client+0xd8` = AppleKeyStore provider object, resolved+stored in the start override `0x916adcc`: `0x916adf8 bl 0x919c9bc(provider_service, &AppleKeyStore::gMetaClass @0xaf04ea0); 0x916adfc str x0,[x19,#0xd8]`; then calls super slot 0x2b0 (`0x916ae24`, base `0xa93e714`).
- `AppleKeyStoreUserClient::userClientClose 0x916bc08` (the detach path): `[provider vt+0x2d0](provider, client)` `0x916bc54`; on nonzero `[provider vt+0x2c8](provider, client, 0)` `0x916bc88`. Its ONLY caller is `0x916eb64` = tail of **selector 1** handler `0x916eae8` (app-reachable: sel 1 returned success on device).
- Residual interleaves (aimed shapes): with ≥2 connections, the per-connection gates no longer cover the shared provider: conn B selector → `[provider vt+0x2d0]` (`0x916c81c`) / sel-0 `[vt+0x2c0]` (`0x916c9b4`) vs conn A close/teardown → `[provider vt+0x2d0]/[vt+0x2c8]` via `0x916bc54/0x916bc88` (reachable from sel 1, and from any code path that runs userClientClose). The provider slot bodies (`0xa93e550/0xa93e324/0xa93e27c`, kernel addresses) were **not** audited — UNVERIFIED whether provider-side locking covers this.
- Async/out-of-gate paths seen but NOT audited: notification blocks `set_backup_notify_port` `0x9163eb8`, `set_systembag_notify_port` `0x9163efc`, `clear_notification_ports_for_client` `0x9163f58`, tickle blocks `0x9163cbc/0x9163e8c`, timer `global_assertion_timer_fired 0x9161888`. UNVERIFIED.
- IOMobileFramebuffer: not reached in this pass (budget) — not assessed.

## 3. lookup-by-id vs remove (IOSurface `0x9c65b28`-style) — for the AKS client

- `client+0xd8` is NOT an id-table; it is the provider object pointer (above). No `find object by id in client+0xd8`-pattern found in the AKS user client this pass.
- Nearest AKS analogues, both with unresolved remove-side:
  - key-record lookup helper `0x918f5d0` (16-byte key compare `0x919d13c` vs `record+8`; used by sels 110/111/112 per `sub_aks_sep_builders_2026-11-29.md`); sel 112 is app-reachable (`0x918f990` builder, lookup at `0x918fa40`). The insert/remove counterpart was NOT located — UNVERIFIED; known writers are behind `f0.4` (sels 110/111 not app-reachable).
  - keybag-handle registry (`AppleKeyStore::load_keybag`, `get_slot_count`, `backup_bag_uuid_for_handle`; remove: `_code_ipc_invalidate_keybag 0x91846a8`, `keybag_persona_delete 0x9197980`) — handlers gated by `f0.4` (keystore.device) ⇒ not app-reachable.
- Status: **no app-reachable lookup-vs-remove pair confirmed; INCONCLUSIVE** (list above is the verified candidate set for any future pass).

## 4. Verified vs unverified

Verified (instruction-level, this pass): §1 retains/releases/locks/counters/close-once CAS; gate routing (§2); sel1→userClientClose tail `0x916eb64`; provider pointer origin `0x916adfc`; double-close log string; bl-caller censuses.

Unverified: port-death-only path (last send right, no io_service_close) — not traced; provider slot bodies `0xa93e550/0xa93e324/0xa93e27c`; class at `0xfffffff00adbd0d88`; async notify/timer paths; IOMobileFramebuffer; `tcbsl` (token absent).

## 5. Aimed shapes for the racer (what blind hammering could have missed)

1. **Cross-connection teardown**: open ≥2 connections; hammer selectors on B..N while tearing down A (IOServiceClose) and/or running sel 1 on A. The single-shared-connection selector-vs-selector runs are gate-serialized by construction — cross-connection is the uncovered domain. Sharpest window: selector on B inside dispatcher after `0x916c81c` (provider call) until handler return.
2. **sel 1 vs selector on same client**: sel 1 tail-calls `userClientClose` (`0x916eb64`→`0x916bc08`) which calls provider `vt+0x2d0`+`vt+0x2c8` — these bypass the client's rw-lock used by kernel close; whether they're covered by the gate or provider locking is unverified.
3. **Notification-port selector vs close** (if app-reachable; reachability not verified): `set_backup_notify_port`/`clear_notification_ports_for_client` blocks run on workloop threads, outside both gates.

Command log: `dis_va.py` on `0xa3721c8/0xa3761dc/0xa9ce87c/0xa9ce774/0xa9cd254/0xa9c56f4/0xa24b758/0xa24bed8/0xa9d02e8/0xa93d15c/0x916b23c/0x916bb34/0x916bbc4/0x916bc08/0x917619c/0x916c70c/0x916c778/0x916c978/0x916eae8/0x916adcc/0x916eb30`; `vtable_dump.py` (AKS user client vs IOUserClient2022; AppleKeyStore; IOCommandGate); `resolve_stub.py` (0x919cc6c→0xa94d848; auth_got walks); scratch `lt/{fn.py,dis_range.py}`; `bl_callers_24A446.json` queries.

VERDICT: NO-LIFETIME-TARGET (close-during-externalMethod proven serialized by retained ref `0xa36f0b8`/release `0xa372378` + per-client rw-lock `0xa9ce7d8`/`0xa9cd308` + in-flight counter `0xa9ce7e8`/`0xa9cd314` + close-once CAS `0xa9cd2fc`). Residual aimed shapes (unverified): cross-connection provider calls — sel1 `0x916eb64`→`0x916bc54`/`0x916bc88` vs dispatcher `0x916c81c`; notify-port block paths. Report: /path/to/sptm-lab/results/sub_lifetime_map_2026-11-29.md
