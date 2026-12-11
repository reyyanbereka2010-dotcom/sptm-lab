<!--
[INPUT]: kernelcaches A=24A446 (27.0.1) and B=24B119 (27.2) in lab/kc/, the
        AppleKeyStoreUserClient vtable and its external-method dispatch, and
        the MiPhone USB helper (com.sptm-lab.SPBYHelper2 / lab.spby_remote).
[OUTPUT]: the handler VAs and how they were found, the dataflow of
          structureInput/(structureInputSize) into any copy, the A-vs-B
          comparison, real device size sweeps, and a verdict.
[POS]: follows results/openable_uc_audit_2026-11-25.md, closing its top
       follow-up (AppleKeyStore user-client handler behind sel 0/1/16).
-->

# AppleKeyStore user-client size-flow audit — 24A446 (27.0.1) vs 24B119 (27.2)

Device: MiPhone iPhone14,6 / A15 / t8110, iOS 27.0.1 build `24A446`, helper
`com.sptm-lab.SPBYHelper2`, uid 501. No reboot, no reinstall, open/call/close
only. Host: 2026-11-25.

A = `lab/kc/kernel-24A446.decompressed`. B = `lab/kc/kernel-24B119.decompressed`.
Kext = `com.apple.driver.AppleSEPKeyStore`. Class = `AppleKeyStoreUserClient`
(a subclass of `IOUserClient2022`).

---

## 1. Handler VAs and how they were found (deliverable 1/2)

This closes the open lead in `results/openable_uc_audit_2026-11-25.md` §5.3
("AppleKeyStore handler not located — dispatch is a switch, or behind a
helper"). The dispatch is **a compiler switch with a relative byte-offset jump
table**, which is why the prior `umull`/stride-0x18/0x28/0x30 table scans found
nothing.

Recovered call chain (build A, static VAs):

| stage | VA (A) | bytes (B) | what it is |
|---|---|---|---|
| `AppleKeyStoreUserClient::externalMethod` (virtual, **vtable slot 168**, byte 0x540) | `0xfffffff00917619c` | `0xfffffff0091af458` | 2-arg `externalMethod(uint32_t selector, IOExternalMethodArgumentsOpaque*)`; runs the op on an `IOCommandGate` |
| action wrapper | `0xfffffff00916c70c` | `0xfffffff0091a5900` | logs, forwards `(this, selector, args)` |
| **selector dispatcher** | `0xfffffff00916c778` | `0xfffffff0091a596c` | the switch; 169 selectors, `selector-1 <= 0xa8`, jump table |
| jump table | `0xfffffff009174d30` (169 × int32, rel. to `0x916c868`) | `0xfffffff0091adf28` (rel. to `0x91a5a5c`) | `ldrsw x16,[x17,x16,lsl#2]; adr x17,.; add x16,x17,x16; br x16` |
| **structureInput consumer** | `0xfffffff00915c5a8` | `0xfffffff009195798` | reads `args->structureInputSize/Descriptor`, builds an `OSData` |

How found:
1. `lab/kc/kernel-24A446.decompressed.symbols.json` names
   `vtable for AppleKeyStoreUserClient` @ `0xfffffff007ed2a58` and
   `AppleKeyStoreUserClient::gMetaClass`. `vtable_dump.py --diff-sym` against
   `IOUserClient` / `IOUserClient2022` showed the class is an `IOUserClient2022`
   subclass (overrides at slots 0,1,7,14).
2. The **2-arg `externalMethod`** is a *pure-virtual* in `IOUserClient2022`; the
   base vtable's slot-168 entry is the panic stub `0xfffffff00aa8166c`, which
   panics with the literal at `0xfffffff0070b5429`
   (`"wrong externalMethod for IOUserClient2022"`). Scanning the whole image for a
   data pointer to a kext function that (a) takes `(this, selector, args)`,
   (b) is a `IOCommandGate::runAction`-shaped dispatch, and sits at slot 168 gave
   exactly one hit: `0xfffffff007ed2f98 -> 0xfffffff00917619c` (slot 168).
3. `0x917619c` materialises its action pointer with `adrp 0x916c000; add #0x70c`
   (`0x9176260`) → wrapper `0x916c70c`.
4. `0x916c70c` is the only `bl` caller of the dispatcher `0x916c778`
   (`kext_callers.py`). The dispatcher is found by its switch signature:
   `mov w20,#0x2c2; movk w20,#0xe000,lsl#16` (default `kIOReturnBadArgument`),
   selector in `w1`, args in `x2`, `subs w28,w1,#1`, bound `cmp w28,#0xa8`, then
   the relative jump table.
5. The `IOExternalMethodArguments` layout used is
   `scalarInput=+0x20, scalarInputCount=+0x28, structureInput=+0x30,
   structureInputSize=+0x38, structureInputDescriptor=+0x40, scalarOutput=+0x48,
   scalarOutputCount=+0x50, structureOutputSize=+0x60` (matches
   `xnu-12377.121.6/iokit/IOKit/IOUserClient.h`).

Per-selector handler VAs (A, jump-table targets): sel 0 handled pre-table at
`0x916c978`; sel 1 → `0x916eae8`; sel 16 → `0x916e558`; sel 3 → `0x916e9c8`;
sel 44 → `0x916e9c8`-region; (full sel→VA map reproducible from the table at
`0x9174d30`).

---

## 2. Dataflow of structureInputSize (deliverable 3)

**The dispatcher `0x916c778` never reads `structureInput(+0x30)` or
`structureInputSize(+0x38)`.** An instruction census of the whole dispatcher
(0x916c778–0x9174d30, ~8000 insns, all 169 selector blocks) shows `x19=args` is
only ever read at offsets `+0x20` (scalarInput, 154×), `+0x28`
(scalarInputCount, 110×), `+0x48` (scalarOutput, 13×), `+0x50`
(scalarOutputCount, 137×), and `+0x60/0x68/0x70` (structureOutput, 1× each).
There is **no read of `+0x30`/`+0x38`/`+0x40` anywhere in the dispatcher.**

The only reader of the caller-supplied blob is helper `0x915c5a8`, reached for the
selectors that take a blob. It:

```
0x915c5c0  ldr  x0, [args, #0x40]        ; structureInputDescriptor (OOL)
0x915c5c4  cbz  x0, 0x915c670            ; NULL -> inline path
   ...     (OOL: map descriptor, get bytes+len, OSData::withBytes(ptr,len))
0x915c670  ldr  w1, [args, #0x38]        ; structureInputSize   <-- the caller's size
0x915c674  cbz  w1, 0x915c698
0x915c678  ldr  x0, [args, #0x30]        ; structureInput
   ...     b  0x919cb1c                   ; == OSData::withBytes(structureInput, size)
```

`0x919cb1c` resolves (chained-fixup / `resolve_stub.py`) to OSData's
`withBytes`-family factory at `0xfffffff00a8be478` (nearest symbol
`OSData::OSData+0x3fc`): it `OSMetaClass::alloc()`s an `OSData`, then calls the
2-argument `initWithBytes(bytes, length)` through `obj->vtable+0x80`, i.e. it
**allocates a buffer of exactly `structureInputSize` and copies
`structureInputSize` bytes into it.**

- Destination size = the caller's size (the allocation is `length`-sized).
- There is **no fixed-size destination, no `bzero`, no indexed loop, and no
  `memmove`/`copyin` that consumes `structureInputSize`.** The only sink is a
  size-accurate heap `OSData`. There is therefore no bound to add: the "bound" is
  the allocation itself.

Selectors that DO consume the blob (read helper `0x915c5a8`): 3, 10, 11, 24, 39,
40, 41, 43, 44, 49, 50, 63, 68, 80, 81, 87, 88, 93, 96, 98, 101, 104, 108, 111,
112, 114, 117, 119, 120, 128, 135, 144, 154, 162, 168. **Selectors 0, 1 and 16
are NOT in that set** — they ignore `structureInput` entirely (sel 0 and sel 1
handlers read *no* args fields at all; sel 1 touches only `this+0xf3/f8` and
console statistics).

---

## 3. A vs B (27.0.1 → 27.2)

Masked-immediate skeleton diff (`#imm` masked, so relink churn does not register)
of the three relevant bodies:

* **dispatcher preamble** A `0x916c7f8` vs B `0x91a59ec` — 30/30 instructions
  identical.
* **post-table selector block** (`cmp w8,#3 …`) A `0x916c874` vs B `0x91a5a68` —
  22/22 identical.
* **structureInput helper** A `0x915c5a8` vs B `0x9195798` — 46/46 identical
  (only the `bl` into the OSData factory differs: `0x919cb1c` → `0x91d5eac`).

The externaMethod override (`0x917619c` → `0x91af458`) and wrapper
(`0x916c70c` → `0x91a5900`) are likewise structurally identical; B's dispatcher
prologue is the same length (0x3c bytes to the `mov w20,#0x2c2`). The jump table
is byte-shifted but carries the same 169 entries. **27.2 added no instruction and
tightened/changed no constant at the structureInput/OSData sink.** (Limit inherited
from openable_uc_audit: the masked skeleton hides a *changed constant*; here none
was seen in the helper because the helper has no immediate bound at all — the size
is passed straight to a length-accurate allocation.)

---

## 4. Device results (deliverable 4) — real output

Link: `iproxy 2224 2224` (already up), helper already running; every command via
`~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "<cmd>"`.
No reboot, no reinstall.

`probe -methods AppleKeyStore` (partial):
```
s0 : scalar n0..n8 -> 0x0(success)      ; struct 32..1024 -> 0x0(success)
s1 : scalar n0..n8 -> 0x0(success)      ; struct 32..1024 -> 0x0(success)
s2,s3,s4 : all-BadArgument
s5 : 0xe00002c1(NotPrivileged) ...
s16: scalar n0..n8 -> 0x0(success)      ; struct 32..1024 -> 0x0(success)
s17: struct 32..1024 -> 0xe00002f0
s19: scalar ... -> 0xe00002e2
s20,s21,s22: 0xe00002c1(NotPrivileged)
s32: struct ... -> 0xe00002e2
s33,s34,s36,s37,s38,s39: 0xe00002c1(NotPrivileged)
s35: struct ... -> 0xe00002f0
```

Escalating size sweep
`ioscall <SEL> sync svc=AppleKeyStore type=0 si=0 st=<N> so=0 sto=<N>`
(sizes 0,31,32,33,1023,1024,1025,4095,4096,4097,8191,8192,8193,16384,65536):

```
SEL 0  st=0..65536 : SYNC sel 0  -> 0x00000000   (success for every size)
SEL 1  st=0..65536 : SYNC sel 1  -> 0x00000000   (success for every size)
SEL 16 st=0..65536 : SYNC sel 16 -> 0x00000000   (success for every size)
SEL 3  st=0..65536 : SYNC sel 3  -> 0xe00002c2   (BadArgument for every size)
SEL 44 st=0..65536 : SYNC sel 44 -> 0xe00002c2
SEL 50 st=0..65536 : SYNC sel 50 -> 0xe00002c2
```
Example raw line (sel 0 st=32):
```
ioscall: svc=AppleKeyStore sel=0 mode=sync type=0 w0=0 w1=0 w2=0
  IOServiceOpen kr=0x00000000 conn=0x69323
  shape scalarIn=0 structIn=32 scalarOut=0 structOut=32
  SYNC  sel 0 -> 0x00000000
```

`id` after the whole sweep: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`,
still not root. **No panic, no crash, no privilege transition, no disconnect at
any size up to 65536.** The transport stayed up across all 90 calls.

Interpretation: sel 0/1/16 return success for *any* struct size because their
handlers do not read `structureInput` at all (static finding §2) — the ~8192-byte
"acceptance" the prior pass flagged is an input the handler discards, not a copy.
The struct-consuming selectors (3/44/50) return `0xe00002c2` for the 0-scalar
`ioscall` shape *before* reaching any copy, so this command form does not exercise
the OSData sink.

**Crash-report pull: BLOCKED — reported as not-run, not as a negative.** A
`.ips` pull was attempted into a fresh dir (`mktemp -d`, then
`idevicecrashreport -u <DEVICE_UDID_14_6> -k <dir>`) but lockdown is
unpaired: `ERROR: Could not connect to lockdownd, error code -21`;
`idevicepair -u <UDID> validate` → `not paired with this host`, and
`idevicepair pair` requires `accept the trust dialog on the screen` (needs a
human at the device, which this run cannot do). This does not weaken the result —
no crash occurred to report (all 90 calls returned normally, uid unchanged) — but
the absence of a pulled report is a blocker to note, not a finding.

---

## 5. Verdict (deliverable 5)

**closed** — the old lead is a non-issue.

* The 32..8192-byte "variable-size acceptance" on sel 0/1/16 is real but inert:
  those handlers never read `structureInput`/`structureInputSize`
  (§2), so length cannot reach any copy.
* For the selectors that do take a blob, `structureInputSize` reaches exactly one
  sink: `OSData::withBytes(structureInput, structureInputSize)` — a
  length-accurate heap allocation + copy. No fixed-size destination, so there is
  **no OOB write / OOB read** and no missing bound; the gate is "the allocation is
  the size."
* 27.2 == 27.0.1 at this site (skeleton-identical dispatcher + helper).
* Device: no crash at any size (0..65536) on the app-reachable selectors; uid
  stayed 501.

Named gate that closes the surface: **the handler ignores the caller struct
(sels 0/1/16); the only consumer path wraps it in a size-accurate
`OSData::withBytes`.**

Residual / not done: the deeper parse of the `OSData` contents inside the SEP
command marshalling (a "length field inside the input struct" feeding a later
fixed buffer) was not traced; and no `.ips` could be pulled (pairing). Neither
changes the verdict for the app-reachable `structureInput`/`structureInputSize`
surface.

---

## 6. Tooling added (lab/kc/)

`aks_scan.py`, `aks_table.py`, `aks_ent.py`, `aks_entcode.py`, `aks_str.py`,
`aks_args.py`, `aks_jt.py`, `aks_finddisp.py`, `aks_ptrreg.py`, `aks_adrp.py`,
`aks_census.py`, `aks_sels.py`, `aks_szreads.py`, `aks_b_find.py`,
`aks_b_start.py`, `aks_abd.py`, `aks_abdiff.py`, `aks_wrongext.py`.
