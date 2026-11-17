# 24A446 `copyin` destination recheck — 2026-11-09

Host-only recheck using the repository's `copyin_dst.py` with the project
virtual environment (`capstone 5.0.7`). The complete kernel image contains 420
`copyin` call sites:

```text
STACK=290  REG=83  REGDEF=34  MEM=6  UNKNOWN=7
```

The six `MEM` sites are:

| Call site | Current destination provenance | Assessment |
|---|---|---|
| `0xfffffff00a37dd7c` | `[x23+0x370]`, with the preceding count capped at `0x20` | kernel object field; bounded internal destination |
| `0xfffffff00a7377ac` | `[sp+0x88]` | stack destination; classifier label is a false positive |
| `0xfffffff00a75b364` | `[sp+0x10]` | helper-filled stack out-slot |
| `0xfffffff00a760114` | `[x24+0x770]` | kernel object buffer, not user-selected address |
| `0xfffffff00a7c76a4` | `[x21+0x10]`, after range checks | socket-option/mbuf-backed destination |
| `0xfffffff00a7d01ec` | `[x19+0x10]`, after range checks | `sockargs`/mbuf-backed destination |

The `copyin` destination audit therefore still finds no
`copyin(user_src, user_controlled_kernel_dst, len)` path on 24A446. No device
probe was justified by this pass, and no kernel read/write or UID-0 result was
obtained.
