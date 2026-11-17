# IMF continue — tail + bridge sweep [O device, 2026-11-04]

**Log:** `results/imf_continue_20261104_204432.log`  
**Command driver:** `./lab/run_imf_continue.sh` (`SPBY_SKIP_INSTALL=1`, 350 rounds × 4 profiles)

| Profile | sel5 | tail 18/25/19 | bridge 12 | bridge 20 | sel15 ok |
|---------|------|---------------|-----------|-----------|----------|
| `tail12` | 700/0 | 2800/2800 OK | 2800 OK | — | **0** (all `0x2bc`) |
| `tail20` | 700/0 | 2800/2800 OK | — | 2800× `0x2c2` | **0** |
| `tail1912` | 700/0 | +19 2800 OK | 2800 OK | 2800× `0x2c2` | **0** |
| `12` | 700/0 | — | 2800 OK | — | **0** |

**Reading [O]:** After a **successful sel 5 (v0)**, running **sel 18, 25, 19, and 12** (all `kr=0`) does **not** change sel 15 — still **`0xe00002bc` (Error/NotOpen class)** every time. **Not timing or volume**; the missing piece is **not** this selector sequence alone.

**sel 20:** Still **`0xe00002c2` BadArgument** even after tail (table uses `si=2`, `soc=0`).

**Next [D]:** Host-side sel **15** handler @ `0xfffffff009ac9f04` — what provider/UC field it checks that sel 5 success does not set; extend **0x6e0 CLCDTransaction** fill beyond token/W/H/`+0x98`/`+0x351` per `results/imf_sel5_layout_2026-11-04.md`.

**Tooling shipped:** `imfrace5b` profiles `tail12`, `tail20`, `tail1912`, `12`; `run_imf_continue.sh`; `SPBY_SKIP_INSTALL` in `run_imfrace5b.sh`.
