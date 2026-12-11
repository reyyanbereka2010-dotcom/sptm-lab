# AGX `0xfffffff0082aa038` — reachability, resolved

Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Question: `com.apple.AGXG17P` function `0xfffffff0082aa038` (the app-openable
kext's function that gains a bounds/overflow guard in 26.5) — is it reachable?


> **Update:** the guarded function is now decoded. See
> `agx_002aa038_bitmap_stack_write.md`: slot 17 is the AGX submit that performs a
> single-bit OR on its own stack frame at an index Apple bounds only from 26.5 on.

## Answer

It is reachable **only through C++ virtual dispatch**. There is no direct branch
to it anywhere in the image. It is index **17** of a 47-entry vtable in
`com.apple.AGXG17P __const` at `0xfffffff007d50f30`, and that vtable is installed
into a freshly allocated object by a constructor. App-level reachability (can an
application drive the construction and the virtual call) is **not established**.

## Evidence

### 1. No direct branch (correct tool, after fixing the earlier tooling bug)

```
$ python lab/kext_callers.py <kernel> 0xfffffff0082aa038
callers of 0xfffffff0082aa038: 0
```

The earlier "no reference" result in `results/ave_avd_disp_deltas_2026-12-01.md`
was produced by a scanner that misread `kext_regions` element [1] (a file-offset
*end*) as a size, so it disassembled from the wrong offsets. That result is
superseded by this file. `kext_regions` returns
`(fo_start, fo_end, va, kext, section)`.

### 2. It is a pointer in a vtable (chained-fixup scan)

```
$ python lab/kext_callers.py <kernel> 0xfffffff0082aa038 --refs
pointer references to 0xfffffff0082aa038 (chained-fixup decode, base 0xfffffff007004000):
  1 reference(s)
  com.apple.AGXG17P  __const
      ref at 0xfffffff007d50fb8   hi32 0x8011ffe3
```

`hi32 0x8011ffe3` has bit 63 set → an **authenticated** (PAC-signed) chained-fixup
rebase; target = base + `0x12a6038` = `0xfffffff0082aa038`.

### 3. The slot sits in a 47-entry vtable

Walking outward from the slot while the neighbours decode as authenticated
function-pointer rebases into image `__text`:

```
TABLE 0xfffffff007d50f30 .. 0xfffffff007d510a0  (47 entries)
  in com.apple.AGXG17P:__const
  slot of TGT at index 17 from table start
```

The entries resolve across `com.apple.AGXG17P`, `com.apple.iokit.IOGPUFamily` and
`com.apple.kernel` `__text` — the shape of a vtable whose base-class methods live
in IOGPUFamily / kernel and are overridden in AGX.

### 4. The vtable is installed by a constructor

At `0xfffffff00830f170` the AGX vtable-install idiom materialises exactly the
table start:

```
adrp x16, #0xfffffff007d50000
add  x16, x16, #0xf20
add  x16, x16, #0x10          ; x16 = 0xfffffff007d50f30  (the vtable)
mov  x17, x0
movk x17, #0xcda1, lsl #48    ; PAC modifier
pacda x16, x17
str  x16, [x0]                ; object->vtable = signed pointer
```

The enclosing function `0xfffffff00830f130` is the constructor: it allocates a
`0x200`-byte object from an AGXG17P `__kalloc_type` zone
(`0xfffffff007d5a890`, inside AGXG17P `__kalloc_type` va `0xfffffff007d59810`),
runs an init helper, then installs the vtable. So `0xfffffff0082aa038` is a
**virtual method of that object's class**.

## What this does and does not establish

Establishes: the guarded function is a virtual method reachable through the
object's vtable; direct-call reachability is definitively zero; the method is
slot 17 of a 47-slot vtable installed by the constructor at `0xfffffff00830f130`.

Does not establish: that an application can cause the object to be constructed
and slot 17 to be invoked. That needs the class identity and the call site of the
virtual method, neither of which is recoverable from the class-name strings here
(the constructor's name operands point into a zerofill section, so they are
runtime-populated globals, not literals).

## Implication for the objective

The AGX lead is weaker than it first looked: it is a deep virtual-dispatch path
of unknown app-reachability, on top of a `kalloc_type` object. The HEVC/AVD
long-term-SPS lead (`root16e/leads.md` #1) is app-reachable with a proven parser
path and stays the primary.

