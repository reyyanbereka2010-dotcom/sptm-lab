# VM compressor (WKDM) — unvalidated 16-bit dictionary offset

Date: 2026-11-27
Target: iPhone14,6 (A15), iOS 27.0.1 build 24A446
Method: diff-blind shape scan (`lab/kc/byteidx_corpus_scan.py`) — see RESULTS section for why
this class of bug is invisible to binary diffing.

## The site

Function entry `0xfffffff00a1f1000` (com.apple.kernel), dictionary-rebuild loop:

```
0xa1f105c: mov  x12, #4
0xa1f1060: mov  x6, #0
0xa1f1064: ldr  w13, [x0], #4        ; value
0xa1f1068: ldrh w6,  [x0], #2        ; 16-bit offset, taken from the input stream
0xa1f106c: str  w13, [x1, x6]        ; write into output buffer at byte offset w6
0xa1f1070: add  x12, x12, #6
0xa1f1074: cmp  x12, x3
0xa1f1078: b.ne 0xa1f1064
```

- `x1` (output) was zeroed over `0x4000` bytes by a `dc zva` loop at `0xa1f1034` — i.e. a
  **16 KB** buffer.
- `x6` is a **16-bit** field read from the input, used **unmasked** as a **byte** offset.
  Nothing between the `ldrh` and the `str` constrains it (no `and`/`ubfx`/`cmp`).
- Maximum reachable offset is 0xFFFF, i.e. up to ~48 KB past a 16 KB buffer.
- A `cmp w13, #0x4321` at `0xa1f1020` selects this path; the alternative path
  (`0xa1f1080`) is the vectorised WKDM core (shift/mask/shuffle).

Subsystem identified by string refs in the callers: `vm_compressor.c`,
`vm_compressor_algorithms.c`, `vm_compressor_codec`, `-vm_compressor_wk`,
`-vm_compressor_hybrid`, `"Recursive WKDM workaround? @%s:%d"`. This is the kernel's
memory compressor.

## Not fixed between builds

The instruction bytes at the site are **identical** in 24A446 (VA `0xfffffff00a1f1240`
region) and 24B119 (VA `0xfffffff00a231240`):

```
a446 bytes: 89ffff343f090071c0010054ac0200540615403865254078ed7b66b8ad240033ed7b26b82d4400b8...
found in B119: yes, fileoff 0x322d240 (VA 0xfffffff00a231240)
```

So unlike the APFS purgeable OOB (which 27.2 clamps to `[1,12]`), Apple has not touched
this site. That is consistent with either (a) an unresolved bug, or (b) a producer-side
invariant that makes it unreachable — see below.

## Reachability: poor, and this is the honest read

The single call site reached from the compressor path:

```
0xa2e65e0: ldr  w8, [x8, #0x3d4]
0xa2e65e4: cmp  w8, #3                 ; global compressor mode; only mode 3 enters
0xa2e65e8: b.ne 0xa2e660c
0xa2e65f0: ldrh w9, [x23]              ; offset from the page header
0xa2e65f4: add  x0, x8, x9, lsl #2     ; input = compressed page data + header offset
0xa2e65fc: mov  x2, x4
0xa2e6600: mov  x3, x24                ; loop count
0xa2e6604: bl   0xa1f1000
```

Two BL callers total (`0xa2e6604`, `0xa2eecd4`), both inside the compressor.

The input is a **compressed page produced by the kernel's own compressor**. WKDM's
dictionary index is 12 bits, so a correct *encoder* can never emit a byte offset >= 16384;
the decompressor is trusting that producer invariant rather than checking it. To reach the
bad write from userspace you would need the **compressor** to first emit an out-of-range
index — i.e. a second, separate bug on the encode side — or a privileged path that feeds
the decoder hand-built data.

An app cannot forge a compressed page: page compression is driven by memory pressure over
pages the kernel selects. App-controlled page *contents* do not give control of the
*offsets* in the emitted stream.

## Verdict

**Real unchecked offset, in the core kernel, unfixed across builds — but not reachable
from an app.** Classify as a robustness/trusted-producer issue, not a primitive. It does
not yield a kernel read or write for us, and it does not advance the chain. Recorded so
that (a) it is not "rediscovered" as a find later, and (b) if a compressor-side encode bug
surfaces, this is the sink that would weaponise it.

### ADJUDICATED 2026-11-27 — closed as not reachable. See `results/wkdm_compressor_adjudication_2026-11-27.md`

A dedicated encode-side audit settled this: **the invariant holds, and the sink is not
reachable from the producer.** Two corrections to the description above:

1. **Mechanism.** The `0x4321` stream is not a WKDM dictionary. It is a **sparse-page
   record list** — `[0x4321][ (u32 value, u16 page-byte-offset) … ]`. The decompressor
   zeroes the 16 KB output page and then stores `value` at `page + offset`; the offset is a
   page-relative *byte* offset (16-bit fields where 14 bits would suffice). The
   12-bit/16-slot dictionary idea in §"Reachability" above belongs to the *sibling* compact
   format in the same codec, not to this one.
2. **The real invariant** is therefore not a mask on an index but a **page-size bound on
   the producer's page-walk counter**, enforced inside the record-emitting loop:
   `0xfffffff00a1f1610: cmp x15, #4, lsl #12` (i.e. against 0x4000). The offset cannot
   exceed 0x3FFC (16 KB flavor) / 0xFFC (4 KB flavor), and the number of bytes the consumer
   reads is pinned to the producer's exact count.

Producer `0xfffffff00a1f12c0` (mode 3) ↔ consumer `0xfffffff00a1f1000`; the 4 KB pair
(`0xa1f1940` / `0xa1f1680`) has zero references in this build.

## Method note (why the scan was worth writing)

Diff-based sweeps can only see what Apple changed. This site is unchanged across builds and
would be invisible to that method; it was found by scanning for the *shape* (a byte/word
load feeding an indexed access with no intervening constraint). The scanner was validated
by requiring it to rediscover the known APFS purgeable OOB (`0xa1f314c`/`0xa1f3164`
equivalent: `0xfffffff009ff314c`/`0xfffffff009ff3164`) from shape alone.

Corpus scan: 135 hits total across all executable sections; 33 on the write side. Remaining
write-side candidates not yet triaged (ranked by plausible app reachability):
AppleM2ScalerCSCDriver (0x8dc9518/0x8dc951c), IODisplayPortFamily (0x9914a00, 0x9914e6c),
AppleBasebandPCIMAVPDP, AppleMCA2-T8110, AppleSPMI, ApplePMGR (multiple),
ApplePhoneBTM (multiple), AppleT8110CLPC, ApplePPMCPMS, AppleInterruptControllerV2.
Data: `results/byteidx_corpus_scan_2026-11-27.jsonl`
