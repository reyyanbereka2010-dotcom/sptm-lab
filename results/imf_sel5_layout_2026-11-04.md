# IMF sel 5 (`0x6e0` struct) — handler layout [O host, 24A446 KC]

**Handler:** `IOMobileFramebufferUserClient` sel 5 → `0xfffffff009ac9250`  
**Device today:** `sel 5 variant * → 0xe00002bc` (Error) after bring-up (`results/full_auth_run_2026-11-04.txt`)  
**Sel 15:** still `NotOpen` until sel 5 / provider accepts the transaction.

---

## Dispatch path [O]

1. Load `structureInput` ptr from method args `[args+0x30]` → must be **non-NULL**.
2. **Optional entitlement:** `[struct+0x3f2]` bit 0 — if **set**, checks entitlement string **`com.apple.private.gain-map-access`** @ `0x78640e34`; failure → **`0xe00002c1` NotPrivileged**.
3. Pass `structureInputSize` from `[args+0x38]` as `w2` to worker **`0x9ac75dc`**.
4. Worker **`0x9ac75dc`:** requires **`w2 == 0x6e0`** exactly; else logs **`IOMFBKernelTestsArguments size mismatch`** and returns **`0xe00002bc`**.
5. On size match, calls **provider vtable +0x5a0** with `(provider, struct, client, 0)`.

So **`0x6e0` is pinned [O]** — our `imfbringup` size is correct. **`0xe00002bc`** means the provider rejected the **payload**, not the IOKit shape.

---

## Struct offsets referenced in client code [O]

| Offset | Use |
|--------|-----|
| `+0x3f2` | Gain-map entitlement gate (bit 0) |
| `+0x98` | u32 read on fallback error path (`0x9ac7694`) |
| (provider) | Kernel string **`CLCDTransaction size mismatch`** — inner layout validation |

---

## App fill today [D]

`imfSel5Fill` writes token @ 0, width/height @ 8/12 from sel 4/8; variant 2 clears `+0x3f2`.

**Missing [I]:** fields the **provider +0x5a0** method expects inside the `0x6e0` **CLCDTransaction** (likely serial/type/command beyond display token).

---

## Provider method [O] — `IOMobileFramebufferShim` vtable **`+0x5a0`**

| Item | Value |
|------|--------|
| Vtable | `0xfffffff007e7b868` |
| Slot **`+0x5a0`** | **`0xfffffff008ebec08`** (AMDDCP / display pipeline kext text) |
| Args | `(provider=x0, struct=x1, IMF-UC=x2, x3=0)` — matches sel 5 worker `0x9ac75dc` |

**Struct `x1` (0x6e0 bytes) — fields touched early [O]:**

| Offset | Use |
|--------|-----|
| `+0x98` | u32 passed to nested vtable `+0x6e0` helper (`0x8ebecdc`) |
| `+0x351` | bit 0: if **clear**, enter main path `@ 0x8ebed1c` |
| `+0x9c`, `+0xac`, `+0x10c`, `+0x432`, `+0x442` | Sub-buffers copied in main path setup |

**Provider object gates (not struct-fill alone) [O]:**

- `[provider+0x5e88]` must be non-NULL; vtable `+0x320` call must return non-zero (`0x8ebec88..b4`).
- `[provider+0x61b8]` must be non-NULL for main path (`0x8ebed1c`); else early exit `@ 0xebf494` → Error.

So **`0xe00002bc` can be “provider not ready”** even with correct `0x6e0` size. `imfbringup` must run enough selectors to light up **`0x61b8` / `0x5e88`** before sel 5 matters.

---

## Next steps

1. Device: `imfbringup` (default **AppleCLCD2**) + sel 5 variants 0–3 after signed helper install.  
2. If still `0x2bc`: trace which provider gate is NULL (likely **`0x61b8`**) and extend bring-up (sel 17/`0xc0c`, 18, 25 already attempted).  
3. No kernel-write claim — this is **opening sel 15** for the 112459 race class only.
