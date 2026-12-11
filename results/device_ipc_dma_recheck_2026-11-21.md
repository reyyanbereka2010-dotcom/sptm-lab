# IPC and DMA-oracle recheck — 2026-11-21

**Device:** MiPhone, iPhone SE 3 / `iPhone14,6`, iOS 27.0.1 / `24A446`  
**App:** `com.sptm-lab.SPBYHelper2`, uid 501

## IPC request-table race

The fresh helper container reported:

```text
portcount: table_size=2048 in_use=169 headroom=1879
burst_needed: 2007 ports to reliably trigger grow
```

The bounded run was:

```text
ipc1race 20 4 site2
```

Observed counters:

```text
entry-table grows completed=38 rounds=410 final_size=34133
alloc: ok=5797576 fail=0
notify: register_ok=3438494 cancel_ok=3435459
sparm: arm_rounds=17777 {0x10000004:17777}
kr=0 count=3456271
kr=0xf count=2436
survived=yes
```

No kernel abort or panic was observed. This is a null result for this bounded
schedule. It is not promoted to a safety negative because the oracle is a
panic or fixed-side trap, and neither occurred.

## Designed DMA-write oracle

The bounded run was:

```text
race 2 1 noCopyDrain 16 128
```

The real DMA preflight was refused before the campaign began. Metal returned
`MTLCommandBufferErrorDomain Code=7`,
`kIOGPUCommandBufferCallbackErrorBackgroundExecutionNotPermitted`, because the
helper was backgrounded. No stub DMA fallback ran, no stale mapping was
formed, and no structured readback or write oracle was reached.

This is a harness-gated result, not a clean negative. The arm remains open for
a foreground device run.

## Post-run identity

`krwprep status` remained target proof `CLOSED`, kread backend `NONE`, kwrite
backend `NONE`, uid/euid/gid `501/501/501`. `uid0` returned `EPERM` and left
the process at uid 501.
