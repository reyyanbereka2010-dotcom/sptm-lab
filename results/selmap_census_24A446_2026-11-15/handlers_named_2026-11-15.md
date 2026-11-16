# Named selector-map handlers — legibility prep for the device sweep (2026-11-15)

Host-only. No device interaction. Companion to
`results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json` (the 14 census
maps) and `results/device_test_plan_2026-11-15.md`.

Objective part 2 (prep). The 8 gap services the census found are
**selector-map** services (`getTargetAndTrapForIndex` / `getTargetAndMethodForIndex`)
that no exact-shape sweep can reach — they have to be probed (see the device
plan §3 correction). Before probing, it helps to know *what each selector asks
the kernel to do*. The 24A446 symbol resource
(`kernel-24A446.decompressed.symbols.plus.json`) supplies that: it is **exact
for kext addresses** (30,251 names) even though its core-kernel names are from a
different build.

`lab/kc/selmap_census.py --symbols <syms.json>` now annotates every map handler
with its **demangled** C++ name (new additive `handler_names` field in the census
JSON). Coverage: **48/142 handlers named.**

## What is now legible

### Fully named (every selector)

* **`AppleM2ScalerCSCDriver`** — 12/12. `IOSurfaceAcceleratorClient`:
  `user_transform_surface`, `user_capture_surface`, `user_set_filter`,
  `user_kernel_tests`, `user_get_histogram`, `user_get_estimation`,
  `user_set_client_property`, `user_get_capabilities`, `user_abort_copies`,
  `user_abort_captures`, `user_get_iosurfaceaccelerator_id`, `user_get_iosaDiag`.
  (This is the map the earlier `G11` pass worked from; the names confirm the
  entry decode.)
* **`AppleMultitouchDriver`** — 12/12. `AppleMultitouchDeviceUserClient`:
  `injectFrame`, `postKeyboardEvent`, `postRelativeMouseEvent`,
  `postScrollWheelEvent`, `postMomentumScrollWheelEvent`, `setMapClicks`,
  `getReport`/`setReport`, `issueDriverRequest`, `setSendsFrames`, …
* **`AppleActuatorDriver`** — 10/10. `AppleActuatorDeviceUserClient`:
  `setWaveform`, `changeHostClickControl`, `setHostClickControlRequested`,
  `issueDriverRequest`, `getReport`/`setReport`, `recacheProperties`,
  `reservedMethod`.

### Partly named

* **`IOGPUFamily`** (trap maps) — 7/14 and 3/14. `IOGPUDeviceUserClient`:
  `t_submit_command_buffer`, `t_group_add_resources`,
  `t_group_remove_resources`, `t_group_update_resources`,
  `t_queue_set_resource_groups`, `t_set_resource_purgeable`,
  `t_check_background_app_role`. (Map 2 entries 4–7 all alias `0x996fdc0`.)
* **`FairPlayIOKit`** — 2/21. Only `ucRunVersioned` and `ucSendFPMessage`;
  the rest are stripped locals (`0x9527f80…` consecutive 0x34 stubs).
* **`IOSurface`** (trap maps) — 1/13. Only `t_remove_corevideo_bridged_values`;
  indices 0–7 are 8-byte-spaced stubs (`0x9c60b44, b4c, b54 …`) — a jump/thunk
  table, not method entries (another reason this family is not exact-shape
  sweepable).

### Still opaque (0 named) — stripped kexts

`AppleSMC` (3), `IOAudio2Family` (16 + 2), `IOStreamFamily` (8 + 2),
`DiskImages` (2). Their natives are not in the transfer; the only handle on them
is the census handler VAs themselves.

## Why this matters

For the three fully-named gap services, the device probe is now targeted: a
`user_kernel_tests` / `injectFrame` / `setWaveform` selector is a *writer* worth
a size ladder, while `reservedMethod` / `recacheProperties` are not. For the
opaque ones, the probe still proceeds blind — but that is now an explicit,
named limit rather than an unknown.

Reproduce:

```bash
python3 lab/kc/selmap_census.py lab/kc/kernel-24A446.decompressed --dispatchers \
  --symbols /path/to/sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.plus.json \
  --json results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json
```

No primitive; standing gate unchanged (`target proof: CLOSED`, kread `NONE`,
kwrite `NONE`, uid 501). Device run still blocked (both A15 units `unavailable`).
