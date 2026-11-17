# imfrace5 campaign — 2026-11-04 [O device]

**Command:** `imfrace5 2500 AppleCLCD2 8 120`  
**Log:** `results/imfrace5_20261104_203253.log`

## Path

Each round: **new** dual `AppleCLCD2` connections → **4→7→8→sel5 v0 (once)** → **8× interleaved sel15** per connection (only if sel5=0) → close both.

No sel5 variants 1–4, no tail 16/17/18/25 (avoids poisoning from blitz).

## Results [O]

| Metric | Value |
|--------|--------|
| Rounds | **2500** |
| **sel5 success** | **5000 / 5000** (100% both conns every round) |
| **sel15 success (kr=0)** | **0** |
| sel15 errors | **40000** — all **`0xe00002bc` (Error)** |
| Panic | **None** |
| uid | **501** |

## Reading

**[O]** The **4→7→8→sel5 v0** sequence is **stable** when isolated — this confirms blitz “pre v0 ok / post fail” was **state poisoning**, not a flaky one-off.

**[O]** **sel15 remains blocked** after a successful sel5: the provider accepts the **0x6e0** transaction once but **sel15 still returns Error** — likely missing **CLCDTransaction completion** fields or a **different sel** between 5 and 15 (not a race timing issue at 25k calls).

## Next [D]

1. Host RE: what sel5 success **mutates** in provider (`+0x61b8` path) and what sel15 **requires** beyond token scalars.  
2. Device: after sel5=0, probe **sel20** / **sel6** / **sel12** in same round before sel15 (table from `clcdfuzz`).  
3. Optional: **single-connection** sel5→sel15 **zero delay** (same conn, no close) inside one round — one shot, not 8 bursts.

Re-run: `./lab/run_imfrace5.sh` or tune `IMFRACE5_ITERS=5000 IMFRACE5_SECS=300`.
