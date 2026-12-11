<!--
[INPUT]: advisory capture results/adv/ios27.txt (iOS 27 / 27.0, Kernel bucket,
         22 blocks, lines ~412-532); target kernelcache
         lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 (23E254,
         iOS 26.4.1) and fix references lab/kc/27.0.1/24A446__iPhone17,5/
         kernelcache.release.iPhone17,5 (24A446) and
         lab/kc/kernel-24A446.decompressed; iOS-27 isolation build
         lab/kc/26.6.1/23G83__iPhone17,5/kernelcache.release.v59 (23G83); the
         KDK-27 name chain in .../T/opencode/namechain/ (names_chain.json =
         23E254 names, names_a446_full.json = 24A446 names, funcs_23E254/
         funcs_a446/funcs_23G83.json); lab/kc/core_guard_delta.py,
         lab/kc/kext_idxstore_delta.py, lab/kc/kernel_func_align.py,
         lab/kc/kext_semdiff.py; prior records
         results/ios27_0x_kernel_cve_23e254_2026-12-03.md,
         results/cve_2026_84495_2026-11-10.md, STATUS.md.
[OUTPUT]: a ranked table mapping every iOS 27 Kernel-bucket entry with
          use-after-free / arbitrary-write / arbitrary-read wording to CVE,
          class, component, the 23E254-side function (address + name) where a
          candidate exists, the iOS 27 fix build (24A446), reachability on
          23E254, and an explicit localization verdict; plus the named-delta
          negative that explains why CVE-level pinning was not achieved.
[POS]: wave-1 host-only record for the root16e "27.0.x-era kernel CVE" task. It
       supersedes the per-CVE verdict table in
       results/ios27_0x_kernel_cve_23e254_2026-12-03.md §2 for this wave and
       adds the function-localization attempt. It claims no primitive.
-->

# Wave 1 — iOS 27 Kernel-bucket UAF / arbitrary-write / arbitrary-read ranking (`23E254`, host-only)

Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1`, build **`23E254`**, arm64e.
Kernel static base `KB = 0xfffffff007004000`; in-kernel file offset = VA − KB.
Static only; no device command was run. All VAs are static (KASLR-slide-relative).

Standing verdict is unchanged: `kread backend: NONE`, `kwrite backend: NONE`,
`target proof: CLOSED`. **No CVE is instruction-level pinned; no primitive is claimed.**

## 0. Build ladder and "present on 23E254"

```text
23E254  iOS 26.4.1  (TARGET)      first __TEXT_EXEC func 0xfffffff00a658000
23F77   iOS 26.5
23G71   iOS 26.6
23G83   iOS 26.6.1               first __TEXT_EXEC func 0xfffffff00a658000
24A446  iOS 27.0.1  (fix ref)     first __TEXT_EXEC func 0xfffffff00a1f0000
24B156  iOS 27.2.1
```

The advisory `results/adv/ios27.txt` is *"iOS 27 and iPadOS 27"* (27.0, released
2026-09-14). 27.0.1 (`24A446`) is the nearest obtainable image at or after the
fix; because `23E254` precedes every 27.x build, every 27.0 Kernel-bucket entry
below is **present — unfixed on the target**.

## 1. Ranked table (UAF / arbitrary-write / arbitrary-read wording)

Rank key: impact severity first (kernel-priv code exec > arbitrary write >
arbitrary read > termination), then breadth of reachability. "23E254 candidate"
is the best-supported *changed* function on the target for that CVE's class; it
is **not** an attribution (see §2).

| # | CVE | class | component | vulnerable fn on 23E254 (addr + name) | iOS 27 fix | reachability on 23E254 | localization |
|---|-----|-------|-----------|---------------------------------------|------------|------------------------|--------------|
| 1 | **CVE-2026-86916** | use after free → "execute arbitrary code with kernel privileges" | Kernel (`com.apple.kernel`) | **not localized** | `24A446` | app (uid 501) | unpinned |
| 2 | **CVE-2026-28968** | out-of-bounds write → "corrupt kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 3 | CVE-2026-84566 | memory handling → "corrupt kernel memory" | Kernel | **not localized** | `24A446` | local attacker | unpinned |
| 4 | CVE-2026-84561 | double free → "corrupt kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 5 | CVE-2026-84507 | race / state handling → "corrupt kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 6 | CVE-2026-84599 | memory handling → "corrupt kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 7 | CVE-2026-43686 | use after free → "kernel memory corruption" | NFS client (kext; advisory lists under Kernel) | **not localized** (kext, not `com.apple.kernel`) | `24A446` | attacker-controlled NFS server (network) | unpinned |
| 8 | CVE-2026-65415 | race → "read kernel memory" | Kernel | **not localized** | `24A446` | local user | unpinned |
| 9 | CVE-2026-65359 | out-of-bounds read → "read kernel memory" | Kernel | **not localized** | `24A446` | local user | unpinned |
| 10 | CVE-2026-86903 | out-of-bounds read → "disclose kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 11 | CVE-2026-84530 | information disclosure → "disclose kernel memory" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 12 | CVE-2026-84622 | memory initialization → "read uninitialized kernel memory" | Kernel | **not localized** | `24A446` | app with root | unpinned |
| 13 | CVE-2026-43687 | memory handling → "disclose kernel memory" | NFS client (kext) | **not localized** (kext) | `24A446` | attacker-controlled NFS server | unpinned |
| 14 | CVE-2026-65405 | memory initialization → "determine kernel memory layout" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 15 | CVE-2026-84521 / CVE-2026-65402 | use after free → "unexpected system termination" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 16 | CVE-2026-86962 | double free → "unexpected system termination" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 17 | CVE-2026-84602 | type confusion → "unexpected system termination" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 18 | CVE-2026-65377 | memory corruption → "unexpected system termination" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |
| 19 | CVE-2026-84630 / -65360 / -65358 | race / state handling → "unexpected system termination" | Kernel | **not localized** | `24A446` | app (uid 501) | unpinned |

Out of the UAF/write/read class (listed for completeness, same advisory bucket):
CVE-2026-86964 (null pointer dereference → termination, app), CVE-2026-43689
(permissions → "gain root privileges", app), CVE-2019-5598 (third-party firewall
bypass, remote).

## 2. Why no row is pinned — the named-delta negative

Method (`/tmp/wave1_named_delta.py`, `/tmp/wave1_ios27_isolation.py`,
`/tmp/wave1_pair_dis.py`, `/tmp/wave1_guardscan2.py`):

- Both sides of the core-kernel delta are named through the KDK-27 chain
  (23E254: 16860 names / 21029 funcs; 24A446: 30790 names / 20878 funcs). The
  23E254→24A446 delta is 7024 changed rows, 5912 named.
- A direct 23E254→24A446 guard→indexed-store / guard→indexed-load scan
  (3260 candidate pairs) is **inconclusive as attribution**: even at
  match-fraction 0.8 it yields 1738 "hits", because a single register-allocation
  difference is enough to register as an inserted hunk. Example: `_ipc_port_spnotify`
  (`0xfffffff00a680034`, the Mach-port special-reply notify) shows a `bg` gain of
  4, but instruction-level diff proves the change is `x12`→`x13` register renaming
  only — codegen, not a bounds fix.
- The iOS-27 isolation pass (23G83 26.6.1 → 24A446) is dominated by feature work
  (`_kernel_startup_bootstrap`, `_tcp_input`, `_necp_socket_is_allowed_to_send_recv_internal`,
  `_ip_output_list`, pmap/hv). None carries an advisory-named bounds fix.

Result: at the function level, the 23E254→24A446 core-kernel delta is
inseparable from compiler churn, so CVE-2026-28968 (and the co-shipped
write/read/UAF rows) cannot be pinned to a function or an access from binaries
alone. This is the same residual recorded in
`results/ios27_0x_kernel_cve_23e254_2026-12-03.md` §5 and in
`findings/cve28972_23e254_23f77_named_delta_2026-12-03.md`.

## 3. Best-effort candidate shortlist (unattributed)

These are the named 23E254 functions whose **instruction count** changed
substantially between 23E254 and 24A446 and whose subsystem matches the class.
They are candidates for wave-2 review, **not** attributions.

| subsystem / class match | 23E254 fn | addr | 23E254→24A446 |
|---|---|---|---|
| ref/lifetime (UAF class) | `_proc_ref_nowait` | `0xfffffff00abae260` | 25 → 57; adds a pointer-range/PAC check and a `cas` refcount loop |
| ref/lifetime (UAF class) | `_proc_ref_wait_for_exec` | `0xfffffff00abad158` | 51 → 104 |
| Mach IPC port (UAF class) | `_ipc_port_request_grow` | `0xfffffff00a67f360` | 337 → 348 (request-table walk) |
| Mach IPC port (UAF class) | `_ipc_port_dnnotify` | `0xfffffff00a680804` | unchanged in this delta (the dnnotify hardening is 27.2, not 27.0) |
| netif lifetime | `_nx_netif_qset_free` | `0xfffffff00acfa1b4` | 168 → 303 |
| OOB write class | — | — | no defensible candidate (see §2) |
| OOB read class | — | — | no defensible candidate (see §2) |

Note on the two rows a prior pass localized: the Wang-Yu UAF class (this
advisory's **86916**, and the co-credited **84495**) is documented in
`results/cve_2026_84495_2026-11-10.md` §3.2 as inseparable and pinned there only
to 27.2-era sites (`_ipc_port_dnnotify`, `IOSKMapper::free`); neither is the
27.0 (24A446) fix, so neither transfers to 86916 on 23E254. The device H1
(`_ipc_port_dnnotify`) exercised ~16.3 M cycles clean on 24A446 and is a null
result, not a hit.

## 4. Verdict

- `[O]` Every iOS 27 Kernel-bucket entry above is present — unfixed on `23E254`
  by build ordering.
- `[O]` No entry is instruction-level pinned to a 23E254 function (or to an
  access) from the binaries; the two NFS rows are kext-side and out of the
  `com.apple.kernel` scope of this wave.
- `[I]` The strongest impact rows (86916 kernel-priv code exec; 28968 OOB write)
  remain unpinned; loopback / uid-501 reachability of any candidate is unproven.
- Standing readiness record unchanged:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 5. Reproduce

```text
# build cached namechain function lists (23G83 side)
venv/bin/python /tmp/build_g83.py

# named 23E254 -> 24A446 delta (names from names_chain.json / names_a446_full.json)
venv/bin/python /tmp/wave1_named_delta.py           # -> /tmp/wave1_named_delta_full.json

# iOS-27 isolation (23G83 -> 24A446)
venv/bin/python /tmp/wave1_ios27_isolation.py       # -> /tmp/wave1_ios27_delta_full.json

# instruction-level pair check (folds immediates)
venv/bin/python /tmp/wave1_pair_dis.py \
  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/kernel-24A446.decompressed <A_VA> <B_VA> --show 6

# guard->store / indexed-access scan (mf-scored)
venv/bin/python /tmp/wave1_guardscan2.py /tmp/wave1_named_delta_full.json \
  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/kernel-24A446.decompressed 23E254 a446 0.8   # -> /tmp/wave1_guardscan2.json
```

Base static record: `results/ios27_0x_kernel_cve_23e254_2026-12-03.md`;
advisory capture `results/adv/ios27.txt`.

