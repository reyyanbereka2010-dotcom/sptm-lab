# Path doc — kern read OPEN (2026-11-15) [D]

This branch continues the assumption that G1/G2 in `docs/GREY_AREAS.md`
flips **OPEN**: a real kernel read and/or write primitive is established
`[O]` on 24A446 (iOS 27.0.1). It exists so the work has a home that does not
have to re-litigate the standing verdict.

## Entry criteria (all three, or the branch is not OPEN)

1. **kwrite:** a device-verified write of attacker-chosen bytes to a chosen
   kernel address (not an in-app scratch readback — stage B magic is scratch
   by measurement, `results/kernel_read/README.md` §2).
2. **kread:** either a verified arbitrary read, or the decmpfs CVE-2026-113910
   sidecar upgraded by a **stable-offset run** (today: 0 stable offsets in
   50 runs).
3. **Producer pin:** STATUS §143's producer-or-hardening question answered
   OPEN (a producer fires under the `ipc1race` oracle).

## Chain once OPEN

```text
kwrite (G2 OPEN) → controlled target → arbitrary kernel r/w
                 → ucred patch (stage C / §4E) → uid 0
```

The read half may be the decmpfs sidecar — read-only, one 64 KiB slot,
unstable residue — it aims the write, it does not replace it.

## Ordered next actions on this branch

1. Land the §323 `clcd2 strsweep` / `clcd2 bringup` device run and write
   §324 — it is the last unbuilt-or-unrun app-reachable sweep in the tree.
2. Binary-verify `ipc_entry_grow_table` lock discipline on 24A446 (the
   README kern-r/w track "next step"); if a producer window exists, port the
   `ipc1race` oracle to it.
3. Re-run the §4B AGX / clcd2 classifier sweeps against the new primitive —
   the 27.3-beta strings (`reports/SPTM_vuln_hunt_27.0.1_to_27.3_beta_2026-11-04.md`)
   give the assertion names to listen for.
4. Only then touch stage C: `sptm_jb.py --stage C` with real kern rw, and
   measure `getuid()`.

## Do not claim on this branch

* That stage B magic `0x53504259` is kernel execution (it is in-app scratch).
* That sim hit rates are device hit rates.
* That the SPTM TOCTOU model is a bypass — it is a timing hypothesis that
  still needs the two METHODOLOGY prerequisites (G8).

## Re-open criteria (mirrors `results/SPTM_PATH_REQUIRES_KERN_RW.md`)

Mark this path working only on: verified kernel read/write then `uid=0`, or a
structured PTE hit + successful §4E write + `getuid()==0`. Everything else is
a connectivity test.
