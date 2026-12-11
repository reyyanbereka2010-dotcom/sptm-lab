# G5 MPTCP `SIOCGCONNIDS` copyout provenance audit — 24A446

<!--
[INPUT]: depends on the 24A446 decompressed kernelcache, exact ARM64
        disassembly of function `0xfffffff00a652334`, and the matching XNU
        MPTCP structure and ioctl definitions.
[OUTPUT]: classifies copyout sites `0xfffffff00a652530` and
          `0xfffffff00a652598` as clean static negatives for arbitrary
          kernel-source selection and arbitrary copy length.
[POS]: host-only source-provenance audit for the G5 kern-rw triage. It does
       not claim a device result or an arbitrary kread/kwrite primitive.
-->

Date: 2026-11-23  
Target: iPhone SE (3rd generation), iOS 27.0.1, kernelcache `24A446`  
Kernelcache SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`  
Device action: none. MiPhone was not contacted, flashed, updated, restored,
rebooted, or moved into recovery.

## Question

Determine whether the two remaining G5 `x0=mem` rows in the MPTCP control
function can copy from an attacker-selected kernel address or with an
attacker-selected length.

## Exact sites

The two call sites are in the exact function
`0xfffffff00a652334`:

| Call site | Command | User input | Kernel source | Length |
|---|---|---|---|---:|
| `0xfffffff00a652530` | `SIOCGCONNIDS64` (`0xc0107397`) | `so_cidreq64.scr_cidp` at `x2 + 0x8` | `mpts_connid` at `mpte_subflows` node `+0x1c` | `4` |
| `0xfffffff00a652598` | `SIOCGCONNIDS32` (`0xc00c7397`) | `so_cidreq32.scr_cidp` at `x2 + 0x8` | `mpts_connid` at `mpte_subflows` node `+0x1c` | `4` |

The relevant 24A446 instruction sequence is identical in both branches:

```text
ldr      x24, [x0, #0x20]   ; mpte_subflows.tqh_first
cbz      x24, done
mov      x19, x20            ; user destination
add      x0, x24, #0x1c      ; mpts_connid
mov      x1, x19             ; user destination
mov      w2, #4              ; fixed copy length
bl       0xfffffff00a3ada3c  ; copyout(source, destination, 4)
...
ldr      x24, [x24]          ; next mpts_entry link
cbnz     x24, loop
```

The source register is re-derived from the kernel-owned list head on every
iteration. The user pointer is used only as the `copyout` destination and is
advanced by four bytes after a successful copy. No instruction in either
branch loads the source pointer or the copy length from user memory.

## Provenance proof

The local XNU definitions match the offsets used by the shipped code:

```text
struct mptses:
  mpte_subflows  : +0x20  (TAILQ head; first node at [mpte + 0x20])
  mpte_numflows  : +0x30  (uint16_t)
  mpte_associd   : +0x34  (association identifier)

struct mptsub:
  mpts_entry     : +0x00  (next pointer at the node base)
  mpts_connid    : +0x1c  (sae_connid_t, four bytes)
```

The handler first validates the incoming object type and its embedded MPTCP
session pointer. The `SIOCGCONNIDS` branches then compare the requested
association identifier with the session's kernel-stored association ID, allow
the defined wildcard values, and return the kernel-stored flow count. The
source list remains the session's internal `TAILQ`; the request's pointer is
the output destination only.

The matching XNU implementation performs the same logical operation in
`mptcp_getconnids`: it validates the association ID, obtains
`mpte_numflows`, walks `mpte_subflows`, and copies the fixed-size
`mpts_connid` field to the user pointer. The 32-bit and 64-bit ioctl wrappers
only change the layout of the user request structure.

## Verdict

Both exact sites are **clean static negatives for arbitrary kernel-source
selection and arbitrary copy length**.

They are ordinary kernel-to-user disclosure paths for MPTCP connection IDs.
They do not provide an attacker-selected kernel address, an attacker-selected
length, a kernel write, or an arbitrary `kread64(address)` primitive. A
corrupted MPTCP list would be a separate object-integrity or lifetime finding;
this audit does not manufacture such corruption and does not close unrelated
MPTCP lifetime paths.

No device test was justified. The arbitrary kernel-read and kernel-write
status remains unchanged:

```text
kread backend: NONE
kwrite backend: NONE
arbitrary kread: NOT DEMONSTRATED
arbitrary kwrite: NOT DEMONSTRATED
```

Receipts and source references:

- [`g5_copyout_mem_origin_triage_2026-11-23.md`](/path/to/sptm-lab/results/g5_copyout_mem_origin_triage_2026-11-23.md)
- [`mptcp_usrreq.c`](/path/to/sptm-resources/lab/tmp_work/xnu-main/bsd/netinet/mptcp_usrreq.c), `mptcp_getconnids`
- [`mptcp_var.h`](/path/to/sptm-resources/lab/tmp_work/xnu-main/bsd/netinet/mptcp_var.h), `struct mptses` and `struct mptsub`
- [`sockio_private.h`](/path/to/sptm-resources/lab/tmp_work/xnu-main/bsd/sys/sockio_private.h), `SIOCGCONNIDS32` and `SIOCGCONNIDS64`

