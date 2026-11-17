# IOSurfaceRoot selector 13 static closure — 24A446

## Scope

Selector 13 accepts no input and copies a 40-byte record to the caller. The
record's final 64-bit field initially looked like a possible kernel-pointer
disclosure because it is copied from surface offset `+0xc8`. This pass traces
the field's writers and resolves that ambiguity.

## Handler

Table-A selector 13 is `0xfffffff009c5f8dc`, with a 40-byte structure output.
The handler copies:

```text
surface + 0xac  -> output + 0x00 (8 bytes)
surface + 0xb8  -> output + 0x08 (16 bytes)
surface + 0xc8  -> output + 0x18 (8 bytes)
UC      + 0x126 -> output + 0x20 (masked flag)
constant 1      -> output + 0x22
constant 0x28   -> output-size word
```

## Field provenance

The surface initializer at `0xfffffff009c58240` sets:

```text
surface + 0xac = 0x7fffffff, 0x7fffffff
surface + 0xb8 = 0x7fffffff, 0x7fffffff
surface + 0xc8 = 0x000000007fffffff
```

The update helper at `0xfffffff009c5b0d0` compares the existing `+0xc8` value
with a 32-bit caller-derived limit and stores the smaller 32-bit value. Thus
`surface+0xc8` is a bounded size/limit field, not a pointer. The analogous
copy helper at `0xfffffff009c63488` confirms the same record layout.

## Verdict

Selector 13 is a reachable metadata getter, but its output is composed of
bounded surface geometry/limits and a flag. It does not disclose a kernel
pointer, read arbitrary kernel memory, or write kernel memory. No device run is
needed to classify it as a kread/kwrite primitive; a live output dump would
only confirm the already-resolved field layout.
