# Where a kernel write could sit — 24A446 re-pass (2026-11-05)

Static only. No device run. Claims labeled. This does not add a working kernel write.

## Could an app get a kernel write from here?

| Place | Looked before? | This pass | Could it be the missing write? |
|-------|----------------|-----------|--------------------------------|
| `copyin` (420 sites) | Yes | Ghidra 416 BL; 15 mem len/dst; each traced site capped or alloc-matched | **No** [O] |
| `copyinstr` (44) | Yes | Non-const maxlen is a kernel cap or same-size alloc | **No** [O] |
| IPC Site2 `0xa215050` | Yes | Store uses pre-check pointer `x12`; 13 callers; sample index is `[obj+0xc]`, skip if 0. Phone `ipcfuzz` did not fire | **Shape only** [O]. Not a proven write. Not enough for uid 0 |
| IPC sibling `0xa21475c` | Scanner only | Mixed: some stores use the checked pointer, one `str` still targets the pre-check address | **Same family** [O]. Not proven from the app |
| IPC sibling `0xa21482c` | Scanner only | Load/store after `csel` uses the checked register | **Check is wired** [O] |
| NECP TLV `0xa507dec` | Yes | `cmp` remaining vs claimed length, `b.lo` reject @ `0xa508238` | **No** on that walker [O]. MPTCP reach still [I] |
| IOKit dispatch tables (`kctriage`) | Yes (per-kext audits) | `handler_scan`: 4 rows, all the same ANE sel 1 (2 indexed stores, 68 bound ops) plus AppleFirmwareKit sel 1 (1 indexed store) | ANE already closed clean at depth 5 [O]. FirmwareKit is one indexed store with bound ops — not a new primitive |
| IOSurface / JPEG / IMF / AVE | Yes | No new store past a declared size in this pass | **No** demonstrated write [O]. Races and AVE counts stay [I] |
| decmpfs 113910 | Yes | Read leftover only | **No** (read) [O] |
| SPTM / TXM / iBoot in the IPSW | Yes | SPTM has 0 `copyin`. Not an app syscall | **No** for uid-501 kernel write [O] |
| SPTM TOCTOU §4D/§4E | Yes | 0 structured PTE hits on device (prior) | **Design path**, not a write yet [O] |
| Stage C `:5350` | Yes | `errNoKernelPrimitive` | Plumbing, not the write [O] |

## Bottom line

Every place that can put app bytes into the kernel was opened again. The only store that ignores its own size check is the port-table family (`0xa215050`, and a sibling store at `0xa21475c`). That is still not a kernel write the app has fired, and it is not “pick address and bytes.” The empty slot on the path to uid 0 is still empty.
