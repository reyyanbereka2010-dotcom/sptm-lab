# Fallback branch audited — no straight-line-trigger kernel-write CVE is available here

<!--
[INPUT]: the duper-cves board as fetched earlier (groups 01-12), the session's own three
         kernel-write leads, and the evidence limits recorded this goal.
[OUTPUT]: this receipt — why the fallback branch cannot be satisfied from the material in
          hand, and what would change that.
[POS]: round-37 — the audit the instruction asks for before building another oracle.
-->

Date: 2026-11-28
No device operation.

## 1. Branch (a): source / KDK / B115 bytes — not obtainable from this machine

- `xnu-13432.2.10` source: unpublished (newest apple-oss-distributions tag is
  `xnu-12377.121.6`).
- A KDK for that revision: the on-disk kits are `27.0.1 (13432.1.9~1)`, `27.2`, `26.7.2`;
  none is `13432.2.10`, and no public iOS kernel dSYM exists.
- The reporter's B115 byte sequences for `0xfffffff00ad564fc` / `ad56594`: not published.

All three are user-supplied inputs only.

## 2. Branch (b): a straight-line-trigger, write-class CVE — audited against the board

The instruction's fallback is a bug class with a deterministic (non-refcount, non-request-table)
trigger. Classifying the board by *what it writes to and how it triggers*:

| group | bug | write target | trigger |
|---|---|---|---|
| 01 ImageIO | TIFF scatter / libTIFF trunc-alloc / JPEG / DDS / APNG | **userspace heap** | crafted file |
| 02 libarchive | ISO9660-Joliet pathname OOB | **userspace heap** | crafted archive |
| 03 audio | ImmersiveRenderer deserialize count | **userspace heap** | crafted blob |
| 04 fonts/ModelIO | FontParser mul + sign-extended pointer | **userspace heap** | crafted font |
| 05 CoreMedia | Dolby Vision RPU 3× OOB writes (the "ACE" line) | **userspace stack** | crafted media |
| 06 IOHIDFamily | caps-table index | kernel **read** | peripheral lane |
| 07 USB | CDC-NCM alignment gates | none (validation) | USB gadget |
| 08 compression | decmpfs under-produce | kernel **read** (stale heap) | file read |
| 09 ipc/vm | request-table free-path; shared-lock count | kernel write | **closed here** (ipc) / not localized (vm) |
| 10 video codecs | AVD/AVE gates | kernel **read** / validation | codec input |
| 11 kext OOB | GPT read, HFS/livefiles (userspace), ANE (closed), IOKit userspace | mixed | — |
| 12 app userspace | LC3 memcpy, Calendar unzip | **userspace heap** | crafted media |

**Every remaining straight-line write on the board lands in a userspace heap or stack, not in
kernel memory.** The kernel-write lines are exactly the two already worked to a verdict in
this session (ipc, ANE) plus the vm line that cannot be localized without source.

## 3. Verdict for the fallback branch

There is **no straight-line-trigger kernel-write CVE in the available material** to build an
oracle against. Building one anyway would mean inventing a vulnerability, which is the one
thing this session has refused to do at every step.

## 4. Session position (unchanged, stated once here)

```text
ANE symbolIndex storeback      both-build verified → unreferenced dead code on 24A446
ipc request-table OOB write    both-build verified → not user-reachable (1M churn clean,
                               ≤4 request slots per port, index rides an _ipc_right_copyin arg)
vm_map_entry shared lock       fix not localized (459-function changed set; signature is noise)
address_select_implemented     []
device writes                  none; write64 refuses with E_NOSYS by design
```

## 5. What would reopen the work

1. `xnu-13432.2.10` source or its KDK → settles 84495 *and* the ipc index question statically.
2. The reporter's B115 byte sequences → 84495 by shape, no source needed.
3. A kernel-write CVE with a straight-line trigger that is actually present on `24A446` — the
   board does not currently offer one; a different advisory or a vendor report would.
