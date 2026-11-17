# Small guard-to-indexed-store recheck — A446 → B119

The fixed `guard_store_scan.py` reported eight rows, which reduce to five
unique functions after coalescing multiple guards in the same function.  The
scan is a candidate generator; an indexed store alone is not an arbitrary
kernel write.

| Component / function | Store shape | Smallest controlling facts | Verdict |
|---|---|---|---|
| AppleAVE2 `0xfffffff008520bbc` | `str x17,[x12,x14,lsl#3]` | `x14 = x10 & 0xff`; outer state is bounded by `[x9+4] <= 0x3f`; the destination is a stack-built 0x1000-byte work area | Internal bounded table/work buffer |
| APFS `0xfffffff00a02e7e0` | `str x9,[x19+0x48,x26,lsl#3]` | New branch rejects the undersized state before the update; base is an object field, not a user pointer; no user-address/value pair reaches the store in the matched body | Bounds hardening, not arbitrary write |
| APFS `0xfffffff00a02ee64` | `str x10,[x20+0x48,x8,lsl#3]` | Index is the byte state at `x21+0x30`; the path checks the state range and validates the backing array before the store | Internal array update |
| XNU `0xfffffff00a7e8424` | `str x0,[x19,x8]` | `x8` is selected from the fixed offsets `0x38` or `0x70` after a one-byte tag test; destination is a field of the current kernel object | Fixed-field bookkeeping |
| XNU `0xfffffff00a37fd68` | `str x11,[x10,x9,lsl#3]` | `x9` is derived from packed object state; the surrounding code checks the target lies within the `[x28+0x10, x25+0x8]` range before the bitmap update | Bounded internal bitmap |

The three AppleAVE2 guard rows are the same function/region, not three
independent sinks.  No row has both an app-controlled destination and an
app-controlled value.  No row establishes kread/kwrite or a credential write.

## Device-side cross-check

The related IOSurface async selectors remain reachable on MiPhone:

```text
selector 17 async: success
selector 40 async: success
uid/euid/gid: 501/501/501
```

Selector 17 is separately documented as the confirmed pre-27.2 lifecycle-UAF
candidate in `iosurface_sel17_uaf_closure_2026-11-09.md`.  Selector 40's body
uses the same client-owned notification state but has no corresponding
user-controlled indexed store or new teardown-state delta in this scan.
