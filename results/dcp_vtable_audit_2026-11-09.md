# DCP/IMF delegated-vtable audit — 24A446

## Scope

This pass closes the coverage gap left by the ordinary `IOExternalMethod`
table audit. The AppleCLCD2/IOMobileFramebuffer path delegates through named
vtable slots in `IOMobileFramebufferShim`, `IOMobileFramebufferAP`,
`UnifiedPipeline2`, and `AppleCLCD2`.

The companion tool is
[`lab/kc/dcp_vtable_audit.py`](../lab/kc/dcp_vtable_audit.py). It is a
read-only static triage tool: it decodes the named vtables, resolves targets
in the two DCP/IMF kexts, and reports register-indexed stores. It does not
invoke a driver, patch a kernel, or generate exploit input.

## Coverage result

- Kernel image: `kernel-24A446.decompressed`
- Named vtable targets: **265 unique**
  - `AppleMobileDispH14P-DCP`: 103
  - `IOMobileGraphicsFamily-DCP`: 162
- Indexed stores found in those targets: **41**
- Local triage hints: 7 near a compare, 34 requiring provenance review
- Device census: **20 openable classes / 32 openable `(class,type)` pairs**

The apparent residuals at `0x9aad5ac` and `0x9aad7a8` are byte-identical
bounded helper bodies used by the selector-78/85 forwarding path. Their
relevant checks and stores are:

1. `w23` is rejected when it is `>= 9`; the indexed pointer array therefore
   has at most eight entries.
2. `x21` is rejected when it is `> 0x1000`.
3. The published output object is `0x106c` bytes. The byte copy starts at
   `obj+0x54` and is at most `0x1000` bytes, ending at `obj+0x1054`, before
   the trailer fields at `0x1054`, `0x105c`, `0x1064`, and `0x1068`.
4. The indexed 8-byte stores land at `obj+0x10 + index*8`, with the index
   bounded by the first check. The byte stores land at `obj+0x54 + offset`,
   with the offset bounded by the second check.

The other reported indexed stores are fixed four- or six-entry pipeline
arrays, bitmap-selected entries with an internal four-entry limit, or arrays
bounded by object-owned count fields. The audit did not identify an
app-controlled index reaching an unbounded kernel destination.

## Device-side status

The current MiPhone helper remains a sandboxed uid-501 process. The fresh
service census reached the display/scaler chain, but no kernel read/write
primitive or uid-0 transition was demonstrated. The static result therefore
does not justify adding a kernel-write stage or changing the device probe
parameters.

## Reproduction

From the repository root:

```sh
venv/bin/python lab/kc/dcp_vtable_audit.py lab/kc/kernel-24A446.decompressed
```

