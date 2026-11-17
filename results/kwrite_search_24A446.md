# Kernel write search — 24A446 kernel (this pass)

**Ask:** find a kernel write (change kernel memory from the app).  
**Result:** **no working kernel write on the phone.** Below is what this pass actually opened.

---

## Closest thing in the kernel binary (not proven from the app)

**ipc port request table @ `0xfffffff00a215050`**

This function **does write kernel memory** (`str` to a table slot) and **ignores** a bounds check it just computed. That **is** a kernel-write bug **in the code**.

On the phone, `ipcfuzz` registered **4288** notifications, all success, **no crash**. The kernel never used a too-big index. So: **bug exists in firmware; our test did not fire it.**

---

## Other kernel sites checked this pass

| Site | What it is | Kernel write? |
|------|------------|----------------|
| **IOHID caps lookup `0x9a0cd14`** | Reads caps table with a bad index, **stores the leaked word** into a HID object | **Read + copy into HID fields**, not “write anywhere” |
| **420 `copyin` calls** | 6 “pointer from memory” dests | All looked like **fixed/global/capped** buffers (e.g. `0xa37dccc` caps length at 0x20) |
| **NECP parser `0xa51f4f4`** | 27.2 rewrite target | Stores are **list links / stack**, not a clear “user blob past buffer” |
| **ANE / JPEG / IOSurface tables** | Already audited | **0** over-size stores on app-open tables |

---

## What this is **not**

- Not uid 0  
- Not a PoC that patches creds  
- Not SPTM page-table write (still 0 structured hits)  
- Not QuickLook / HEIC — those write **app** memory  

---

## Plain sentence

**On this IPSW kernel, the only instruction-level “the kernel writes using a pointer it failed to clamp” we still trust is the ipc port table function. We can call the notify APIs; we have not made that pointer go out of range. There is no second, easier kernel write sitting in the copyin list or HID parser from this pass.**

---

## 2026-11-05 hunt pass — still no kwrite [O]

| Check | Result |
|-------|--------|
| Fifteen flagged `copyin` sites (recheck) | All capped or alloc-matched (`0x154` must equal length @ `0xa730470`) |
| `copyinstr` non-const maxlen | Kernel caps (`0x100`/`0x400`) or `min(len,0x400)` |
| NECP `@ 0xa507dec` TLV walker | `cmp remaining, tlv_len; b.lo` @ `0xa508238` [O] |
| ipc Site2 callers (13) | Example `@ 0xa21b984`: index `w2` = `[x28,#0xc]`, not user register; `cbz w2` skips Site2 |
| Prior `ipcfuzz` | 4288× success, no OOB |

**Verdict:** No kernel-write primitive found. Path B in `results/paths_to_root_24A446_2026-11-04.md` unchanged. Unproven: full ipc notify chain to `w2`; NECP/MPTCP reach **[I]**; SPTM §4E on device (0 structured PTE hits).
