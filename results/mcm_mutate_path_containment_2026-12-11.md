<!--
[INPUT]: `JBApp/SandboxProbes.swift` (`sbmcm mutate`, added 2026-12-11) driven
         over `lab/spby_remote.py` to the physical 16e (24A446), and the static
         exports/disassembly of the 24A446 `libsystem_containermanager.dylib`
         and `ContainerManagerCommon` under `.analysis/sbx_mcm/`.
[OUTPUT]: the first mutating-verb probe of the MCM client: the client-identity
          construction that works on 24A446, and the observation that
          `container_create_or_lookup_path` returns a container object for any
          caller path with no containment rejection - the same weakness family
          as the proven class-7 query, now on the create/lookup path.
[POS]: first step of the M1 "root write via containermanagerd" chain in
       `results/fairplayd_taskport_recon_2026-12-11.md`. Extends the class-7
       root cause (`results/sbx_mcm_class7_rootcause_2026-12-11.md`) from the
       query verb to the mutating verb.
-->

> **CORRECTED 2026-12-11 — read `results/mcm_mutate_path_containment_REFUTED_2026-12-11.md` first.**
> §0 and §2 below are wrong. `container_create_or_lookup_path` has **no path
> argument**; every object this probe obtained was the caller's own container,
> selected by `(class, identifier)`, and a foreign identifier is refused with
> `err=0x37`. The recovery of the client constructor (§1) and the crash
> observations (§3) still stand. This file is kept as the record of the wrong
> reading and its cause.

# MCM mutating verb: no containment check on the caller path (24A446)

**Date:** 2026-12-11 · **Device:** iPhone 16e `iPhone17,5`, **24A446 (iOS 27.0.1)**, uid 501
**Claims:** **[O]** observed on the named device/host, **[I]** inference

## 0. Result in one line

`container_create_or_lookup_path` accepts a **caller-supplied path** and returns
a container object for it **without any containment rejection** — including paths
this process cannot `open()` and paths that do not exist **[O]**. Classes 2 and 3
return objects; classes 7 and 13 return nil with error `0x37` **[O]**.

## 1. The client identity [O]

`container_manager()` is **not exported** on 24A446. The mutating verbs need a
`container_client_t`, which we build from our own audit token:

```
client = container_client_create_from_audit_token(&audittoken, 0, &err)
  -> kr(task_info TASK_AUDIT_TOKEN=15) = 0x0, err = 0, client = 0x146cb82a0   [O]
```

Signature recovered from the 24A446 stub (3 args; arg3 is the error out-param,
`str x8,[x19]`; arg1 is a 32-byte `audit_token_t`, `ldp q0,q1,[x0]`). Arg2 is
forwarded to `…_with_launch_persona`; `0` is accepted.

## 2. The containment observation [O]

`sbmcm mutate` calls, for each candidate,
`container_create_or_lookup_path(client, class, identifier, path, create, NULL, &err)`:

| candidate | class | path | `open(path)` from us | result |
|---|---|---|---|---|
| own-Documents | 7 | our `…/Documents` | OK | `obj=nil err=0x37` |
| own-root | 7 | our container root | OK | `obj=nil err=0x37` |
| own-root | 3 | our container root | OK | **`obj=0x…`** |
| own-root | 2 | our container root | OK | **`obj=0x…`** |
| own-root | 13 | our container root | OK | `obj=nil err=0x37` |
| user-path | 3 | `/private/var/mobile/Library/FairPlay` | **DENIED errno=1** | **`obj=0x…`** |
| user-path | 3 | `/private/var/mobile/Containers/Data/Application` | **DENIED errno=1** | **`obj=0x…`** |
| user-path | 2 | `/private/var/mobile/Library/FairPlay` | **DENIED errno=1** | **`obj=0x…`** |

The daemon resolves neither the path against the caller's container root nor the
caller's class, for classes 2 and 3. The `CONTROL open(path)=DENIED` line is the
in-process control in the same call, so the object is not explained by our own
access.

`err = 0x37` (55) is returned for class 7/13 with a bundle identifier; it is the
class/identifier-key rejection, not a path rejection.

## 3. What does NOT hold yet [O]

- `create=1` at a **new** path inside our own container (`…/Documents/sbxnew`)
  still reported `CONTROL open(path)=DENIED errno=2` and created nothing — so the
  `path` argument of this verb is **not** a create destination. The verb's exact
  role for `path` is unresolved.
- `container_object_get_path` / `container_object_get_class` on an object returned
  by this verb **crash the helper** (two attempts, `deep=1`). The returned object
  is therefore not a plain `container_object_t`, or those are not the accessors
  for its type. `deep=1` is left in the probe but is known-unsafe.
- No write has been performed. This step is a **lookup only**.

## 4. Why this matters for the root chain [I]

`container_delete(container_t, int*)` and `container_replace(old, new, …)` act on
a container object. If the object returned for an arbitrary path keeps that path
as its backing store, then a delete/replace on it is a **root operation at a path
we chose**. That is the same family as the class-7 query bug (a part-URL the
daemon never resolves against the container root), moved onto a mutating verb.

The open question is now precise: **which field of the returned object holds the
backing URL, and does `container_delete` / `container_replace` resolve it?**
Answering it needs either the client prototype or a guarded `container_delete`
against a scratch path we create first.

## 5. Reproduce

```
PY=$HOME/pwnenv/bin/python
$PY lab/spby_remote.py --host 127.0.0.1 run "sbmcm mutate"
$PY lab/spby_remote.py --host 127.0.0.1 run "sbmcm mutate class=3 path=/private/var/mobile/Library/FairPlay"
$PY lab/spby_remote.py --host 127.0.0.1 run "sbmcm mutate class=3 create=1 path=<own container>/Documents/sbxnew"
```

Build: `bash lab/sbx_build.sh` then `xcrun devicectl device install app` +
`… process launch com.sptm-lab.SPBYHelper2` (UDID <DEVICE_UDID_16E>).
