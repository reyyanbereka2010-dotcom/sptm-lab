# IOSurfaceRoot selector 19 static closure — 24A446

## Scope

The reachability map recorded `IOSurfaceRoot` selector 19 as an unprivileged
success path with variable struct input. This pass traces its exact table-A
handler to determine whether it reaches the stale-notification/UAF code at
`0xfffffff009c5c1c0` or supplies a kernel write sink.

## Exact dispatch

Table A entry 19 is:

```text
handler: 0xfffffff009c5fa04
scalar input: 0
struct input: variable
scalar output: 0
struct output: 0
async: no
```

The handler performs only these checks before its final call:

```text
ldr  w9, [x2,#0x38]        ; copied input length
cmp  w9, #0x1ff
b.ls continue
ldr  x8, [x2,#0x40]        ; copied pointer
cbz  x8, continue
ldr  x8, [x2,#0x30]        ; inline/descriptor bytes
cmp  x8, #0
ccmp w9, #0, #4, ne
b.eq error
sub  w9, w9, #1
ldrb w9, [x8,w9,uxtw]      ; one bounded byte read
cbnz w9, error
```

On the accepted path it calls the runtime-resolved island at
`0xfffffff009c7059c` with a fixed kernel string as `x0`, then returns zero.
The user-derived pointer and length are not forwarded to that call and there
are no stores through them. The only stores in the handler are to its local
stack frame.

## Relation to the UAF path

The stale-notification insertion site is
`0xfffffff009c5c1c0`; selector 19 does not call it directly or pass an object
that reaches it. The handler's only dynamic call is the unrelated runtime
island, and the input is reduced to a single final-byte predicate before that
call.

## Verdict

Selector 19 is a real reachable driver method, but on 24A446 it is a bounded
validation/status path, not a kernel read/write primitive and not a route into
the IOSurface notification UAF. No device run is justified while MiPhone is
unavailable; the existing successful selector-19 result remains consistent
with this static closure.
