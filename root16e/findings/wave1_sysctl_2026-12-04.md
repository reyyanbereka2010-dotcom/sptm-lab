<!--
[INPUT]: depends on the two iPhone17,5 fileset kernelcaches
         23E254 (target, lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5)
         and 23F77 (26.5, lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5),
         the KDK name chains (namechain/names_chain.json for 23E254,
         names_23F77.json for 23F77), the KDK-27.0 xnu source
         (bsd/kern/kern_newsysctl.c, bsd/kern/kern_sysctl.c, bsd/sys/sysctl.h),
         lab/kc/sysctl_write_surface.py (oid-struct enum + handler audit),
         lab/kc/sysctl_handler_delta.py (per-handler bound delta), and
         lab/kc/sysent_write_index_scan.py (sysent user-index store scan).
[OUTPUT]: the complete uid-501-writable sysctl surface on 23E254: 108
          WR|ANYBODY nodes over 61 distinct handlers, every handler
          classified for unbounded user-size copyin / user-derived indexed
          store, the 23E254->23F77 handler-body delta (0 changed), and the
          sysent user-index store scan (1 site, validated). Extends
          results/sysctl_write_census_2026-11-28.md from a name-probe device
          census on 24A446 to a static, name-independent, kext-complete census
          on 23E254.
[POS]: wave-1 write-surface write-up for root16e. It is a host-only static
       audit; it claims no primitive and runs no device command.
-->

# Wave-1 sysctl write surface — iPhone 16e / 23E254 (2026-12-04)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `26.4.1`, build `23E254`.
Diff side: iOS 26.5 `23F77__iPhone17,5`. Same device model, same XNU branch.
Host-only: no device command ran for this document.

Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

The write gate itself is `sysctl_root` in `bsd/kern/kern_newsysctl.c`: a node
accepts a uid-501 write only when `oid_kind` carries `CTLFLAG_WR` (0x40000000)
**and** `CTLFLAG_ANYBODY` (0x10000000) **and** not (`CTLFLAG_SECURE`
0x08000000 with `securelevel > 0`). A `WR` node without `ANYBODY` needs
`proc_suser` → `suser`, i.e. root. So the uid-501-writable set is exactly the
`WR|ANYBODY` set, and `sysctl_root` rejects everything else before any handler
runs.

## 1. Core implementation

### 1.1 Method [O]

`lab/kc/sysctl_write_surface.py` walks every fileset entry's `__DATA*`
sections, accepts a candidate `struct sysctl_oid` when `oid_version` (+0x48) is
`SYSCTL_OID_VERSION` == 1, `oid_kind` low nibble is a real `CTLTYPE`,
`oid_number` (+0x10) is `OID_AUTO` (-1), `OID_MUTABLE_ANCHOR` (INT_MIN), or
`0..0x8000`, `oid_name` (+0x28) fixes up to a printable string, and
`oid_handler` (+0x30) is NULL or a known function start. Chained-fixup pointer
decode is `VA = 0xfffffff007004000 + (w & 0xffffffff)`. It rebuilds each node's
dotted path from the parent list-head and the NODE child list, names each
handler through the KDK chain, then disassembles every distinct `WR|ANYBODY`
handler body (bounded by the next function start) and reports length compares,
`copyin`/`copyout` calls, and register-indexed stores.

`lab/kc/sysctl_handler_delta.py` pairs the two builds' nodes by `(kext, path)`
and diffs each handler's mnemonic multiset, isolating the boundary-shaped ops
(`cmp`/`tst`/`ccmp`/`cbz`/`cbnz`/`tbz`/`tbnz`/`b.*`) the newer build added.

`lab/kc/sysent_write_index_scan.py` locates the BSD `sysent` table by its
chained-fixup metadata signature (0x8010bcad / 0x8030bcad, a run ≥ 120 stride-24
records), derives the image base as `table_VA - table_fileoff`, decodes every
unique `sy_call`, and runs the argument-taint store tracker
(`double_fetch.control_va`) on each handler.

### 1.2 Target census — 23E254 [O]

```text
sysctl_oid structs   : 2183   (oid_version == 1)
  WR nodes           : 1062
  WR|ANYBODY         :  108   (uid-501 writable)     <- the write surface
  WR|SECURE          :    0   (no securelevel-gated writable node)
```

The 108 nodes span 61 distinct handlers and six owners:

```text
com.apple.kernel                      92
com.apple.security.AppleImage4        11   (security.mac.image4.* / img4.*)
com.apple.driver.AppleSPMIPMU          2   (kern.monotoniclock/nvram_offset_usecs)
com.apple.driver.AppleARMPlatform      1   (debug.mcc_clampwaycount)
com.apple.driver.AppleT8140MCC         1   (debug.mcc_clampwaycount)
com.apple.security.sandbox             1   (security.mac.sandbox.audio_active)
```

By CTLTYPE: 76 INT, 21 OPAQUE, 5 QUAD, 4 STRING, 2 NODE (the two NODE entries
`kern.hvg` and `kern.ipc` carry a NULL handler and are writable containers only).
By registration flag: 38 carry `CTLFLAG_EXPERIMENT` (the `kern.memorystatus*`/
`kern.trial*` experiment knobs), 70 do not.

This supersedes the earlier host enumeration that reported 6 `WR|ANYBODY`
nodes: that pass rejected `oid_number == OID_AUTO` (-1), which is the common
case for macro-registered nodes. The correct set is 108.

The full path list and per-node handler VA are in
`findings/data/sysctl_write_surface_23E254.json`; the raw transcript is
`findings/data/sysctl_handler_audit_23E254.txt`.

### 1.3 Handler classification — unbounded size / user index [O]

Of the 61 distinct handlers, only three touch variable-length user data; the
audit reports zero register-indexed stores everywhere except one (the generic
string null-terminator).

**1.3.1 `kern.threadname` — `_sysctl_handle_kern_threadname` @ `0xfffffff00abc8fc0`**

`copyin` + `copyout` of the per-thread name. The write path compares
`newlen` against the fixed cap before copying:
`cmp x19, #0x3f ; b.hi` → `ENAMETOOLONG` (`MAXTHREADNAMESIZE - 1` = 63). The
`copyin` destination is the fixed heap buffer `ut->pth_name`
(`kalloc_data(MAXTHREADNAMESIZE, …)`), not a user-controlled address.
Bounded.

**1.3.2 `user.extended_research_mode_config` — `0xfffffff00abcd0e4`**

`copyin` + `copyout` of a variable-length opaque blob. Two independent gates:
the write path calls `IOTaskHasEntitlement(proc_task(req->p), 
"com.apple.private.security-research-device.extended-research-mode")` first, and
clamps `requested_len > ERM_CONFIG_SYSCTL_MAX_SIZE` (PAGE_SIZE = 0x4000). The
node also registers only when `extended_research_mode_state()` is true
(`__startup_func extended_research_mode_config_sysctl_startup`). The disasm
matches: `cmp w0, #1` / `cmp w0, #2` (entitlement returns) and
`cmp x21, #4, lsl #12` (0x4000). An unentitled uid-501 process fails the
entitlement check; an entitled one is still clamped to one page. Bounded.

**1.3.3 `_sysctl_handle_string` @ `0xfffffff00abcecec` (2 nodes) and `kern.procname`**

Both route through `sysctl_io_string`, which rejects `req->newlen >= valueSize`
with `EINVAL` before the `SYSCTL_IN`, then writes the null terminator at
`pValue[newlen]`. The one indexed store in the whole audit is exactly that
terminator (`strb wzr, [x19, x8]` @ `0xfffffff00abced74`) and it is safe because
`newlen < valueSize`. `kern.procname` (`_sysctl_procname` @
`0xfffffff00abcb090`) is a 3-instruction shim into the same helper.

**1.3.4 The remaining 58 handlers**

Fixed-width copies into the node's own `oid_arg1` (via `sysctl_io_number`,
`sysctl_handle_int`/`quad`, `sysctl_handle_opaque`, or a bespoke scalar path).
The value is user-controlled; the destination is a fixed registration-time
kernel address, so no index or length is user-derived. The bespoke handlers
(`_kpc_sysctl`, `kperf.*` `0xfffffff00ac67290`, `_nexus_mib_get_sysctl`,
`_sysctl_handle_necp_drop_dest_level`, the 11 `security.mac.image4.*` Image4
handlers, the MCC/PMIPMU/sandbox counters) each add their own fixed-value
allow-list compares (`cmp …, #2`, `cmp …, #0x1e`, `cmp …, #0x6b`, range checks)
and store a scalar. None feeds a caller length or index into a copy or store.

### 1.4 23E254 → 23F77 bound delta [O]

The writable set is unchanged between the builds: both enumerate 2183 oid
structs, 1062 WR nodes, **108 WR|ANYBODY nodes with the identical path set and
identical `oid_kind` words**. `sysctl_handler_delta.py` paired 106 nodes by
`(kext, path)` (the two NULL-handler NODE containers have no body):

```text
paired nodes          : 106
changed handler bodies:   0   (0 added branchish ops, 0 added copies)
```

No `WR|ANYBODY` sysctl handler gained or lost a bounds check between 26.4.1 and
26.5. This is a clean negative: the writable sysctl surface was not the site of
a 26.5 hardening change. Transcript:
`findings/data/sysctl_handler_delta_23E254_23F77.json`.

### 1.5 `sysent` user-index store scan [O]

```text
sysent table  : VA 0xfffffff007cda370  fileoff 0xcd6370  records 558
unique handlers: 433
index-store sites: 1   (unvalidated: 0)
```

The single site is `sys_fcntl` (syscall 92, handler `0xfffffff00ab7bb30`):
`strb w9, [x8, x27]` @ `0xfffffff00ab7b9f4`, with `orr w9, w9, #4`
immediately before it. The observed shape is a byte-OR into an array indexed by
`x27` where `x27` also indexes the `fd_ofiles` table (`ldr x3, [x16, x27, lsl #3]`
@ `0xfffffff00ab7b984`), the `fd_ofiles` load is null-checked (`cbz x3`), and a
guard/flags bit is tested (`tbnz w8, #0`) before the store — the
`fd_ofileflags[fd] |= UF_RESERVED (0x4)` update, with `x27` the descriptor
index. The argument-taint model marks it validated (a dominating compare guards
the index); the value stored is a kernel flags byte, not user data.

No unnamed syscall handler stores a user value to a kernel address with an
argument-derived index. Result:
`findings/data/sysent_write_index_23E254.json`.

## 2. Classification

```text
sysctl write surface (uid 501, 23E254):  108 nodes / 61 handlers, enumerated
unbounded user-size copyin:              0
user-derived indexed store in a handler: 0   (1 null-terminator, bounded)
WR|SECURE gated writable node:           0
23E254->23F77 handler bound change:      0
sysent user-index store:                 1   (validated fd index, no user data)
arbitrary kread:                         NOT OBSERVED
arbitrary kwrite:                        NOT OBSERVED
kernel R/W primitive:                    NOT DEMONSTRATED
```

The sysctl write path from uid 501 is characterized to the handler body and
closed: every writable node is gated by `sysctl_root`, and the only two
variable-length handlers are bounded (fixed 63-byte cap; entitlement + one
page). This agrees with the device verdict of
`results/sysctl_write_census_2026-11-28.md` (0/97 writable, all `EPERM`,
`iPhone14,6` / `24A446`) and extends it: this pass is static, needs no name
list, covers numeric-MIB-only nodes and every kext-registered node, and names
the two bounded `copyin` paths the probe could not reach.

## 3. Taste self-check

- Counts come from the on-disk oid structs with `oid_version == 1` enforced;
  the 3 nodes an over-strict `oid_fmt` check had dropped were confirmed real
  (`net.necp.drop_dest_level`, `kern.skywalk.stats.flow`, `kern.progressoptions`)
  and restored by reading their raw `oid_fmt` pointer.
- The `WR|ANYBODY` count is identical on both builds, and the delta pairs node
  by node, so the "0 changed" claim is a real per-handler comparison, not an
  absence of pairs.
- Every address is from the named build; the source claims
  (`MAXTHREADNAMESIZE`, `ERM_CONFIG_SYSCTL_MAX_SIZE`, `UF_RESERVED`) are quoted
  from the KDK-27.0 xnu tree and each is matched to its disassembled compare.
- No device command ran. No claim of runtime behavior.

## 4. Suggestions for improvement

1. The 61 handlers are the fixed-backend `sysctl_oid` nodes. The `kern.ipc` and
   `kern.hvg` NODE containers are writable but carry no handler; a numeric-MIB
   walk (`CTL_KERN` / `CTL_NET` recursion) would prove they enumerate no child
   leaves on this build.
2. The sysent scan covers `sy_call` targets only. `sy_arg_munge` targets (the
   per-syscall argument-copy shims, `+0x08` in each record) are a second entry
   surface and are not covered here.
3. The one bounded `copyin` handler to keep an eye on across future builds is
   `user.extended_research_mode_config`: it is entitlement-gated and page-sized
   today, and it is the only writable node that copies a caller length into a
   kernel buffer.

