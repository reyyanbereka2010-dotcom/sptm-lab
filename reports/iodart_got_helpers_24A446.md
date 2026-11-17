# IODARTFamily GOT helpers (24A446 kernelcache) [O]

Resolved with `lab/kc_got_resolve.py` against `lab/kc/kernel.decompressed` (chained fixups, format 8).

## Stub call sites

Both helpers are **GOT stubs** at the tail of IODARTFamily `__TEXT_EXEC`:

| Stub VA | GOT slot | Resolved target | Notes |
|---------|----------|-----------------|-------|
| `0xfffffff00994ab54` | `0xfffffff007ff5c60` | `0xfffffff00aa91ba0` | auth chain, level 0 |
| `0xfffffff00994ae54` | `0xfffffff007ff5de0` | `0xfffffff00a3c9c64` | auth chain, level 0 |

Disassembly pattern (both): `adrp x17, …; add x17, #imm; ldr x16, [x17]; braa x16, x17`.

## Symbolication [O partial]

| Target | Segment | Disasm head |
|--------|---------|-------------|
| `0xfffffff00aa91ba0` | `com.apple.kernel` `__TEXT_BOOT_EXEC` | Long **NOP sled** at resolved VA — likely PAC/auth trampoline landing pad, not the logical helper body |
| `0xfffffff00a3c9c64` | `com.apple.kernel` `__TEXT_EXEC` | Real code: `lsr x0, x10, #0xe` (PA-style shift), `bl #0xfffffff00a39608c`, `cmp w8, #0x16` — **page-size / pmap-class helper [I]**, not a string name yet |

Callee **`0xfffffff00a39608c`** [O]: `ubfiz x8, x0, #0xe, #0x20` then range-check against two globals from `0xfffffff007bf4df0/df8`; on success calls `#0xfffffff00a3a9398` and compares `[result+0x14]` to **`0x534b494f`** (`"IOSK"` ASCII). **Not IODART-specific naming** — shared kernel PA/page-metadata path [I].

Tooling: `lab/kc_got_resolve.py`, `lab/kc/disasm.py`.

Encoded symtab still **unidentified**; no Apple symbol string pinned for either target.

## §10.4 status

GOT **VA resolution** + first disasm: **done [O]**. Human-readable **symbol names**: **open**.

> **Update 2026-11-16:** the target-disasm half above is superseded — see `reports/iodart_got_bind_decode_24A446.md` (edges are 27.2-image; `0xa3c9c64` disasm above is 24A446 content; tool recreated at `lab/kc_got_resolve.py`).
