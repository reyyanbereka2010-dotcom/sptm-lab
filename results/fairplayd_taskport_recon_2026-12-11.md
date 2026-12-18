<!--
[INPUT]: the on-device helper `JBApp/SSHServer.swift` (commands `tryroot`,
         `ps`, `svclookup`, `xpcsend`, `taskinfoprobe`) driven over
         `lab/spby_remote.py` to the physical 16e (24A446); the device's
         `/System/Library/LaunchDaemons/com.apple.fairplayd.H2.plist`
         (`readfile`); the host sandbox kext strings
         (`.analysis/27.2.1_24B156/kexts_a446/com.apple.security.sandbox`);
         and the public credential retriever source of
         `EthanArbuckle/fairplay-decrypt` (`core.py`,
         `credential-retrieval/retrieve.py`).
[OUTPUT]: the reach and privilege facts for the "credential → decrypted IPA"
          goal: fairplayd is uid 501 and its two base Mach services are in our
          sandbox allow-list, but the credential is memory-resident and every
          task-port/root shortcut is closed (task_for_pid kr=0x5, setuid(0)
          errno 1). Names the real endpoint of the chain: a task port, not uid 0.
[POS]: supersedes the credential-availability section of
       `results/ipa_decrypt_on_iphone_2026-12-11.md`; fronts the root/task-port
       hunt. Complements `results/trade_handover_class7_appinfo_appipa_2026-12-11.md`
       (the file-read half).
-->

# fairplayd + task-port reconnaissance on the 16e (24A446)

**Date:** 2026-12-11 · **Device:** iPhone 16e `iPhone17,5`, **24A446 (iOS 27.0.1)**, uid 501
**Claims:** **[O]** observed on the named device/host, **[I]** inference

## 0. Result in one line

The credential is **memory-resident in fairplayd** and fairplayd is **reachable
at uid 501**, but **every task-port and root shortcut is closed** —
`task_for_pid` returns `kr=0x5`, `setuid(0)` returns `errno 1` — so the chain's
real endpoint is a **task port / kernel r/w**, not uid 0.

## 1. What is and is not reachable [O]

`svclookup` from the sandboxed app (uid 501, no escape, no entitlement):

```
svclookup com.apple.fairplayd com.apple.fairplayd.versioned \
          com.apple.fairplayd.xpc com.apple.unfreed com.apple.fairplay.xpc \
          fairplaypsshatomparser.xpc fairplay-client \
          com.apple.fairplaydeviceidentityd com.apple.fairplaydeviceidentityd.xpc
  REACHABLE  com.apple.fairplayd            port 0x61ab
  REACHABLE  com.apple.fairplayd.versioned  port 0xef1b
  reachable: 2/9
```

`com.apple.fairplayd.xpc` and `com.apple.unfreed` are **not** reachable. The
launchd plist (read with `readfile`) gives the ground truth:

```
Program     /usr/sbin/fairplayd.H2
UserName    mobile                      # uid 501, the same user as the app
MachServices: com.apple.fairplayd
              com.apple.fairplayd.versioned
              com.apple.fairplayd.xpc        # NOT in our allow-list
              com.apple.unfreed (HostSpecialPort 17)
```

`xpcsend com.apple.fairplayd` (empty dictionary) reaches the port and gets no
reply (`timeout after 4.0s`), i.e. the connection is available but the protocol
needs specific keys. The sandbox kext carries the profile tokens
`Rcom.apple.fairplayd`, `Vcom.apple.fairplayd.xpc`, `\com.apple.fairplayd.versioned`,
`R/usr/sbin/fairplayd`, `P/Library/FairPlay`, and the string `fairplay-client`,
which is the entitlement class that speaks this XPC.

## 2. The credential is not a file [O]

From `fairplay-decrypt` (HEAD `d81d98b`, the repo's own pin):

- `core.py: derive_work16(credential, sinf)` = `AES_dec(xor(credential, "0"*16))`
  over the SINF `schi/priv` record; the page keys then come from the `SUPF`
  records. Its inputs are the **SINF** (from the IPA — we have that path) and a
  **16-byte credential**.
- `credential-retrieval/retrieve.py` obtains that credential by reading
  **running `fairplayd` memory**: it locates Arcade table masks inside the
  fairplayd image (`arcade_table_masks`), captures three block snapshots, and
  solves for the credential that satisfies `derive_work16`. It also reads the
  account state file `IC-Info.sido`
  (`/private/var/mobile/Library/FairPlay/iTunes_Control/iTunes/`).

So no credential is stored in any container we can reach; it exists only as
computed bytes inside the daemon.

## 3. Every shortcut is closed [O]

`tryroot` (euid 501):

```
setuid(0)  rc=-1 errno=1        seteuid(0)  rc=-1 errno=1
setreuid(0,0) rc=-1 errno=1     (uid stays 501)
task_for_pid(0)    kr=0x5 port=0x0
task_for_pid(1)    kr=0x5 port=0x0
task_for_pid(9029) kr=0x5 port=0x0        # 9029 = our own helper pid
host_get_special_port(HOST_PRIV)  kr=0x10000003 port=0x0
host_get_special_port(HOST_LOCAL) kr=0x10000003 port=0x0
```

`ps` is denied (`process list unavailable (errno 1)`), and `task_for_pid` fails
with `KERN_FAILURE` even against our own pid — so the gate is the
**task-port entitlement**, applied before pid ownership is considered.
`taskinfoprobe` shows that only the non-privileged `proc_info(PROC_PIDTASKINFO)`
on **self** is allowed.

## 4. Why uid 0 does not buy decryption [I]

On iOS, `task_for_pid` is gated by the caller's entitlement
(`com.apple.system-task-ports` / platform binary), not by uid. A uid-0 process
without that entitlement still gets `kr=0x5`. Jailbreaks reach FairPlay
plaintext by **patching the kernel** (`cs_enforcement_disable` /
`amfi_get_out_of_my_way` / task-port relaxation), which is why a userspace LPE
alone is not the endpoint here. Therefore the chain to the credential is:

```
sandboxed app → (kernel r/w OR a task port to fairplayd) → read fairplayd memory
             → solve credential → offline decrypt the IPA
```

Root is a means only if it converts into kernel r/w or a task-port bypass.

## 5. Root/primitive leads, ranked

| # | lead | why it is plausible | state |
|---|---|---|---|
| 1 | MCM `container_replace` (root RPC, URL-based) | client stub `_container_replace` (0x20706fa90 in the 24A446 client lib) is an XPC RPC to `com.apple.containermanagerd`; daemon-side keys `MCMReplaceOperation{Dest,New,Old,Staging}URL` and checks "Can't replace containers of different class types" / "Can't replace the same container at %@" / "Invalid Replace File Info: old/new/staging/dest". Same containment-check family as the proven class-7 bug. | [O] symbols/strings; [I] exploitability |
| 2 | MCM `container_delete` / `_container_operation_delete` | root unlink at a path; destructive — only against a scratch container | [O] symbol exists |
| 3 | 660 launch daemons | readable as uid 501; `svclookup`/`svcscan`/`fuzzsvc` already in the helper | harness ready |
| 4 | kernel r/w from our current primitives | decmpfs 113910 read-only/non-aimable; AVE 112705 writes to `0x59` (fault) | farthest |

## 6. Reproduce

```
PY=$HOME/pwnenv/bin/python
$PY lab/spby_remote.py --host 127.0.0.1 run "tryroot"
$PY lab/spby_remote.py --host 127.0.0.1 run "svclookup com.apple.fairplayd com.apple.fairplayd.versioned com.apple.fairplayd.xpc com.apple.unfreed"
$PY lab/spby_remote.py --host 127.0.0.1 run "readfile /System/Library/LaunchDaemons/com.apple.fairplayd.H2.plist 0 8192"
```
