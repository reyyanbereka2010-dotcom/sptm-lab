# DeviceTree knob state — 24A446 (iOS 27.0.1) vs 24B5099f (iOS 27.2)

**Status:** hardware-input-derived results for docs/design/BYPASS_DESIGN.md §10 steps 1–2,
which resolve design forks §2.1 and §2.2. All claims below are **[O]** unless
marked otherwise; they derive from parsing the *boot* DeviceTrees contained in
`vuln-27.0.1.ipsw` (24A446) and `iPhone14,6_27.2_24B5099f_Restore.ipsw`
(24B5099f), iPhone14,6 (D49AP).

## Method (reproducible)

```sh
# 1. pull DeviceTree.<board>.im4p from each IPSW
unzip -j <ipsw> 'Firmware/all_flash/DeviceTree.d49ap.im4p' -d lab/dt/<v>/
# 2. strip the ASN.1/IM4P container, take the dtre OCTET STRING (lab/im4p_extract.py)
python3 lab/im4p_extract.py lab/dt/<v>/DeviceTree.d49ap.im4p lab/dt/<v>/dtree.bin
# 3. de-LZFSE the payload (magic bvx2)
compression_tool -decode -a lzfse -i lab/dt/<v>/dtree.bin -o lab/dt/<v>/dtree.raw
# 4. parse + inventory
python3 lab/parse_devicetree.py  lab/dt/<v>/dtree.raw
python3 lab/dart_inventory.py
```

Both blobs parse *exactly* (243868 B / 243960 B consumed, no overrun,
338 nodes each), i.e. the container, LZFSE and node formats are correctly
handled. Parse of the raw blob required masking a flag bit in the property
length field (observed `regulatory-model-number` length `0x80000011`);
`lab/parse_devicetree.py` now masks with `PROP_LENGTH_MASK = 0x7FFFFFFF`.

## §2.2 — scope of the 27.2 fix (resolved)

In the 24B5099f boot DeviceTree, the properties

- `verify-gmmu-tlbis-at-sync = 1`
- `gmmu-tlbi-verification-reg = 0x204017038`
- `gmmu-tlbi-verification-bit = 0x10 (16)`

exist on exactly **one** node: the GPU node (`compatible = gpu,t8110`,
node name `sgx`, path `/device-tree/arm-io/sgx`). No other node in the tree carries `verify-gmmu-tlbis-at-sync`.
These are also the **only** three property names that exist in 24B5099f and not
in 24A446 (over 1567 vs 1569 distinct property names).

**Consequence:** every DART instance except the GPU's runs the 27.2 code with
verification off — per report O7 such instances "follow the same sequence as
27.0.1". The 27.2 corollary experiment (BYPASS_DESIGN §7) is therefore
near-certain to be viable on any non-GPU DART, e.g. `usb` (0x61030000) or
`ane` (0x6b800000).

## §2.1 — retype-time drain knob (resolved: knob absent, code default = off, **variant W confirmed**)

The 24A446 boot DeviceTree contains **no** `issue-gmmu-tlbis-at-retype` —
not just on dart nodes, but anywhere in the tree. There is also no
`allow-pte-remap` and no `relaxed-rw-protections` in either build's tree, so
the §3.4 config-combo widening does not apply on any instance.

### Addendum: binary resolution of the flag default (§10 step 3)

Disassembly of the 24A446 SPTM image (`sptm-27.0.1/24A446__iPhone14,6/`),
`llvm-objdump` on raw arm64e Mach-O, resolves the last open fork [O]:

**UAT init `0270af4d4`** — the property lookup feeding `uat->flag_0x80`:

```
0270af5f0: adrp x21, <"issue-gmmu-tlbis-at-retype">   ; string @0x270005b25 [O]
0270af608: bl  0270b0ac8                             ; DT property lookup
0270af60c: cmp w0, #1 ; b.ne 0270af668                ; not found ->
0270af668: mov w8, #0                                ;   default = 0
...
0270af674: strb w8, [x22, #0x80]                      ; uat->flag_0x80 = w8
```

(the found-path computes `w8 = (value != 0)`, and the string constant at
`__cstring+0x1275` — VMA `0xfffffff027005b25` — is exactly
`'issue-gmmu-tlbis-at-retype'` [O, `lab/sptm_strings.py`])

**`sptm_retype` `0270e8d9c`** — the flag test and what it gates:

```
0270e8f9c: ldrb w10, [x9, #0x80]        ; x9 = uat (global @0x270921b8)
0270e8fa0: tbz w10, #0x0, 0270e8fe8     ; flag clear -> SKIP entire drain
```

The skipped block (flag-set path) is the GMMU drain itself: page-type
descriptor gates (`0270e8fa4..0270e8fe7`), then the status-token poll
(`ldaddb` loop over `uat+0x82..0x102`, `cmp #0x102`), `tlbi alle1os`,
`dsb osh`, second poll (`uat+0x83..0x103`, `cmp #0x103`), plus a per-ASID
variant (`tlbi aside1os, x9`) at `0270e9648..0270e96b0`. Both paths merge at
`0270e8fe8`. This matches the ROOT_CAUSE description of the retype-time
drain byte-for-byte.

**Conclusion:** with the knob absent from the DT (observed) and the code
default being 0 (observed), the 24A446 retype path publishes the protected
page type **with no GMMU TLBI at all**. The window is therefore variant **W**
(macroscopic): the stale device translation survives until the DART's *next*
flush on that UAT/context (an unmap, a sync, or any other invalidation) —
not a one-shot race. This materially de-risks the campaign: the trigger
does not need to win a single-cycle race; it needs to issue its DMA before
any other TLB invalidation on the chosen UAT/context occurs.

### Remaining caveats

- The SecureDT delivered to SPTM at EL2 could in principle differ from the
  boot DT (WRITEUP §7g); the knob-absence observation is therefore about the
  restore IPSW's boot DT. The code path is identical either way unless Apple
  ships a different iBoot-stage DT blob than the IPSW one, which the device
  ground truth so far does not suggest.

## Per-dart-node inventory

Both builds: 19 `dart-*` nodes, identical names, `reg` and
`dart-options` (no config drift between builds):

| node | dart-options | reg0 | node | dart-options | reg0 |
|---|---|---|---|---|---|
| aop | 0x25 | 0x4a808000 | jpeg0 | 0x25 | 0x65004000 |
| pmp | 0x25 | 0x3b300000 | jpeg1 | 0x25 | 0x6500c000 |
| sep | 0x25 | 0x5d2c0000 | isp | 0x25 | 0x2c4a8000 |
| sio | 0x25 | 0x35004000 | ave | 0x25 | 0x67030000 |
| rsm | 0x25 | 0x3d33c000 | avd | 0x25 | 0x69010000 |
| usb | 0x27 | 0x61030000 | apr | 0x25 | 0x6d008000 |
| dcp | 0x65 | 0x3130c000 | ane | 0x25 | 0x6b800000 |
| disp0 | 0x65 | 0x31304000 | apcie0 | 0x37 | 0x601008000 |
| dispgrt | 0x65 | 0x31350000 | apcie1 | 0x37 | 0x602008000 |
| scaler | 0x25 | 0x63200000 | | | |

Notes:
- `dart-options` values observed: `0x25`, `0x27` (usb), `0x65` (dcp/disp*),
  `0x37` (apcie*). These bits are candidate config-combo inputs for §3.4; they
  are *identical across builds*, so they can only widen the 24A446 window, not
  create a 27.0.1↔27.2 behavioral difference.
- `gmmu-tlbi-verification-reg = 0x204017038` matches the value already
  recorded from the device (CLAUDE.md "Key established facts") — boot DT of
  the restore IPSW and running device agree [O].

## Files

- `lab/dt/27.0.1/`, `lab/dt/27.2/` — im4p, LZFSE payload, raw DT, JSON, text dumps
- `lab/im4p_extract.py` — ASN.1/IM4P container extractor (new)
- `lab/parse_devicetree.py` — fixed: `PROP_LENGTH_MASK` flag-bit handling
- `lab/dart_inventory.py` — per-dart-node property table (new)
- `lab/dt_debug.py` — debug helper used to find the length-flag parse issue

## Raw evidence locations

- `lab/dt/27.0.1/knobs.txt`, `lab/dt/27.2/knobs.txt` — full filtered dumps
- `lab/dt/<v>/dtree.dtree.json` — full parsed trees (all 338 nodes each)
