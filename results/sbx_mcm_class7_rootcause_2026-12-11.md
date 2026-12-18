# MCM class-7 root cause: containermanagerd mints a part-URL token with no part-level containment check

/**
 * [INPUT]: consumes the on-disk A/B dyld-cache images of the 27.0 (24A446) and
 *          27.2 (24B156) `ContainerManagerCommon` (the containermanagerd MCM
 *          implementation) and `libsystem_containermanager`, plus the
 *          shared-cache selector stubs, all under `.analysis/sbx_mcm/`. Reads
 *          the device-confirmed primitive recorded in STATUS.md (2026-12-11)
 *          and `results/sbx_systemgroup_mg_write_23E254_2026-12-11.md`, and the
 *          client-side probe in `JBApp/SandboxProbes.swift`.
 * [OUTPUT]: the static root cause for why an MCM class-7 query with an empty
 *          `partDomain` mints a usable sandbox extension for a symlink-resolved
 *          path outside the queried container. Exact mint-chain symbols and
 *          addresses, the absence of a part-level containment check, the
 *          24A446-vs-24B156 delta, and the SystemGroup-reachability verdict.
 * [POS]: the host-only, static explanation of the sandbox-escape primitive. It
 *        explains the observed escape; it does not re-run it. The device
 *        receipt is `results/sbx_systemgroup_mg_write_23E254_2026-12-11.md`;
 *        STATUS.md cites this file.
 */

Host-only static analysis. No device was touched. Claims are labelled **[O]**
(observed in the named image) or **[I]** (inferred). Nothing in this file is
decompiler prose: every address was read from the named Mach-O/section.

## 0. Targets, pins, addressing

| Item | 24A446 (iOS 26.x, minos 27.0) | 24B156 (iOS 27.2, minos 27.2) |
|---|---|---|
| `ContainerManagerCommon` | `__TEXT` vmaddr `0x206f24000`, syms 7183 | `__TEXT` vmaddr `0x207dfc000`, syms 7379 |
| `libsystem_containermanager.dylib` | `__TEXT` vmaddr `0x207044000` | `__TEXT` vmaddr `0x207f48000` |
| VA -> file offset | `VA - 0x206f24000` (CMC) | `VA - 0x207dfc000` (CMC) |

**[O]** Extracted dylibs carry **zero-size `__auth_stubs`**; every
`bl <low>` in the extracted `ContainerManagerCommon` lands on a *branch island*
or *selector stub* in the dyld shared cache, not on the callee. All selector
names in this file were recovered by decoding the shared-cache stub pattern
(`adrp x1,<page>; add x1,x1,#imm; b <objc_msgSend>`) against
`.analysis/glyph_{24A446,24B156}/24*__iPhone14,6/dyld_shared_cache_arm64e*`.
No anonymous `bl` target in this file is named without that resolution.

**[O]** The anchor is `ContainerManagerCommon` (ObjC `MCM*` implementation),
**not** `libsystem_containermanager`, for the mint; the latter is the client
library and only supplies string helpers.

## 1. The mint chain (24A446)

Class-7 query, identifier = the caller's own app-group id, `part = 3`,
`partDomain` unset, flags `0x8100000000`.

```
-[MCMCommandQuery execute]                                0x206f37e94
  -> -[MCMCommandQuery _processContainers:finalize:]      0x206f2e678
  -> -[MCMCommandQuery _finalizeWithContainers:error:]    0x206f49db8
       -> -[MCMCommandQuery _checkIfSecureContainers:error:]   0x206fc573c   <- integrity gate
       -> -[MCMResultQuery _compileContainerDataForIndex:...]  0x206f4c7a8
            -> -[MCMContainerPath urlForPart:partDomain:error:] 0x206f38e48   (via stub 0x2080d6f80)
            -> -[MCMResultQuery _tokenForContainerPath:...]     0x206f4cbc0
                 -> -[MCMSandboxExtension tokenForPart:partDomain:error:]  0x206f2a508
                      -> -[MCMContainerPath urlForPart:partDomain:error:]  0x206f2a704
                      -> _container_sandbox_issue_custom_extension
                                    (libsystem_containermanager 0x20704a8d8, site 0x206f2ac74)
```

Access gating is class-scoped and separate from the path:

```
-[MCMCommandQuery _canAccessAllContainersWithEntitlements:]         0x206f35574
  -> -[MCMEntitlements isAllowedToPerformOperationType:
        forAllContainersOfContainerConfig:part:partDomain:access:]  0x206f489c0
```

`_canAccessAllContainersWithEntitlements:` passes the query's `part` and
`partDomain` through and returns allowed when `entitlements.allowed` (ivar bit
`[self+0x18]&1`) or `entitlements.otherIDLookup` is set, or when the generic
`isAllowedWithContainerConfig:part:partDomain:operation:access:`
(stub `0x2080d5740`) or `lookup` admits it **[O]**.

## 2. The only path-integrity gate is container-level

`-[MCMCommandQuery _checkIfSecureContainers:error:]` **0x206fc573c** is the
sole caller of `_checkIfSecureURL:error:` (call-site map:
`0x206fc5834` is the only site in the image) **[O]**.

```
206fc5790  bl  0x2080d49f0   ; objc_msgSend("hasDynamicProtection")
206fc579c  cbz w23, 0x206fc5888                  ; false -> securedByPlatformPolicy branch
...
206fc5808  bl  0x2080d3e80   ; objc_msgSend("containerPath")   <- container, not the part
206fc5814  bl  0x2080d3d50   ; objc_msgSend("containerDataURL")<- the container DATA ROOT
206fc582c  mov x0, x21
206fc5830  mov x2, x25                            ; x2 = containerDataURL
206fc5834  bl  0x2080d24d0   ; objc_msgSend("_checkIfSecureURL:error:")
...
206fc5898  bl  0x2080d6770   ; objc_msgSend("securedByPlatformPolicy")
...
206fc58cc  mov w2, #0xa1     ; 161
206fc58d0  mov w3, #0x6      ; category 6   -> MCMError(0xa1, 6)
```

**[O]** The gate:
1. For each container, reads `container.containerPath.containerDataURL` — the
   **container root**, never the requested part.
2. If `containerConfig.hasDynamicProtection` is false and
   `containerConfig.securedByPlatformPolicy` is false, it fails with
   `MCMError` type `0xa1`(161), category `6`.
3. It never reads, resolves, or containment-tests the part URL.

`-[MCMCommandQuery _checkIfSecureURL:error:]` **0x206fc5954** builds
`MCMFileHandle` (`_OBJC_CLASS_$_MCMFileHandle` `0x2708810a8`) with
`initWithPath:relativeToFileHandle:direction:symlinks:createMode:createDPClass:openLazily:`
(stub `0x2080d5240`, site `0x206fc59d0`) on the **root** URL path, then calls
`checkAppContainerProtection:error:` (stub `0x2080d39d0`, site `0x206fc59f0`);
failure -> `MCMError` `0x90`(144, NSerror subclass) or `0xa1`(161) **[O]**.
This is an *"is this container root a real app container"* check, evaluated on
the container root only.

**Root cause, one paragraph.** The query/mint path treats the requested part as
pure string composition and never canonicalizes it. `_checkIfSecureContainers:`
proves only that the container *root* is an app container; the container root
here is the caller's own app-group container, which is genuine, so the gate
passes. `urlForPart:partDomain:error:` then concatenates the part subpath onto
the container data URL with no filesystem access, and
`tokenForPart:partDomain:error:` hands that literal string to
`_container_sandbox_issue_custom_extension`. Because the symlink
(`<own group>/Library/Caches` -> victim) is resolved by the kernel sandbox at
extension-consume / path-lookup time and not by containermanagerd at mint time,
the daemon mints a token whose path, once resolved, is the victim. The missing
check is the **part-level containment test**; it exists in this image
(`-[MCMFileManager realPathForURL:ifChildOfURL:]` `0x206f78a90`) but is never on
the query path.

## 3. The part URL is string composition only

`-[MCMContainerPath urlForPart:partDomain:error:]` **0x206f38e48** **[O]**:

```
206f38e88  sub  x8, x21, #0x2
206f38e8c  cmp  x8, #0x5
206f38e90  b.hs 0x206f38f40           ; part < 2 or part > 6 -> error 0x26(38)/cat 3
206f38edc  bl   0x2080d3d50          ; objc_msgSend("containerDataURL")   <- registered string
206f38f0c  bl   0x208001240          ; objc_msgSend("URLByAppendingPathComponent:isDirectory:")
206f390d4  ...  brk #0x1             ; part == 1 -> trap
```

`_container_paths_copy_part_subpath(class, part, partDomain)`
(**libsystem_containermanager 0x20705dda8**) is a pure string builder **[O]**:

```
20705de2c  cbz  x2, 0x20705de78      ; partDomain == NULL -> the empty-domain branch
20705de6c  bl   0x2081321c0          ; partDomain != NULL -> asprintf("%s/%s", subpath, domain)
20705de78  bl   0x2081326e0          ; partDomain == NULL -> strdup(subpath)
```

Constant pool (resolved) **[O]**:

| part | subpath | domain format |
|---|---|---|
| 2 | `Library/Preferences` (`0x207078b67`) | `%s/%s.plist` (`0x2070767ba`) |
| 3 | `Library/Caches` (`0x207078b58`) | `%s/%s` (`0x2070767c6`) |
| 4 | `Documents` (`0x207078b7f`) | `%s/%s` |
| 5 | `tmp` (`0x207078b7b`) | `%s/%s` |
| 6 | `SystemData` (`0x207078b89`) | `%s/%s` |

**Answer to Q1 (SystemGroup mint; what the empty-`partDomain` path skips).**
Statically the empty-`partDomain` (unset) path is the extra `strdup(subpath)`
arm above; the set-`partDomain` path is the `asprintf("%s/%s")` arm. Both arms
are string formatting — **neither performs a filesystem access, a realpath, or a
containment test** **[O]**. So the empty-`partDomain` path does not skip an
*in-helper* check; what it produces is a path that is exactly
`<own group container>/Library/Caches` with no domain leaf. Nothing downstream
re-validates that leaf:

* the entitlement gate (`_canAccessAllContainersWithEntitlements:` ->
  `isAllowedToPerformOperationType:forAllContainersOfContainerConfig:...`) is
  **class-scoped** and passes for the caller's own app-group class/identifier;
  it inspects `part`/`partDomain` only through the generic
  `isAllowedWithContainerConfig:part:partDomain:operation:access:` sub-check
  **[O]**;
* the only path-integrity gate (`_checkIfSecureContainers:`) runs on the
  container **root** (§2) **[O]**;
* the mint (`_compileContainerDataForIndex` -> `_tokenForContainerPath:` ->
  `tokenForPart:`) does no realpath (§4) **[O]**.

Root ownership of the resolved target therefore never enters the daemon's
decision: type/ownership/data-protection of the part is enforced by the kernel
sandbox against the *extension's* path token when it is consumed, not by
containermanagerd at mint time. The reason the *escape* uses an unset
`partDomain` (rather than a set one) is a property of the query shape, not of a
skipped daemon check: the client (`JBApp/SandboxProbes.swift:330`) leaves
`container_query_operation_set_part_domain` uncalled, and
`_container_query_operation_set_part_domain` (**lcm 0x207067700**, 24B156
`0x207f5c224`) rejects a NULL domain and requires the query path field
(`query+0x80`) to be set **[O]**.

> **[I]** The client comment at `JBApp/SandboxProbes.swift:137-141`
> ("in 27.2+ canonicalizes the part dir with `realPathForURL:ifChildOfURL:` and
> rejects a symlinked part") is **not corroborated** by the shipped 24B156
> `ContainerManagerCommon`: `realPathForURL:ifChildOfURL:` has no query-path
> caller in either build (§5). If the set-`partDomain` path is refused on
> device, the mechanism is elsewhere (sandbox-extension service or a
> libsystem-side validation), not this symbol.

## 4. The minted extension string is the queried, un-resolved path (Answer to Q2)

`-[MCMResultQuery _compileContainerDataForIndex:container:infos:tokens:error:]`
**0x206f4c7a8** **[O]**:

```
206f4c8b4  bl   0x2080d6020   ; objc_msgSend("part")
206f4c8c0  bl   0x2080d6030   ; objc_msgSend("partDomain")
206f4c8e0  bl   0x2080d6f80   ; objc_msgSend("urlForPart:partDomain:error:")  -> x24 (part URL)
206f4c93c  bl   0x2080d3540   ; objc_msgSend("_tokenForContainerPath:containerIdentity:") -> x26
206f4c95c  bl   0x2080d6960   ; objc_msgSend("setIssuedAnyExtensions:")
206f4c968  bl   0x2080013a0   ; objc_msgSend("UTF8String")   (xpc-append token)
206f4c9a0  bl   0x208009ab0   ; objc_msgSend("fileSystemRepresentation") of the same URL
206f4c9ac  bl   0x20704c9dc   ; _container_object_set_path(container, <unresolved path>)
```

`-[MCMSandboxExtension tokenForPart:partDomain:error:]` (Swift body 0x206f2a508)
**[O]**:

```
206f2a6cc  bl   0x2080d3e80   ; objc_msgSend("containerPath")
206f2a704  bl   0x2080d6f80   ; objc_msgSend("urlForPart:partDomain:error:")
...        (build the extension request from that URL)
206f2ac74  bl -> 0x20704a8d8  ; _container_sandbox_issue_custom_extension
```

**Verdict [O].** Between `urlForPart:` and
`_container_sandbox_issue_custom_extension` there is no
`realPathForURL:`, no `URLByResolvingSymlinksInPath`, and no
`containerPathForRealPath` call. The string used for the token — and for
`_container_object_set_path` — is the *composed container path*
(`<registered container path>/Library/Caches`), i.e. **the queried,
un-resolved path (the symlink), not the resolved SystemGroup target**. The
resolution to the victim happens later, in the kernel sandbox, when the client
consumes/uses the extension.

## 5. Containment machinery exists but is not on the query path

**[O]** Call-site maps (built by decoding shared-cache selector stubs) in
`ContainerManagerCommon`:

| Selector | 24A446 callers | 24B156 callers |
|---|---|---|
| `realPathForURL:ifChildOfURL:` | `0x206f9b4e0`, `0x206f9b53c` — both `-[MCMCommandStageSharedContent execute]` | `MCMCommandStageSharedContent execute` only |
| `realPathForURL:isDirectory:error:` | `_realPathForURL:allowNonExistentPathComponents:`, `mountPointForURL:error:`, `MCMPlistReadOnly _urlByResolvingConfigName:`, `MCMCommandDeleteUserManagedAsset execute` (x2), `containerPathForRealPath` | same family |
| `containerPathForRealPath` | `MCMLibraryRepair`/`MCMContainerCacheEntry _metadataFromContainerPath:` only | same |
| `_checkIfSecureURL:error:` | `_checkIfSecureContainers:error:+0xf8` only | `_checkIfSecureContainers:error:` only |

`_container_realpath` is an **undefined import** in 24A446 CMC and is not
referenced from its `__text`; the string helpers that could canonicalize
(`MCMFileManager realPathForURL:*`) are confined to
`MCMCommandStageSharedContent`, `MCMCommandDeleteUserManagedAsset`, plist
reading, and metadata extraction — **never** the query/token path **[O]**.

Consequence: there is **no part-level containment check anywhere on the
class-7 query/mint path** in either build.

## 6. 24A446 (27.0) vs 24B156 (27.2) delta

Normalized instruction-sequence diff (opcodes/operands with shared-cache stub
targets normalized to selector names) **[O]**:

| Function | 24A446 | 24B156 | result |
|---|---|---|---|
| `-[MCMContainerPath urlForPart:partDomain:error:]` | `0x206f38e48` | `0x207e10954` | `SAME-LOGIC` (167 insns, same selector set) |
| `-[MCMCommandQuery _checkIfSecureContainers:error:]` | `0x206fc573c` | `0x207e9e8a0` | `SAME-LOGIC` (134) |
| `-[MCMCommandQuery _checkIfSecureURL:error:]` | `0x206fc5954` | `0x207e9eab8` | `SAME-LOGIC` (90) |
| `-[MCMCommandQuery _finalizeWithContainers:error:]` | `0x206f49db8` | `0x207e2088c` | `SAME-LOGIC` (548) |
| `-[MCMResultQuery _compileContainerDataForIndex:...]` | `0x206f4c7a8` | `0x207e2325c` | `SAME-LOGIC` (240) |
| `-[MCMResultQuery _tokenForContainerPath:containerIdentity:]` | `0x206f4cbc0` | `0x207e23674` | `SAME-LOGIC` (93) |
| `-[MCMCommandQuery _canAccessAllContainersWithEntitlements:]` | `0x206f35574` | `0x207e0d154` | `SAMESEL` |
| `-[MCMEntitlements isAllowedToPerformOperationType:containerIdentity:part:partDomain:access:]` | `0x206f39284` | `0x207e10d90` | `SAMESEL` |
| `-[MCMEntitlements isAllowedToPerformOperationType:forAllContainersOfContainerConfig:part:partDomain:access:]` | `0x206f489c0` | `0x207e1f68c` | `SAMESEL` |
| `_container_paths_copy_part_subpath` | `0x20705dda8` | `0x207f521d8` | identical (68 insns, same immediates `949`/`25002`) |
| `realPathForURL:ifChildOfURL:` | `0x206f78a90` | `0x207e50ec8` | present; callers unchanged |

**[O]** The one query-path symbol that **changed** is
`-[MCMCommandQuery _queryPlanWithIdentifiers:containerConfig:clientIdentity:error:]`
(24A446 `0x206f4d1ac` -> 24B156 `0x207e23c60`; `SELDIFF`, r≈0.483). The new
selectors appear only in 24B156: `coexistingInstances`,
`defaultInstanceUUID`, `instanceUUID`, and
`initWithContext:identities:createIfNecessary:fuzzyMatchTransient:coexistingInstances:`.
That is the **container-instance** feature (new symbol families
`MCMContainerIdentityRecord _instanceUUID`, `MCMContainerSupersession`,
`MCMCommandSupersedeContainer`), not a containment check. New-in-24B156 symbols
filtered for `contain|realpath|child|sandbox|secure|canonical|escape|guard|validate`
produce only data-protection repair symbols (`MCMMetadataDataProtectionRepair`,
`MCMSetDataProtectionClass`, `MCMCompareDataProtectionClassTarget`) **[O]**.

## 7. Verdict

**Did 27.2.1 (24B156) add a containment check? No [O].** The class-7 mint path
(`urlForPart:` -> `_container_paths_copy_part_subpath` ->
`_compileContainerDataForIndex` -> `_tokenForContainerPath:` ->
`tokenForPart:` -> `_container_sandbox_issue_custom_extension`) is
instruction-equivalent across 24A446 and 24B156, the container-root integrity
gate is unchanged, and `realPathForURL:ifChildOfURL:` retains its non-query
callers. The only query-path change is the unrelated container-instance feature.

**Answer to Q3 (SystemGroup reachability).** The empty-`partDomain` class-7
mint still composes `<own group container>/Library/Caches` and issues a token
for that literal string in 24B156 exactly as in 24A446 **[O]**. Since the gate
is class-scoped and container-root-level, and no part-level containment or
ownership test exists on the path in either build, the SystemGroup reachability
observed on device is **still present in 24B156** as far as static evidence
shows **[O]**. This is a static presence verdict; it is not a device re-run.

## 8. Limitations

* Host-only, static. No device was contacted; the 27.2 device behaviour is
  inferred from the 24B156 image, not re-observed.
* The escape works only where the caller can create the `<own
  group>/Library/Caches` symlink (its own container); the daemon does not
  inspect the symlink target.
* No 27.3 image was on disk, so this file compares 24A446 (27.0) with 24B156
  (27.2) only. No 27.3 claim is made.
* The entitlement layer is described to the granularity of the decoded
  branch structure (§1); `isAllowedWithContainerConfig:part:partDomain:operation:access:`
  has no ObjC method-list entry in the extracted image (stub-only, resolved to
  the selector) and was not fully decoded.
* `JBApp/SandboxProbes.swift:137-141` asserts a 27.2+ `realPathForURL:ifChildOfURL:`
  canonicalization on the set-`partDomain` path; the shipped 24B156 CMC does
  not support that attribution (§3). Left as an open [I].
