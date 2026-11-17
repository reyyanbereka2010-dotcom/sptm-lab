# AppleAVD guard field provenance — selector 2 path

Target: iPhone14,6 / A15 / iOS 27.0.1 (`24A446`), compared with `24B119`.
This is a static, non-destructive follow-up to the AppleAVD decode-command
guard review. No malformed command state, crash pressure, or device run was
added.

## External selector input

The A446 selector-2 thunk declares a 2,888-byte structure input and a 4-byte
structure output. `createAndSubmitDecodeCMD` reads fields from the copied
input, including `+0x12c`, `+0x14c`, `+0x15c`, `+0x160`, `+0x164`, and `+0x564`.
The input fields are used as scalar indices, lengths, and fixed-offset arrays;
the reviewed body does not store through the structure-input pointer.

The `+0x12c` field is reduced modulo nine before the store at
`client+0x3a0+slot*8`. The stored value is an object pointer returned by the
internal lookup path, not a value copied from the user structure. The other
input arrays are consumed by internal validation/parsing helpers whose
destinations are allocation-relative buffers with arithmetic checks.

## Provenance of the B119-added guarded transfer

The A446 `processFrameDone` body at `0xfffffff0083a48b0` and B119 counterpart
at `0xfffffff0083ccf50` select an internal record using `w1 & 0xf`, then load
the record's `+0xd80` and `+0xd84` fields. B119 adds the wrap, extent, and
0x40-byte cap checks before calling its internal consumer with
`buffer+8+offset`.

The external selector's call at A446 `0xfffffff0083a8268` passes:

```text
x0 = client
x1 = internal frame index
x2 = client state
x3 = internal object/state
x5 = 0
```

`processFrameDone` saves `x5` as its source-buffer pointer (`x23`). Because
the selector path passes zero, the guarded `x23` transfer branch is skipped.
The nonzero source-buffer form is supplied by the separate decoder completion
or interrupt path, whose callers are `dropDecodeCommand` and `avdOutbox0ISR`.

## Result

- **Confirmed:** B119 adds real internal source-buffer bounds hardening.
- **Not established:** that selector 2 supplies the guarded buffer pointer,
  offset, or length; the external structure does not choose the destination.
- **Impact:** no attacker-controlled kernel address/value pair, pointer leak,
  arbitrary write, or kread/kwrite primitive.
- **Device decision:** no MiPhone test is justified. A direct AppleAVD open is
  entitlement-gated, and the public VideoToolbox path does not expose the
  internal completion-state fields needed to enter the guarded branch.
