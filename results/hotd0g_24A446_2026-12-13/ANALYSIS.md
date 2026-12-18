<!--
[INPUT]: the vendored lostfnm/hotd0g repository (commit 7419636, 2026-12-12),
         its README, its poc/ Xcode project (Hotd0gShim.{h,m},
         ContentView.swift), and the on-disk dyld shared caches for
         24A446 and 24B156 plus the a446->b156 Entitlements diff.
[OUTPUT]: what hotd0g is, its two-bug chain, an on-disk match of the
          vulnerable XPC method against our target builds, its relation to
          the class-7 MCM / worse_query lane, and the build/install status.
[POS]: per-lead write-up for the sandbox-escape lane. It does NOT touch the
       kernel-R/W primitive verdict in ../BUG_INVENTORY_2026-11-27.md.
-->

# hotd0g — missing bookmark-authorisation in VoiceShortcuts + PhotosFileProvider traversal

Vendored at `results/hotd0g_24A446_2026-12-13/hotd0g` (`git clone --depth 1
https://github.com/lostfnm/hotd0g.git`). GPL-3.0, author Simon Münch
(`lostfnm`), one commit `74196365492f8c1132587869b60984aa7f8ab978`,
2026-12-12. README self-describes it as "a sandbox escape for iOS 15.0 to 27.3
(RC)", 0-day at write time (reported 2026-07-24, no fix shipped).

Target of this receipt (fixed): **iPhone 16e / `iPhone17,5` / `t8140` /
arm64e**, builds **24A446** (iOS 27.0.1, the device) and **24B156** (iOS 27.2.1,
the patch-diff image). Evidence classes: **[O]** observed on these images;
**[I]** inferred; **[U]** unverified (needs the device).


---

## 1. TL;DR

**[O]** hotd0g is a **userspace sandbox escape**, not a kernel primitive. It
chains two independent defects:

1. **Missing authorisation check** (CWE-862) on
   `-[VCVoiceShortcutManagerAccessWrapper resolveBookmarkData:completion:]`,
   exported by `siriactionsd` over the mach service
   `com.apple.siri.VoiceShortcuts.xpc`. The method resolves *caller-supplied*
   bookmark data into a security-scoped `FPSandboxingURLWrapper` and never
   consults `VCAccessSpecifier allowFileBookmarksAccess` — the gate its sibling
   `resolveFilePath:workflowID:completion:` does apply.
2. **Path traversal in `PhotosFileProvider`**: the forged `fp:` item
   `../../../../Data/Application/...` walks the FileProvider out of its own
   tree into `/private/var/mobile/Containers` (and `/private/var/mobile/Media`).

Result: read/write of the `mobile`-owned roots `/private/var/mobile/Containers`,
`/private/var/mobile/Media`, `/private/var/mobile/Library` (excluding Keychain,
TCC, live Health). This is the **same capability class** as our class-7 MCM /
`worse_query` escape, reached through a **different, unrelated bug**.

**[O]** It is a *different bug*, not a re-derivation of ours: the vulnerable
sink (VoiceShortcuts, not `containermanagerd`), the trigger (a bookmark
identifier, not a symlinked MCM part), and the escalation (FileProvider
traversal) are all disjoint from the class-7 lane.

---

## 2. The chain

### 2.1 Bug 1 — unguarded bookmark resolution (the "LOL, Apple forgot")

`VCVoiceShortcutManagerAccessWrapper` is the XPC-facing wrapper inside
`siriactionsd`. Per the README's own quote of the two methods:

```
resolveBookmarkData:completion:            # VULNERABLE
    url = [NSURL URLByResolvingBookmarkData:bookmarkData ...];   # caller's data
    [url startAccessingSecurityScopedResource];
    wrapper = [FPSandboxingURLWrapper wrapperWithURL:u readonly:!writable ...];
    completion(wrapper, error);

resolveFilePath:workflowID:completion:     # PROPERLY GATED
    if (![self.accessSpecifier allowFileBookmarksAccess]) { ...1011... return; }
    bookmark = [[WFDatabase defaultDatabase] bookmarkDataForWorkflowID:...];
    ... same resolve ...
```

Two differences: the vulnerable one takes the bookmark **from the caller**
(the gated one looks it up in `WFDatabase` by `workflowID`), and it **omits the
`allowFileBookmarksAccess` gate**.

On top of that, `siriactionsd` resolves the FileProvider *identifier* on a path
that never verifies the embedded per-app HMAC "blob" the README documents
(`fp:/<blob>/<provider>/<domain>/<item>`). So a real `blob` can be kept and the
`provider` / `domain` / `item` fields swapped to anything.

### 2.2 Bug 2 — PhotosFileProvider traversal (the escalation)

Point the identifier at provider `com.apple.mobileslideshow.PhotosFileProvider`
with `item = ../../../../Data/Application/...`. The provider does not validate
the item path, so the resolved URL leaves its own tree and lands in
`/private/var/mobile/Containers` — giving read/write of other apps' data. The
same forge against `com.apple.FileProvider.LocalStorage` with `item = fid=<inode>`
(an inode number) resolves any inode to its path via `fsgetpath`, reaching
`/private/var/mobile/Library`.

### 2.3 Client shim (`poc/hotd0g/Hotd0gShim.m`, 1302 lines)

- `hd_connect` — `NSXPCConnection initWithMachServiceName:@"com.apple.siri.VoiceShortcuts.xpc"`,
  interface built from the **daemon's real protocol**
  `NSProtocolFromString(@"VCVoiceShortcutManagerXPCInterface")`, then a control
  call `getVoiceShortcutsWithCompletion:` to confirm the harness replies.
- `hd_grant(path)` — bookmark the path client-side, send it through
  `resolveBookmarkData:`, KVC-read `scope`/`url` off the returned wrapper,
  `sandbox_extension_consume(scope)`, then compare `access()`/`opendir()` before
  and after to prove the token bought new access.
- `hd_photos_grant(path)` / `hd_fid_grant(path)` — the two escalation routes in
  §2.2. Both forge the `fp:` string, rebuild the bookmark's key `0x2070` record
  (`RebuildWithKey`), resolve, and report which URL came back.
- `hd_inode_sweep` — `fsgetpath` over an inode range builds the
  `path -> inode` map that `fid=` needs for paths the sandbox cannot `stat`.

The shim is a probe, not a persistence tool: every action is a query or a
non-destructive `access(W_OK)` capability check; the UI never writes.

---

## 3. On-disk match against our target builds

The relevant code lives in
`/System/Library/PrivateFrameworks/VoiceShortcuts.framework/VoiceShortcuts`
(the `siriactionsd` binary itself is a 0xd0-byte `__swift5_entry` stub that just
loads this framework). Extracted from the local glyph caches with
`ipsw dyld extract ... --objc` into `results/hotd0g_24A446_2026-12-13/extract/`.

| what | 24A446 (27.0.1) | 24B156 (27.2.1) | verdict |
| ---- | --------------- | --------------- | ------- |
| `-[VCVoiceShortcutManagerAccessWrapper resolveBookmarkData:completion:]` | present, RVA `0x674b8` | present, RVA `0x62010` | **[O] both** |
| `-[VCVoiceShortcutManagerAccessWrapper resolveFilePath:workflowID:completion:]` | present, RVA `0x66e5c` | present, RVA `0x619b4` | **[O] both** |
| the unguarded method's instructions | 180 disassembly lines | 180 lines | **[O] byte-identical encodings** |
| the gated method's instructions | 342 lines | 342 lines | **[O] byte-identical encodings** |
| `com.apple.siri.VoiceShortcuts.xpc` in the fileset | — | mach-lookup exception entitlement on Setup.app, SiriSuggestionsLightHousePlugin, others | **[O] real service** |
| `siriactionsd` runs as | `mobile` (not root), `daemons_full_24A446.txt:426` | — | **[O]** |
| provider app group `group.com.apple.mobileslideshow.PhotosFileProvider` | present (`Entitlements.md:3259`) | — | **[O] provider name real** |

**[O] Structural difference (the bug):** `resolveFilePath:` opens with a
`tbz w<reg>, #0x0, <denial>` branch on a boolean auth result (the
`allowFileBookmarksAccess` gate, denial path carries the `1011`/"Access was
denied" family). `resolveBookmarkData:` has no such branch: its only early exit
before the resolve is `cbz x21` (the resolve itself returned nil). This is the
missing gate, visible in the raw bytes.

**[O] Not patched on our axis:** the two functions are instruction-identical
between 24A446 and 24B156 (diff is only in slid addresses and the disassembler's
nearest-symbol labels). 24B156 is 27.2.1; hotd0g claims through 27.3 RC.

---

## 4. Relation to our lanes

| | hotd0g | our class-7 MCM bug / `worse_query` |
| --- | --- | --- |
| sink | `siriactionsd` / VoiceShortcuts XPC | `containermanagerd` (MCM `container_query`) |
| defect | missing authorisation check (CWE-862) | missing part-path containment check in a mint |
| trigger | caller-supplied FileProvider bookmark identifier | symlinked `<appgroup>/Library/Caches` + class-7 query |
| escalation | PhotosFileProvider traversal / LocalStorage `fid=` | kernel sandbox resolves the symlink at consume |
| reach | `/var/mobile/{Containers,Media,Library}` | MCM-managed containers incl. SystemGroups |
| second bug | yes (PhotosFileProvider) | no (single defect) |
| entitlement needed | none for the bug path *(author claim; **[U]** on our device)* | app group required |

Both are **userspace sandbox escapes**, both end at the same wall:
`kread backend: NONE`, `kwrite backend: NONE`, `target proof: CLOSED`
(`../BUG_INVENTORY_2026-11-27.md`). hotd0g adds no kernel primitive.

**[I] Worth noting for us:** hotd0g is a *second, independent route* to the same
`mobile`-owned roots our class-7 lane already reaches, via a subsystem
(VoiceShortcuts / FileProvider) we have not looked at. It is a genuine
cross-check that the reach ceiling is a class property, not a bug-specific one.

---

## 5. Build / install status

- **[O] Builds clean, unsigned.** `xcodebuild -project hotd0g.xcodeproj -scheme
  hotd0g -configuration Debug -destination 'generic/platform=iOS'
  CODE_SIGNING_ALLOWED=NO build` → `** BUILD SUCCEEDED **` against Xcode 27.2 /
  iPhoneOS27.2 SDK, target `arm64-apple-ios17.0`. Product:
  `results/hotd0g_24A446_2026-12-13/build/Build/Products/Debug-iphoneos/hotd0g.app`.
- **[U] Install / run: NOT done.** The device is **offline this session**
  (`idevice_id -l` empty; `ideviceinfo -u <DEVICE_UDID_16E>` →
  "Device not found"; `devicectl list` shows `AiPhone` *unavailable*; no
  `iproxy`/`tunneld` running). Target execution is therefore **unverified**.
- To install on the 16e once it is back: sign with a Development profile
  (bundle id is `com.example.hotd0g`, no special entitlement is declared in the
  shim — the exploit rides the daemon's missing check, not an app entitlement),
  then `ideviceinstaller -i hotd0g.app` or `xcrun devicectl`.

---

## 6. Open items

1. **[U] Service reachability from our sandbox.** The claim that a *plain*
   sandboxed third-party app can look up `com.apple.siri.VoiceShortcuts.xpc`
   without a `com.apple.security.exception.mach-lookup.global-name` entry is
   the load-bearing assumption. Apple's own clients (Setup.app, etc.) *do*
   declare it as an exception, which is consistent with the service not being
   globally reachable by default. Verify with a lookup attempt from SPBYHelper
   on the 16e before trusting the route. **(one focused on-device test)**
2. **[U] PhotosFileProvider traversal not statically verified.** The appex is
   not in the dyld shared cache, so its item-path handling is unread from our
   images. The a446→b156 diff shows only a `ContentProvenance` addition
   (`_PXAsyncShareFileProviderErrorIsProvenanceFatal`, +280 B on one function),
   not a path-validation fix — but "not fixed" is **[I]**, not proven.
3. **[O→I] Where `allowFileBookmarksAccess` lives.** The selector is in the
   shared-cache symbol table and the `.26.dyldreadonly` subcache but not in
   VoiceShortcuts' own `__objc_methname`; the receiver `VCAccessSpecifier` and
   the gate's home image are not yet resolved. Cosmetic for the verdict.

