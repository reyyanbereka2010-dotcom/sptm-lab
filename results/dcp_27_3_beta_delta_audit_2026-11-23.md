# DCP 27.3 beta delta audit — direct R/W gate

<!--
[INPUT]: depends on the shipped iPhone SE (3rd generation) 24A446,
         24B119, and 24C5037i kernelcache/DCP artifacts, the three-way
         IOMobileGraphicsFamily-DCP function delta, and local ARM64e
         disassembly of the changed bodies.
[OUTPUT]: records whether the 27.3 beta DCP delta provides an attacker-
          selected kernel read, kernel write, DMA destination, or copyout.
[POS]: host-only continuation of the AppleCLCD2/DCP DMA-mapping
       investigation. It grades the reviewed 27.3 delta and does not close
       G1 or claim a general kernel R/W primitive.
-->

## Scope and device boundary

This audit compares the iOS 27.0.1 / `24A446`, iOS 27.2 / `24B119`, and
iOS 27.3 beta / `24C5037i` DCP code for the iPhone SE (3rd generation). The
question is narrow:

> Does a 27.3-only DCP change turn the known AppleCLCD2/DCP DMA-mapping
> denial of service into an arbitrary kernel read, arbitrary kernel write,
> controlled DMA destination, controlled copyout, or controllable indirect
> call?

The work was host-only. MiPhone was not installed to, flashed, restored,
updated, rebooted, or moved through recovery. No new iOS image was put on the
device.

## Inputs

| Build | Artifact | Path | SHA-256 |
|---|---|---|---|
| 24A446 | kernelcache used as the 27.0.1 baseline | `/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B119 | kernelcache used as the 27.2 baseline | `/path/to/sptm-resources/lab/kc/kernel-24B119.decompressed` | `61b0a7e7511993bed11d591654addd989da1876f95e0c34c9d8b73512a220974` |
| 24C5037i | kernelcache containing the beta DCP kext | `/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed` | `da21c56d0a2c38fc3615be26c71e17d44134f004938aa2430ca3512402818d0f` |
| 24C5037i | standalone DCP `im4p` | temporary extraction from `iPhone14,6_27.3_24C5037i_Restore.ipsw` | `c2dcb6c1806349af811474354ff56527954ee1c03fd9ad6d0adc6a5fcc6291f4` |
| 24C5037i | decompressed standalone DCP Mach-O | temporary extraction | `4bceb55129f949085baf198f923054599f4f40821af7feb2e7777b84602b020c` |

The standalone DCP image is a separate arm64e firmware image. The new
`IOMFB` strings are in the kernelcache's embedded
`com.apple.iokit.IOMobileGraphicsFamily-DCP` kext, not in that standalone
firmware member. The code audit therefore uses the kernelcache kext slice.

## Three-way delta

The local three-way function matcher reported:

| Comparison | Result |
|---|---:|
| Common DCP functions across all three builds | 1 matched anchor |
| Function bodies in 24A446 | 800 |
| Function bodies in 24B119 | 800 |
| Function bodies in 24C5037i | 803 |
| 27.3-only candidate body changes after A/B filtering | 23 |
| Candidates with an explicit new bounds guard | 1 |

The 23 candidates were dumped from the 24C5037i kernelcache with
`/path/to/sptm-resources/lab/kc/func_dump.py` and checked for:

- `copyin`, `copyout`, `copyinstr`, or equivalent variable copies;
- a destination derived from a caller register or a DCP-supplied address;
- an attacker-sized allocation without a checked bound;
- variable indexed stores whose index is not bounded before use;
- a new user-data-as-address operation; and
- an indirect call whose target or receiver is directly selected by the
  changed input.

The 23 candidates are not a proof about every indirect implementation behind
a virtual call. They are the complete changed-body set emitted by the local
three-way matcher for this DCP kext.

## New 27.3 paths

### `_task_lock` initialization

The new string `"%s: Couldn't create _task_lock"` is referenced from the
initialization body at `0xfffffff009b9c6ec`. The body creates the internal
task lock and stores the returned object in the DCP object. Its other stores
initialize fixed fields and arrays in that object. No caller address, caller
length, `copyout`, or user-data-as-address operation appears in the body.

This is an initialization diagnostic, not a read or write primitive.

### PBL/SCL capture-property path

The new `iomfb_capture_scl_buffer` property is read in the 24C5037i start
path at `0xfffffff009b9cd38`. The relevant sequence is:

```text
getProperty("iomfb_capture_scl_buffer", &count, 4)
if count == 0: skip
if count >= 1001: count = 1000
bytes_a = 32 * count
bytes_b =  4 * count
allocate(bytes_a)
allocate(bytes_b)
```

The property value is copied into a local four-byte stack slot. The code then
caps it to `1000` before calculating either allocation size. The resulting
buffers are stored in fixed fields of the DCP object. On allocation failure,
the code releases the internal buffers and clears the fields. There is no
caller-provided destination, no variable `copyout`, and no direct use of the
property value as an address.

The new PBL strings are therefore telemetry/debug output around a bounded
internal allocation path. The `site.uint8_t *` and `site.uint32_t` strings did
not have an ADRP-plus-ADD code reference in the scanned DCP text; they do not
identify an additional data path.

### SCL capture worker

The new `IOMFB: SCL r%u: pixel ...` string is used by the body at
`0xfffffff009badaa8`. Its inputs are internal DCP objects. The body builds
internal pointers from the object bases, runs fixed four-entry and six-entry
loops, updates internal state records, and calls the existing DCP logging and
display-timing helpers. The indexed stores use the loop counters that are
bounded by those fixed loop conditions. The function does not receive a user
pointer or a caller-supplied length, and it contains no `copyout` or
variable-length copy.

This is a clean static negative for direct arbitrary R/W in the SCL capture
worker. It does not make the worker a device-side reachability proof because
27.3 is not installed on MiPhone.

### Async remap completion path

The new message
`Async remap skipped, swap %u was released or completed before its remap ran`
is used by `0xfffffff009bb0220`. The body:

1. checks an internal object flag;
2. invokes an internal callback through a PAC-authenticated vtable;
3. reads the swap identifier from the internal callback object;
4. logs the fixed message when the callback returns `0xe00002eb`; and
5. returns the existing status path.

The function writes no caller buffer and does not turn the swap identifier or
callback result into an address. The callback registration/reference is
internal DCP machinery. The unresolved callback implementation remains a
residual indirect-provider question, not a demonstrated primitive.

## Explicit new bounds guard

The only candidate that the three-way matcher classified as an explicit new
upper-bound guard is:

```text
24B119: 0xfffffff009ae514c
24C5037i: 0xfffffff009bad840
```

The 24C5037i body rejects `w2 < 4` before using the bounded index. It then
uses the index in fixed internal object tables and fixed state fields. The
fallback address is the compiler's PAC/poison path when the scaled index does
not fit the signed-width check. The body has three direct internal DCP
callers:

```text
0xfffffff009bae7b0
0xfffffff009baea7c
0xfffffff009baeee4
```

No caller-provided address, copy length, or direct user buffer is present in
the body. This change is hardening/bounds behavior, not a new R/W sink.

## Other 27.3-only candidate classes

The remaining candidate bodies fall into the following observed classes:

| Class | Observed behavior | Direct R/W result |
|---|---|---|
| Object and power-state updates | fixed stores to DCP object fields and internal records | clean negative |
| Bounded table dispatch | `w2 <= 0xbd` checks, fixed `0x38` table stride, PAC poison fallback, indirect internal calls | clean negative in the changed bodies; table providers remain indirect residuals |
| Fixed structure copies | fixed `0x38`-byte records copied between internal pointers | clean negative for caller-controlled destination/length |
| List and callback state | internal pointer-list updates and vtable calls | clean negative for direct R/W; indirect providers remain open |
| Async remap logging | fixed log and internal status cleanup | clean negative |

The two fixed-structure copy bodies at `0xfffffff009ba9884` and
`0xfffffff009ba98bc` use internal source/destination registers and fixed
field offsets. No variable length, user pointer, or `copyout` is present.
The table-dispatch bodies at `0xfffffff009b9f8f8` and
`0xfffffff009b9fa4c` use bounded indexes and internal constant tables.

## Verdict

**Clean static negative for direct arbitrary kernel R/W in the reviewed
27.3-only DCP delta.** The changed bodies show no attacker-selected kernel
destination, attacker-selected value, unbounded copy length, direct copyout,
or user-data-as-address operation. The PBL property is capped before
allocation, the SCL path is an internal fixed-table worker, the async path is
an internal callback/status path, and the explicit new index guard tightens a
bounded internal table access.

This does **not** establish that the whole DCP subsystem is safe, and it does
not close G1. The following remain later-investigation items:

- unresolved virtual implementations behind the changed DCP slots;
- indirect callback and table-provider provenance;
- privileged or non-app DCP callers; and
- the known AppleCLCD2 zero-range DMA-mapping denial of service, which remains
  a DoS and has not produced a kread or kwrite primitive.

No device test was justified for this delta because the relevant build is not
installed and the device must not be flashed. The present result is a clean
negative for the reviewed static delta, not a device-side positive or a
general claim that no kernel R/W exists.

