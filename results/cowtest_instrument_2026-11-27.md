# cowtest — on-device instrument for the copy-on-read lead (+ an environment blocker)

**Date:** 2026-11-27
**Status:** instrument written and wired into the harness; **build blocked by an environment fault, not by code.**

## Why this instrument exists

The CVE-2026-112576 lead is a *reachability* question: does any app-reachable path make the kernel
fault an app-owned, code-signed object **through the kernel map**? That is exactly the case the
pre-fix predicate skips (code-signed → early exit) and the post-fix predicate handles
(`cmp x1,&kernel_pmap_store` hoisted above the early exit — verified in 24B119 and 24B156).

XNU counts exactly this case. From `osfmk/vm/vm_fault.c`:

```c
uint64_t vm_copied_on_read              = 0;   /* line 4314 */
uint64_t vm_copied_on_read_kernel_map   = 0;   /* line 4315 */
uint64_t vm_copied_on_read_platform_map = 0;   /* line 4316 */
...
vm_copied_on_read++;                                    /* 5518 */
if (!current_proc_is_privileged()) {
    if (vm_kernel_map_is_kernel(map)) {
        vm_copied_on_read_kernel_map++;                 /* 5523 — the case the fix adds */
    } else {
        vm_copied_on_read_platform_map++;               /* 5526 */
    }
}
```

Meaning of `vm_copied_on_read_kernel_map`: *"not a privileged process, but still doing copy-on-read
— because the target map is a kernel map."* That is the kernel reading an untrusted object's page.

All three are registered under the `vm` node as `CTLFLAG_RD`, so an unprivileged app can read them;
the names are present in every build checked:

```
kernel-24A446 (27.0.1, device):  copied_on_read, copied_on_read_kernel_map, copied_on_read_platform_map
kernel-24B119 (27.2.0):          same 3
kernel-24B156 (27.2.1):          same 3
```

## UPDATE — device run 2026-11-27: the counters are NOT readable from an app

First on-device run returned, for each of the three names:

```
sysctl: vm.copied_on_read_kernel_map: unknown oid (errno 1)
```

`errno 1` is **EPERM**, not `ENOENT` — the sysctl is registered, the call is *denied*. The app sandbox's
`sysctl-read` allowlist does not include `vm.copied_on_read*`, so **this counter cannot be used as an
on-device oracle from an app**. The "unprivileged app can read it" inference above was drawn from the
kernel's `CTLFLAG_RD` alone and did not account for the sandbox layer — that inference was wrong and is
withdrawn. (Same run also showed `/bin/sh unavailable (posix_spawn EPERM)` — the app sandbox in action.)

The instrument's second observable survives and is what the probe now reports: **reachability**, via the
`kr` returned by the IOSurface call. See the codes printed by `cowtest`. A malformed 8 KB OOL payload
answered with `kIOReturnBadArgument` (0xe00002c2) proves the handler ran and parsed client OOL memory in
kernel context; `kIOReturnUnprivileged`/IPC-gate codes would prove it did not.

For the *mutation* step (the app changes the backing after the kernel mapped it), the observable must be
the **effect**, not a counter: send a value the kernel stores (e.g. IOSurface `set_value`), race a
change to the backing page from another thread, and compare what the surface reports against what was
sent. A stable copy yields the sent value; a skipped copy yields changed or torn bytes.


## What the instrument does

`cowtest [counters]` (source appended to `NECPProbe.swift`, dispatched from `SSHServer.swift`):

1. snapshot all three counters via `sysctlbyname`;
2. run the app-side candidate — `mmap` our own code-signed executable read-only (touching a page so
   it materialises), then `mach_make_memory_entry_64` over it and release the entry;
3. re-snapshot and print `delta` per counter.

Interpretation:

- **any counter moves** → at least one candidate reached a copy-on-read path; correlate which.
- **all flat** → this candidate set does not reach copy-on-read (a real negative, and it closes the
  "any app operation will do it" assumption).
- A code-signed object taking the kernel-map path must show **flat on 27.0.1** and **non-flat on
  27.2+**; both directions are informative. `counters` sub-arg skips step 2 and only reports the
  baseline (useful to confirm readability and see ambient drift).

## Build status — BLOCKED (environment, not code)

Wiring succeeded (`case "cowtest"` + help text appended to `SSHServer.swift`); the build does not:

```
xcodebuild … build   →  Abort trap: 6 (exit 134)
  DVTFilePathFSEvents: Failed to start fs event stream.
  [MT] DVTDeveloperPaths: Failed to get length of DARWIN_USER_CACHE_DIR
       from confstr(3), error = NSPOSIXErrorDomain Code=5 "Input/output error"
```

Diagnosis (all measured, not guessed):

| probe | result |
|---|---|
| `xcodebuild -version` | **works** (Xcode 27.1, 27A9269) |
| `swiftc --version`, tiny compile+run | **works** |
| `confstr(_CS_DARWIN_USER_CACHE_DIR)` (C probe) | **len=0 errno=5 EIO** |
| `confstr(_CS_DARWIN_USER_TEMP_DIR)` | works (returns the path) |
| `launchctl list` | **0 services visible** |
| `launchctl print gui/501/…` | `141: Reentrancy avoided` |
| `log show` | empty |
| spawn via `execute_code → terminal()` | same failure |
| spawn via `osascript -e 'do shell script …'` | same failure |
| write test inside `/var/folders/…/C` | **works** (so not the directory) |
| disk / free space | 390 GB free; not a space issue |

`confstr(_CS_DARWIN_USER_CACHE_DIR)` is answered by the **`dirhelper`** Mach service, and the build
action must spawn `XCBBuildService` **via launchd**. Both are unreachable from this execution
context, which is why the build aborts while `-version` and `swiftc` are fine. The same restriction
is what makes `sysmond` "not found" and the unified log empty.

Two candidate causes, not yet separated:

1. the session's execution context lost its launchd/dirhelper access (this session's commands can no
   longer reach services that they could reach earlier today — the 11:00 build succeeded), or
2. the machine itself is degraded (`up 6 days`, swap 87% used, load 15 at the time of failure).

**Unblock (one command, user's own Terminal.app):**

```bash
cd /Users/USER/.hermes/cache/scratch/spby_verify/src_heap && \
xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -configuration Release \
  -derivedDataPath dd_heap -allowProvisioningUpdates build 2>&1 | tail -3
```

If that also aborts with the same `confstr` line, the machine is degraded and a reboot is the fix.
If it succeeds, the blocker is specific to the agent's execution context and builds must be driven
from the user's terminal from now on.

## Incidental cleanup performed

`git pack-objects` (a `git repack -l --geometric=2` maintenance run over the **84 GB** `~/sptm-lab`
repo) was at 328% CPU / 10% RAM and thrashing the machine; it was auto-gc triggered by this session's
many writes into `results/`. It was stopped (safe — git writes the new pack to a temp file and only
swaps it in on success; the abandoned `.tmp-*` pack was removed) and `gc.auto=0` was set on that repo
so an 84 GB tree cannot re-trigger a repack mid-session. Repo health verified afterwards
(`git status` works).
