<!--
[INPUT]: depends on the hash-pinned 24A446 kernelcache, its symbol-plus
        metadata, the IOSurface selector-10 parser trace, and the matching
        XNU OSDictionary and OSSerialize sources.
[OUTPUT]: records the resolved selector-10 indirect callback, the
          input-to-key-to-dictionary-value data flow, and the serializer
          source, length, destination, and capacity contracts.
[POS]: host-only callback and output-provenance recheck. It closes only the
       attacker-controlled callback and arbitrary source/destination/length
       questions for this selector-10 chain. It does not close the separate
       validate-then-reread, handler-reachability, or COW-state questions.
-->

# IOSurface selector-10 callback recheck — 2026-11-28

## 1. Core implementation

This is a host-only, read-only trace of the iOS 27.0.1 / 24A446 selector-10
path. No MiPhone operation, input construction, installation, firmware
operation, or trigger execution was performed.

The pinned kernelcache is:

```text
SHA-256: 786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71
fixup base: 0xfffffff007004000
```

The earlier selector-10 sink review left an authenticated indirect call
unresolved. The question was whether that call could be an attacker-selected
callback or could return a source, destination, or length that forms an
arbitrary kernel-memory primitive.

## 2. Resolved callback identity

The selector-10 worker loads the object at `client + 0x1a8`, authenticates
its vtable, and calls vtable slot `0x128`:

```text
0xfffffff009c4b934  ldr x0, [x20, #0x1a8]
0xfffffff009c4b938  ldr x16, [x0]
0xfffffff009c4b964  add x8, x2, #0x128
0xfffffff009c4b968  ldr x9, [x2, #0x128]
0xfffffff009c4b978  blraa x9, x17
```

The object at `client + 0x1a8` is initialized as an internal
`OSDictionary` with capacity four. The vtable at
`0xfffffff007c29608`, slot byte `0x128`, resolves to
`0xfffffff00a8beca4`. Its body compares a supplied `OSSymbol` against
dictionary keys and returns the corresponding stored value. The matching
XNU source is `OSDictionary::getObject(const OSSymbol*) const`.

This is a fixed virtual method on an internally created dictionary. It is not
a function pointer read from the mapped input, and the input does not replace
the dictionary object or its vtable.

## 3. Input and returned-object data flow

The selector-10 string input follows this path:

```text
mapped input bytes
  -> kernel OSString copy
  -> OSSymbol key
  -> OSDictionary::getObject(key)
  -> pre-existing dictionary value object
  -> value->serialize(OSSerialize*)
  -> bounded copy into the caller output mapping
```

The input-derived symbol controls the dictionary lookup key. It does not
become the returned object. The returned object is a pre-existing value held
by the internal dictionary. Therefore, the input can select among values
already present in that dictionary, but it does not directly supply a kernel
pointer or a callback address.

The key conversion is visible at `0xfffffff009c4ecf0`: the input string is
converted to an `OSSymbol` before the worker calls the dictionary lookup.

## 4. Serializer source and destination contract

The worker creates a new kernel-owned `OSSerialize` object using the caller's
output-capacity budget. It then calls the returned object's serializer through
the authenticated serialization interface.

The relevant `OSSerialize` vtable entries are:

| Field | Build-local body | Meaning |
|---|---|---|
| `+0x78` | `0xfffffff00a8edf34` | returns serializer data pointer from `+0x10` |
| `+0xb8` | `0xfffffff00a8ed770` | returns serializer length from `+0x18` |

The final copy uses the serializer-owned data pointer and serializer-owned
length. The destination is the output record derived from the caller's
structure-output mapping at `+0xc`, and the length is checked against the
declared output capacity before the copy.

No reviewed instruction forms the following attacker-controlled triple:

```text
arbitrary kernel source pointer + arbitrary kernel destination pointer
  + arbitrary copy length
```

The result can contain data chosen indirectly by a matching dictionary key,
but this is a bounded content-selection question. It is not an arbitrary
address-read contract.

## 5. Caller-control matrix

| Question | Result | Scope |
|---|---|---|
| Can mapped input replace the callback? | **CLEAN NEGATIVE** | Vtable slot is fixed on the internal dictionary object. |
| Can mapped input replace the dictionary object? | **CLEAN NEGATIVE** | The object is loaded from `client + 0x1a8`. |
| Can mapped input become the serializer source pointer? | **CLEAN NEGATIVE** | Source comes from the returned object's `OSSerialize` state. |
| Can mapped input choose the serializer length directly? | **CLEAN NEGATIVE** | Length comes from the serializer state and is capacity-checked. |
| Can mapped input choose the output destination? | **CLEAN NEGATIVE** | Destination is the existing structure-output record. |
| Can mapped input select pre-existing dictionary content? | **POSSIBLE** | It supplies the lookup symbol; dictionary contents and reachability remain separate questions. |
| Is arbitrary `kread` or `kwrite` demonstrated? | **NO** | No arbitrary source, destination, or length contract was found. |

## 6. Verdict

> **SCOPED CLEAN NEGATIVE for an attacker-controlled callback and for an
> arbitrary source/destination/length triple.** Selector 10 converts input
> into a lookup symbol, retrieves a pre-existing internal dictionary value,
> serializes that value into kernel-owned state, and performs a bounded output
> copy. This does not close the separate validate-then-reread reachability
> lead, the VM/COW state-transition residual, or the exact contents and live
> population of the internal dictionary.

Standing verdict for this receipt:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 7. Verification

- `check_tools.py --task ios`: 21/66 known tools; 4/5 iOS tools present; only the optional `class-dump` tool was absent.
- `sh ../lab/verify_inputs.sh`: passed.
- Kernel SHA-256 matched the pinned A446 artifact.
- `git diff --check`: passed after the documentation update.
- MiPhone remained connected and untouched.
- No source, firmware, device, or trigger artifact was changed.

## 8. Taste self-check

- A fixed virtual method is not reported as an attacker-controlled callback.
- Input-controlled key selection is not reported as arbitrary address selection.
- A bounded serializer copy is not reported as a kernel read primitive.
- The separate reachability and COW questions remain OPEN.

## 9. Suggestions for improvement

Keep this receipt scoped to selector 10. Reopen the broader lead only after a
separate proof establishes live handler entry, dictionary population, and the
complete VM/COW state transition.

