# AppleCLCD2 DCP slot `+0xa10` provider audit — 27.2 and 27.3

<!--
[INPUT]: depends on the shipped 24B119 and 24C5037i kernelcaches, the
         positional AppleCLCD2 vtable clusters, local ARM64e disassembly,
         and the 24A446 provider-route comparison.
[OUTPUT]: records whether the 27.2 or 27.3 AppleCLCD2 `+0xa10` provider
          route converts its fixed 12-byte wrapper into arbitrary kernel
          read, kernel write, or controlled DMA.
[POS]: host-only continuation of the AppleCLCD2/DCP kern-rw investigation.
       It closes the reviewed wrapper, bounded-copy, and nested callback
       argument paths. The runtime transport class remains separate.
-->

## Scope and device boundary

The 24A446 audit closed the exact installed-build AppleCLCD2 `+0xa10` route
at its downstream length gate. This follow-up checks the corresponding
AppleCLCD2 vtable cluster in iOS 27.2 / `24B119` and iOS 27.3 beta /
`24C5037i`.

The question is narrow:

> Does either newer provider route turn the common helper's fixed 12-byte
> record into a caller-selected kernel address, kernel value, or unbounded
> DMA operation?

The work was host-only. MiPhone was not installed to, flashed, restored,
updated, rebooted, or moved through recovery. No iOS image was put on the
device.

## Artifact identity

| Build | Kernelcache | SHA-256 |
|---|---|---|
| iOS 27.2 / `24B119` | `/path/to/sptm-resources/lab/kc/kernel-24B119.decompressed` | `61b0a7e7511993bed11d591654addd989da1876f95e0c34c9d8b73512a220974` |
| iOS 27.3 beta / `24C5037i` | `/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed` | `da21c56d0a2c38fc3615be26c71e17d44134f004938aa2430ca3512402818d0f` |

The symbol-stripped DCP images contain three related vtable clusters with
the same common `+0xa10` helper shape. The middle entry in each cluster is
the positional AppleCLCD2 correspondence established against the
symbol-backed 24A446 vtable:

| Build | Common helper | Middle `+0xa10` entry | Middle vtable base |
|---|---:|---:|---:|
| `24B119` | `0xfffffff009aead4c` | `0xfffffff007e888b8` | `0xfffffff007e87ea8` |
| `24C5037i` | `0xfffffff009bb40f4` | `0xfffffff007eab258` | `0xfffffff007eaa848` |

The positional identification is an artifact-comparison result. It is not
a symbol claim for the stripped 27.2 or 27.3 images.

The `+0xe8` entry in this associated middle-vtable cluster is also
decodable:

| Build | Associated `+0xe8` target |
|---|---:|
| `24B119` | `0xfffffff00a9730c4` in `com.apple.kernel` |
| `24C5037i` | `0xfffffff00aa528f4` in `com.apple.kernel` |

## Provider resolution

Both common helpers retain the same relevant contract as 24A446: they select
the object's `+0x8b0` provider, save the incoming `x1` value behind a local
stack word, pass a fixed `w3 = 0xc`, and set `w5 = 4`.

The provider implementations differ in their object-field offsets but keep
the fixed-field and fixed-mode behavior:

| Build | AppleCLCD2 `+0x8b0` provider | Field loaded | Downstream target |
|---|---:|---|---:|
| `24B119` | `0xfffffff008eeeb7c` | `ldr x0, [x0, #0x5e30]` | `0xfffffff009af4bcc` |
| `24C5037i` | `0xfffffff008fb2a90` | `mov w8, #0x8410; add x8, x0, x8; ldr x0, [x8]` | `0xfffffff009bbdfec` |

Each provider returns `0xe00002d8` when its fixed object field is absent and
sets `w6 = 0` before entering the authenticated downstream routine. Neither
provider replaces the common helper's 12-byte length with a caller-selected
length.

## Downstream wrapper and transport record

The 27.2 downstream routine begins at `0xfffffff009af4bcc`. The 27.3
counterpart begins at `0xfffffff009bbdfec`. Their relevant bodies are
structurally identical:

1. Save the six message arguments.
2. Call the build-specific state helper (`0xfffffff009af4958` or
   `0xfffffff009bbdd78`).
3. When `w6 = 0`, pass the object at `[request + 0x28]` and the saved message
   arguments to the internal dispatcher (`0xfffffff009aee25c` or
   `0xfffffff009bb767c`).
4. When the alternate mode is selected, invoke the request object's fixed
   start/stop method, call the same dispatcher, and invoke the fixed cleanup
   method.

The state helpers inspect internal object state. They do not dereference the
incoming `x1` pointer or treat it as a kernel destination.

The internal dispatchers build the same 0x40-byte dispatch record:

```text
[0x00] = request_object + 0x1f0
[0x08] = fixed build-tag/message identifier from the common helper
[0x10] = x2, which points to the common helper's saved x1 stack word
[0x18] = fixed w3 = 0xc from the common helper
[0x20] = x4, which points to the common helper's fixed local word
[0x28] = fixed w5 = 4 from the common helper
[0x30] = fixed 0xaaaaaaaaaaaaaaaa sentinel
```

The dispatcher then passes only the record pointer to its build-specific
internal routine. The first virtual call uses fixed callback/type pointers:

| Build | Dispatcher | Internal routine | First callback pair |
|---|---:|---:|---|
| `24B119` | `0xfffffff009aee25c` | `0xfffffff009aec828` | `0xfffffff009aef42c`, `0xfffffff009aee818` |
| `24C5037i` | `0xfffffff009bb767c` | `0xfffffff009bb5c48` | `0xfffffff009bb884c`, `0xfffffff009bb7c38` |

The newer 27.3 routine changes addresses but not this data-flow shape. Its
first callback arguments remain internal code pointers and the request
object. The original incoming `x1` value is represented only by the address
of the common helper's saved local word; it is not passed as a virtual-call
destination.

## Transport-object provenance

The indirect object is also created and selected internally. In the 24B119
initialization path, the object returned by the authenticated factory at
`0xfffffff009afc990` is stored at `request + 0x90` and then copied to
`request + 0x240` at `0xfffffff009aed414`–`0xfffffff009aed418`. The dispatcher
later loads `request + 0x240` before selecting the `+0xe8` slot. The 27.3
initialization path has the same field relationship at its corresponding
addresses.

The 24B119 factory stub resolves to the kernel routine beginning at
`0xfffffff00a9c4074`. That routine obtains an object from an internal kernel
singleton, invokes its authenticated `+0xd8` initializer with
`x1 = request` and `x2 = 0`, and releases the temporary object on failure.
It does not consume the common helper's saved data pointer, the fixed length,
or any app-selected address/value as a factory or vtable selector. The
factory and field assignment therefore leave the `+0xe8` transport object
inside the trusted request graph.

## Associated `+0xe8` implementation

When the positional middle-vtable association is the runtime object used by
the dispatcher, its `+0xe8` implementation is a kernel-resident orchestration
method, not a memory-copy primitive. The 24B119 body at
`0xfffffff00a9730c4` and the 24C5037i body at
`0xfffffff00aa528f4` have the same relevant shape:

1. Save `x1`, `x2`, and `x3` as ordinary object/callback/context values.
2. Obtain an internal singleton through a kernel global and invoke its
   authenticated virtual slot `+0x80` with the fixed callback and the
   internal context.
3. On success, pass the result through the fixed kernel helper beginning at
   `0xfffffff00a9382e4` on 24B119 or `0xfffffff00aa1708c` on 24C5037i.
4. Invoke the original object's authenticated virtual slot `+0xb8` with
   the helper result and the internal singleton result.
5. Release the temporary object through its authenticated `+0x28` method.

The resolved method does not dereference `x2` or `x3` as addresses, does not
form a destination from either value, and does not copy a caller-selected
length. It forwards `x3` as an internal callback context. The fixed helper
also performs allocator/range bookkeeping before returning an internal
object; its visible stores target allocator state and not a caller-selected
kernel address.

## Nested callback argument provenance

The internal routine does not forward the incoming message pointer into the
resolved `+0xe8` call. In the first call, the 24B119 body sets:

```text
x0 = [internal_request + 0x50]
x1 = PAC(fixed callback 0xfffffff009aef42c)
x2 = PAC(fixed callback 0xfffffff009aee818)
x3 = internal_request
x4 = 0
x5 = 0
```

The 24C5037i body has the same shape with fixed callbacks
`0xfffffff009bb884c` and `0xfffffff009bb7c38`. The second call is built from
a stack record. It keeps the first fixed callback in `x1`, supplies the fixed
parser callback `0xfffffff009aee3c4` or `0xfffffff009bb77e4` in `x2`, and
passes the stack record in `x3`. That record contains the internal request,
the internal result, a fixed message identifier, pointers to common-helper
stack locals, a fixed length of 12, and fixed flags.

The `+0x80` method therefore receives fixed code and internal object/context
values. The `+0xb8` method receives the helper-produced internal object and
the internal singleton result. Its stores update lock, thread-owner, and
reference-count fields, and its final virtual call receives the same fixed
callback plus the internal context. The method does not form an address from
the callback value, interpret the context as a byte count, or copy through a
caller-selected destination.

The allocator/range helper called between the nested methods is also fed the
fixed callback address. It obtains an internal allocation, performs checked
range arithmetic, and stores through the allocated object's fixed fields. No
user pointer, message length, or app-selected value reaches its destination
calculation. This closes the nested callback-argument and helper-provenance
branch as a static negative; it does not name every possible runtime class
that could implement the same virtual slots.

## Bounded data path

After the internal state callbacks succeed, the dispatcher invokes the
second fixed callback pair. The parser/copy callback is:

| Build | Parser/copy callback | Equivalent bounded-copy helper |
|---|---:|---:|
| `24B119` | `0xfffffff009aee3c4` | `0xfffffff009afd420` (authenticated copy stub) |
| `24C5037i` | `0xfffffff009bb77e4` | `0xfffffff009bc6868` (authenticated copy stub) |

The second-stage callback receives a new internal record. Its relevant fields
are copied from the dispatch record as follows:

```text
x27 = record + 0x18       ; pointer to common-helper local saved x1
x26 = record + 0x20       ; fixed 12-byte length
x28 = record + 0x28       ; pointer to common-helper fixed local word
```

Before the copy path, it performs the following checks:

- adds the internal header size `0xc` with carry detection;
- rejects a wrapped or negative-sized record;
- aligns the required internal space using the internal buffer alignment;
- compares the required space with the remaining internal buffer capacity;
- computes the destination from an internal buffer base plus a checked offset;
- passes the validated length to the copy stub; and
- records the internal queue/ring state before the follow-up callback.

The copy call is formed as `destination = internal_base + checked_offset`,
`source = x27` (the common helper's local saved word), and `length = x26`
(`0xc`). The reviewed body does not form `destination = x27`, does not load
a kernel destination from the caller's record, and does not use a
caller-selected length. The later descriptor helper also masks and validates
its encoded value before calling its own internal `+0xe8` method with
`x2 = 0` and `x3 = 1`.

This is a bounded message-data copy into an internal DCP buffer. It is not an
arbitrary kernel read, arbitrary kernel write, or controlled DMA mapping
primitive. The unresolved authenticated copy stub does not change the
destination and length registers already established by the caller body.

## OSData singleton `+0x80` resolution

The singleton used by the associated `+0xe8` method is the `OSData` class in
all three compared kernelcaches. The positional vtable entries are:

| Build | `OSData` vtable | `+0x78` | `+0x80` |
|---|---:|---:|---:|
| `24A446` | `0xfffffff007c29448` | `0xfffffff00a8bd4b4` | `0xfffffff00a8bd404` |
| `24B119` | `0xfffffff007c35540` | `0xfffffff00a9012a0` | `0xfffffff00a9011f0` |
| `24C5037i` | `0xfffffff007c55d80` | `0xfffffff00a9e00fc` | `0xfffffff00a9e004c` |

The `+0x80` implementation is `OSData::initWithBytes`. It rejects a null
source or zero length, calls the adjacent capacity method, copies the source
into newly allocated `OSData` storage, and records the copied length in the
object. It does not use the source as a destination and does not write to an
address supplied by the caller.

In the first nested call, the source register reaching `initWithBytes` is a
fixed PAC-authenticated callback and the length register is the internally
derived request/object value. In the second call, the source is a fixed parser
callback and the length register is a stack-built internal record pointer.
Neither call supplies an app pointer, an app-selected destination, or an
app-selected length to `OSData::initWithBytes`. The 27.2 and 27.3 functions
match the installed 24A446 `OSData` slot semantics. This closes the singleton
`+0x80` path as a clean static negative for arbitrary kread, kwrite, and
controlled DMA; it does not establish whether malformed internal lengths
produce a separate denial of service.

## Request-object `+0xb8` follow-on

The positional middle-vtable also resolves the original request-object
`+0xb8` target and its immediate follow-on slots:

| Build | `+0xb8` | `+0xf0` | `+0x108` | `+0x128` | `+0x1a8` |
|---|---:|---:|---:|---:|---:|
| `24A446` | `0xfffffff00a92f490` | `0xfffffff00a92eed0` | `0xfffffff00a92ecd8` | `0xfffffff00a92e818` | `0xfffffff00a92d1dc` |
| `24B119` | `0xfffffff00a973584` | `0xfffffff00a972fc4` | `0xfffffff00a972dcc` | `0xfffffff00a97290c` | `0xfffffff00a9712d0` |
| `24C5037i` | `0xfffffff00aa52db4` | `0xfffffff00aa527f4` | `0xfffffff00aa525fc` | `0xfffffff00aa5213c` | `0xfffffff00aa50b00` |

The `+0xb8` body performs the expected owner-thread acquisition and
reference-count updates. When the metaclass check matches, it invokes the
original object's `+0x1a8` slot with `x1 = 0`; that body follows an internal
singleton and fixed-size allocation path. Otherwise, the body invokes the
singleton result's `OSData::ensureCapacity` slot with `w1 = -1` and fixed
auxiliary arguments. The OSData implementation checks the existing capacity,
rounds with its internal capacity increment, rejects a wrapped result, and
only then performs an internal reallocation. The reviewed initialized object
uses the nonzero minimum capacity increment, so this sentinel does not form a
caller-sized allocation or a caller-selected destination.

The same `+0xb8` body then invokes the receiver's `+0xf0` slot with the
helper-produced object in `x1` and the internal OSData result in `x2`. The
resolved `+0xf0` body acquires its own lock/refcount state and calls the
receiver's `+0x108` slot. That slot repeats the same lock/refcount pattern and
passes the internal values to `+0x128`, which allocates a fixed `0x50`-byte
internal record, stores the receiver and internal context pointers, and
invokes fixed object slots. The `+0x1a8`, `+0xf0`, `+0x108`, and `+0x128`
functions contain no user pointer, `copyout`, caller-selected length, or
caller-selected kernel destination. Their indirect providers remain a
separate class-variant residual.

This closes the reviewed request-object `+0xb8` body and its immediate
follow-on data-flow as a clean static negative for arbitrary kread, kwrite,
and controlled DMA. It does not claim that every privileged caller or every
other DCP vtable class has the same implementation.

## Residual nested transport

The object reached through `[request + 0x1f0]` and its `+0x50` field is
runtime-selected and stripped in both images, although its storage is now
known to be the internally-created `request + 0x240` object. The associated
middle-vtable `+0xe8` implementation, its nested call arguments, and the
singleton `OSData` `+0x80` implementation are resolved above. The original
request-object `+0xb8` implementation and its immediate follow-on slots are
also resolved above for the positional middle-vtable. The wrapper, object
provenance, resolved methods, `OSData::initWithBytes` path, and callback
bodies prove that the reviewed path passes fixed callback pointers,
internally derived context values, and a bounded record; they do not prove
that every possible privileged caller or request-object variant is equivalent.

Keep the following as a later-investigation residual rather than treating it
as a positive or as a closure of all DCP slots:

- enumerate alternate runtime-class implementations for the singleton and
  request-object virtual slots, with the reviewed `OSData` `+0x80` and
  positional request-object `+0xb8` paths now closed;
- confirm the same data-flow for privileged/non-app callers; and
- test only on the already-installed build if a reachable caller is found.

No device test is justified for this 27.2/27.3 comparison because MiPhone is
not running either artifact and flashing is prohibited.

## Verdict

**Clean static negative for direct arbitrary kread, kwrite, or controlled DMA
in the reviewed 27.2/27.3 AppleCLCD2 `+0xa10` wrapper, provider, dispatcher,
resolved `+0xe8` method, nested callback argument path, bounded-copy bodies,
and positional request-object `+0xb8` follow-on.** Both providers retain a
fixed 12-byte wrapper and fixed mode. The
downstream code carries the incoming value only through the common helper's
local saved word, computes the copy destination from an internal buffer and
checked offset, and supplies fixed callback/type pointers to the nested
transport.

This closes the direct wrapper/data-flow, internal-object provenance,
associated `+0xe8` method, nested callback-argument lead, singleton
`OSData::initWithBytes` path, and positional request-object `+0xb8`
follow-on for `24B119` and `24C5037i`, with the same `OSData` slot semantics
confirmed against installed `24A446`. It does not close alternate
runtime-class implementations, privileged callers, other DCP virtual slots,
or the known AppleCLCD2 zero-range DMA denial of service. No iOS flash or
device state change occurred.

