# is_io_connect_method inband-vs-OOL coexistence + structure-input size trust (24A446)
subagent report, 2026-11-28. All VAs unslid fileset addresses. Chained-fixup base = 0xfffffff007004000
(validated: IOSurface sel 9 handler lands on a clean function start with the known map site 0xfffffff009c5f4cc;
IOSurface GOT 0xfffffff00807b170 -> 0xfffffff00a9d0774; kernel vtable slot -> pacibsp start). Tools:
`lab/kc/dis_va.py`, `lab/arm64_sweep.py`; in-place arm64e fixup decode (cross-image refs are rebases).

## (1) COEXISTENCE in is_io_connect_method (com.apple.kernel/__TEXT_EXEC @ 0xfffffff00a9ce880..0xfffffff00a9cec08)

Arg mapping (confirmed by the stores into the IOExternalMethodArguments struct at sp+0x30):
x0=connection, w1=selector, x2/x3=scalarInput/Count, x4/x5=inb_input/inb_input_size,
x6/x7=ool_input/ool_input_size, stack arg8/arg9=inb_output/inb_output_size*, arg10/arg11=scalar_output/Cnt*,
arg12/arg13=ool_output/ool_output_size*.
Store order (both fields written unconditionally, BEFORE any OOL branch; nothing later zeroes them —
verified: in 0xfffffff00a9ce880..0xfffffff00a9cec08 the only writes to [sp+0x60]/[sp+0x68] are these):

    0xfffffff00a9ce9a4: str x27, [sp, #0x60]        ; args.structureInput   = inb_input   (x4)
    0xfffffff00a9ce9a8: str w26, [sp, #0x68]        ; args.structureInputSize = inb_input_size (x5)
    0xfffffff00a9cea10: stp x21, x0, [sp, #0x70]    ; args.structureInputDescriptor = x21 (see below), args+0x48 = arg10

Every validation on the trap's input side, with the branch it guards:
  1. 0xfffffff00a9ce8a8 `cbz x0, 0xfffffff00a9ce928` -> connection NULL returns 0xe00002c2 (adds 3 to w23=0xe00002bf).
  2. 0xfffffff00a9ce8f0-0x924: isa->vtable[0x38] (blraa, disc 0xfffc) walks the class chain; must contain
     IOUserClient::gMetaClass @ 0xfffffff00adc0160, else 0xfffffff00a9ce928 -> 0xe00002c2.
  3. OOL input: 0xfffffff00a9ce9ac `cbz x25,...` (skip if ool_input==0) then
     0xfffffff00a9ce9b0 `cmp x21,#1,lsl#12` / `b.ls 0xfffffff00a9ce92c` -> if ool_input!=NULL and
     ool_input_size <= 0x1000, return 0xe00002bf (kIOReturnIPCError). Only constant enforced here.
  4. OOL output: 0xfffffff00a9ce9bc `cbz x22,..` (skip if ool_output==0) then
     0xfffffff00a9ce9c0-0x9d8: v=*ool_output_size; reject unless 0x1001 <= v <= 0xffffffff
     ((v-0x100000000) <u 0xffffffff00001001), else 0xfffffff00a9ce92c -> 0xe00002bf.
  5. NO check on inb_input or inb_input_size anywhere. NO mutual-exclusion check, NO rejection, NO
     "one wins" zeroing of the pair. Both are unconditionally forwarded in the same args struct.
Descriptor creation (OOL input): 0xfffffff00a9ce9dc-0xa00:
    0xfffffff00a9ce9e8: mov x3, <current_task()>            (bl 0xfffffff00a2bf6f4 = current_task)
    0xfffffff00a9ce9f4: mov w2, #0x20002                    (kIODirectionOut|kIOMemoryMapCopyOnWrite)
    0xfffffff00a9ce9f8: bl 0xfffffff00a99ad70               (IOMemoryDescriptor::withAddressRange(buf,size,opts,task))
    -> args+0x40 := descriptor. Descriptor length == ool_input_size exactly (same x21).
OOL output: 0xfffffff00a9cea40-58 `mov w2,#1` (kIODirectionIn) -> withAddressRange(x22,*P13) -> args+0x68;
*ool_output_size is copied to args+0x70 (structureOutputDescriptorSize) at 0xa18/0xa78 and written back after the call.
Then the lock (casa on [conn+0xc8]) and 0xfffffff00a9ceae8 `bl 0xfffffff00a9ce774` -> vtable[isa+0x540 or +0x5d0]
(chosen by [conn+0x9b] bit1) = the client's externalMethod(selector, &args).

Per-selector gate in IOUserClient2022::dispatchExternalMethod @ 0xfffffff00a9d0774 (reached by IOSurface via
stub 0xfffffff009c7024c -> GOT 0x807b170 -> 0xa9d0774; args: w1=sel, x2=&args, x3=table, x4=count):
  entry+0x08 == args.scalarInputCount (or -1); entry+0x10 == args.scalarOutputCount (or -1);
  entry+0x0c (checkStructureInputSize) != -1 =>
    0xfffffff00a9d07e0: ldr x8,[x2,#0x40]   ; descriptor present?
    0xfffffff00a9d07e4: cbz x8, 0xfffffff00a9d0850
    0xfffffff00a9d07f8: ldr x9,[x16,#0xb0]! -> blraa        ; descriptor->getLength() (IOMemoryDescriptor vtable +0xb0)
    0xfffffff00a9d082c: cmp x8, x19 ; b.ne 0xfffffff00a9d083c -> 0xe00002c2
    ...
    0xfffffff00a9d0850: ldr w8, [x2, #0x38] ; cmp x8, x19 ; b.ne -> 0xe00002c2   ; NO descriptor: inb size must equal
  entry+0x14 (checkStructureOutputSize) != -1: same shape using args+0x68 getLength or args+0x60 (gate at 0x8d8-0xe0).
  entry+0x18 byte: nonzero required if args.asyncWakePort (args+8) is set, else 0xe00002c2.
  entry+0x20 string ptr: if nonzero, current task/proc + entitlement check; kernel task or NULL proc ->
  0xe00002c1 (kIOReturnNotPrivileged) at 0xfffffff00a9d0920-0x960.
  entry+0x00 == 0 -> 0xe00002ea (0x2c2+0x28). Handler then tail-called as handler(target=x5, reference=x6, args=x2).

ANSWER (1): the trap-layer *allows* both a non-NULL inb_input and a non-NULL ool_input in the same call;
neither is zeroed, both are placed in args. Hard size rules: OOL input must be > 0x1000 bytes (0xe00002bf
otherwise); OOL output capacity must be in [0x1001, 0xffffffff]. Inband structure input has no kernel size cap.
Reachability bound this creates: a descriptor always has length > 0x1000, so for entries whose
checkStructureInputSize is a fixed value <= 0x1000 a descriptor can never satisfy the gate — coexistence is
only reachable for entries with checkStructureInputSize == -1 (VAR). When a descriptor IS present, the gate
validates the descriptor's length and does NOT look at args.structureInputSize at all (no agreement check);
handlers audited below, however, never mix sources.

## (2a) IOSurfaceRootUserClient (com.apple.iokit.IOSurface)
externalMethod @ 0xfffffff009c6576c: x3 = (client+0x127 bit0) ? restricted 0xfffffff008077f80 : regular
0xfffffff008077620; count 0x3c; tail-call via 0xfffffff009c7024c to dispatchExternalMethod.
Regular-table entries 0xfffffff008077620 + 0x28*sel, handler = entry->fn (decoded, base 0x70040000).

Descriptor-consuming entries (handler maps args+0x40 read-only (desc vtable +0xe8, w1=0x1000), then
getAddress (map +0x78) + getLength (desc +0xb0 or map +0x88); inband fallback uses args+0x30/+0x38;
both sources land in the SAME (ptr,len) pair and are passed together to the worker):
  sel  0 entry 0xfffffff008077620 handler 0xfffffff009c5f1e4 : map 0xfffffff009c5f278, getLen 0xfffffff009c5f2c0;
        fallback 0xfffffff009c5f2d0-2d4; guard 0xfffffff009c5f2d8 (ptr!=0 && len!=0); worker 0x9c614e4 gets w4=len.
  sel  9 entry 0xfffffff008077788 handler 0xfffffff009c5f484 : map 0xfffffff009c5f4cc, getLen 0xfffffff009c5f518;
        fallback 0xfffffff009c5f530-534; guard 0xfffffff009c5f53c (len >= 0xd); worker 0x9c62d10(x1=ptr,x2=len).
  sel 10 entry 0xfffffff0080777b0 handler 0xfffffff009c5f59c : in+out descriptors; out map (w1=0) 0xfffffff009c5f690,
        out len from args+0x70 @0xfffffff009c5f6c8; guard 0xfffffff009c5f6d8; worker 0x9c62e90(x1,x2,x3=len,x4=&len).
  sel 11 entry 0xfffffff0080777d8 handler 0xfffffff009c5f7ac : as sel 9; worker 0x9c63318.
  sel 24 entry 0xfffffff0080779e0 handler 0xfffffff009c5fc18 : guard len >= 0x11; worker 0x9c63eb8(x1,w2=len).
  sel 26 entry 0xfffffff008077a30 handler 0xfffffff009c5fda0 : as sel 10.
  sel 46 entry 0xfffffff008077d50 handler 0xfffffff009c603d0 : guard len!=0; worker 0x9c64cdc (entry x3=ptr,w4=len).
  sel 47 entry 0xfffffff008077d78 handler 0xfffffff009c60534 : guard len!=0; worker 0x9c64ec8 (entry x2=ptr,w3=len).
  sel 48 entry 0xfffffff008077da0 handler 0xfffffff009c6064c : guard len!=0; worker 0x9c651c4 (entry x2=ptr,w3=len);
        all three pass (ptr,len) to factory 0x9c700bc.
  sel 54 entry 0xfffffff008077e90 handler 0xfffffff009c608b4 : guard len >= 0xd; worker 0x9c63154 computes
        (buf+0xc, len-0xc) at 0xfffffff009c63178-0x180 before the factory call.
Entries that READ both fields but REJECT the descriptor:
  sel 19 entry 0xfffffff008077918 handler 0xfffffff009c5fa04 : reads args+0x38, requires <= 0x1ff
        (0xfffffff009c5fa10-18); args+0x40 != 0 -> w0 = 0xe00002c2-5 = 0xe00002bd (0xfffffff009c5fa28); then reads
        args+0x30 and does a bounded read of input[size-1] (0xfffffff009c5fa44). Device-consistent: sweep sel 19
        8192-byte OOL -> 0xe00002bd.  sel 50 entry 0xfffffff008077df0 handler 0xfffffff009c60810 : args+0x40 != 0 ->
        0xe00002c2; else uses args+0x38/+0x30 at 0xfffffff009c60834-38. (51/52 reject the OUTPUT descriptor args+0x68.)
Size source: for every descriptor-consuming entry the length used for the byte access is the descriptor's own
getLength()/map length; args.structureInputSize is used only on the no-descriptor path. In the coexistence case
(both set) the inband values are simply not consulted. Nothing in the 60-entry table uses structureInputSize (or
input bytes) to bound descriptor-backed memory, so a mismatched pair (inb size != desc length) cannot steer the
access bounds here. Requested structure-INPUT size at the table (entry+0x0c) is VAR (-1) for all descriptor-
capable entries {0,9,10,11,19,24,26,30,46,47,48,50,51,54}; fixed-size entries (e.g. sel 2/3 ssi=12, sel 17/18
ssi=24, sel 27 ssi=160) can never receive a descriptor (trap min 0x1001 > fixed size) and read only the inband pair.

## (2b) AppleKeyStore (kext com.apple.driver.AppleSEPKeyStore, no IOExternalMethodDispatch tables)
Client AppleKeyStoreUserClient (vtable 0xfffffff007ed2a58; ctor 0xfffffff009176524).
externalMethod = vtable slot +0x540 = 0xfffffff00917619c -> gated action 0xfffffff00916c70c ->
dispatcher 0xfffffff00916c778 (x22=client, x25=selector, x19=args at 0xfffffff00916c7c8 "mov x19,x2").
Selector switch: 0xfffffff00916c838 (sel-1 <= 0xa8), computed goto with 169-entry int32 table
0xfffffff009174d30, base 0xfffffff00916c868 (`ldrsw x16,[x17,x16,lsl#2]; adr x17,#0x916c868; add; br x16`).
sel 0 special branch 0xfffffff00916c978: touches no structure input at all (device sweep: sel 0 returns 0 for
every shape incl. 8192-byte OOL — input ignored).
The ONE structure-input path is helper 0xfffffff00915c5a8 (called with x0=args from ~50 case sites):
    0xfffffff00915c5c0: ldr x0, [x0, #0x40]           ; descriptor present?
    0xfffffff00915c5c4: cbz x0, 0xfffffff00915c670    ; no -> inband path
    0xfffffff00915c5cc-0x5e4: desc->map(w1=0x1000) via vtable+0xe8 -> map; map->getAddress vtable+0x78 -> x20;
    map->getLength vtable+0x88 -> x1; x0=x20; 0xfffffff00915c638 bl 0xfffffff00919cb1c
    inband path 0xfffffff00915c670: ldr w1,[x8,#0x38] (args.structureInputSize); cbz -> empty; ldr x0,[x8,#0x30]
        (args.structureInput); b 0xfffffff00919cb1c
    0x919cb1c is a PLT slot -> GOT 0xfffffff007ed6010 -> kernel 0xfffffff00a8be478 (class factory taking
    (buf, len): metaClass @0xfffffff00adbd0b68 slot 0x68, init slot 0x80; OSData-style). Size-0 path -> 0xa8be3dc.
Entries whose case code calls 0x915c5a8 (jump-table slot = 0xfffffff009174d30 + 4*(sel-1); case-label VAs):
  0xfffffff00916cb60 {123,154}; 0xfffffff00916d15c {144}; 0xfffffff00916d1e4 {114}; 0xfffffff00916d588 {80};
  0xfffffff00916d664 {119}; 0xfffffff00916d6b0 {41}; 0xfffffff00916d7c8 {81}; 0xfffffff00916d944 {111};
  0xfffffff00916da04 {88}; 0xfffffff00916dc3c {43}; 0xfffffff00916dd94 {98}; 0xfffffff00916de70 {39};
  0xfffffff00916df38 {108}; 0xfffffff00916e18c {68}; 0xfffffff00916e478 {44}; 0xfffffff00916e5e0 {10};
  0xfffffff00916e6d8 {11}; 0xfffffff00916e830 {40}; 0xfffffff00916e9c8 {3}; 0xfffffff00916f144 {24};
  0xfffffff00916f638 {87}; 0xfffffff00916f860 {50}; 0xfffffff00916fbc0 {128}; 0xfffffff00916fce8 {120};
  0xfffffff00916ff20 {49}; 0xfffffff009170004 {63}; 0xfffffff009170280 {112}; 0xfffffff0091702c0 {135};
  0xfffffff0091703bc {93}; 0xfffffff009170580 {96}; 0xfffffff00917068c {117}; 0xfffffff00917080c {104};
  0xfffffff0091709b8 {162}; 0xfffffff0091717d0 {26,27,100,101}; 0xfffffff00917287c {25,28,29,47,59-62,99,102,103,134,
  136,158,163-168}; case 0xfffffff00916c9c8 tail-calls fn 0xfffffff009175108 which calls the helper 3x {74-79,84,85}.
Size source: same as IOSurface — descriptor branch uses the map's own length; the inband branch uses
args.structureInputSize. No AKS case reads args+0x38 directly (the only [R,#0x38]/[R,#0x30] args readers are the
helper) and none bounds a descriptor-backed op with args.structureInputSize. Descriptor rejection analogue: none
in the switch; helper 0x915da50 (args+0x40 must be NULL) is not reachable from the switch cases (callers 0x915d8d4/
0x915d970 only).
Caveat (marked unverified): consumers then run their own content verifiers (e.g. 0xfffffff00915c6b8) on the
OSData bytes; content-driven parsing was out of scope here, only size provenance was audited.

## Verdict and next test
Both user clients prefer the descriptor whenever present and always take (pointer, length) from the SAME source;
the kernel trap allows coexistence but no audited code path can be made to use an inband-derived size (or input
bytes) against descriptor-backed memory. Mismatched pairs do not reach an OOB in the audited surface — hence
MISMATCH-BLOCKED (static; content parsers not audited).

Best next ON-DEVICE test (private-wire route is required; IOKitLib cannot set both fields):
  Service IOSurfaceRoot, selector 9, dispatch entry 0xfffffff008077788, handler 0xfffffff009c5f484.
  Call 1 (the coexistence probe): inband structureInput = 12 bytes (0x41 filler, size 12) AND out-of-line input
    = 8192 bytes; structOut inband = 4 bytes; sci=0/sco=0 (table shape). Note 12 < the handler's 0xd gate
    (0xfffffff009c5f53c), so an implementation that consulted the inband size would return 0xe00002c2.
  Controls: call 2 = same but OOL-only (8192, no inband) -> expected to pass the gate and fail later in the
    content parse; call 3 = inband-only (12 bytes) -> expected 0xe00002c2 from the gate.
  Expected (if this analysis is right): ret(call1) == ret(call2) != ret(call3) and no panic — proving the kernel
    hands the handler both fields and the descriptor's length/pointer win. Optionally repeat on AppleKeyStore
    selector 3 (case 0xfffffff00916e9c8, helper 0x915c5a8) with inband=12 + OOL=8192.

VERDICT: MISMATCH-BLOCKED
