<!--
[INPUT]: depends on the pinned 24A446 and 24B156 kernelcaches;
        exact LC_FUNCTION_STARTS decoding for com.apple.kernel;
        the known direct parser-call census; and the A446/B156
        parser-parent dominance receipt.
[OUTPUT]: records the bounded direct-caller census for the eight
          non-parent parser callers per build and the presence or
          absence of the known preparation-helper call.
[POS]: host-only AppleSEPKeyStore parser reachability and
       source-contract follow-up. It narrows caller coverage without
       assigning a vulnerability or a kernel read/write primitive.
-->

# AppleSEPKeyStore non-parent parser callers — 2026-11-28

## 1. Core implementation

This is a host-only, read-only comparison of the pinned A446 and B156
kernelcaches. It did not use MiPhone and did not construct a parser input.

The earlier parent-path receipt covers six direct parser calls per build and
proves that the known preparation helper dominates those six calls. This
follow-up checks the remaining eight direct parser callers per build. It
decodes `LC_FUNCTION_STARTS`, attributes each call to its build-local
`com.apple.kernel` function, builds a bounded ARM64 CFG for that function,
and searches for a direct call to the same preparation helper before the
parser call.

| Build | Additional direct parser callers checked | Known preparation-helper call found | Other direct helper before parser | Result |
|---|---:|---:|---:|---|
| 24A446 / iOS 27.0.1 | 8 | 0 | 5 | One thin-wrapper contract and two guarded callers remain open |
| 24B156 / iOS 27.2.1 | 8 | 0 | 5 | One thin-wrapper contract and two guarded callers remain open |

The absence of the known helper is not proof of an unchecked parser input.
Five callers invoke other internal helpers before the parser. Those helpers
contain guard operations, but this census does not prove that they validate
the parser source, length, capacity, or lifetime. Two of the remaining three
callers contain local count or size guards before the parser call. One thin
wrapper has only a flag test before it loads the object source and length and
calls the parser.

A direct `BL`/`B` census found zero direct kernel references to that thin
wrapper in A446 and one direct `BL` site in B156. The B156 site is in a CFG
block that is unreachable from the canonical `LC_FUNCTION_STARTS` entry of
its containing routine. That routine has no direct `BL` callers; two direct
`B` edges enter its nominal start. These are kernel control-flow observations,
not proof of app reachability. Mid-function entry, indirect dispatch,
provider registration, and function-pointer reachability were not modeled.

A second direct-branch scan found zero references to the B156 parser-call
block and zero references to its sole predecessor from the kernel `__text`
section. The only direct references into the containing routine are the two
internal branch entries described above. This strengthens the direct-CFG
negative but does not close alternate entry forms.

The A446 vtable scan found no slot containing the thin-wrapper entry. A
qword-aligned whole-image scan found no exact function pointer and no common
32-bit rebased pointer form for the thin wrapper in either build. PAC-bearing
and computed encodings are outside this scan.

The repository's authenticated-stub/GOT resolver found zero kernel auth-GOT
slots and zero resolved indirect sites for `com.apple.kernel` in both builds.
It therefore found no wrapper target through that representation, but it does
not model kernel vtables or computed receiver/table dispatch.

## 2. Taste self-check

This result is a coverage and provenance lead, not a confirmed OOB read,
disclosure, or arbitrary kernel read/write. The thin-wrapper source
capacity, descriptor ownership, object lifetime, alternate-helper contracts,
mid-function entry, indirect dispatch, PAC-bearing or computed pointer
encodings, kernel vtable/table dispatch, and pre-load table-span proof remain
OPEN. No device operation was performed.

Standing verdict remains:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 3. Suggestions for improvement

Resolve the eight caller functions one at a time with a bounded local
contract review. Record an alternate validator only when its source, length,
capacity, and failure path are directly proven. Keep indirect calls and
provider callbacks separate from the direct-CFG result.

