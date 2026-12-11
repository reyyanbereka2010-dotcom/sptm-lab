# IOKit type-4 selector sweep recheck — 24A446

<!--
[INPUT]: depends on the installed SPBYHelper `selsweep` command, the
        24A446 MiPhone device session, and the declared-shape IOKit tables in
        `JBApp/SSHServer.swift`.
[OUTPUT]: records exact type-4 device receipts for AppleCLCD2,
          IOMobileFramebuffer, and H1xANELoadBalancer, including pointer-output,
          output-guard, timeout, crash, and primitive classifications.
[POS]: device-side complement to the kern-rw selector audit. It distinguishes
       a completed exact schedule from a timed-out display path and does not
       convert return-code variation into a kernel read or write.
-->

## Scope

MiPhone was tested in place on iOS 27.0.1 / build `24A446`, product
`iPhone14,6`, over the existing wired helper connection. The runs used the
already-installed SPBYHelper. No iOS image was installed. No flash, restore,
update, reboot, or recovery transition was performed.

The helper's `selsweep` command opens the requested IOKit user-client type,
submits the service's declared input/output shapes under four input patterns,
checks output canaries, and records kernel-range-shaped scalar and structure
outputs. A pointer-shaped value is a lead only; this command does not
dereference a returned value and does not provide an arbitrary kread or kwrite
oracle.

## Receipts

### AppleCLCD2, type 4

Command:

```text
 selsweep svc=AppleCLCD2 type=4 secs=12 pats=4
```

Receipt:

```text
AppleCLCD2: type 4 client=?-536870206, 85 shapes, 484 calls, 55 reached
sel 0: si=3 st=0 so=0 sos=0 -> 0xe00002c7 (4p)
sel 1: si=3 st=0 so=0 sos=0 -> 0xe00002c7 (4p)
sel 4: si=0 st=0 so=1 sos=0 -> 0x00000000 (4p)
sel 5: * si=0 st=1760 so=0 sos=0 -> 0xe00002bc,0xe00002c1 (4p)
sel 6: si=3 -> 0xe00002e3
sel 7: scalar output -> 0
sel 8: scalar output count 2 -> 0
sel 47: si=4 -> 0xe00002bc (3p)
sel 48: si=2 so=1 -> 0xe00002bd,0xe00002c8 (3p)
sel 49: -> 0
sel 56: st=156 -> 0
sel 57: -> 0
sel 58: -> bad arg
total calls: 484
```

The complete receipt contained no `KPTR` line and no `GUARD=` line. The
pattern-sensitive selectors 5 and 48 changed only ordinary IOKit return codes.
The completed schedule is a clean negative for kernel-pointer-shaped output,
an output-buffer overrun, and an app-visible arbitrary kernel R/W primitive.
It does not close other display-provider routes or the previously observed
state-dependent selector-6 hang under other input schedules.

### IOMobileFramebuffer, type 4

Command:

```text
 selsweep svc=IOMobileFramebuffer type=4 secs=12 pats=4
```

The SSH transport returned `ssh: command timed out` with exit status 124 after
the 90-second wrapper window. No digest and no completed-call count were
returned. A follow-up `id` command answered as uid/euid/gid `501/501/501`, and
CoreDevice still reported MiPhone connected, paired, wired, booted, and on
24A446. This is an interrupted/inconclusive run, not a clean negative and not
a positive. The exact type-4 IOMobileFramebuffer schedule remains open.

Selector isolation narrowed the behavior:

```text
 selsweep svc=IOMobileFramebuffer type=4 sel=0 pats=1 secs=4
   15 calls, 1 reached, sel 0 -> 0xe00002c7

 selsweep svc=IOMobileFramebuffer type=4 sel=6 pats=1 secs=4
   2 calls, 1 reached, sel 6 -> 0x00000000

 selsweep svc=IOMobileFramebuffer type=4 sel=6 pats=4 secs=4
   no output before the local SSH wait was interrupted after the same
   silent nonzero-pattern hang was observed
```

The first two isolated cells completed without a `KPTR` or `GUARD=` line. The
four-pattern selector-6 isolation reproduced the silent hang seen in the full
run. The helper still answered a subsequent `id` request as uid 501. This
localizes the unresolved behavior to the selector-6 nonzero-pattern path, but
does not establish a memory-safety fault or a kernel R/W primitive.

### H1xANELoadBalancer, type 4

Command:

```text
 selsweep svc=H1xANELoadBalancer type=4 secs=12 pats=4
```

Receipt:

```text
H1xANELoadBalancer: type 4 client=?-536870206, 36 shapes, 144 calls, 8 reached
sel 0: * si=0 st=136 so=0 sos=136 -> 0x00000000,0xe00002f0 (4p)
sel 0: si=20 st=0 so=0 sos=0 -> 0xfffffecd (4p)
sel 1: si=0 st=0 so=0 sos=0 -> 0x00000000 (4p)
sel 1: si=20 st=0 so=0 sos=0 -> 0xfffffecd (4p)
sel 5: si=1 st=2088 so=1 sos=0 -> 0xe00002f0 (1p)
sel 6: si=0 st=2088 so=0 sos=0 -> 0xe00002f0 (1p)
sel 9: si=0 st=520 so=1 sos=0 -> 0xe00002e2 (2p)
sel 10: si=1 st=0 so=0 sos=0 -> 0x00000000 (4p)
total calls: 144
```

The receipt contained no `KPTR` line, no `GUARD=` line, no panic, and no
transport failure. The completed schedule is a clean negative for the tested
type-4 declared shapes. The timeout-style return `0xe00002f0` is not itself a
memory-safety or kernel-write signal.

## Verdict

The completed AppleCLCD2 and H1xANELoadBalancer type-4 schedules add scoped
clean negatives. The IOMobileFramebuffer type-4 schedule remains an open
device-side lead because the helper timed out before producing a receipt.
Nothing in these runs establishes an attacker-selected kernel address, a
caller-selected kernel write value, arbitrary kread, or arbitrary kwrite.

