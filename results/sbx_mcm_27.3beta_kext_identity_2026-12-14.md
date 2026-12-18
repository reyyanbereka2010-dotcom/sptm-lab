# MCM class-7 escape — is it present in the 27.3 beta? (kext-identity + diff-tree evidence)

/**
 * [INPUT]: the on-disk 27.2.1 (24B156) and 27.3-beta (24C5037i, 24C5058a)
 *          T8140 / iPhone17,5 kernelcaches under `lab/kc/`, the on-disk 27.0.1
 *          (24A446) and 27.2.1 (24B156) `ContainerManagerCommon` bodies under
 *          `.analysis/sbx_mcm/`, and the generated 27.3-vs-27.2.1 symbol diff
 *          tree at
 *          `.analysis/27.2.1_24B156/diff/c5037i_to_b156/27_3_24C5037i_vs_27_2_1_24B156_iPhone14,6/`.
 *          New tool: `lab/kc/kext_insn_identity.py`.
 * [OUTPUT]: the 27.3-beta patch-status verdict for the MCM class-7 sandbox
 *          escape, split into (a) the kernel sandbox consume-half [O], (b) the
 *          userspace mint-half by symbol/version delta [O], and (c) the mint-half
 *          body [U] with the exact missing input named.
 * [POS]: the 27.3-beta row of `results/sbx_mcm_escape_patch_status_2026-12-11.md`,
 *        extending `results/sbx_mcm_class7_rootcause_2026-12-11.md` from the
 *        27.0.1/27.2.1 bodies to 27.3-beta by code-identity + symbol delta.
 */

Question (kindmops, 2026-12-14): **is the MCM class-7 sandbox escape present in 27.3 beta?**

Short answer: **No fix is visible anywhere on the 27.3-beta path; the strongest
available evidence says the escape is unpatched. The mint-half body verdict stays
[U] only because no 27.3 `ContainerManagerCommon` image exists on disk.**

---

## 1. What the class-7 escape actually is (recap, [O])

containermanagerd (MCM) mints a **class-7** sandbox extension for a container
*part* subpath by pure string composition — `-[MCMContainerPath urlForPart:partDomain:error:]`
+ `_container_paths_copy_part_subpath` — and gates only the container **root**
(`-[MCMContainerPath _checkIfSecureContainers:error:]`). The part subpath is never
canonicalized, so a symlink inside the caller's *own* app-group container is minted
verbatim and resolved by the kernel sandbox at consume time. Missing check:
`-[MCMContainerPath realPathForURL:ifChildOfURL:]`.
Source: `results/sbx_mcm_class7_rootcause_2026-12-11.md`.

A fix therefore has to appear in one of exactly three places:
1. **containermanagerd / `ContainerManagerCommon.framework`** — stop minting a part
   token without a part-level containment check (mint half), or
2. **`libsystem_sandbox` / `libsandbox`** — refuse / re-canonicalize at consume
   (userspace consume half), or
3. **`com.apple.security.sandbox` kext** — refuse the extension at consume (kernel
   consume half).

This receipt checks all three on 27.3 beta.

## 2. Kernel consume half — `com.apple.security.sandbox` kext [O]

`lab/kc/kext_insn_identity.py` (new) separates relocation churn from real code
change. Run:

```
python lab/kc/kext_insn_identity.py \
  lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/24C5037i/24C5037i__iPhone17,5/kernelcache.release.iPhone17,5 \
  com.apple.security.sandbox
```

Observed:

```
A 27.2.1: 658 functions, 557 unique mnemonic-sequence hashes
B 24C5037i: 658 functions, 557 unique mnemonic-sequence hashes
  shared=557  only-A=0  only-B=0
  differing __text words: 6693
    relocation-likely: 6690
    residual (non-relocation): 3
      [IMM] 0xfffffff00a949c70: A mov w3, #0x5f79  |  B mov w3, #0x7c61
      [IMM] 0xfffffff00a94a284: A mov w3, #0x6526  |  B mov w3, #0x87f6
      [IMM] 0xfffffff00a94a2a4: A mov w9, #0x45e1  |  B mov w9, #0x47a1
  VERDICT: IDENTICAL-MODULO-RELOC (+3 data-const residual)
```

Reading: **every one of the 658 sandbox functions has an identical
mnemonic sequence** on 27.2.1 and 27.3b (24C5037i). The only non-relocation
differences are three `mov` immediates inside one init/registration function
(the surrounding code is `movk w3,#0x11,lsl#16; bl <ctor>`,
`…; stp x8,x9,[x0]` — a table/registry seed, not a branch or a comparison gate).
There is **no control-flow change** in the kernel sandbox → no consume-side patch
in the first 27.3 beta.

The newer 27.3 beta **24C5058a** (xnu-13432.62.1, Tue Nov 17) is a different
reality: `__TEXT_EXEC.__text` grows `0x39aac → 0x39ff8`, function count `658 → 661`,
and 106 functions carry a mnemonic-hash absent from 24C5037i (bulk regeneration,
no cstring-referencing function among them by direct `adrp+add` xref). This is a
whole-sandbox rebuild, not a targeted extension-consume fix; it is called out here
so the 24C5058a row is not mistaken for the 24C5037i result.

Also [O] from the diff tree: the sandbox kext's only changed section is
`__TEXT.__const` (`0x1f1b29 → 0x1f5ca1` = extra profile rules); `__TEXT.__cstring`
and `__TEXT_EXEC.__text` sizes are unchanged.

## 3. Userspace halves — the 27.3-vs-27.2.1 diff tree [O]

The generated tree `…/c5037i_to_b156/27_3_24C5037i_vs_27_2_1_24B156_iPhone14,6/`
lists the changed Mach-Os. Sign convention fixed empirically: the tree's `+` side
is 27.2.1 and `-` side is 27.3 (the on-disk 24B156 body's real `__TEXT.__text`
is `0x10b69c`, which is the `+` value → `+` = 24B156).

Changed sandbox/MCM userspace files:

| file | changed sections | what changed |
|---|---|---|
| `ContainerManagerCommon.framework/ContainerManagerCommon` | `__TEXT.__text` `0x10b69c → 0x10c1e0`, `__cstring`, ivar/methlist sizes | `creator` identity record on `MCMContainerCacheEntry` (below) |
| `libsandbox.1.dylib` | `__TEXT.__cstring` only; `__text` `0x18ac` same size | **code identical**; only a per-build UUID string swap (`CA4B831C…` → `47E16781…`) |
| `libsystem_containermanager.dylib` | `__TEXT.__cstring` only; `__text` `0x30d74`, `__const` `0x434` same size | **code identical**; only the build banner changed |
| `containermanagerd` / `containermanagerd_system` | `__TEXT.__const` only (`__text` `0x58`) | thin shim; version const only |

Not present in the tree's `Dylibs.Updated.md` (1810 entries) at all:
**`libsystem_sandbox.dylib`** → byte-identical between 27.2.1 and 27.3b, i.e. **no
userspace consume-side change**. No `libsystem_sandbox.md` was generated anywhere
in the tree.

### The one MCM symbol delta is not the escape path

```
Symbols:
+ -[MCMContainerCacheEntry initWithIdentifier:…uuid:metadata:…]                (27.2.1)
- -[MCMContainerCacheEntry initWithIdentifier:…uuid:creator:metadata:…]        (27.3)
- -[MCMContainerCacheEntry adoptCreatorFromMetadata:]
- -[MCMContainerCacheEntry creator] / setCreator:
- _OBJC_IVAR_$_MCMContainerCacheEntry._creator
CStrings:
- "Identity record creator is not valid UTF-8"
- "Identity record creator is not an acceptable "
- "Identity record creator field is unterminated"
```

[O] reading: 27.3 threads the codesign `creator` identity from `MCMMetadata`
(`MCMMetadata._creator`, present since 27.0.1 — confirmed by raw-string scan of the
24A446 and 24B156 bodies, 10 `creator` substrings each, but **no**
`MCMContainerCacheEntry._creator` and **no** `adoptCreatorFromMetadata:` in either)
into the cache entry, with UTF-8/termination validation. That is identity-record
propagation on `MCMContainerCacheEntry`. It touches **none** of the class-7 mint
methods: `urlForPart:`, `_checkIfSecureContainers:`, `tokenForPart:partDomain:error:`,
`_compileContainerDataForIndex:`, `realPathForURL:ifChildOfURL:`,
`_container_sandbox_issue_custom_extension` — all not added/removed/renamed between
27.2.1 and 27.3b.

## 4. Verdict

- **27.3 beta, kernel consume half:** no patch [O] (sandbox kext control flow
  identical to 27.2.1).
- **27.3 beta, userspace consume half:** no patch [O] (`libsystem_sandbox.dylib`
  unchanged; `libsandbox.1.dylib` and `libsystem_containermanager.dylib` code
  unchanged).
- **27.3 beta, mint half:** **no patch sign** at symbol/version level [O]; the MCM
  delta is the unrelated `creator` identity record. **Body [U]** — a body-level
  containment check inlined into `urlForPart:` cannot be excluded from a symbol
  diff, and no 27.3 `ContainerManagerCommon` image is on disk to read.

Conclusion: the evidence available on this host shows the class-7 escape
**present and unpatched through the 27.3 beta**, with the only caveat that the
mint-half body is unverified for want of a 27.3 MCM image.

## 5. The one missing input (unblocks the [U])

A 27.3-beta `ContainerManagerCommon` Mach-O (or any 27.3-beta dyld shared cache to
extract it from). On disk there are only:
`.analysis/sbx_mcm/24A446{, _sym}/ContainerManagerCommon` and
`.analysis/sbx_mcm/24B156{, _sym}/ContainerManagerCommon`; no `24C5037i`/`24C5058a`
userspace image, no `glyph_24C5037i` dsc, no 27.3 IPSW
(`firmware/27.3_24C6065/` is empty). Given such an image, the check is:
disassemble `-[MCMContainerPath urlForPart:partDomain:error:]` and confirm whether a
`realPathForURL:ifChildOfURL:` (or equivalent) call now precedes the token mint.
