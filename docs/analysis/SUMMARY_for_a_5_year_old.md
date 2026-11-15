# What I found — explained like you're 5

## The toy box rule

Imagine the iPhone has a super-strong **toy box guard** named SPTM. His whole
job is to decide which toys (pages of memory) are allowed to change into other
toys. We looked at the **old guard** (version 27.0.1) and the **new guard**
(version 27.2) and played "spot the difference."

## The difference

The new guard learned **three new safety habits**:

1. **"Wait — is someone still holding that toy?"** 🧸
   Before the old guard let a toy be swapped, he mostly just swapped it.
   The new guard first **counts how many robot arms (DMA/other chips) are still
   holding the toy**. If even one arm is still holding on, he **stops and yells
   STOP** instead of swapping. (That's the `iommu_read_refcnt` check.)

2. **"One at a time, and say it really happened."** 🚦
   The new guard makes everyone **take a turn-stick** so two people can't grab
   the same toy at once (that's the "Dekker lock"). And after he says "okay, put
   that toy away," he **double-checks that it was actually put away** before
   moving on. If it wasn't, he yells STOP. (That's the "verify TLBI" part.)

3. **"You can't have both of these at the same time."** 🙅
   Someone used to be able to turn on two risky settings together. The new guard
   says **"nope, not both,"** and stops. (The `relaxed_rw_protections` +
   `allow_pte_remap` rule.)

## Why it matters

All three new habits are about the **same worry**: a sneaky robot arm using a
toy *for a split second* right when it's being swapped — the tiny timing gap
your lab was poking at. The new guard closes that gap by **counting hands,
taking turns, and checking that things really finished.**

## We checked a real phone! 📱

We plugged in an actual **iPhone SE 3** (the same chip the guard protects —
"t8110" / A15 Bionic) running the **old guard** (27.0.1). Here's what we found:

- **8 robot-arm stations** are running on this phone (they're called DARTs —
  one for USB, one for the camera, one for the screen, one for the neural
  engine, and more). Each one is a place where a sneaky arm could reach for a
  toy during a swap. 🤖🤖🤖🤖🤖🤖🤖🤖
- **15 fences** around the toy shelves (GAPF protection slices) — the guard put
  up little fences to keep robot arms from reaching into certain shelves. We
  can see exactly where each fence starts and ends.
- **The old guard's rule book is shorter.** We lined up the old and new rule
  books page by page. The old one has **no page for the "GAPF RACE" alarm** —
  it literally doesn't exist. The new guard added it at the very end of the
  chapter. The alarm that catches the sneaky swap? The old guard **doesn't even
  know what it is.**
- **Same four toy types, different checklist.** Both guards handle the same four
  special toy types (types 11, 17, 35, 37). But on the old guard's checklist
  (slot 14), the rule is `dc7b0` — "just count hands, ignore robot arms." On
  the new guard's checklist it's `dd084` — "count hands AND robot arms." We
  read the old checklist line by line: it really does skip the robot-arm count.

## How sure am I?

- I **opened up the guard's instructions** with Ghidra and read them line by
  line. The three new habits are really there, and really **missing in the old
  guard**. ✅
- The new rules are **plugged into the real toy-box machine** (the handler
  tables the phone uses) — not dead code. ✅
- We **plugged in a real phone** and confirmed the old guard is running, with
  all 8 robot-arm stations active and none of the new safety habits installed.
  The phone is running the vulnerable code right now. ✅
- We **read the phone's hardware registry** and got the actual physical
  addresses and fence layouts — not guessing from the code, **seeing the live
  hardware state**. ✅
- What I *didn't* fully prove: the exact **doorway and ticket number** a kid
  would use to walk up and trigger each rule. The doors are locked with a
  special key (arm64e PAC) that my tools can't trace all the way, so I can say
  "these rules are installed and used," but not "press button #7 to reach
  them." ⚠️
- And I'm **not** saying anyone can break in, or that this fixes one exact
  named bug. Just: here's what changed, it all points the same way, and the
  real phone confirms the old guard is missing these protections.

The grown-up version with addresses, code, and device data is in
`docs/analysis/WRITEUP_SPTM_27.2_patch_analysis.md`.
