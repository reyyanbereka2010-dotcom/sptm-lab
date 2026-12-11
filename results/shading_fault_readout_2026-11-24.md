# 112611 — fault readout restored; root cause narrowed to the pointer plant

Date: 2026-11-24 · Device: MiPhone iPhone14,6, 27.0.1 / 24A446

## Correction to the earlier note

The claim in `shading_heapmesh_2026-11-24.md` that iOS was suppressing crash
reports was **wrong**. The reports were being pulled; I was reading a stale
directory and matching on the wrong slice of the output. A fresh pull shows
`VTDraw-2026-11-24-18*.ips` for every run — crash reports land normally, and
`.ips` parsing gives registers, `pc`, `far`, `esr` and symbolicated frames.

Do **not** re-derive this: the readout works with plain
`idevicecrashreport -u <udid> -k <dir>` + a JSON parse of header line + body.

## What the crash actually says

Newest run (`shading hrel -0x120 3 0x101 0xbd0`):

```
exception: EXC_BAD_ACCESS / SIGSEGV
subtype:   KERN_INVALID_ADDRESS at 0x3ff0000000000000
far:       4607182418800017408  == 0x3ff0000000000000   (the bits of 1.0)
esr:       (Data Abort) byte read Translation fault
pc:        cg_shading_type5_draw + 0x147950   (matchesCrashFrame)
thread:    spby.ssh.builtin
frames:    cg_shading_type5_draw -> CGShadingDrawInContextDelegate
           -> ripc_DrawShading -> op_sh -> pdf_scanner_handle_xname -> CGPDFScannerScan
```

Registers of interest (`x26=6`, `x27=1`, `x28=2`) show the fake mesh **is being
walked** — the loop/counter state is live and plausible. `1.0`
(`0x3ff0000000000000`) appears in `x2`, `x9`, `x13`, `x14`, `x25`, and the fault
is a load from a pointer holding exactly `1.0` at offset 0.

## Conclusion

The construction reaches `cg_shading_type5_draw` and the fake mesh is consumed,
but **a pointer-valued plant is missing and has fallen back to the default
`1.0`**. Integer-ish plants are present; the pointer plants are not. So the
blocker is not the mesh's location (the heap move is fine) and not memory
corruption — it is the **encoding of pointer plants** through the shading
function.

Working hypothesis to test next (cheap, host-side first): for a pointer plant the
generator needs `C1 = value / P` with `P = 1/255^134` (`Double(bitPattern: 7)`).
A pointer's value as a double is subnormal (~1e-313), so `C1` is a normal ~1e9 —
arithmetically fine — but the *round trip* (format `%.17f`, parse, multiply by
`P`) is what must be verified per slot, not assumed.

## Next step (decisive, one cycle)

Instrument `runHeapMesh` to append, into the **journal** (which is flushed before
the draw and survives the crash), the encoded `C0`/`C1` decimal strings for slots
95/96/97 together with the value each decodes back to. Fire once, relaunch
**without reinstalling** (a reinstall recreates the container and destroys the
journal), then read the journal from the same container and compare against the
intended bit patterns. That distinguishes "plant never written" from "plant
written and lossy", which is the last unknown between here and a surviving
render.

## Tooling notes worth keeping

- `ideviceinstaller` requires the `install PATH` subcommand — `-i` is not a
  valid flag and fails silently.
- A reinstall recreates the app container, so any file written by a crashed run
  is gone unless read before the next install.
- Crashes land in thread `spby.ssh.builtin` because the draw runs on the SSH
  command thread.
- The in-app signal-handler fault logger (`JBApp/FaultLog.swift`) installed
  cleanly (`fd=19 buf=true`) but produced no record for either `abort()` or the
  draw fault — it is not a usable readout on this platform and should not be
  relied on.
