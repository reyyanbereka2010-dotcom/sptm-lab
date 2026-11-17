# IMF AppleCLCD2 sel 15 — fully decoded and CLOSED (2026-11-05)

Status: [O] host RE on kernel-24A446.decompressed; device behavior from 2026-11-04 campaigns.

## Bottom line

**sel 15 is permanently `0xe00002bc` on stock iOS 27.0.1 because its provider-side
first call is gated on the device-tree `/chosen` property `debug-enabled`, which is
absent on production iPhones. The gate global has zero writers in the entire kernel
text — it is set once, at boot, from the DTB. Not reachable from userspace.**

## Full dispatch chain

| Stage | Address | Function |
|-------|---------|----------|
| IOMFB dispatch entry | `0xfffffff009ac9f04` | thunk: `w1 = sc0.lo32`, `w2 = sc1.lo32`, `x0 = autda([UC+0xD8])`, tail-call vtable+0x5B0 |
| Provider vtable +0x5B0 | `0xfffffff008ec0ec8` | wrapper (near-clone of sel5's +0x5a0 sibling) |
| wrapper first call | stub `0xfffffff008ecead8` → GOT `0xfffffff007e7dd10` → **F = `0xfffffff009aa424c`** | `F(provider, sc0, sc1, &out)` — THE 0x2bc SOURCE |
| provider vtable +0x5A0 (sel5 side) | `0xfffffff008ebec08` | sel5 wrapper, calls THE SAME shared F |

## Wrapper (0x8ec0ec8) — merge society

```
w19 = F(self, sc0, sc1, &out)                       ; x0 = provider (UC+0xD8 object)
if ([provider+0x61B8] != 0 && [[p+0x61B8]+0x5DF1].b0 && w19 == 0)
    w23 = F([provider+0x61B8], sc0, sc1, &out)      ; sub-object re-issue
else w23 = w19
if ([provider+0x6000+0x5B5].b0 && bl [0x5A6].b0 && w19 == 0 && cnt=[p+0x6000+0x1E0] != 0)
    for i in 0..cnt:                                ; listener array fold (LAST non-zero wins)
        w23 = fold(w23, F([provider+0x61C0 + i*8], sc0, sc1, &out))
return (w19 ? w19 : w23)
```

## F (0x9aa424c) — the real sel15 body

```
F(obj, a, b, out):
    x0 = 0; bl 0x9abf6d0          ; gate → stub island → GOT 0x8030660
                                  ; gate fn @ 0xfffffff00aa367a0:
                                  ;   A = [0xfffffff007c6e448]
                                  ;   B = [0xfffffff007c6e578]
                                  ;   return A (F calls with x0=0, no store branch)
    if (A == 0) return 0xe00002bc ; ← all 40,000 device observations die HERE
    ; success path: deferred-queue submit
    x0 = [obj+0x148]
    x1 = pacia(&callback@0x9aa42e0, 0xBD41)
    w2 = a ; w3 = b ; x4 = out ; x5 = 0
    tail-jump 0x9abfd80
```

Success-path callback `0x9aa42e0(obj, a, b, out)`:

```
[obj+0x378] = ([obj+0x378] & ~b) | (a & b)    ; MASKED MOD of u32 flag word
[*out]      = [obj+0x378]                     ; READBACK of the new value
bl 0x9aae930(obj, [obj+0x378])                ; notification propagate
return 0
```

So **sel 15 = "clear/set bits in the provider's u32 at +0x378, then push the
notification, and hand back the new value"** — would have been an excellent
read/write-adjacent primitive (readback of a kernel u32 + controlled bit write
on provider state) if it ran.

Sibling deferred machinery (same page of code, [O]):

- `0x9aa4350(obj, a, b)` leaf: sets pending byte `[obj+0x4D21]=1`, books `{a,b}` into `[obj+0x4D10/+0x4D14]`, returns 0.
- `0x9aa4370(obj)`: if pending, calls provider vtable **+0xAD0** (1 arg) and **+0xAC8** (w1=a, w2=b),
  then zeroes `[obj+0x4D10]` and clears the flag. (A second funnels-to-vtable pair.)

## The gate — and why it is dead on stock

Gate fn `0xfffffff007c6e448` is a u32 inside the **AppleARMSMP.cpp SoCD config
struct** (verified via string refs): the init constructor at `0xfffffff00aa36440`
does:

```
x19 = parse("/chosen")                        ; registry root node
bl 0xfffffff00aa960d0(x19, "debug-enabled", &payload, &size)
on success: memcpy(dst=0xfffffff007c6e448, src=payload, n=min(size, 4))
```

- Property `debug-enabled` @ string `0xfffffff0070bda33`, next DT props in the same
  table: `firmware-version`, `unique-chip-id`, `dram-vendor-id`; sibling init for
  `socd-trace-ram`, `cpu-debug-interface`, `enable-sw-drain`, `sub-product-type`.
- File image value: **0x0**. Exhaustive scan (adrp-window + full register-tracked
  pass over all three text regions + literal-pool qword sweep): **zero writers**
  anywhere in device text. Reads only (~50 sites, all optional-feature checks).
- Production iPhone device trees do not carry `debug-enabled` → gate is 0 at boot →
  sel15 = 0x2bc forever, matching all device data (25,000/40,000 calls).

## Device evidence re-interpreted

- Boot modes where sel5=0 100% but sel15=0x2bc always: CONSISTENT with the
  entitlement-free but DT-gated story. Not a shadow race, not shape, not size.
- `imfbringup` sequence 18/25/19/12 after sel5: none of these touch the gate global.

## Consequences

- **CLOSED for unentitled exploitation.** Reaching sel15 success requires
  pre-boot control (DT patch / debug-enabled=1) — i.e., it becomes trivially
  available *after* root or post-exploitation with at least a one-shot kwrite
  into `0xfffffff007c6e448` set to any nonzero value on a box that can then
  reboot — not useful as an attacker primitive pre-Pwn.
- [I] If a future PRIMITIVE GIVES kern-write once, this gate is NOT a second bug —
  but knowing the sel15 → `+0x378` masked-mod + readback semantics is still useful
  post-exploitation surface mapping.
- Sel5 (v0) remains the only IMF path we own end to end [O].

## Artifact pointers

- IMF wrapper: file `0x1EBCEC8` = VA `0xfffffff008ec0ec8` (PAC'd slot dep-2 of
  vtable `0xfffffff007E7B868`+0x5B0; base decode rule holds).
- Stub island: `0xfffffff008ECEAD8` = branch thunks (GOT page `0xfffffff007E7D000`,
  slot +0xD10 → F). Do NOT disassemble the island as code — it is thunks only.
- F + callback + deferred pair: `0x9AA424C / 0x9AA42E0 / 0x9AA4350 / 0x9AA4370`
  (file `0x2AA0240-region`).
- Gate + struct init family: `0xfffffff00AA367A0 / 0xfffffff00AA36440`.
- Config struct: `0xfffffff007C6E000`; A=`+0x448`, B=`+0x578`(u8, bits 0x2|0x8
  tested as `&0xa`), `+0x46C` u32 getter (stub `0x9abf6e0` → `0x9acdac8`), pointer
  slots `+0x450/+0x458/+0x460/+0x580`.
