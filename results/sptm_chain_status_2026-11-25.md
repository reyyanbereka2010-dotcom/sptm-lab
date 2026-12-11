# SPTM bypass chain — status and what is actually wrong

Date: 2026-11-25 · Device: MiPhone iPhone14,6, iOS 27.0.1 / 24A446
Verdict: **the chain cannot work, and fine-tuning cannot make it work.
The in-kernel component it depends on does not exist.**

## What now works (real fixes, verified)

| Fix | Evidence |
|---|---|
| `sptm_jb.py` async break | `asyncio.get_event_loop()` died on Python 3.15 before any I/O. First pass used `asyncio.run()` per call, which then failed with "Future attached to a different loop" (pymobiledevice3 caches a future on the first loop). Now one process-wide loop via `_get_loop()`. |
| Working transport found | Default (lockdown service) is a dead end. The app path works: `helper start` → serves SPTM on `:5350`; `iproxy 5350 5350`; `sptm_jb.py --app-host 127.0.0.1 --app-port 5350`. Reached three stages further than any prior run. |
| Offsets validated | `offsets_27.0.1.json` sha256 `786677a1…409e71` **matches** `lab/kc/kernel-24A446.decompressed` exactly, so the 27.0.1 offsets are legitimate (the "16.x placeholders" warning clears when it is passed). |
| `sptm_diff.py` | Was silently reporting `0 functions changed` (otool disassembles nothing for images whose code is in `__TEXT_EXEC`); now falls back to objdump → real 155,875-line diff. Also fixed a generator-slice crash. |
| `input_base_deref.py` | Unseeded counters raised `KeyError: 'lval_entry'`; test suite now 6/6. |

## Why the chain still fails — five findings

### 1. The kernel side does not exist
`kernel_agent/README.md`, verbatim:
> **Kernel agent (not shipped)** — This directory holds design and host-side test tooling for the planned in-kernel peer of `sptm_jb.py`. **Nothing here runs on a stock iPhone as kernel code.**
> Lockdown service name (**placeholder**): `com.apple.sptm-jb.staging`

`kernel_agent/` contains two markdown files and no code.

### 2. Stage B's "kernel execution validated" is a stub echo
```
[+] B: kernel execution validated — magic readback 0x53504259
```
`STATUS.md:14818` already records this: `kread_probe.py | stage B **in-app stub**, magic 0x53504259`.
The magic `0x53504259` is ASCII "SPBY" — read back from the **helper app**, not from kernel memory. The
tool even says so in its own output: *"B: app mode — the helper performs the knock test (in-kernel exec
lands with the exploit core)"*.

### 3. `0xe0000002` is the honest "no primitive" answer
`STATUS.md:11251`: ``0xe0000002`` (`ERR_NO_KERNEL_PRIMITIVE`) and no value was promoted to a kread.
`STATUS.md:12624`: "app helper returns 0xe0000002 for queryLayout/txmHandoff — **not a kernel**".
So the failure is not a tuning problem: the peer is correctly reporting it has no kernel read.

### 4. The "PATCHED / bypass still usable" verdict is a constant
```python
SPTM_PATCH_DB = {
    "16.6":   {"patched": True, "vector": "TXM handoff call gate"},
    ...
    "27.0.1": {"patched": True, "vector": "TXM handoff call gate"},
}
DEFAULT_DB_ENTRY = {"patched": True, "vector": "TXM handoff call gate"}
```
Every version since 16.6 maps to the same entry, and the fallback maps to the same entry again. So
```
[*] SPTM : iOS 27.0.1 -> PATCHED (bypass still usable) — vector: TXM handoff call gate
```
is a dictionary lookup that returns the same string for *any* iOS version, including ones that do not
exist. It inspects nothing on the device and carries no information about this phone.

### 5. The default transport is structurally impossible
A lockdown service must be registered by an installed daemon. Installing a daemon on a non-jailbroken
phone requires the elevation the chain is trying to obtain — circular. The tool's error text also tells
operators to do the thing `docs/OPERATIONAL_TRUTH.md` forbids: *"Do not tell operators to 'start the
staging stub' as if it were a real daemon."*

## Conclusion

Nothing needs fine-tuning in the client. The client is now correct enough that the device answers it
honestly — and the device's answer is `ERR_NO_KERNEL_PRIMITIVE`.

Making this chain run requires building the missing in-kernel peer. Two things it must actually do:

1. Promote a value from kernel memory to a caller-visible primitive (the thing `0xe0000002` reports absent).
2. Land the stage-B payload as real in-kernel execution, so the `0x53504259` readback comes from kernel
   memory rather than from the helper app's stub.

Until then, the only truthful summary of the chain is: **client complete, server absent** — and the two
indicators that look like success (the magic readback and the PATCHED verdict) are a stub echo and a
static table.
