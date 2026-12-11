<!--
[INPUT]: 24A446 IOSurface selector-0, selector-9, and selector-10 handler and
        parser disassembly; mapped-descriptor length contracts; and the
        pinned A446 device reachability receipt.
[OUTPUT]: records mapped-byte load multiplicity and validation-separated-from-
          use windows without claiming arbitrary kernel address selection.
[POS]: host-only parser load census for the IOSurface mapped-blob family. It
      complements the A446/B156 sink and reachability rechecks.
-->

# Do the 3 IOSurface mapped-blob handlers read attacker bytes more than once? (24A446, sel 0/9/10)

Static only. All VAs unslid fileset addresses; fixup/base = 0xfffffff007004000. Handlers: sel 0
0x9c5f1e4, sel 9 0x9c5f484, sel 10 0x9c5f59c; workers 0x9c614e4 / 0x9c62d10 / 0x9c62e90.
Tools: `lab/kc/dis_va.py`, `lab/kc/resolve_stub.py`; source oracle: xnu-12377.121.6
(~/sptm-resources/lab/tmp_work). Parser identities (deployed addresses):
- F = 0xa8f8968 = `OSUnserializeXML(buffer, size, err)` KERNEL dispatcher, matches
  OSUnserializeXMLSharedImplementation.h:3054: `strcmp("\xd3\0\0",buf) || buf[0]==0xd4 -> binary; else if
  buf[size-1] -> NULL; else text`. Const at 0x7043938 = bytes `d3 00 00` (kOSSerializeBinarySignature);
  0xd4 = kOSSerializeIndexedBinarySignature.
- H = 0xa8f9908 = the binary parser (OSSerializeBinary.cpp:347 family; deployed type byte 0x08=symbol ...
  0x0c=object matches libkern/libkern/OSSerializeBinary.h).
- G = 0xa8f8680 = 1-arg text parser (`OSUnserializeXML(buffer)`; yyparse; NO length passed - F hands x1=0).
- h = 0xa8f2414 = `OSString::withCString(cString)` (factory calls vtable +0x80; +0x80 init = 0xa8f1464
  = strnlen(0x3fffe)+kalloc+memcpy; +0x88 init = 0xa8f13c4 = the kOSStringNoCopy variant; NOT used here).
- 0xaa9451c = strcmp; 0xa1f54a0 = strnlen; 0xaa84d30 = memcpy; kMaxStringLength = 262142 (0x3FFFE).

## Ground rules established (shared by all three)
- Handlers perform ZERO mapped-byte loads; they only map (sel0 0x9c5f278 / sel9 0x9c5f4cc / sel10 in
  0x9c5f610 w1=0x1000, out 0x9c5f690 w1=0), then getVirtualAddress(+0x78)/getLength(+0xb0) and hand
  (map VA, len) to the worker. Workers hand the SAME map VA straight to F/G/h - the parsers read the
  kernel's live mapping, there is no snapshot copy layer.
- Length values that bound copies are register snapshots taken from the descriptor getLength or from a
  tag word that is bounds-checked (deployed 0xa8f9a60-64: `cmp x26,x10` bufferSize; 0xa8f9dac) BEFORE
  use, with no reload - a racing app cannot inflate them.
- Every leaf object is COPIED into fresh kernel memory (deep copy): no object ever aliases the mapping.
  Only the NoCopy inits 0xa8f13c4 (OSString) exist but none of the three paths call them.

## (1)+(2) Every load from the mapped region, per handler

### SEL 0 (0x9c5f1e4) - one worker call: F(ptr, len, 0) @0x9c61574 (`mov x1,x8`=len w4, `bl 0x9c700bc`)
- F: buf[0] via strcmp 0xaa9451c (reads buf[0], then buf[1..2] if matching "\xd3\0\0"); buf[0] again
  0x8f89a8-0x8f89b0 (`ldrb w8,[x20]; cmp #0xd4`); if not binary: buf[len-1] 0x8f89e0-0x8f89e8
  (`sub x8,x21,#1; ldrb w8,[x20,x8]; cbz -> XML`). All three immediate gates. H re-reads buf[0] and may
  re-strcmp at 0x8f9940/0x8f9950 - a full revalidation, divergence just returns NULL.
- H parse (buf+4 onward, 0x8f99f0 `add x27,x22,#4`): tag word read once per iteration
  (0x8f9a5c `ldr w25,[x27],#4`); len/wordLen stored to w-regs and bounded vs bufferSize; then per type:
  symbol 0xa8f9e58: bounds 0x8f9e5c-64, then `sub w8,w23,#1; ldrb w8,[x27,w8]` (0x8f9e68-6c READ of
  byte@(next+len-1)) `cbnz -> fail` (0x8f9e70), then `bl 0xa8f44f8` = OSSymbol::withCString(next)
  (0x8f9e78): strnlen(next,0x3fffe) at 0x8f4518, pool findSymbol 0x8f454c, then kalloc+memcpy - the
  check byte and the whole string are re-read 2-3x;
  string 0xa8f9be8-0x8f9c2c: `bl 0xa8f2264` = initWithStringOfLength(next,len): strnlen(cString,len)
  (0x8f22a8) + bounded bcopy (0x8f22e8) - two passes, both bounded by the len REGISTER (flip-safe);
  data 0x8f9da8-0x8f9e04: OSData initWithBytes(next,len) = bcopy, one read pass (OSData.cpp:116-127);
  number/boolean/object-ref: fixed-size or objsArray, single reads.
- G (text path): scans the buffer to the first NUL (0xa8f8680 -> parse; the only terminator bound is the
  byte F checked, see W3). G receives NO length.

### SEL 9 (0x9c5f484) - worker 0x9c62d10
- 0x9c62d40 `ldr w1,[x1]` = u32@0 - read ONCE, consumed immediately as the lookup id (bl 0x9c65b28).
- F(ptr+0xc, len-0xc, 0) @0x9c62d54-60 - identical read pattern to sel 0 over the sub-range.

### SEL 10 (0x9c5f59c) - worker 0x9c62e90
- 0x9c62ed0 `ldr w1,[x1]` = u32@0 - once, immediate id (0x9c65b28).
- 0x9c62ee4 `ldrb w8,[x0,#0xc]!` = byte@0xc - once, immediate branch (nonzero required to proceed).
- 0x9c62ef4 `ldrb w8,[x0,x8]` (x0=ptr+0xc, x8=len-0xd) = byte@(len-1) - once, immediate branch
  (MUST be 0; nonzero -> error 0x9c63110).
- 0x9c62efc `bl 0x9c7042c` -> 0xa8f2414 -> vtable+0x80 init 0xa8f1464: strnlen(ptr+0xc, 0x3FFFE)
  (0x8f148c `mov w1,#0x3fffe`; 0x8f1490 bl strnlen) + kalloc (0x8f14d0) + memcpy w20=len+1 bytes
  (0x8f14e4 `bl 0xaa84d30`) + store string/length/flags. Reads [0xc..] AGAIN (2 more passes).
- Nothing else reads the input mapping; the rest (0x9c4ecf0/0x9c4bf9c/0x9c4b8dc/0x9c7012c tail) operates
  on kernel objects and writes into the OUTPUT mapping.

## (3) Validation-separated-from-use windows
- W1 (sel 10): byte@(len-1)==0 checked at 0x9c62ef4/0x9c62ef8, then the SAME byte is re-read by
  strnlen inside OSString::withCString (0xa8f2414 -> 0x8f1490) and by memcpy (0x8f14e4), with only a
  `cbnz`+branch+`bl` in between. The scan's bound is content-derived (first NUL), not len; if the byte
  is flipped to nonzero before the scan reaches it, strnlen runs up to 0x3FFFE bytes from ptr+0xc.
- W2 (sel 0, sel 9; binary path): the identically-shaped per-symbol check byte@(next+len-1) at
  0xa8f9e6c -> OSSymbol::withCString at 0xa8f9e78, whose strnlen (0xa8f4518) re-reads the same region;
  a flipped terminator unbounds the scan to 0x3FFFE bytes from `next`.
- W3 (sel 0, sel 9; text path): buf[len-1]==0 checked at 0x8f89e8 -> G=0xa8f8680 parses/scans to the
  first NUL; G has no length, so that single checked byte is the entire end-of-buffer guarantee
  (remove it mid-call and the yyparse scan crosses buf+len-1).
- Can the app win? The windows are real in program order and one-shot (must land inside the call).
  They are winnable EXACTLY IF the read side sees the app's live pages, i.e. iff the fault-time
  copy-on-read predicate skips the protective copy for those pages (the code-signed early-exit case
  this investigation targets). With the protective copy engaged the first kernel touch snapshots the
  page and a racing store is invisible - window closed. Given a live view, a second thread flipping the
  checked terminator wins: the scan/copy over-reads past the checked boundary; past the mapping's end
  it reads un-aimed kernel VA (unmapped -> panic/DoS; if mapped, up to 256 KiB flows into an OSString).
  Whether sel 10 then echoes those bytes back through its output descriptor (0x9c4bf9c -> 0x9c4b8dc ->
  [ctx+0x128] serialize call) is suggested but NOT fully traced (unverified).
- NOT windows (checked explicitly): the buf[0]/magic re-reads (each is a complete revalidation;
  divergence -> NULL); tag-word lengths (register snapshot, bounds-checked before use); descriptor
  length (kernel-owned, not in the mapping).

## (4) Copy-once vs parse-in-place, per handler
- sel 0 / sel 9: parse-in-place with deep copies per leaf (OSString 0xa8f2264 / OSData initWithBytes /
  OSSymbol 0xa8f44f8). Objects never alias the mapping, but the whole parse runs on the mapping, so
  every leaf read is a live-mapping read; copy closes the window only after that leaf's copy completes.
- sel 10: exactly one kernel copy of the string (0xa8f1464: strnlen + kalloc 0x8f14d0 + memcpy
  0x8f14e4); the copy itself is the multi-pass (strnlen then memcpy over the same bytes) - that pair
  IS the window W1; after it, no further mapping reads.
- No withCStringNoCopy/withBytesNoCopy path is reached (0xa8f13c4 exists at slot +0x88 but the call
  sites use +0x80 = copy).

## Unverified / open
- G (0xa8f8680) internals not instruction-audited; its re-read count is content-dependent; W3 is
  structural (NUL-terminated interface + F's single prior check).
- sel10 output-echo leg of an over-read string (see W1) not end-to-end traced.
- Winnability gate = the fault-side predicate (vm_fault_need_copy_on_read / code-signed early exit);
  its per-page outcome is out of scope here.

VERDICT: READ-TWICE-WINDOW(sel 10 @0x9c62ef4 byte@len-1 checked then re-read by strnlen at 0xa8f1490/0x8f14e4; same shape sel 0/9: 0xa8f9e6c -> OSSymbol::withCString 0xa8f44f8 and 0xa8f89e8 -> OSUnserializeXML 0xa8f8680) + /path/to/sptm-lab/results/sub_read_twice_2026-11-29.md
