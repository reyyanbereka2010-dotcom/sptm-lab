# 112611 — heap-backed mesh variant: built, deployed, unverified

Date: 2026-11-24 · Device: MiPhone iPhone14,6, 27.0.1 / 24A446 · app `com.sptm-lab.SPBYHelper2`

## What was built

The lab's own notes (STATUS item 82, `cg_shading_span_store_2026-11-07.txt`) name
the blocker for a surviving render: the fake mesh is planted at `out[70..82]`,
which sits inside the 72-byte vertex-output path, so the vertex stores overwrite
the mesh fields with `1.0`/`0` before phase 2 dereferences them.

Two new commands implement the prescribed fix — the mesh object now lives in the
app's own heap, out of the write window:

- `shading heap TARGETHEX [COUNT] [BOUND] [FPOFFHEX]` — absolute target
- `shading hrel <+/-OFFSETHEX> [COUNT] [BOUND] [FPOFFHEX]` — target relative to
  the calibrated draw frame

Mesh layout (raw 64-bit stores, matching the integer reads the renderer does):

```
mesh+0x00 = 0                 refcount (keeps the cleanup path that skips frees)
mesh+0x20 = 1                 scale
mesh+0x38 = 0                 base
mesh+0x48 = BOUND             inner triangle bound
mesh+0x50 = TARGET - 0x30     records; records[6] is the first fake-driven deref
plants: out[95] = params (in-frame), out[96] = COUNT, out[97] = mesh pointer
```

Source: `/Users/USER/.hermes/cache/scratch/spby_verify/src_heap/`
(`JBApp/ShadingSelftest.swift` → `runHeapMesh`, `JBApp/SSHServer.swift` → dispatch).
Build: `xcodebuild … -configuration Release -destination generic/platform=iOS
-allowProvisioningUpdates -derivedDataPath dd_heap build` → **BUILD SUCCEEDED**.
Installed with `ideviceinstaller -u <udid> install <app>` (**note: `-i` is not a
valid flag and silently does nothing — it must be the `install` subcommand**),
launched with `devicectl … process launch … -- -startHelper`. Both commands
verified live on the device (`shading hrel` prints its usage line).

## What happened when fired

| run | target | count | bound | result |
|---|---|---|---|---|
| 1 | CG `__TEXT` `0x1900701a4` (unslid `0x183d741a4` + slide `0xc2fc000`) | 3 | 3 | app terminated |
| 2 | fp−0x120 (params slot, holds a valid stack pointer) | 3 | 3 | app terminated |
| 3 | fp−0x120 | 0 | 3 | app terminated |
| 4 | fp−0x120 | 3 | 0x101 | app terminated |

The pre-draw journal line confirms the construction is being formed correctly:

```
2026-11-24 18:37:14 HEAPMESH leak=0x16d262698 fp=0x16d261ac8 mesh=0x104665400 target=0x1900701a4 bound=3
```

`fp = leak − 0xbd0` matches the calibrated offset, and `mesh` is a real heap
address, so the new path is live and computing what it should.

## Why this stopped

**No crash report is produced for any of these runs.** A fresh
`idevicecrashreport -k` pull contains no `VTDraw`/`SPBYHelper` crash for
2026-11-24 — only a `JetsamEvent` at 17:19 and the last real crash from
2026-11-21. That is the report throttling already documented in
`cg_shading_controlled_write_2026-11-02.md` §"Crash-report throttling"
(`consecutiveCrashCount` climbing), so "no report" is **not** evidence of no
crash — the process does terminate (SSH drops every time).

Without the fault address I cannot distinguish the remaining failure modes:

- the mesh is now correct and the read faulted at the value of `*TARGET`
  (which would be success for the read primitive), from
- the tail still aborts on the guard slots (`out[90]`/`out[91]` alias
  `[fp−0x138]`/`[fp−0x140]`), from
- the decode itself is dying earlier.

Blind firing on a device with no readout is not a convergent loop, so this
stopped at four throws rather than continuing.

## Next step (concrete, one iteration)

1. Restore the readout: bounce the host (reinstall resets
   `consecutiveCrashCount`) or pull with `pymobiledevice3 crash pull`, as the
   Nov 1/2 sessions did.
2. With the fault address in hand, set `BOUND ≥ 0x101` **and** the two guard
   slots (`out[90]`, `out[91]`) to the store-time `x21`/`x22` values — the
   "one empirical iteration" named in the Nov 2 note but never completed.
3. Re-fire `shading hrel -0x120 3 0x101 0xbd0`; a `SURVIVED` plus a saved
   bitmap is the first surviving render, and the arbitrary-read channel
   becomes usable in-process.
