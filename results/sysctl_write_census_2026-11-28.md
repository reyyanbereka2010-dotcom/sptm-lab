<!--
[INPUT]: depends on the heap-v9 helper (merged tree
         ~/.hermes/cache/scratch/spby_verify/src_heap, SysctlW.swift),
         MiPhone (iPhone14,6, 24A446) over USB iproxy 2224,
         Documents/sysctl_names.txt (3016 names extracted from the
         xnu-12377.121.6 source tree), and Documents/sysctlw_journal.txt.
[OUTPUT]: records the sysctl write-path census from uid 501: 3016 name
          probes, 99 readable nodes, 0 writable nodes (97 EPERM write
          attempts + 2 danger-skipped), the readable-set composition, and
          the tooling corrections (journal truncation bug, xcodegen
          regeneration requirement).
[POS]: device receipt for the sysctl write surface. It closes the
       sysctl write path from uid 501 and claims no kernel primitive; the
       hostile-write sweep stage is recorded as moot (no writable probes).
-->

# Sysctl write-path census — device receipt (2026-11-28)

**Device:** MiPhone, iPhone14,6 (A15), iOS 27.0.1 / `24A446`, helper
`com.sptm-lab.SPBYHelper2` build **heap-v9 sysctlw** (verified via
`decmpfs ver` + `imgbase` after a full uninstall/reinstall), uid 501.
Transport: USB `iproxy 2224 2224` + `lab.spby_remote`.

## 1. Core implementation

### 1.1 Why this surface was untested [O]

`KFuzz.c`'s sysctl mode is **read-only by design** (`newp=0`, with the
in-code note that a garbage write into e.g.
`kern.debug_syscall_rejection_mode` arms a persistent kill switch). No
prior front touched the sysctl write path: zero mentions in STATUS.md and
the bug inventory. The write path — every SYSCTL handler's copyin of
`req->newptr` with user-chosen `newlen` — is the classic kernel-write
candidate surface, so it was swept next.

### 1.2 Method [O]

1. Host-side extraction of candidate node names from the xnu source tree
   (`SYSCTL_*` macro parents+names plus quoted dotted literals):
   **3016 names** → pushed to `Documents/sysctl_names.txt`.
2. New builtin `sysctlw probe`: `sysctlbyname` read of each name, then a
   **same-value write-back** on readable non-danger nodes. Same-value
   writes classify writability without changing state.
3. New builtin `sysctlw sweep`: hostile newlen ladder
   (0/1/3/4/8/0x100/0x1000, 0xAA fill) on writable nodes only, snapshot +
   restore around every write, journal-before-call. Danger-name skip list
   (debug/panic/boot/kext/security/amfi/... words) keeps persistent-state
   knobs out of the write path entirely.
4. Every call journaled to `Documents/sysctlw_journal.txt`.

### 1.3 Device results [O]

```
sysctlw probe: names=3016 read_ok=99 writable=0 denied=275
               missing=2739 danger_skipped=2
sysctlw sweep: writable_probed=0 hostile_writes=0 changed=0 restored=0
```

- **Write errno distribution (97 attempts): `EPERM` × 97.** Not one node
  accepted even a same-value write-back from uid 501.
- Read census: 99 readable (ENOENT 2739 — the source-tree names largely
  do not exist in this build; EPERM-on-read 178).
- The readable set is entirely **static reporting nodes**: all `hw.*`
  (CPU feature/capability + topology), `hw.memsize`, `hw.product`,
  read-only `kern.*` limits and status (`kern.secure_kernel`,
  `kern.osreleasetype`, `kern.ipc.maxsockbuf`, `kern.maxfilesperproc`,
  ...), `machdep.virtual_address_size`, `kern.boottime`,
  `security.mac.amfi.developer_mode_status`.
- Danger-skipped (read OK, write deliberately not attempted):
  `kern.boottime`, `security.mac.amfi.developer_mode_status`.
- **Verdict: the sysctl write path is closed from uid 501.** There is no
  writable node to host a hostile copyin; `sysctl_root` gates every write
  before any handler runs. The hostile-sweep stage is recorded as moot.

## 2. Tooling corrections exposed this session [O]

1. **Journal truncation bug (repeated from the rawsock front).**
   `FileManager.createFile` truncates on every call, so per-call
   `createFile + seekToEndOfFile` leaves exactly one line on disk. Fix:
   `createFile` only when the file does not exist. The first probe run's
   journal was 36 bytes; the rerun produced the full 3016 rows.
2. **xcodegen regeneration requirement.** The in-tree `SPBYHelper.xcodeproj`
   is generated from `project.yml`; a newly added Swift file
   (`SysctlW.swift`) is invisible to the static project until `xcodegen`
   reruns — the build fails with `cannot find 'SysctlW' in scope` even
   though the file is inside the `JBApp` sources path.
3. Build/install/verify discipline held: clean `dd_v8` (absolute path),
   full uninstall+install (bundle-pair collapse), `decmpfs ver` marker
   (`build heap-v9 sysctlw`) + `imgbase` readback.

## 2. Classification

```text
sysctl write surface (uid 501):   CLOSED — 0/97 writable, all EPERM
sysctl hostile-write sweep:       MOOT (no writable probes)
sysctl read census:               99 static-reporting nodes, no user-length copyin surface
arbitrary kread:                  NOT OBSERVED
arbitrary kwrite:                 NOT OBSERVED
kernel R/W primitive:             NOT DEMONSTRATED
```

## 3. Taste self-check

- Every count and errno is from the pulled journal
  (`/path/to/sptm-lab/sysctlw_journal.txt`, 3016 rows).
- The danger skip list ran as designed; the two skipped names are named.
- No persistent device state was modified: the only writes attempted were
  same-value write-backs, all refused with EPERM. No panic, no reboot.
- The first run's truncated journal is stated, and the rerun is the
  evidence source.

## 4. Suggestions for improvement

1. The 178 EPERM-on-read nodes are a ready-made read-gating census for a
   future privileged context (jailbreak prerequisite enumeration).
2. Extend the name list with `oidformat` probing
   (CTL_KERN/KERN_*-number MIB walks) to cover numeric-MIB-only nodes the
   name list misses.
3. If a future build gains more privilege, rerun `sysctlw sweep` BEFORE
   probing writability of danger nodes — the snapshot/restore path is
   already implemented.

