# Store lead `0xfffffff0082f2888` — index provenance measured, not statically resolvable

<!--
[INPUT]: lab/kc/va_disasm.py (function window), lab/kc/indirect_calls.py Image/segments/slots
         (reference search over 256 filesets), lab/kc/kernel-24A446.decompressed.symbols.json
         (12,771-entry name map), the com.apple.kernel fileset load commands (LC_UUID, LC_SYMTAB).
[OUTPUT]: this receipt; lab/tmp_work/kernel_uuid_24A446.txt; kern rw/krw_pin.json
          store_hunt.open_lead + symbol_map.ios_symbols.
[POS]: round-9 record of the only store-site lead that is not closed, with the exact
       measurements that bound it and the one input that would close it.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`; image `lab/kc/kernel-24A446.decompressed`
No device operation was performed for this receipt.

## 1. The site [O]

Function entry (nearest preceding `pacibsp`): `0xfffffff0082f2548`, fileset
`com.apple.driver.AppleARMPMU`, `__TEXT_EXEC` vm `0xfffffff0082de700`, file `0x12da700`,
size `0x15710`. The function's own file offset is `0x12ee548`.

```asm
0xfffffff0082f2548  pacibsp
0xfffffff0082f256c  mov      x23, x2            ; arg2
0xfffffff0082f2570  mov      x20, x1            ; arg1
0xfffffff0082f2574  mov      x19, x0            ; this
0xfffffff0082f2588  ldrb     w8, [x0, #0x1e4]
0xfffffff0082f258c  tbz      w8, #1, 0xfffffff0082f2648
...
0xfffffff0082f2648  add      x21, x19, #0x1c0   ; x21 = this + 0x1c0
0xfffffff0082f264c  mov      w27, w20           ; index = arg1 (zero-extended)
...
0xfffffff0082f286c  lsl      x9, x27, #3
0xfffffff0082f2874  cmp      x9, w9, sxtw       ; passes only while x27 < 2^28
0xfffffff0082f2878  add      x8, x21, w9, sxtw
0xfffffff0082f287c  add      x16, x21, x9
0xfffffff0082f2880  movk     x16, #0x2bad, lsl #48
0xfffffff0082f2884  csel     x8, x8, x16, eq    ; poison 0x2bad... when x27 >= 2^28
0xfffffff0082f2888  str      x23, [x8]          ; destination = x21 + 8*x27, value = arg2
```

When `[this+0x1e4]` bit 1 is set, `x21` is instead the return of `bl 0xfffffff0082f3c50`
called with `x0 = 0xfffffff00ae529c8`, which the name map records as
`AppleARMPMUPowerSource::gMetaClass`. The same index drives `strb wzr, [x19+0x1b6+x27]`
(`0xfffffff0082f27d8`) and `strb wzr, [x19+0x1b2+x27]` (`0xfffffff0082f27f4`).

What the site would be **if** `x1` were attacker-controlled [I]: a forward-only relative
store, `x21 + 8·x27` for `x27 ∈ [0, 2^28)`, i.e. up to +2 GiB from the base, with the
stored value fixed to the third argument (a kernel pointer in a registration-shaped
method). `x27 ≥ 2^28` stores through the poison value `0x2bad…` — a crash, not control.
That is weaker than an arbitrary write even in the best case.

## 2. Where `x1` comes from — reference search, all forms, zero hits [O]

| form searched | scope | hits |
|---|---|---|
| direct `bl`/`b` to `0xfffffff0082f2548` | executable segments of all 256 filesets (raw encoding scan) | 0 |
| 8-byte slot, low 48 bits = VA | whole kernelcache | 0 |
| 8-byte slot, low 32 bits = `0x12ee548` (file offset) | whole kernelcache | 0 |
| 8-byte slot, low 32 bits = `0x1198e58` (offset − fileset header) | whole kernelcache | 0 |
| 8-byte slot, low 32/30 bits = `0x12e6548` (VA − kernel `__TEXT` base) | ARMPMU and kernel data segments | 0 |
| decoded GOT slots `img.slots("com.apple.driver.AppleARMPMU")` | 101 targets | not present |
| `adrp xN, 0xfffffff0082f2000` + `add xN, xN, #0x548` | all executable text | 0 |
| `movz Xn, #0x2548` (hw = 0) | all executable text | 0 |
| raw 4-byte word of `0x12ee548` or of the VA's low 32 bits, any alignment | whole kernelcache | 0 |

The chain format was confirmed from ARMPMU `__DATA_CONST` samples such as
`0x80113a87038b0d0c` (low 32 bits = whole-file offset), so the slot search used the right
encoding. The 12,771-entry name map has no entry for the function; its nearest named
neighbours are `AppleARMPMUCharger::AppleARMPMUCharger` (`0xfffffff0082ee620`) and
`AppleARMPMUPowerSource::AppleARMPMUPowerSource` (`0xfffffff0082f33c8`).

Conclusion [I]: the function is either reached through a pointer built at runtime from
data that is not a stored address, or it is unreferenced in this build. Either way the
origin of `x1` cannot be established from the image. The lead stays **OPEN**; a
device-side runtime trace is not available on this build (no KDP, no reboot permitted).

## 3. iOS-side symbol sources, measured [O]

| source | measurement |
|---|---|
| `/Library/Developer/KDKs` | does not exist |
| `kernel.release.t*` dSYM on this host (`mdfind`) | none; only the macOS kernels `/System/Library/Kernels/kernel.release.t81{03,12,22,32,40}` exist, none for `t8110` |
| `com.apple.kernel` fileset load commands (27) | `LC_SYMTAB symoff=0x3fdc000 nsyms=0 strsize=1`; `LC_DYSYMTAB ilocal=iext=iundef=0`; no `LC_DYLD_EXPORTS_TRIE`; no `LC_DYLD_CHAINED_FIXUPS` |
| `lab/kc/kernel-24A446.decompressed.symbols.json` (12,771 names) | 0 entries containing `copyout`, `copyin`, `uiomove`, `copyio`, `copystr` |
| `com.apple.kernel` `LC_UUID` | `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577` (platform 2 = iOS, minos 27.0.0) |
| Apple symbol server | not queried this session |

`copyout`/`copyin`/`uiomove` therefore cannot be named on 24A446 with what is on this
machine. Naming them needs one of: the iOS 27.0.1 (24A446) Kernel Debug Kit, or a
`kernel.release.t8110` dSYM whose UUID is `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`.

## 4. User-executable next step

1. Supply the KDK for iOS 27.0.1 build 24A446, or the kernel dSYM with the UUID above,
   into the workspace (for example `lab/kdk/`).
2. I then run `lab/kc/callee_graph.py` with the real names injected for
   `copyout`/`copyin`/`uiomove`, and re-run the caller search for
   `0xfffffff0082f2548` against the dSYM's symbol table (the function is unnamed in
   every source available here).
3. A named address is necessary, not sufficient: `address_select_implemented` stays
   `[]` until a reviewed primitive accepts a caller-supplied kernel address. The store
   census (A=10, B=3, unguarded B=0) and this open lead are the current store-side state.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff0082f2548 210
~/pwnenv/bin/python lab/kc/store_taint.py --json lab/tmp_work/store_taint_24A446.json
```
