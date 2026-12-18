<!--
[INPUT]: `JBApp/SandboxProbes.swift` (`sbmcm mutate`, 2026-12-11) driven over
         `lab/spby_remote.py` to the physical 16e (24A446), plus the static
         disassembly of the 24A446 `libsystem_containermanager.dylib`
         (`_container_create_or_lookup_path` -> `_…_for_current_user` ->
         `_…_for_platform` -> `__container_legacy_lookup`).
[OUTPUT]: the corrected prototype of `container_create_or_lookup_path`, the
          refutation of the earlier "no containment check on the caller path"
          reading, and the refutation of client-side identity forgery.
[POS]: CORRECTS `results/mcm_mutate_path_containment_2026-12-11.md` and closes
       the M1 "root write via containermanagerd mutating verbs" lead that
       `results/fairplayd_taskport_recon_2026-12-11.md` ranks first. The root
       chain needs a different primitive; this file says which leads are dead.
-->

# MCM mutating verbs: this API cannot be aimed at a caller path (24A446)

**Date:** 2026-12-11 · **Device:** iPhone 16e `iPhone17,5`, **24A446 (iOS 27.0.1)**, uid 501
**Claims:** **[O]** observed on the named device/host, **[I]** inference
**Status:** refutes `results/mcm_mutate_path_containment_2026-12-11.md` §0 and §2

## 0. Result in one line

`container_create_or_lookup_path` has **no path argument** **[O]**; it resolves a
container from `(class, identifier)` alone, returns the caller's own container,
and refuses a **foreign identifier** with `err = 0x37` **[O]**. A client identity
that claims uid 0 changes neither result **[O]**. The "arbitrary-path container
object" that the first probe reported was our own container, reached because the
`path` value the probe passed was never an input at all.

## 1. The real prototype, recovered from the wrapper chain [O]

Four functions, each an async wrapper that shifts the argument block:

| function | address (24A446 client) | what it forwards |
|---|---|---|
| `_container_create_or_lookup_path` | `0x20706dda0` | captures x1..x6; **x0 is not captured** |
| `_container_create_or_lookup_path_for_current_user` | `0x207056358` | forwards the block unchanged in meaning |
| `_container_create_or_lookup_path_for_platform` | `0x20705614c` | `w2 = 0`; class 7/13 moves the identifier to x2 |
| `__container_legacy_lookup` | `0x207046ec4` | the worker; issues the XPC lookup |

`__container_legacy_lookup` logs its own arguments at `0x207046fdc`:

```
"Requesting container lookup; class = %llu, identifier = %{private}s,
 group_identifier = %{private}s, create = %d, temp = %d, euid = %u, uid = %u"
```

The mapping that reaches that log is:

```
x0 ignored · x1 = container_class · x2 = identifier (const char *)
x3 = create_if_necessary (byte) · x4 = temp (byte)
x5 = container_client_t · x6 = container_error_t *  (out)
```

There is no `const char *path` in the signature. `_container_legacy_lookup(class,
identifier, group_identifier, 0, create, temp, client, out)` is the only call the
path can reach, and the first probe's `path` pointer landed in the **low byte of
`create`** (the wrapper reduces x3 to one byte).

## 2. The corrected on-device result [O]

`sbmcm mutate cand=control|test class=<n> id=<bundle> deep=1 what=dump,cclass`.
The object's first field is a NUL-terminated path string; the dump prints it.

| run | class | identifier | result |
|---|---|---|---|
| own | 3 | `com.sptm-lab.SPBYHelper2` | object, path `/private/var/containers/Bundle/PluginKitPlugin/B58DEF8D-E695-441E-B6A1-DEC1ACFB5180` |
| own | 2 | `com.sptm-lab.SPBYHelper2` | object, path `/private/var/mobile/Containers/Data/Application/9C819886-6DCC-4511-B266-3F52FC98E35C` |
| foreign | 3 | `com.apple.mobilesafari` | `obj=nil err=0x37` |
| foreign | 2 | `com.apple.mobilesafari` | `obj=nil err=0x37` |

The class-2 path in row 2 is **byte-identical** to `NSHomeDirectory()` in the
same run, and the class-3 path is the PluginKitPlugin container that belongs to
our bundle. Both are the caller's own containers, selected by the identifier.

`com.apple.mobilesafari` exists on this device, so `0x37` is a **denial**, not an
"unknown identifier" **[I]**, and it is the same code the first probe saw for its
class-7/class-13 rows.

## 3. Why the first probe read it wrong [O]

The first probe passed seven arguments
`lookup(client, class, id, path, create, NULL, &err)`. The wrapper consumes
x1..x6, so the daemon received `create = path & 0xFF`. Every "[user-path] class=3
path=/private/var/mobile/Library/FairPlay -> obj=0x…" line in the first report is
therefore **the caller's own container**, returned because `class=3` and
`identifier=com.sptm-lab.SPBYHelper2` name our own Bundle container. The binding
`CONTROL open(path)=DENIED` line did not discriminate the two, because the object
never had anything to do with `path`.

## 4. Client-side identity forgery is also refuted [O]

`container_client_create_from_audit_token(token, 0, &err)` accepts a
caller-supplied `audit_token_t` (`kr=0x0, err=0`). The audit token is 8 x uint32
(`auid, euid, egid, ruid, rgid, pid/version, asid, tid`), so `uid0=1` zeroes
`euid` and `ruid`.

```
uid0=1: class=2 id=com.apple.mobilesafari  -> obj=nil err=0x37   (still denied)
uid0=1: class=2 id=com.sptm-lab.SPBYHelper2 -> own Data container (still ours)
```

An identity claiming uid 0 changes nothing, so `containermanagerd` authorises
from the kernel-supplied audit token on the XPC message, not from the client
struct the library builds in our address space.

## 5. Consequence for the root chain [I]

`container_delete(container_t, int *)` and `container_replace(container_t,
container_t, int *)` act on a container object. Every object we can obtain is our
own container, so both verbs are confined to containers we already own. The
"root write via containermanagerd mutating verbs" step of the M1 chain is dead
for a sandboxed caller **without the container-manager entitlements**.

The remaining facts that still stand from the first report, because they are
static or independent:

- `container_manager()` is **not exported** on 24A446; the audit-token
  constructor works and is the way to build a client (`client_create=true`).
- `container_object_get_path`, `container_object_get_identifier`,
  `container_object_get_class` and `container_get_path` all **crash** when called
  on the object this API returns; the object is not a `container_object_t`. The
  only safe reads are the inline path string at `+0x00` and the fields at
  `+0x60..+0x78`.

## 6. Reproduce

```
PY=$HOME/pwnenv/bin/python
R="$PY lab/spby_remote.py --host 127.0.0.1 run"
$R "sbmcm mutate cand=control                       deep=1 what=dump"
$R "sbmcm mutate cand=test class=3 id=com.apple.mobilesafari deep=1 what=dump"
$R "sbmcm mutate cand=test class=2 id=com.apple.mobilesafari deep=1 what=dump"
$R "sbmcm mutate cand=test class=2 id=com.apple.mobilesafari uid0=1 deep=1 what=dump"
```

Static: `otool -tvV -p _container_create_or_lookup_path
.analysis/sbx_mcm/24A446/libsystem_containermanager.dylib`, then the
`_…_for_current_user`, `_…_for_platform` and `__container_legacy_lookup`
listings, and the log format string at `0x207046fdc`.

Build: `bash lab/sbx_build.sh`; install `build/sbx/dd/Build/Products/Release-iphoneos/VTDraw.app`
and launch `com.sptm-lab.SPBYHelper2` (UDID <DEVICE_UDID_16E>).
