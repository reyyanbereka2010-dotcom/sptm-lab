# Write-side double-fetch census — 0 validate-then-reread windows at copyin sites

<!--
[INPUT]: copyin 0xfffffff00a3acec0 / copyinstr 0xfffffff00a3ad8b0 (contract anchors,
         re-verified 2026-11-28); lab/tmp_work/indirect_openable_24A446.json (kext stub sites);
         lab/kc/va_disasm.py; lab/kc/indirect_calls.py Image.
[OUTPUT]: lab/kc/double_fetch.py, lab/tmp_work/double_fetch_24A446.json, this receipt.
[POS]: round-10 replacement for the stalled symbol route — the write-side analogue of
       the copyout residual census, measured on the pinned build.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`. No device operation.

## 1. Method

`lab/kc/double_fetch.py` resolves the user-address argument (`x0`) of every
`copyin`/`copyinstr` call back to a function argument (`argN+offset`, the same
provenance scheme as `store_taint.py`: `mov/add/sub` propagate, loads and calls clear)
and groups sites per function:

- **EXACT** — the same `(argument, offset)` fetched two or more times;
- **FIELD** — the same argument at two or more offsets (a struct field re-read);
- `branches_between` — conditional branches between the first and last fetch.

Scope: `com.apple.kernel` `__TEXT_EXEC` by direct `bl`; the 12 app-openable kexts via
their resolved stub/GOT sites (`__auth_stubs` tails decoded arithmetically).

## 2. Result [O]

```text
kernel: 460 copyin/copyinstr sites in 286 functions
EXACT re-fetch: 6 functions (4 with a conditional branch between the fetches)
FIELD re-read: 2 functions (0xfffffff00a57c7c8 arg1+0x0/+0x14, 0xfffffff00a6ff684 arg0+0x0/+0x28)
openable kexts: 0 copyin/copyinstr sites (IOSurface only: 4 copyout stub sites)
```

Every EXACT hit was read at instruction level; all are **ABI-width alternatives**, two
fetches of the same pointer on mutually exclusive paths, never a validation of a value
that is then fetched again:

| entry | guard between the fetches | sizes |
|---|---|---|
| `0xfffffff00aa3a104` | `ldrb w9,[x0,#0x444]; tbnz w9,#2` | 8 / 0x10 |
| `0xfffffff00aa3a284` | `ldrb w9,[x0,#0x444]; tbnz w9,#2` | 8 / 0x10 |
| `0xfffffff00a724bfc` | `tbnz w0,#8` | 8 / 0x10 |
| `0xfffffff00a7047c0` | `ldrb w8,[x20,#0x444]; tbnz w8,#2` | 0x38 / wider |
| `0xfffffff00a7fb7d4`, `0xfffffff00a7fb8e0` | none (0 branches) — fixed copyin then copyinstr of the same pointer | — |

The FIELD pairs copy a header at `+0` and a different region at `+0x14`/`+0x28`: different
bytes, so no value is fetched twice.

## 3. Verdict and boundary

- **0 validate-then-reread windows** among the kernel's direct `copyin`/`copyinstr` sites.
- The 12 app-openable kexts do not call `copyin`/`copyinstr` at all; user data reaches them
  through the `IOExternalMethodArguments` `structureInput`, copied once by the kernel.
  A copy-side double fetch is therefore absent on that surface by construction.
- Boundary: the classifier sees only `x0` provenance through `mov/add/sub`; a user address
  re-materialised through a load (`ldr x0,[sp]` of a saved pointer) counts as `unknown`
  and is not flagged. Sites reached only through `__auth_stubs` from *non-openable* kexts
  are out of scope. A double fetch of a **length** field used to size a later `copyin`
  is not detected by this pass (it tracks the address argument only).
- Nothing was registered: `address_select_implemented` stays `[]`.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/double_fetch.py --json lab/tmp_work/double_fetch_24A446.json
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00aa3a104 52
```
