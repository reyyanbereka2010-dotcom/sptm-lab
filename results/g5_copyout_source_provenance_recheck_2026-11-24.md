<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache, the G5
        `copyout` census, the sysctl OID inventory, the matching XNU source
        declarations, and direct ARM64e caller/source traces.
[OUTPUT]: records four exact source-provenance negatives and keeps
          unproven external caller contracts open.
[POS]: host-only static receipt for the G5 copyout continuation. It separates
      kernel-owned source objects from caller-selectable kernel addresses.
-->

# G5 copyout source-provenance recheck — 24A446 — 2026-11-24

## 1. Core implementation

This is a host-only ARM64e recheck of four exact `copyout` rows in the pinned
24A446 kernelcache. It used the decompressed image at
`/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed`, the G5
call-site census, the decoded sysctl OID inventory, and direct caller traces.
No device action was performed because MiPhone was unavailable. No row below
provides arbitrary kernel read, arbitrary kernel write, or a caller-selected
kernel address.

### `0xfffffff00a536ac8`: NECP object-field source

The exact row is inside the helper beginning at `0xfffffff00a5366f0`. The
helper preserves its incoming object in `x19` and reaches the row with:

```text
x0 = x19 + 0x70
x1 = [x21 + 0x20]
```

The direct callers in `necp_client_action` pass `x19` from the kernel's NECP
client lookup/list path. The object is a kernel-owned client record. The
destination is the user output pointer stored in the request record, and the
length is bounded by the helper before the call. The source therefore resolves
to a field of a kernel object selected by the NECP lookup, not to a raw address
chosen by the caller.

This exact row is a clean static negative for arbitrary source selection. It
does not close other NECP output rows or prove a device result.

### `0xfffffff00a75d600`: PAC-authenticated chunk-span source

The exact row is in the chunk-copy loop beginning at `0xfffffff00a75d514`.
The helper walks PAC-authenticated linked chunk records. Each iteration derives
the source from the current internal chunk span and computes the copied length
as the smaller of the remaining request and the bytes available in that span.
The destination is the checked output pointer stored in the chunk record.

The source is thus an internal buffer reached through the authenticated chunk
chain. The loop does not accept an unvalidated kernel address as its source,
and the length cannot exceed the current span or the remaining request.

This exact row is a clean static negative for arbitrary source selection and
an over-length copyout. It does not close unrelated chunk helpers.

### `0xfffffff00a766a60`: fixed sysctl statistics objects

The exact row is reached through the `SYSCTL_OUT` implementation beginning at
`0xfffffff00a766a10`. The helper copies from the source passed by the OID
handler to the user destination recorded in the sysctl request. The relevant
handler is installed on six immutable read-only statistics OIDs in the pinned
image:

```text
igmpstat   -> &igmpstat
icmpstat   -> &icmpstat
ipsecstat  -> &ipsecstat
ipsecstat  -> &ipsec6stat
rip6stat   -> &rip6stat
icmp6stat  -> &icmp6stat
```

The decoded `arg1` fields are fixed addresses in the kernel's constant OID
records. The matching XNU declarations use `SYSCTL_STRUCT` with
`CTLFLAG_RD | CTLFLAG_LOCKED`; the handler is not a general caller-supplied
source-address interface. The exact row is therefore a clean static negative
for arbitrary kread and kwrite. The negative is scoped to these six OID
dispatches, not to every possible `SYSCTL_OUT` callback.

### `0xfffffff00a8b1f2c`: bounded persona string source

The exact row is in the bounded string-output helper beginning at
`0xfffffff00a8b1ea0`. Its direct `persona` caller loads the source from the
kernel object field `[object + 0x110]`, passes a user destination, and supplies
`0x400` as the maximum length. The helper computes the string length, adds the
terminator, clamps the result to the supplied maximum, performs `copyout`, and
writes the resulting length to the caller's count pointer.

The source is a kernel object field, not a user-selected kernel address. The
length is bounded at `0x400`, and the destination follows the normal user
pointer validation in `copyout`. This exact row is a clean static negative for
arbitrary source selection and an unbounded output.

## 2. Open residuals

The four original source-provenance closures remain scoped to their exact
rows. The later authenticated-contract and reachability receipts close the
a7f23fc and a7ea1fc 24A446 app-facing questions separately.

| Row | Reason it remains open |
|---|---|
| Hypothetical external caller for a7ea1fc | The 24A446 image has no in-image entry, but a future runtime registration or external ABI caller is outside this host-only reachability result. |
| Unresolved G5 provenance rows | The 550-site census still contains rows whose allocator, callback, or source contract is not recovered. Unknown provenance is not a negative. |

## 3. Verdict

The four exact rows above are clean host-only source-provenance negatives.
They do not establish a kernel R/W primitive. The previously observed panic
remains a null-UAF denial-of-service positive only; it has not become a
controlled replacement, arbitrary kread, or arbitrary kwrite. MiPhone was
unavailable for this checkpoint, and no flash, restore, update, install,
reboot, or recovery transition was performed.

## 4. Taste self-check

- Each negative is scoped to an exact census row and its traced callers.
- Fixed kernel objects are not described as attacker-selected addresses.
- The authenticated a7f23fc row is closed for its decoded 24A446 caller
  families. The a7ea1fc row is closed for 24A446 app-facing reachability;
  a hypothetical external caller remains outside that scope.
- The panic is separated from arbitrary R/W.
- Host-only evidence is not presented as a device receipt.

## 5. Suggestions for improvement

1. Re-open a7ea1fc only if a 24A446 runtime registration or external caller
   is recovered.
2. Continue reducing the 513 unresolved copyout provenance rows by callback
   contract and source class, not by repeating the same panic schedule.

