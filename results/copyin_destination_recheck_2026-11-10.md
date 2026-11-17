# Kernel `copyin` destination recheck — A15 / 24A446

## Scope

Reran the repository's destination-classifier against the current A446
kernelcache, then disassembled every `MEM` and `UNKNOWN` result. This is a
static, non-destructive sink audit; no user-controlled kernel address was
written and no device probe was used.

Command:

```text
venv/bin/python lab/kc/copyin_dst.py --class MEM --all
venv/bin/python lab/kc/copyin_dst.py --class UNKNOWN --ctx 12 --all
```

## Inventory

```text
copyin call sites: 420
REG: 83  REGDEF: 34  STACK: 290  UNKNOWN: 7  MEM: 6
```

The six `MEM` sites are the same previously triaged BSD/socket/NECP
families. The seven `UNKNOWN` sites are:

| Site / containing function | Exact destination interpretation | Grade |
|---|---|---|
| `0xfffffff00a22a418` → `0xfffffff00a3acec0` | Five-instruction tail wrapper into the common copy helper; no independent destination or length computation. | Wrapper, not a sink. |
| `0xfffffff00a3b1290` / `0xfffffff00a3b0f94` | `pmap_cpu_windows_copy_addr` path. The surrounding code validates the 16-KiB window/range and uses internal pmap-window state. | Internal pmap buffer; no caller-selected address. |
| `0xfffffff00a52a2dc` / `0xfffffff00a52a0dc` | `necp_client_add` copies from the client record's user pointer into a kernel allocation. The input length is checked before allocation and the allocation is fixed at `0x8004` bytes. | Normal user→kernel copy; no arbitrary destination. |
| `0xfffffff00a6ff524` / `0xfffffff00a6ff48c` | Fixed `0x2000`-byte copy into the newly obtained kernel buffer, followed by internal registration. | Fixed-size internal buffer. |
| `0xfffffff00a7669f4` and `0xfffffff00a766b38` / `0xfffffff00a7669d8` | First copy uses a validated internal window; second checks `count <= 0x3ff`, allocates `count+1`, then copies from the user pointer into that allocation. | Bounded allocated destination. |
| `0xfffffff00a7c3ce4` / `0xfffffff00a7c3c98` | Wrapper after `x0+x2` overflow/range checks; tail-calls the common copy helper. | Range-checked wrapper. |
| `0xfffffff00a7cf594` / `0xfffffff00a7cf524` | Rejects lengths outside `[2, 0x80]`, clears a fixed `0x80`-byte local buffer, then copies into the supplied kernel-side buffer. | Bounded stack/struct copy. |

The common helper at `0xfffffff00a3acec0` itself checks the source interval,
addition wrap, address-space tag, and kernel/user copy direction before doing
the lower-level operation. Its presence explains why a destination loaded
from a register is not automatically an arbitrary kernel write.

## Verdict

This recheck found no caller-controlled kernel destination and no missing
copy-length bound among the seven unknown classifications. It does not prove
that every kernel copy path is bug-free, but it removes the remaining
classifier-generated `copyin` candidates from the KRW frontier. No MiPhone
test is justified by a normal bounded copy into a kernel-owned buffer.

