<!--
[INPUT]: depends on results/paths_to_root_24A446_2026-11-04.md (uid-501
         task_for_pid negative), root16e/findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md
         (AMFI surface and reachability), the 2026-12-09 device journal
         (posix_spawn EPERM), and the 16e CoreDevice capability list.
[OUTPUT]: records which gates stand between uid 501 and a task port for
          SpringBoard on 24A446, which of those gates are measured, and the
          exact experiments that would settle the unmeasured ones; includes the
          2026-12-17 AiPhone recheck of task_for_pid(15825) and the target
          SpringBoard entitlement/Mach-service probe.
[POS]: planning and negative-evidence note for the injection question. It
       does not claim a primitive and does not replace the root-path ledger.
-->

# SpringBoard injection from uid 501 — gate map (2026-12-09)

Target: iPhone 16e / `iPhone17,5` / t8140 / iOS 27.0.1 / `24A446`, app
`com.sptm-lab.SPBYHelper2` (product `VTDraw`), uid 501, developer-mode install,
no entitlements beyond the development profile.

Question: is there a way to get code running inside `SpringBoard` (pid 37) from
this app, and if not, which single gate is missing.

## 1. What injection actually requires

Every path to running code in another process on iOS reduces to one of three
starting points:

1. **A task port for SpringBoard.** `task_for_pid(37)` or an inherited send
   right. With a task port, `thread_create_running` plus a remote `dlopen`, or
   a direct `mach_vm_write` of a payload, is ordinary work.
2. **A code-signing/entitlement bypass.** If a binary carrying
   `task_for_pid-allow` or `com.apple.private.cs.debugger` can be installed and
   executed, gate 1 falls by design.
3. **A kernel write.** Patch the `task_for_pid` policy, the caller's
   credentials, or SpringBoard's port table directly.

Nothing else reaches SpringBoard. Mach services, URL schemes, app extensions,
widgets and broadcast extensions all run in their own process and return data;
none of them load code into SpringBoard.

## 2. Gate status

| Gate | State | Evidence |
|---|---|---|
| `task_for_pid` from uid 501 | **denied** | `[O]` `results/paths_to_root_24A446_2026-11-04.md`: "`tryroot` / `setuid(0)` / `task_for_pid` / host priv ports fail from uid 501" (iPhone14,6, 24A446) |
| `posix_spawn` of any helper | **denied (EPERM)** | `[O]` 2026-12-09 16:25 journal, 16e: `shell spawn failed (spawn("posix_spawn failed: 1"))`, repeated for every exec request |
| `setuid(0)` / `seteuid(0)` | **denied** | `[O]` same `tryroot` receipt |
| Kernel read/write backend | **none** | `[O]` `krwprep`: `kread backend: NONE`, `kwrite backend: NONE` |
| AMFI user client (entitlement loading) | **denied to uid 501** | `[O]` `root16e/findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md` §4.1: `open=0xe00002e2` for t0..t7 |
| `amfid` Mach service | reachable, rejects crafted blobs | `[O]` same doc §4.2: every mutation returns `code signature invalid (errno=85)`; amfid pid unchanged |
| Developer debugger channel | **not established** | `[O]` 2026-12-09: `lldb device process attach -p <pid>` returns no target, `detach` → "Process must be launched"; `device select` fails with CoreDevice error 4016 while the phone reboots |
| CoreDevice spawn capability | present, uid untested | `[O]` capability list: `com.apple.coredevice.feature.spawnexecutable`, `...processcontrol`, and `devicectl device process launch` accepts `-u <user>` |

The 16e re-measurement of the first row (a `tryroot 37` against the current
build) did not run: the device panicked twice at 16:31 and 16:34 (CLCD2
`map_memory_dart`, already documented in
`results/apclcd2_sel27_map_memory_dart_panic_verdict_2026-11-17.md`) and was
unreachable afterwards.

## 3. Why the obvious routes do not open

- **Debugger attach is not an exemption.** The Xcode/CoreDevice path starts
  `debugserver` on the device and asks the kernel for the target's task port.
  The kernel applies the same policy there as anywhere else; Xcode's attach
  list is filtered to processes carrying `get-task-allow`. SpringBoard is a
  platform binary and carries neither that flag nor a debugger entitlement
  `[I]` — to be confirmed by the measurement in §5.1.
- **Root would not be enough by itself.** On iOS the `task_for_pid` policy is
  not a plain uid comparison; it consults the caller's signing state and the
  target's debuggability `[I]`. This is the one policy detail worth reading out
  of the 24A446 binary rather than assuming (see §5.2).
- **App extensions do not help.** An extension, widget or broadcast upload
  extension is a separate process launched by the system with its own
  sandbox; it cannot call into SpringBoard's address space.
- **The developer-mode install is not a signing bypass.** A development
  profile grants `get-task-allow` for *this* app. It does not grant
  `task_for_pid-allow`, `platform-application`, or
  `com.apple.private.cs.debugger`, and AMFI rejects restricted entitlements
  that the profile does not carry.

## 4. The only two live routes on this device

### 4.1 A signing/entitlement bypass in 24A446

This is the classical route and the shortest one: install a binary that AMFI
accepts with `task_for_pid-allow`, launch it, take pid 37.

What the lab already knows:

- The 27.0.1 AMFI gained a whole cert-manager / detached-certificate /
  restricted-entitlement subsystem relative to 26.4.1 `[O]` (string diff in
  the CoreTrust finding, §1.4).
- The three "missing bound" candidates in that finding are defects of
  **26.4.1**, not of 27.0.1. On the 16e they are fixed.
- **Done, and negative:** the delta in the useful direction — functions where
  **27.2 added a check that 24A446 lacks** — was run for the two signing kexts
  (see §4.1.1). Neither gained an unsigned bound.

### 4.1.1 Signing-kext guard diff, 24A446 → 24B156 `[O]` (CORRECTED)

**CORRECTION (2026-12-11).** The first version of this section used
`lab/kc/kernel-24A446.decompressed` as A. That file is the iPhone14,6 / t8110
(A15, 256-kext) image, so the A side was a cross-device image against the flat
t8140 B. Measured (`va_disasm.py`): the old A-side VAs `0xfffffff008ed945c` and
`0xfffffff0094f0ae8` land in `AppleMobileFileIntegrity` / `CoreTrust` on t8110
but in `AppleHIDTransportSPI` / `AppleSARService` on t8140 — the wrong device.
The pair is corrected below to the device's own flat t8140 pair; the counts,
B-side VAs and the read are unchanged. `kext_delta_scan.py` now refuses a
cross-device A/B and accepts `--expect t8140`. The same pair (both kexts) is
already tabulated in `results/16e_guard_diff_24A446_to_24B156.json` with
identical values.

Tool: `lab/kc/kext_delta_scan.py` (address-folded mnemonic diff, guard signal =
newly added `cmp` + unsigned branch), A =
`lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`, B =
`lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5` (both flat
t8140 / iPhone17,5), `--expect t8140`.

| Kext | functions A→B | changed candidates | added unsigned bounds |
|---|---|---|---|
| `com.apple.driver.AppleMobileFileIntegrity` | 917 → 917 | 1 | **0** |
| `com.apple.kext.CoreTrust` | 139 → 139 | 1 | **0** |

The single AMFI candidate is `0xfffffff0091ff2bc` → `0xfffffff00923bcac`
(35 → 60 instructions, `ratio 0.379`). Its only added checks are three null
tests (`cbz w0`, `cbnz x9`, `cbnz x8`); no added compare-bound, no added store.
The single CoreTrust candidate is `0xfffffff009b71ba8` → `0xfffffff009bb160c`
(123 → 126 instructions, `ratio 0.835`) with one added `b.ne` and no bound.

Read (holds on the same-device pair): **27.2 did not harden either signing kext
with a bound.** If a signing defect exists on 24A446 it is either still present
in 27.2 (no fix to diff against) or it lives outside these two kexts — in
userland `amfid` / `libmis`, in the core kernel's `cs_*` / `task_for_pid`
policy, or in a consumer of the signature rather than the validator.

A hit in this scan would not be an entitlement bypass by itself; it would be a
validation defect that still has to be shaped into one. None was found.

### 4.2 The AppleUSBSerial out-of-bounds write

`au_research/appleusbserial_sel1_output_record_oobwrite_26A5421a/` documents a
kernel heap over-run of up to `0xbfff` bytes `[I]` from an unprivileged write to
the ACM control endpoint, still present on 26B131 `[O]` (static). It is the only
measured kernel memory-safety defect in the lab that writes.

Two blockers stand between it and a task port:

1. It needs a real CDC ACM device attached. No emulation path exists on macOS
   (answered previously); without hardware the bug cannot be triggered.
2. A heap over-run is not a write-what-where. Turning it into a controlled
   write, then into a `task_for_pid` bypass, is a full exploit chain.

So route 4.2 exists on paper and is blocked by hardware; route 4.1 exists in
principle and is blocked by an unfinished diff.

## 5. Exact next measurements

### 5.1 `task_for_pid(37)` on the 16e

The helper already has the probe. On a booted, unlocked device with the helper
listening:

```text
tryroot 37
```

Record the `task_for_pid(37) kr=...` line verbatim. Expected failure is
`kr=0x5` (`KERN_FAILURE`); any other value changes the whole picture.

### 5.2 The kernel policy, read not assumed

Locate `task_for_pid_posix_check` in `lab/kc/kernel-24A446.decompressed` and
read its branches: which entitlement strings it tests, whether it consults
`cs_get_task_allow(target)`, and whether uid 0 short-circuits it. The function
is not exported, but `com.apple.private.cs.debugger` and `task_for_pid-allow`
are both present as strings in the image `[O]`, so the entitlement test can be
anchored on their cross-references.

### 5.3 CoreDevice `-u` test

`devicectl device process launch` documents `-u <user>`. Whether CoreDevice
will spawn an app binary as `root` decides if a root process (and therefore a
root-context `task_for_pid`) is obtainable with developer tooling alone. Test
with a trivial signed probe bundle that prints `getuid()`, launched with
`-u 0 --console`. A refusal is the answer; a success is a finding that needs
its own write-up.

### 5.4 AMFI/CoreTrust 24A446 → 24B156 removed-check scan — done

Result in §4.1.1: zero added unsigned bounds in either signing kext. The
remaining version of this experiment is the **userland** half — dump `amfid`,
`libmis.dylib` and `CoreTrust.framework` from the 27.2.1 cryptex and diff the
signature-validation entry points against 24A446. That is where a 27.2 signing
fix would show if the kernel side did not change.

## 6. Verdict

**No injection path is available today.** Measured: `task_for_pid` denied from
uid 501 `[O]`, `posix_spawn` denied `[O]`, root denied `[O]`, no kernel read or
write backend `[O]`. Unmeasured: the CoreDevice `-u` spawn, the developer
debugger channel, and the 16e re-run of `task_for_pid(37)`.

The signing route lost its most obvious signal this session: 27.2.1 adds **no**
unsigned bound to AMFI or CoreTrust relative to 27.0.1 (`[O]`, §4.1.1). That
does not prove 24A446 is clean — the 27.0.1 AMFI cert-manager is a new
subsystem, and a defect in it that 27.2 did not fix would be invisible to a
delta. It does mean the cheap "the later build fixed it" lead is empty.

What remains, in order of cost:

1. **Userland signing diff** (`amfid`, `libmis`, `CoreTrust.framework`,
   24A446 vs 24B156). No device needed.
2. **`tryroot 37` and the `-u 0` spawn test** on the 16e, once it is unlocked
   and the helper is running. Minutes, and it settles every gate in §2.
3. **The AppleUSBSerial over-run.** Needs a CDC ACM device attached and a full
   exploit chain after that.

No offset, UUID, entitlement grant or runtime result is claimed here beyond
what the cited files and the 2026-12-09 journal record.

## 7. Addendum — 2026-12-17 recheck on the target AiPhone (unlocked)

`[O]` A bounded read-only probe was rerun on the authorized iPhone17,5 /
`24A446` device over direct USB (`iproxy` 2224 + SSH; SpringBoard pid `15825`,
helper `VTDraw` pid `15934`, uid `501`). `tryroot 15825` returned
`task_for_pid(15825) kr=0x5 port=0x0` (also `kr=0x5` for pids 0, 1 and the
helper), `setuid/seteuid/setreuid` failed with `rc=-1 errno=1`,
`/var/root` paths returned `errno=1`/`2`, and `host_get_special_port` returned
`kr=0x10000003 port=0x0`. `devicectl device info apps --include-default-apps`
listed SpringBoard (`com.apple.springboard`) but no `com.apple.CheckerBoard`
row.

`[I]` Even where CheckerBoard carries
`com.apple.private.exclaves.indicator_min_on_time` (observed in the 24B156
rootfs), launching it as itself is not control of its address space or a way
to supply trap arguments; its entitlements do not transfer to the helper.
No route to SpringBoard/CheckerBoard control was found without a task port,
signing/entitlement bypass, or kernel write. `devicectl ... -u 0` and a
debugger attach to SpringBoard remain unmeasured (the former would restart the
helper). Receipt: `results/springboard_control_gate_recheck_24A446_2026-12-17.txt`.

## 8. Addendum — 2026-12-17 target SpringBoard lookup and entitlement pull

`[O]` Looking specifically for SpringBoard on the target found the live
process (pid `15825`) and readable system-volume files, so its actual embedded
entitlements were pulled read-only over the direct-USB helper rather than
inferred from another build. The target `SpringBoard` executable
(`139,712` bytes, sha256 `85dfb1b3...d7ffaee`, CDHash `73c64934...f0669885`)
carries `com.apple.private.exclaves.indicator_min_on_time = true` and
`com.apple.private.exclaves.conclave-host = true`, with
`application-identifier = com.apple.springboard`; it lacks
`com.apple.private.exclaves.kernel-domain` and `get-task-allow`. Its Info.plist
reports `CFBundleIdentifier = com.apple.springboard`, SDK `27.0` / `24A443`,
and URL scheme `account`.

`[O]` A read-only `svclookup` over every MachService declared in
`com.apple.SpringBoard.plist` resolved 12 of 39 names from the uid-501 helper's
sandbox (`PurpleSystemAppPort`, `com.apple.SBUserNotification`,
`com.apple.UIKit.statusbarserver`, `com.apple.frontboard.systemappservices`,
`com.apple.hangtracermonitor`,
`com.apple.notificationcenter.widgetcontrollerconnection`,
`com.apple.pegasus`, `com.apple.springboard.backgroundappservices`,
`com.apple.springboard.blockableservices`, `com.apple.springboard.services`,
`com.apple.usernotifications.remotenotificationservice`,
`com.apple.usernotifications.usernotificationservice`). Launchd resolution only
shows a reachable normal XPC name, not message acceptance, entitlement
satisfaction, or code execution; no XPC message was sent.

`[I]` On 24A446 the selector-0x20 guard checks cached bit `0x1b` and
`com.apple.private.exclaves.indicator_min_on_time`, while selector `0x21` falls
into the generic type-4 check at `0xabaa39c` requiring cached bit `0x19` or
`com.apple.private.exclaves.kernel-domain` when config bit 2 is set. A/B
dispatch tables accept only selectors `0x01..0x20`; selector `0x21` returns
`KERN_INVALID_ARGUMENT (4)` after that gate without dispatching a handler. The
27.3 `24C5058a` build adds a 33rd selector-`0x21` entry with a handler at
`0xac42744` (input length `0x18`) and routes it through the
`indicator_min_on_time` check. The shared-cache
`_exclaves_indicator_min_on_time` wrapper in A/B uses selector `0x12`, already
gated by that entitlement. Target SpringBoard therefore has the intended
indicator entitlement but lacks `kernel-domain`; selector-`0x21` is not an
implemented handler on A/B, and its own runtime selector-`0x12` result is not
observable from uid 501. Either way, the entitlement stays inside Apple's code
signature, the helper still has no task port (`task_for_pid(15825) kr=0x5`),
and no argument-injection path exists.
Receipt: `results/springboard_target_24A446_probe_2026-12-17.txt`.
