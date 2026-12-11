# ANE symbolIndex kernel write — localized and both-build verified on MY images (24A446 vs 24B119)

<!--
[INPUT]: lead from kindmops: https://github.com/Ping-2o/duper-cves (11_kext_oob, CVE-2026-84494/112696);
         lab/kc/kernel-24A446.decompressed and lab/kc/kernel-24B119.decompressed (com.apple.driver.AppleH11ANEInterface);
         lab/kc/ane_site_diff.py (new: __func__-string localization + adrp+add raw decoder).
[OUTPUT]: this receipt; lab/tmp_work/ane_site_diff.json + per-function key-line dumps.
[POS]: first instruction-level-verified kernel-write site on the pinned build. The device
       build is the VULNERABLE side; the comparison build carries the fix.
-->

Date: 2026-11-28
Device: MiPhone, iPhone14,6, iOS 27.0.1 `24A446` — **vulnerable side**
Fixed side: `lab/kc/kernel-24B119.decompressed` (27.2), same kext family
No device operation was performed for this receipt.

## 1. Lead and independent verification

The lead is the ANE symbol-index family documented for iPhone17,5/24A435→24B115 in
[duper-cves 11_kext_oob](https://github.com/Ping-2o/duper-cves) (CVE-2026-84494
"write kernel memory", CVE-2026-112696 "corrupt kernel memory"). Nothing below is
quoted from that repo: every address is re-localized on **my** iPhone14,6 images by the
kext's own `__func__` strings (`processInputBufferMappingInfo`,
`processOutputBufferMappingInfo`), and every claim is read out of my disassembly.

Localization instrument: `lab/kc/ane_site_diff.py` — adrp+add raw decoder + string xrefs
+ function bounding. Two of my own decoder defects were caught during the work: the
computed adrp page was masked to 48 bits, which corrupts iOS kernel VAs (found by
self-test against a known pair), and an inverted dict swapped name/VA keys. Both fixed
before quoting any result.

## 2. The site [O]

`com.apple.driver.AppleH11ANEInterface`, pinned build 24A446:

| function | entry | symbolIndex load | storeback |
|---|---|---|---|
| `processInputBufferMappingInfo` | `0xfffffff0089cef8c` (358 insns) | `ldr w22, [x10]` @ `0xfffffff0089cf050` | `str w22, [x12]` @ `0xfffffff0089cf3d0` |
| `processOutputBufferMappingInfo` | `0xfffffff0089cf524` (354 insns) | (twin) | `str w22, [x12]` @ `0xfffffff0089cf958` |

Vulnerable sequence (input function):

```asm
0xfffffff0089cf050  ldr   w22, [x10]        ; symbolIndex from the program's mapping record
0xfffffff0089cf094  cmp   w8, w22           ; EQUALITY with record field [x23,#4], b.ne skips — NOT a bound
0xfffffff0089cf0fc  lsl   x10, x22, #9      ; symbolIndex * 0x200
0xfffffff0089cf100  cmp   x10, w10, sxtw    ; PAC overflow idiom only (traps on address overflow)
0xfffffff0089cf104  add   x11, x9, w10, sxtw  ; [obj+0x40] + idx*0x200   (OOB read path)
0xfffffff0089cf118  lsl   x10, x22, #4      ; symbolIndex * 16
0xfffffff0089cf120  add   x12, x9, w10, sxtw  ; [obj+0x20] + idx*16      (OOB read path)
0xfffffff0089cf3d0  str   w22, [x12]        ; STOREBACK through the unchecked index
```

Fixed sequence (24B119, entry `0xfffffff008a0c458`):

```asm
0xfffffff008a0c4f8  ldr   w19, [x10]        ; symbolIndex
0xfffffff008a0c4fc  ldr   w8, [x22, #0x48]  ; totInputBuffers
0xfffffff008a0c500  cmp   w19, w8           ; <<< the check Apple added
0xfffffff008a0c504  b.hs  #0xfffffff008a0c8cc ; -> error path (logging + abort)
```

24B119 also adds a second gate (`cmp w10, #0xff; b.hs` @ `0xfffffff008a0c868`, the
procedure-count family) and the twin gate in the output function
(`b.hs` @ `0xfffffff008a0cbcc`, `0xfffffff008a0cf24`); function sizes grow
358→434 and 354→430 insns. The H11 error path's log wording differs from the H16
string cited in the lead repo, which is why the H16 marker string is absent in my
24B119 kext — the disassembly, not the string, is the evidence.

## 3. Primitive shape [I from O]

The mapping-record `symbolIndex` is supplied by the ANE program (a compiled artifact the
app submits with a CoreML model). On 24A446 it reaches:

- a 32-bit kernel write of the index value itself at `[obj+0x20] + symbolIndex*16`
  (storeback), and
- OOB reads at `[obj+0x20] + symbolIndex*16` and `[obj+0x40] + symbolIndex*0x200`,

with no index-vs-count check; the sxtw/csel pairs only trap address-computation
overflow. Index is 32-bit, so the store's reach is table-base ± (2^31/16) bytes in
16-byte granularity, value = the index.

What is NOT yet established: reachability and a trigger. No compiled ANE program
artifact exists in this workspace, so the mapping-record field has not been mutated,
and no store has been issued on the device. `address_select_implemented` stays `[]`.

## 4. Next steps (with the no-reboot constraint)

1. Host-side: locate `programLoadFromMachoFile` / `makeKernelCopyOfProgramInfo` on
   24A446 (`__func__` strings in the same kext) and pin the mapping-record layout
   (record stride, symbolIndex offset).
2. Build a minimal CoreML model on the host, compile for ANE, and find the mapping
   record inside the compiled artifact; mutate `symbolIndex`.
3. Device: load the mutated model from the helper app. **Panic risk is real** — an
   index landing in kernel text/read-only memory faults (panic = reboot, forbidden by
   the operator's rule), so the first device oracle must pick an index that lands in a
   writable, observable kernel location, or use the OOB-read path first.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/ane_site_diff.py --out lab/tmp_work
cat lab/tmp_work/24A446_processInputBufferMappingInfo.asm
```
