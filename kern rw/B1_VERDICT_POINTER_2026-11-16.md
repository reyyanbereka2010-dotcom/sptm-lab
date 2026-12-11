# B1 closed — pointer note

<!--
[INPUT]: depends on the HID descriptor-container call-chain analysis and its
        entitlement and hardware-gate evidence.
[OUTPUT]: provides the closed classification for the B1 descriptor-container
          pointer lead and its uid-501 reachability boundary.
[POS]: historical closed-lead note within the kern rw evidence module; it
       preserves the pointer-provenance verdict used by later audits.
-->

**Verdict doc:** `results/b1_hid_descriptor_container_verdict_2026-11-16.md`

One-line result: the `"hid "` descriptor containers are built by the single
chain parse fn `0x99ff210` (device vtable slot #84, +0x2b0) → container
-builder `0x99ffe3c` → DEC-with-parse factory `0x9a475a0` → DEC init
`0x9a6db08` → EC wrapper `0x9a59bcc` → `_HIDOpenReportDescriptor`
`0x9a16f10`; construction is driven **at device-attach time** for the 12
device classes that bind slot84 to the parse fn (live dispatchers:
`IOAccessoryManager` ×6 + `IOMikeyBusFamily` ×1), and behind entitlement
gates everywhere a client could influence the input — device-access gate
`0x99f8d40` = `IOHIDLibUserClient` slot +0x2b0 on every client open
(entitlement allowlist + `ProtectedAccess`), user-device gate `0x9a43c20` =
`IOHIDResourceDeviceUserClient` slot +0x558 (`com.apple.developer.hid.virtual
.device` or the manager property). **Not reachable from uid 501 without an
entitlement or physical accessory hardware; latent, read-only; no KRW.**

Also in the verdict: erratum against
`iohid_caps_siblings_272_repinned_2026-11-16.md` — its `0x9a96b00` is a
B-side VA, and its "no pointer/vtable reference found anywhere" negative is
refuted by the wrapper/funnel vcells (`0x801b110`/`0x8022d98` A,
`0x8028778`/`0x8030400` B).

Evidence scripts + outputs (scratch, gitignored): `lab/tmp_work/b1_close_a
.py` … `b1_close_b4.py` and `.out` files.

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE` · uid 501
