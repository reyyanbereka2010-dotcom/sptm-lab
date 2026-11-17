# Openable indexed-store scanner fix and residual triage — 2026-11-10

## Scope

The previous `lab/kc/openable_idxstore.py` followed only direct `bl` targets
and recognized only scalar/pair stores. That could miss a helper reached by a
known-function tail branch (`b`) and could miss indexed vector or
exclusive/ordered stores. The scanner now follows a `b` target only when the
target is in the global `LC_FUNCTION_STARTS` set, and recognizes the additional
store families. This avoids treating ordinary intra-function branches as
callees while closing the specific static false-negative gap.

This was a read-only analysis. No malformed request, kernel corruption,
credential change, deliberate crash, or new MiPhone run was performed.

## Rerun

Inputs:

```text
results/kctriage_all_24A446.json
lab/kc/kernel-24A446.decompressed
```

Command:

```text
venv/bin/python lab/kc/openable_idxstore.py results/kctriage_all_24A446.json --depth 8 --ctx 8 --json /tmp/openable_idx_24A446_tail_atomic.json
```

The patched scan reported 497 reachable indexed stores. The earlier depth-8
run reported 154. The 343-row increase is mostly the same helper sites
appearing through newly followed tail-call closures; there were 47 unique
new `(kext, address, instruction)` sites:

```text
AppleH11ANEInterface  31
AppleJPEGDriver         7
IOSurface               9
```

No `st1`–`st4` or exclusive/ordered indexed store appeared in this A446
surface. The new rows were all `str`, `strb`, or `strh` sites.

## Triage

### ANE — internal table/state operations

The 31 new ANE sites use object-local bases, fixed initialization arrays,
bounded loop counters, or table clear paths. They do not establish an
attacker-controlled destination. The declared-buffer audit still reports
zero findings across 36 openable tables and 298 selectors.

### AppleJPEG — fixed-size internal loops

The seven new rows are in initialization and conversion helpers. The `strh`
sites are paired with a loop value capped at `0x40`; the `str q0` sites target
fixed object offsets around `+0x300`/`+0x39e`. The separate device reachability
recheck already showed the sandbox caller is stopped by the driver’s
delegate/open gate for stateful selectors. No arbitrary destination/value pair
was found.

### IOSurface — bounded component-field copies, no KRW evidence

The new IOSurface rows resolve to existing helper chains:

* `0xfffffff009c4d20c` and `0xfffffff009c4d360` write to constant offsets
  `+0x330`/`+0x338` in an internal output object.
* `0xfffffff009c53058` caps the copied byte count to four and writes only the
  fixed `+0x38` through `+0x4b` field range.
* `0xfffffff009c3d874` clears an eight-entry internal table and checks the
  selected entry before clearing it.
* `0xfffffff009c51ad4` uses `ldrb w23, [x20]` as a byte count and stores at
  `[x19, x22]`. Its callers pass destinations derived from a newly allocated
  internal 0x20-byte record (`+4`, `+8`, `+0xc`, `+0x10`, `+0x14`), not a user
  pointer.
* The record factory calls the A446 `kalloc_type` wrapper at
  `0xfffffff009c6ff8c` with `x0 = 0x20`. That wrapper calls the allocator with
  `w2 = 0x31004`; bit `0x4` is the XNU `Z_ZERO` flag, while the high tag bits
  are allocator accounting metadata. The first byte therefore starts at zero
  when the optional property is absent; it is not an uninitialized heap byte.
* The indexed helper also obtains the source array length and executes
  `cmp w0, #5; b.lo ...`, rejecting five or more elements. The subsequent
  loop compares its index against the record count, and each destination is a
  four-byte field. Thus each copy is limited to four bytes and the five-field
  record remains within its 0x20-byte allocation. This closes the earlier
  initialization/length hypothesis; it is not evidence of an OOB write.

The relevant helper bodies are semantically unchanged in the 24B119 comparison:

```text
24A446                         24B119                         shape
0xfffffff009c51ad4             0xfffffff009c8dca4             same
0xfffffff009c53058             0xfffffff009c8f228             same
0xfffffff009c4d20c             0xfffffff009c893dc             same
0xfffffff009c3d874             0xfffffff009c79a44             same
0xfffffff009c46b34             0xfffffff009c82d04             same
```

The full IOSurface semantic diff reports only nine changed functions, none of
which is this helper chain. Existing MiPhone selector-6 runs already created
64x64 and 128x128 surfaces successfully without a kernel-range pointer in the
3176-byte result, a crash, or a privilege change. The new static proof is more
discriminating than repeating the same factory call, so no new device-side
test is justified.

## Verdict

The scanner fix closes a real static coverage gap. The rerun adds no verified
kernel read, kernel write, pointer disclosure, attacker-controlled indexed
store, or privilege transition. The IOSurface byte-count path is now closed as
a bounded, internally allocated component-field parser. It does not change
the KRW frontier:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```
