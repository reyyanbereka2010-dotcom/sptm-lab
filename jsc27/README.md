# jsc27 — JavaScriptCore on iOS 27.0.1 (24A446), arm64e

Started 2026-12-09. This lane covers the WebKit/JavaScriptCore target shown in
the operator's `soon^27` screenshot (iPhone19,2 · A19 · iOS 27.0.1 · 24A446 ·
arm64e). The screenshot's page itself is **not in this workspace**; nothing here
was derived from it. Everything below is derived from Apple's shipped binaries
and from one device launch.

## Target pin

| Fact | Value | Source |
|---|---|---|
| Device available for testing | iPhone 16e (`iPhone17,5`, `t8140` / A18, `AiPhone`), UDID `<DEVICE_UDID_16E>` | `devicectl device info details` |
| OS | iOS 27.0.1, build `24A446`, arm64e | same |
| JavaScriptCore `LC_UUID` | `491B0C39-BD9E-38D5-8E0B-99717AC3531B` | `otool -l` on the extracted image **`[O]`** |
| WebKit version | `625.1.29.10.33` | `ipsw dyld webkit` **`[O]`** |
| `__TEXT,__text` base | `0x19a43f3b0`, 34,044 defined text symbols | `diff_jsc.py` **`[O]`** |
| Fixed build for the diff | iOS 27.2.1, `24B156`, JSC `55C01032-FF55-34C8-84B0-9C44C130EE62`, WebKit `625.2.8.10.7` | same **`[O]`** |

JavaScriptCore is the same binary across devices on one build, so the cache
extracted from the `24A446` iPhone14,6 cache is the code the iPhone 16e runs.
Section A of the device probe verifies this by `LC_UUID` instead of assuming it.

## Reproduce

```sh
# 1. extract the two images from the lab's cached shared caches
ipsw dyld extract .analysis/glyph_24A446/24A446__iPhone14,6/dyld_shared_cache_arm64e \
    JavaScriptCore -o /tmp/jsc24A446 --force
ipsw dyld extract .analysis/glyph_24B156/24B156__iPhone14,6/dyld_shared_cache_arm64e \
    JavaScriptCore -o /tmp/jsc24B156 --force

# 2. diff
python3 jsc27/diff_jsc.py diff /tmp/jsc24A446/JavaScriptCore /tmp/jsc24B156/JavaScriptCore -o jsc27/out

# 3. locate the code behind a new string
python3 jsc27/jsc_refs.py diff-strings /tmp/jsc24A446/JavaScriptCore /tmp/jsc24B156/JavaScriptCore -o jsc27/out/strings_added.tsv
python3 jsc27/jsc_refs.py refs /tmp/jsc24B156/JavaScriptCore --string 'node->tupleOffset() + node->tupleSize() <= m_graph.m_tupleData.size()'
```

## Results

**Diff size `[O]`.** 33,580 names are common to both builds, 3,343 changed,
654 added, 420 removed.

**The diff is dominated by refactor, not by fixes `[O]`.** The `WTF::PtrTag`
enum is renumbered between the two builds (the `MacroAssemblerCodeRef` and
`CodePtr` specialisations move from the 3369/1427/47720 class to 3497/1427/49989
and so on). Every symbol that mentions a tag therefore hashes differently while
doing the same work. A named function in `changed_demangled.txt` is a candidate
only after its disassembly is read; the count is not a vulnerability count.

**New release assertions `[O]`.** Of 1,218 strings present only in `24B156`,
seven are invariant messages rather than build paths or template names. Five
resolve into one function and two into another:

| New assertion | Function | Address in `24B156` |
|---|---|---|
| `&arg >= &inst.args()[0]` | `JSC::B3::Air::validate` | `0x19ba46968` |
| `&arg <= &inst.args().back()` | `JSC::B3::Air::validate` | `0x19ba46968` |
| `elementByteSize(inst.args()[0].simdInfo().lane) >= 2` | `JSC::B3::Air::validate` | `0x19ba46968` |
| `elementByteSize(inst.args()[0].simdInfo().lane) <= 8` | `JSC::B3::Air::validate` | `0x19ba46968` |
| `node->tupleOffset() + node->tupleSize() <= m_graph.m_tupleData.size()` | `JSC::DFG::(anonymous namespace)::Validate::validate` | `0x19c8c4328` |

**These are not attack surface `[I]`.** Both functions are graph validators run
under `JSC::Options::validateGraphs()`, a debugging option that is off in a
release Safari/WebContent engine. The checks harden a validator against a
malformed graph the optimiser would only produce if it were already broken. The
`elementByteSize(…simdInfo().lane)` pair additionally implies the AIR SIMD lane
model changed in 27.2 — new feature work, not a hardening patch. Recorded as a
negative result so a later pass does not re-derive it.

## Device probe

`JBApp/JitProbe.swift` implements the measurement, reachable two ways: the `jit`
command in the app's shell, or the `JitProbe` launch argument, which streams the
same report through `NSLog`.

It reports Section A (which JavaScriptCore image this process maps, by
`LC_UUID`, and whether it equals the `24A446` pin), Section B (an
executable-memory right matrix: `mmap` RWX with and without `MAP_JIT`, `mmap` RW
then `mprotect` RX and RWX, and
`pthread_jit_write_protect_supported_np()`), Section C (the
`hardware.optional.arm.FEAT_PAuth*` facts and the boot identity), and Section D
(whether the process can execute a page it wrote).

```sh
xcrun devicectl device install app --device <DEVICE_UDID_16E> \
  ~/Library/Developer/Xcode/DerivedData/SPBYHelper-*/Build/Products/Debug-iphoneos/VTDraw.app
xcrun devicectl device process launch --console --terminate-existing \
  --device <DEVICE_UDID_16E> com.sptm-lab.SPBYHelper2 JitProbe
```

Run it with `JitProbe`, not `-JitProbe`. `devicectl` parses a leading `-` as one
of its own options even after `--`, and the flag then silently never reaches the
app — the first attempt logged nothing and looked like a crash.

### Measured on iPhone 16e, iOS 27.0.1, `24A446`, 2026-12-09

Transcript: `out/device_jit_console.txt`. All rows `[O]`.

| Test | Result |
|---|---|
| JSC `LC_UUID` in this process | `491B0C39-BD9E-38D5-8E0B-99717AC3531B` — **matches the analysed image exactly** |
| JSC `__TEXT` vmaddr → slid | `0x19a43e000` → `0x1b2dfe000` (slide `0x189c0000`) |
| `mmap` RWX + `MAP_JIT` | fails, `EPERM` |
| `mmap` RW + `MAP_JIT` | fails, `EPERM` |
| `mmap` RWX, no `MAP_JIT` | **succeeds** |
| `mmap` RW → `mprotect` RX | **succeeds** |
| `mmap` RW → `mprotect` RWX | **succeeds** |
| `pthread_jit_write_protect_supported_np()` | `1` |
| `hw.optional.arm.FEAT_PAuth` / `PAuth2` / `FPAC` | `1` / `1` / `1` |
| Executing a page this process wrote | **process killed with `SIGKILL`** |

Section A is the strongest result in this lane: the device maps the exact binary
the diff and the string scan describe, verified by `LC_UUID` rather than assumed
from the build number.

### What the execution result means

`mmap` returning a RWX or RX page is **not** evidence that the page is
executable. The mapping calls succeed, and instruction fetch from the same page
kills the task with `SIGKILL` `[O]`. Because the kill is `SIGKILL` and not
`SIGSEGV`, the in-process `spby_catch_fault` trap cannot observe it — there is no
signal to catch and no fault record `[O]`. The refusal is out-of-band, which on
this platform means the page carries no code signature `[I]`.

Consequences for the lane:

- A third-party app process on `24A446` cannot reach stage `[7] execute` by
  writing instructions into anonymous memory. The wall is at instruction fetch,
  not at `mmap`, and it is not bypassable by choosing different `mmap` flags `[O]`.
- `MAP_JIT` is the entitlement-gated path and it is the one that fails with
  `EPERM`. Whatever grants executable rights must come from a
  `dynamic-codesigning` entitlement, which this app does not have `[I]`.
- **This app builds for `arm64`, not `arm64e`** `[O]` (`lipo -archs` on the built
  binary). Its indirect calls are plain `blr`, so pointer authentication never
  enters the picture here. The operator's screenshot shows a redirect into
  `jitCode+0x10` and an arm64e native exec, which describes a process with its
  own JIT rights and an arm64e image — WebContent, not a container app. Treating
  the two as the same target would be a category error.
- Probing this from an app process is therefore the wrong vantage point for
  stages `[5]`–`[7]`. The measurement above is a boundary, and the next
  experiment has to cross that boundary rather than repeat it.


- Two build details worth keeping:
  - `JBApp/SPBYHelper.entitlements` cannot be built any more. It requests
    `com.apple.ane.iokit-user-access`, which no profile on this account grants,
    and current Xcode fails the build instead of warning. The last successful
    build (2026-11-09) also dropped the key: its signed entitlements were only
    `application-identifier`, `com.apple.developer.team-identifier` and
    `get-task-allow`. Building with an entitlements file that omits the ANE key
    therefore produces a bundle with the same effective signature as the one
    already on the device.
  - The launch argument must not start with `-`. `devicectl` treats a leading
    dash as its own option whether or not a `--` separator precedes it, so
    `-JitProbe` is dropped in silence; `JitProbe` arrives. `JitProbe` matches
    both spellings in `JBAppApp.init` in case a future `devicectl` changes.

## Open

- Bisect the delta. `27.0.1 → 27.2.1` spans the WebKit 625.1 → 625.2 minor bump,
  so genuine 27.2 security fixes are mixed with upstream trunk churn. A `24A446
  → 27.0.2` or `→ 27.1` pair would shrink 3,343 changed names to the fixes that
  matter. Needed input: that build's dyld shared cache.
- Identify the `soon^27` artefact. No file, script or note with `soon^27`,
  `niels` or `7331` exists in this repo, so the operator's page and its
  `[4] memory / [6] redirect / [7] execute` stages are pinned only by the
  screenshot. Ask where the page lives before treating its stage names as
  requirements.
- Cross the execution boundary. The app-process vantage point is now measured
  and closed: `mmap` is permitted, execution is not, and the refusal is
  `SIGKILL`. The next experiment must run where JIT rights exist — a WebContent
  process, or a binary carrying `dynamic-codesigning` — and must observe from
  outside that process, because an in-process trap cannot record a `SIGKILL`.
- Identify the `soon^27` artefact. No file, script or note with `soon^27`,
  `niels` or `7331` exists in this repo, so the operator's page and its
  `[4] memory / [6] redirect / [7] execute` stages are pinned only by the
  screenshot. Ask where the page lives before treating its stage names as
  requirements.
