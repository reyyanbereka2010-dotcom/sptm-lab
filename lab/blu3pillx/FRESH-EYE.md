<!--
[INPUT]: depends on the pinned 23E254 iPhone17,5 kernelcache
         (sha256 d9af6bcbbd3e00675f36899b7d92ebf87561bc32ebb38c1522279caa99a730a8),
         the IOSurfaceRootUserClient dispatch tables, and the on-device
         receipt run4.log.
[OUTPUT]: independent verdict on the Blu3P1llXscap3 v13.1 code path: the
          selector-50/51 "kread/kwrite" is a bounded keyed blob store.
[POS]: per-app evidence for lab/blu3pillx. It answers the v13.1 assumption
       directly and does not reuse the earlier repo conclusions.
-->

# Blu3P1llXscap3 v13.1 — fresh-eye audit

Device: iPhone 16e, `iPhone17,5`, iOS `26.4.1`, `23E254`, arm64e.

## Verdict

The v13.1 path cannot produce kernel read/write or root. Selectors 50 and 51
are a keyed blob store with a fixed slot count and a fixed maximum size. The
store copies the caller's structure input into a fresh kernel allocation and
returns it on get. It never accepts a caller-supplied kernel address.

## Evidence 1 — on-device receipt

`run4.log`, launched on the target device:

```text
[PHASE 1] Getting kernel leak...
[+] IOSurfaceRoot: 0x4843
[=] sel17 async accepted (#1) at groom #0
[=] ECHO: rb[0x20] = our own input 0xfffffe003a354000 — not kernel memory
[=] sel17 async accepted (#2) at groom #1
[=] ECHO: rb[0x20] = our own input 0xfffffe0050098000 — not kernel memory
[=] sel17 async accepted (#3) at groom #2
[=] ECHO: rb[0x20] = our own input 0xfffffe0037a28000 — not kernel memory
[PHASE 2] Calculating KASLR...
[-] No kernel pointers!
[VERDICT] ECHO ONLY — NOT A PRIMITIVE
```

The value at `rb+0x20` is the address the app itself passed in
`fake[0x20..0x27]`. A kernel-derived read cannot return the caller's own
pointer in that field for three different groomed addresses.

## Evidence 2 — selector dispatch (23E254)

`IOSurfaceRootUserClient::externalMethod` at `0xfffffff009f03b48` selects one
of two 60-entry tables with `[this+0x127]` bit0:

- `0xfffffff0081824b8` (bit0 = 0)
- `0xfffffff008182e18` (bit0 = 1)

Records are `0x28` bytes. In both tables selectors 50 and 51 resolve to the
real handlers, not the table-B stub:

| sel | handler |
| --- | --- |
| 50 | `0xfffffff009eff7fc` |
| 51 | `0xfffffff009eff830` |

## Evidence 3 — handler semantics

Selector 50 rejects `structureInputDescriptor` (`[args+0x40]`), then calls
`0xfffffff009f05140(this, key, n, size, data)`:

```text
0x9f05140: x22=x2 (slot), x21=x3 (size), x20=x4 (source)
           bl 0x9f03ed0            ; lookup object by scalar key
           bl 0x9ef1fcc            ; store
```

`0x9f03ed0` locks `[this+0xd8]` and resolves the key through the object
dictionary at `0x9f03d74`. The key is a scalar `uint64`, not an address.

`0x9ef1fcc` enforces the bounds:

```text
cmp x1, #4        ; slot index must be <= 4
b.hi reject
cmp x2, #0x400    ; size must be <= 0x400
b.hi reject
cbz x3, reject    ; source must be non-null
...
add  x8, x20, #0x1b0
add  x9, x20, #0x200
subs x9, x9, x8   ; 0x50 bytes of slot array
...
lsl  w10, w21, #4 ; slot * 0x10
ldr  x0, [x24]    ; old buffer
bl   0xad80b54    ; free it
mov  x0, x22
bl   0xad80a24    ; allocate size
str  x0, [x24]
bl   0xa658af0    ; memcpy(new buffer, source, size)
```

The destination is the freshly allocated buffer. The source is the IOKit
structure-input bounce buffer, already copied in by the family layer. No
caller address is dereferenced.

Selector 51 calls `0xfffffff009f051c0` → `0x9f03ed0` (same key lookup) →
`0xfffffff009f2110`, and writes the result through the structure-output
arguments. That is the same 48-byte blob coming back, which is exactly the
observed `rb+0x20` echo.

## Why the v13.1 kread cannot work

`kread(address)` builds a 48-byte fake object and passes `address - 0xd8` in
`fake[0x20]`. Selector 50 reads that field as part of the blob; it does not
interpret it. `scalarInput[1]` is the slot index (0..4), not a pointer.
Selector 15 does not turn the blob into an object: the device returns the
blob unchanged.

## What is real on this build

`AppleM2Scaler` selector 11 returns 648 bytes of a fixed kernel object
(`root16e/findings/m2scaler_selector11_bounded_read.md`). It is a real
kernel-data read, but the source is fixed by the driver and the length is
bounded. It does not select an address and does not write.

## Consequence

No audited app-reachable surface on 23E254 yields an address-selectable
kernel read or write. Root is not reachable from this code path, and the app
must not report success. The current build reports the echo and exits 0:

```text
[VERDICT] ECHO ONLY — NOT A PRIMITIVE
```

## Unresolved

- A kernel write primitive reachable from the app sandbox on 23E254 has not
  been found in the audited surfaces (IOSurfaceRootUserClient, M2Scaler,
  AGX selector map).
- Selector 17 remains at most an async-accept path; the earlier repo result
  (null-UAF DoS, no R/W) is consistent with the device behavior.
