# MCM class-7 escape: app Data + app group + SystemGroup (incl. MobileGestalt cache) — 23E254

/**
 * [INPUT]: consumes the `sbmcm wq` built-in of JBApp/SandboxProbes.swift
 *          (class-7 empty-partDomain symlink + sandbox_extension_consume),
 *          driven over lab/spby_remote.py to the 16e.
 * [OUTPUT]: the device-confirmed reach map of the class-7 symlink+consume
 *           primitive on iPhone17,5 / t8140 / 23E254, with exact probe lines.
 * [POS]: the sandbox-escape lane receipt. It SUPERSEDES the SystemGroup
 *        "blocked / token refused" verdict in
 *        root16e/findings/tweak_app_sandbox_escape_2026-12-03.md.
 */

Target (fixed): **iPhone 16e / `iPhone17,5` / `t8140` / arm64e /
iOS 26.4.1 / build 23E254**. Channel: SPBY Helper built-in shell over
`iproxy 2224` (`python3 lab/spby_remote.py --host 127.0.0.1 run "<cmd>"`),
uid 501, app container. Non-destructive.

Evidence classes: **[O]** observed on this device/build; **[I]** inferred.

Primitive (unchanged): replace `<our app group>/Library/Caches` with a symlink
to the victim path, then issue an MCM `container_query` — **class 7**,
identifier = **our own** group id, part 3 (`Library/Caches`), flags
`0x8100000000`, **no** `container_query_operation_set_part_domain` call — and
`container_copy_sandbox_token` -> `sandbox_extension_consume` returns a live
handle. The daemon mints for the symlink-**resolved** path.

---

## 1. Reach map [O] on 23E254

| Target class | Control `open` (no token) | Token | I/O under target |
|---|---|---|---|
| Another app **Data** container | DENIED `errno=1` | issued (`handle=2`) | `opendir` 6 entries; **write+readback** 25 B [O] |
| Another **app group** | DENIED `errno=1` | issued (`handle=5`) | `opendir` 2 entries; **write+readback** 25 B [O] |
| **SystemGroup** `systemgroup.com.apple.mobilegestaltcache` | DENIED `errno=1` | **issued (`handle=4`)** | **READ plist 96 B `bplist00`; WRITE+readback 25 B** [O] |
| **SystemGroup** `systemgroup.com.apple.configurationprofiles` | DENIED `errno=1` | issued (`handle=5`) | `READ` dir -> `EISDIR` (access granted) [O] |
| `/private/var/mobile/Library/Preferences` | DENIED `errno=1` | **no token** (`-4/-5`) | — |
| `/private/var/Keychains` | DENIED `errno=1` | **no token** | — |

Baseline control: with **no** token, `opendir(victim)` and `open(victim)` both
fail `errno=1` (`EPERM`). The token is what widens the profile; this is not a
bookkeeping artifact.

## 2. MobileGestalt cache — answer to "can it write the file?"

The MobileGestalt cache is a **SystemGroup** container:

```
/private/var/containers/Shared/SystemGroup/systemgroup.com.apple.mobilegestaltcache/Library/Caches/com.apple.MobileGestalt.plist
```

Observed [O] through the class-7 token:

```
CONTROL open(target)=DENIED errno=1
symlink installed
query accepted; token consumed handle=4
READ   .../Library/Caches/com.apple.MobileGestalt.plist -> 96 B  62706c6973743030   (bplist00)
WRITE  .../Library/Caches/sbxprobe.txt -> 25 B; readback="sbmcm-escape-write-probe"
LS     .../Library/Caches -> 1 entries: com.apple.MobileGestalt.plist
```

Verdict: the directory that holds `com.apple.MobileGestalt.plist` is
**read+write reachable** from uid 501 via the class-7 extension. Overwriting
the plist itself is the same `open(O_WRONLY|O_CREAT|O_TRUNC)` as the probe, so
the write capability is present [O]. **The plist was deliberately NOT
modified** (soft-brick risk; Erosion's own UI warns of it). The probe file was
removed; the plist re-read intact afterwards [O].

## 3. Falsified prior record

`root16e/findings/tweak_app_sandbox_escape_2026-12-03.md` concluded the
SystemGroup write arm is "entitlement-gated, token refused (`-6`)". That `-6`
came from querying the **SystemGroup identifier directly** (system-daemon
path). Via **class 7 with identifier = our own group** and a symlinked
`Library/Caches`, the SystemGroup is reachable and the token is minted. The
"SystemGroup blocked" verdict is superseded [O].

## 4. Boundary

- Reachable: any MCM Data container, any app group, and **SystemGroups**.
- Not reachable via this primitive: raw system paths outside MCM containers
  (`/private/var/mobile/Library/Preferences`, `/private/var/Keychains`) — query
  returns a result but **no token**. The `realpath` boundary the daemon
  enforces is "is this an MCM-managed container", not "is this our own
  container".

## 5. Open items

- Static root cause (why class 7 mints for a resolved SystemGroup root) and the
  24B156 (27.2.1) presence check: assigned to the MCM root-cause subagent,
  `results/sbx_mcm_class7_rootcause_2026-12-11.md`.
- No kernel R/W. `kread backend: NONE`, `kwrite backend: NONE`.
