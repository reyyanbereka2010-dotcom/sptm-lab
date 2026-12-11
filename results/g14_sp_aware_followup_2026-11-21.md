# G14 SP-aware follow-up (2026-11-21)

Static review of the exact 24A446 A15 kernel with a bounded device
complement. This report does not claim an arbitrary kernel read or write
primitive.

## Scope

The original G14 pass skipped 75 constant-length stack-source `copyout` sites
because a second `sub/add sp` occurred before the call. The linear checker
could not compare stores before and after that adjustment in one coordinate
space.

The exact kernel is the 24A446 kernel from
`/Users/USER/Downloads/yourfile.ipsw`. The `copyout` target is
`0xfffffff00a3ada3c`.

## Method

The follow-up carries the stack pointer as an affine offset from the function's
entry frame. It maps direct stores and stack pointers into that same coordinate
space after every constant `sub sp, sp, #imm` or `add sp, sp, #imm`. It then
compares the copied range with the whole-function union of direct stores.

The first pass was a candidate-narrowing pass. A byte present in its union was
not a path-sensitive proof that every path wrote the byte. The follow-up then
ran path-sensitive must-write analysis, resolved the helper-only sites by
complete disassembly, and inspected the ten CFG/jump-table cases that the
simplified graph did not model.

## Result

All 75 previously skipped sites reached the affine check with a known source
and constant length.

| Result | Count | Meaning |
|---|---:|---|
| Path-sensitive direct-store proof | 41 | Clean negative. Every reachable path writes the complete copied range. |
| Path-dependent length false candidate | 1 | Clean negative after matching the copied length to each path. |
| Manually resolved CFG/jump-table cases | 7 | Clean negative. Complete disassembly resolves the source range or proves the block unreachable. |
| Manually resolved helper/callback cases | 21 | Clean negative. Exact helper or caller-side initialization covers the copied range. |
| Apparent uncovered candidates | 2 | Clean negative after direct disassembly. |
| `F_PREALLOCATE` candidate | 1 | Clean negative. The eligible `posmode=4` path writes `fst_bytesalloc`. |
| Static stack-copyout positives | 2 | Two device-confirmed `csops` positives. |

### Two apparent candidates resolved

`0xfffffff00a2ce7d8` copies 16 bytes from `sp+8`. Before the call,
`stp w1, w19, [sp, #8]` initializes the first 8 bytes and
`str x3, [sp, #0x10]` initializes the next 8 bytes. The full copied range is
therefore initialized.

`0xfffffff00a583d34` copies `0x100` bytes from `sp+0x30`. The function zeros
the complete `[sp+0x30, sp+0x130)` range with eight 32-byte `stp q0, q0`
stores before the call. The full copied range is therefore initialized.

These two are clean direct negatives. They are not device positives.

### The 21 call-only sites

The following sites were initially later investigation because the first pass
had only conservative call coverage. Complete disassembly resolved all 21 as
clean negatives:

```text
0xfffffff00a224830  0xfffffff00a4274ec  0xfffffff00a42ee28
0xfffffff00a42ee3c  0xfffffff00a42ee50  0xfffffff00a4a70c8
0xfffffff00a52ea80  0xfffffff00a531444  0xfffffff00a5829a0
0xfffffff00a71558c  0xfffffff00a716a70  0xfffffff00a737a68
0xfffffff00a737ce0  0xfffffff00a737f5c  0xfffffff00a73b8fc
0xfffffff00a798084  0xfffffff00a7cf430  0xfffffff00a7cf454
0xfffffff00a7cfb98  0xfffffff00a7eed1c  0xfffffff00a7efb8c
```

The path-sensitive pass proved 41 of the 52 direct-store sites on every
reachable path. One additional site, `0xfffffff00a73769c`, was a false hole
caused by path-dependent lengths: its 0x18-byte path and its 0x20-byte path
both write their complete copied ranges. The remaining ten CFG or jump-table
sites were manually classified as seven clean negatives, one additional
`F_PREALLOCATE` clean negative, and two clean positives. The exact table and
device results are in
`results/g14_jump_table_followup_2026-11-21.md`.

The two clean positives are:

* `0xfffffff00a74bd7c`, `csops` operation 5: the fixed 0x14 copyout reads
  from a stack range not initialized by the case; five device runs returned
  `rc=0` and deterministic non-canary bytes.
* `0xfffffff00a74c010`, `csops` operation 0x12: the fixed 0x42 copyout follows
  a variable-length memcpy; five device runs returned `rc=0` and deterministic
  non-canary bytes.

## Grade

**SP-aware subset resolved; G14 remains open.** The 75-site follow-up now has
41 path-sensitive clean negatives, one path-length clean negative, seven
manually resolved CFG/jump-table clean negatives, 21 manually resolved
helper/callback clean negatives, two direct clean negatives, and one
`F_PREALLOCATE` clean negative confirmed by five repeated MiPhone runs. It
also found two clean stack-copyout positives, both confirmed by five repeated
MiPhone runs.

Do not close G14. The formerly unresolved indirect-callback site
`0xfffffff00aa46ba4` is now a clean negative after the guarded-path proof and
five fresh MiPhone launches of the eligible `F_ADDFILESIGS_FOR_DYLD_SIM`
caller. The remaining work is the broader dynamic complement. No controlled
kernel read or write was demonstrated.
