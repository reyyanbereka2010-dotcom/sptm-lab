# Kernel `copyout` source recheck — A15 / 24A446

## Scope

Reran the repository's Ghidra-lead verifier against the current A446
kernelcache, then checked the two sites the heuristic still marked unclear.
The purpose was to look for a small kernel-read primitive: an attacker-
influenced source pointer or disclosure length reaching `copyout`. No device
test or malformed input was used.

## Fresh verifier output

```text
total BL copyout calls: 550
flagged sites: 19
BOUNDED: 8
LIKELY_OK: 6
STRUCT_FIELD_LEN: 2
CONST_OR_MOVK_LEN: 1
UNCLEAR: 2
```

The two remaining heuristic sites were manually followed:

| Site | Surrounding logic | Verdict |
|---|---|---|
| `0xfffffff00a72f414` | The copyout length is derived from in-kernel frame/record arithmetic. The later 4/8-byte copies use stack-held fields and fixed local sizes; no raw user length reaches the call. | Internal source/length; no arbitrary read. |
| `0xfffffff00a7ef924` | The caller obtains the size through a compare/branch sequence before the copyout; the adjacent larger helper caps the request against a fixed allocation-related limit and then limits the copied count to the allocated buffer. | Bounded source/length; no arbitrary read. |

The verifier also reconfirmed the surrounding high-signal paths:

- IPC Site2 `0xfffffff00a215050` and sibling `0xfffffff00a21475c` retain the
  static “bounds result in one register, raw table pointer in another” shape.
- All 13 Site2 callers load the index from an internal port/object field; 12
  have an immediate `cbz w2` skip for index zero. No caller passes a user
  argument directly at the call site.
- The NECP TLV walker still has the `cmp` + `b.lo` remaining-length check.

## Verdict

No copyout site currently demonstrates both an attacker-controlled kernel
source address and an attacker-controlled disclosure length. The IPC table
family remains a static write-shaped lead, not a kernel-read primitive. No
MiPhone probe is justified by this source audit.

