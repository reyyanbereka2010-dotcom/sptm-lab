<!--
[INPUT]: results/byteidx_corpus_scan_2026-11-27.jsonl (135 hits);
        lab/kc/byteidx_reach_build.py (new: caller index + roots + BFS),
        lab/kc/byteidx_reach_verify.py (new: independent re-check);
        sysent 0xfffffff007c252d0, mach_trap_table 0xfffffff007bf4018;
        recovered IOKit tables (openable_uc_audit_2026-11-25, selmap_blindspot,
        kctriage census 0x18 validated); symbols.json for names.
[OUTPUT]: per-hit reachability table, reachable call paths, the unknown/no-ref
          classes with their evidence; machine data in the .build.json.
[POS]: reachability leg of the 135-hit byteidx corpus scan; complements
       vmcomp_wkdm_offset_2026-11-27.md (kernel WKDM) and apfs_purgeable_* (apfs).
-->

# Byte-idx corpus scan — enclosing-function reachability (A=24A446, iOS 27.0.1) — 2026-11-27

Scope: for every one of the 135 hits in `results/byteidx_corpus_scan_2026-11-27.jsonl`
(unvalidated byte-load used as an array index, found by `lab/kc/byteidx_corpus_scan.py`),
decide whether the **enclosing function** is reachable from an app-reachable kernel entry
point: a BSD syscall handler (sysent), a Mach trap handler (mach_trap_table), or an IOKit
user-client external method (recovered dispatch tables). Boundaries are LC_FUNCTION_STARTS
(`lab/kc/funcstarts.py`), never bti scanning.

Tooling: `lab/kc/byteidx_reach_build.py` builds a whole-image caller index over every
executable section — BL (call) and B (tail-call), target = known function start — and runs
a forward BFS from every root (per root class). For hit functions not reached it walks the
upward caller closure and annotates every dead end (no callers) with data-reference
evidence: chained-fixup pointer words / raw pointers in non-exec sections and adrp+add
address-taken sites in code. `lab/kc/byteidx_reach_verify.py` re-derives every claim
independently: 7/7 call paths re-decoded hop-by-hop, 55/55 closures checked for
completeness and class-consistent evidence, 350 pointer refs + 23 adrp refs re-read —
**0 failures**.

**"Reachable"** below means: control can flow from the root to the function over direct
BL/B edges (tail calls included) — each hop hand-verified by decoding the call site.
**"Unknown (indirect-only)"** means: no direct caller chain exists, but the dead end is
pointer-referenced (dispatch table / vtable / PAC callback / adrp-computed address), so an
indirect inbound call cannot be excluded — this is *not* "not reachable".
**"Not reachable (static)"** is reserved for functions with no inbound reference of any
kind at all (see §5 for the six checks run).

## 1. Bottom line

| class | hits | note |
|---|---:|---|
| **reachable** | **7** | 5 via BSD syscall roots (4 of them also via Mach trap #11); 1 via a recovered IOKit table of a uid-501-openable class; 1 via a census IOKit table (openability unproven) |
| — via BSD syscall handler | 5 | #405 msync_nocancel (4 hits), #435 pid_hibernate (1 hit) |
| — via Mach trap handler | 4 | trap #11 mach_vm_purgable_control_trap (same 4 kernel hits) |
| — via IOKit external method | 2 | AppleEmbeddedNVMeTemperatureSensor sel 6 (openable class); apfs census table sel 12 (unproven openability) |
| **unknown — indirect-only** | **110** | no BL/B caller chain; closure node(s) pointer/adrp-referenced → indirect inbound call possible, cannot be excluded |
| **not reachable (static)** | **18** | enclosing closures have no caller, pointer, adrp, literal-32 or movz/movk reference to any node |
| total | 135 | |

All 7 reachable paths end in functions that were already on the triage board, not in new
leads: the kernel WKDM decompressor (`0xfffffff00a1f1000`, analyse by
`vmcomp_wkdm_offset_2026-11-27.md` — reachable but fed by kernel-produced compressed
pages), a hibernate-path kernel function (`0xfffffff00a1f12c0`), and an IONVMe
temperature-sensor selector with fixed-size dispatch. The remaining 128 hits cannot be
shown reachable: 110 sit behind indirect-only references and 18 sit in functions with no
static inbound reference at all.

## 2. The 135 hits, one row each

`fn` = enclosing function (LC_FUNCTION_STARTS). Class: R = reachable, U = unknown
(indirect-only), N = not reachable (static). Full paths for R rows are in §3; the U/N
groups are broken out in §4/§5.

| hit VA | fn VA | kext | cls | reachable-from / why not |
|---|---|---|---|---|
| `0xfffffff00817a090` | `0xfffffff00817a018` | AGXG14P | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00817a018 ref 0xfffffff007c9e050 (AGXG14P/__const), 0xfffffff007c9eeb8 (AGXG14P/__const) |
| `0xfffffff00817a130` | `0xfffffff00817a018` | AGXG14P | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00817a018 ref 0xfffffff007c9e050 (AGXG14P/__const), 0xfffffff007c9eeb8 (AGXG14P/__const) |
| `0xfffffff0088c6f00` | `0xfffffff0088c6e88` | AppleFSCompression.AppleFSCompressionTypeZlib | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0088ce65c ref 0xfffffff007daa5a8 (AppleFSCompressionTypeZlib/__const), 0xfffffff007daa5d8 (AppleFSCompressionTypeZlib/__const) |
| `0xfffffff0088c6f70` | `0xfffffff0088c6e88` | AppleFSCompression.AppleFSCompressionTypeZlib | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0088ce65c ref 0xfffffff007daa5a8 (AppleFSCompressionTypeZlib/__const), 0xfffffff007daa5d8 (AppleFSCompressionTypeZlib/__const) |
| `0xfffffff0088c72fc` | `0xfffffff0088c6e88` | AppleFSCompression.AppleFSCompressionTypeZlib | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0088ce65c ref 0xfffffff007daa5a8 (AppleFSCompressionTypeZlib/__const), 0xfffffff007daa5d8 (AppleFSCompressionTypeZlib/__const) |
| `0xfffffff0088c7328` | `0xfffffff0088c6e88` | AppleFSCompression.AppleFSCompressionTypeZlib | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0088ce65c ref 0xfffffff007daa5a8 (AppleFSCompressionTypeZlib/__const), 0xfffffff007daa5d8 (AppleFSCompressionTypeZlib/__const) |
| `0xfffffff00827f768` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827f770` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827f77c` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827f780` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827f78c` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827f790` | `0xfffffff00827f65c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827fd60` | `0xfffffff00827fa00` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff00827fee4` | `0xfffffff00827fa00` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00827fa00 ref 0xfffffff007cbea58 (AppleALSColorSensor/__const) |
| `0xfffffff008283c54` | `0xfffffff008283b2c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008283ed0 ref 0xfffffff007cc04d0 (AppleALSColorSensor/__const) |
| `0xfffffff008283c5c` | `0xfffffff008283b2c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008283ed0 ref 0xfffffff007cc04d0 (AppleALSColorSensor/__const) |
| `0xfffffff008283c6c` | `0xfffffff008283b2c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008283ed0 ref 0xfffffff007cc04d0 (AppleALSColorSensor/__const) |
| `0xfffffff008283c70` | `0xfffffff008283b2c` | driver.AppleALSColorSensor | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008283ed0 ref 0xfffffff007cc04d0 (AppleALSColorSensor/__const) |
| `0xfffffff0082f019c` | `0xfffffff0082efbdc` | driver.AppleARMPMU | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0082eef88 (dead ends: 2) ref 0xfffffff0082ee904 (adrp+add, AppleARMPMU/__text) |
| `0xfffffff0082f15e4` | `0xfffffff0082f114c` | driver.AppleARMPMU | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0082f114c ref 0xfffffff007cd3038 (AppleARMPMU/__const), 0xfffffff007cd36e8 (AppleARMPMU/__const) |
| `0xfffffff008325870` | `0xfffffff0083257b8` | driver.AppleARMPlatform | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0083257b8 ref 0xfffffff007ce27b0 (AppleARMPlatform/__const) |
| `0xfffffff0086725d4` | `0xfffffff0086724ac` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0086724ac ref 0xfffffff007d3b5e0 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008672718` | `0xfffffff0086724ac` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0086724ac ref 0xfffffff007d3b5e0 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008672784` | `0xfffffff0086724ac` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0086724ac ref 0xfffffff007d3b5e0 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676d90` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676da8` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676dcc` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676dd8` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676ef8` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676f00` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008676f18` | `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008676b74 ref 0xfffffff007d3bec0 (AppleBasebandPCIMAVPDP/__const), 0xfffffff007d3d408 (AppleBasebandPCIMAVPDP/__const) |
| `0xfffffff008788a38` | `0xfffffff00878895c` | driver.AppleDockChannel | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00878895c ref 0xfffffff0087881cc (adrp+add, AppleDockChannel/__text) |
| `0xfffffff008c66900` | `0xfffffff008c66794` | driver.AppleInterruptControllerV2 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008c66794 ref 0xfffffff007e2d170 (AppleInterruptControllerV2/__const) |
| `0xfffffff008c66a34` | `0xfffffff008c66974` | driver.AppleInterruptControllerV2 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008c66974 ref 0xfffffff007e2d178 (AppleInterruptControllerV2/__const) |
| `0xfffffff008dc94e0` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc94e4` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc94f4` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc94f8` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc9518` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc951c` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc9634` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc9638` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc9648` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc964c` | `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008dc935c |
| `0xfffffff008dc998c` | `0xfffffff008dc96d0` | driver.AppleM2ScalerCSCDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008d38984 ref 0xfffffff007e3b038 (AppleM2ScalerCSCDriver/__const), 0xfffffff007e44490 (AppleM2ScalerCSCDriver/__const) |
| `0xfffffff008dc9994` | `0xfffffff008dc96d0` | driver.AppleM2ScalerCSCDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008d38984 ref 0xfffffff007e3b038 (AppleM2ScalerCSCDriver/__const), 0xfffffff007e44490 (AppleM2ScalerCSCDriver/__const) |
| `0xfffffff008dc99b4` | `0xfffffff008dc96d0` | driver.AppleM2ScalerCSCDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008d38984 ref 0xfffffff007e3b038 (AppleM2ScalerCSCDriver/__const), 0xfffffff007e44490 (AppleM2ScalerCSCDriver/__const) |
| `0xfffffff008dc99c0` | `0xfffffff008dc96d0` | driver.AppleM2ScalerCSCDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008d38984 ref 0xfffffff007e3b038 (AppleM2ScalerCSCDriver/__const), 0xfffffff007e44490 (AppleM2ScalerCSCDriver/__const) |
| `0xfffffff008e352c4` | `0xfffffff008e35088` | driver.AppleMCA2-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008e35088 ref 0xfffffff007e6d640 (AppleMCA2-T8110/__const), 0xfffffff007e6e428 (AppleMCA2-T8110/__const) |
| `0xfffffff008e3530c` | `0xfffffff008e35088` | driver.AppleMCA2-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008e35088 ref 0xfffffff007e6d640 (AppleMCA2-T8110/__const), 0xfffffff007e6e428 (AppleMCA2-T8110/__const) |
| `0xfffffff008e35354` | `0xfffffff008e35088` | driver.AppleMCA2-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008e35088 ref 0xfffffff007e6d640 (AppleMCA2-T8110/__const), 0xfffffff007e6e428 (AppleMCA2-T8110/__const) |
| `0xfffffff008f10c50` | `0xfffffff008f10b3c` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f07b6c ref 0xfffffff007e86c20 (AppleMultitouchDriver/__const) |
| `0xfffffff008f10c7c` | `0xfffffff008f10b3c` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f07b6c ref 0xfffffff007e86c20 (AppleMultitouchDriver/__const) |
| `0xfffffff008f10cb8` | `0xfffffff008f10b3c` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f07b6c ref 0xfffffff007e86c20 (AppleMultitouchDriver/__const) |
| `0xfffffff008f11aac` | `0xfffffff008f118bc` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f103a4 ref 0xfffffff007e86c00 (AppleMultitouchDriver/__const) |
| `0xfffffff008f11ae8` | `0xfffffff008f118bc` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f103a4 ref 0xfffffff007e86c00 (AppleMultitouchDriver/__const) |
| `0xfffffff008f11b6c` | `0xfffffff008f118bc` | driver.AppleMultitouchDriver | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f103a4 ref 0xfffffff007e86c00 (AppleMultitouchDriver/__const) |
| `0xfffffff008f6e638` | `0xfffffff008f6da8c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f6da8c ref 0xfffffff007e983e0 (ApplePMGR/__const), 0xfffffff007e9d8d8 (ApplePMGR/__const) |
| `0xfffffff008f79390` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f79634` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f7a518` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f7a678` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f7a6ec` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f7aef0` | `0xfffffff008f75e1c` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f83790` | `0xfffffff008f825a4` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f75e1c ref 0xfffffff007e98aa8 (ApplePMGR/__const) |
| `0xfffffff008f8c628` | `0xfffffff008f8c518` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f8c0e8 ref 0xfffffff007e986c0 (ApplePMGR/__const) |
| `0xfffffff008f8c81c` | `0xfffffff008f8c518` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f8c0e8 ref 0xfffffff007e986c0 (ApplePMGR/__const) |
| `0xfffffff008f9ec9c` | `0xfffffff008f9ec58` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f732c4 (dead ends: 5) ref 0xfffffff007e983c0 (ApplePMGR/__const), 0xfffffff007e9d8b8 (ApplePMGR/__const) |
| `0xfffffff008f9f430` | `0xfffffff008f9f3d0` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f732c4 (dead ends: 2) ref 0xfffffff007e983c0 (ApplePMGR/__const), 0xfffffff007e9d8b8 (ApplePMGR/__const) |
| `0xfffffff008f9fb84` | `0xfffffff008f9fb24` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f732c4 (dead ends: 2) ref 0xfffffff007e983c0 (ApplePMGR/__const), 0xfffffff007e9d8b8 (ApplePMGR/__const) |
| `0xfffffff008fa3914` | `0xfffffff008fa38c4` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f8c0e8 (dead ends: 3) ref 0xfffffff007e986c0 (ApplePMGR/__const) |
| `0xfffffff008fa397c` | `0xfffffff008fa38c4` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008f8c0e8 (dead ends: 3) ref 0xfffffff007e986c0 (ApplePMGR/__const) |
| `0xfffffff008fa3a2c` | `0xfffffff008fa39e0` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa12b8 ref 0xfffffff008fa11ec (adrp+add, ApplePMGR/__text) |
| `0xfffffff008fa3a84` | `0xfffffff008fa39e0` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa12b8 ref 0xfffffff008fa11ec (adrp+add, ApplePMGR/__text) |
| `0xfffffff008fa77e4` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa77f8` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7804` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa78f0` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa78f8` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7a50` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7a58` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7c68` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7c70` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa7c80` | `0xfffffff008fa7688` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fa7640 (dead ends: 3) ref 0xfffffff007e987c0 (ApplePMGR/__const), 0xfffffff007e9dcb8 (ApplePMGR/__const) |
| `0xfffffff008fa9adc` | `0xfffffff008fa9a44` | driver.ApplePMGR | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff008fa9a44 |
| `0xfffffff008faad88` | `0xfffffff008faabb8` | driver.ApplePMGR | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008faabb8 ref 0xfffffff007e98ca0 (ApplePMGR/__const), 0xfffffff007e9e198 (ApplePMGR/__const) |
| `0xfffffff008fee1b0` | `0xfffffff008fedebc` | driver.ApplePPMCPMS | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008fedebc ref 0xfffffff007eab030 (ApplePPMCPMS/__const) |
| `0xfffffff008ff9420` | `0xfffffff008ff88ec` | driver.ApplePPMCPMS | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008ff88ec ref 0xfffffff008ff88a0 (adrp+add, ApplePPMCPMS/__text) |
| `0xfffffff009078c34` | `0xfffffff009078a7c` | driver.ApplePhoneBTM | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009078a7c ref 0xfffffff0090791b0 (adrp+add, ApplePhoneBTM/__text) |
| `0xfffffff009078cfc` | `0xfffffff009078a7c` | driver.ApplePhoneBTM | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009078a7c ref 0xfffffff0090791b0 (adrp+add, ApplePhoneBTM/__text) |
| `0xfffffff009078dac` | `0xfffffff009078a7c` | driver.ApplePhoneBTM | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009078a7c ref 0xfffffff0090791b0 (adrp+add, ApplePhoneBTM/__text) |
| `0xfffffff009078e60` | `0xfffffff009078a7c` | driver.ApplePhoneBTM | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009078a7c ref 0xfffffff0090791b0 (adrp+add, ApplePhoneBTM/__text) |
| `0xfffffff00922f12c` | `0xfffffff00922efb8` | driver.AppleSPMI | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00922efb8 ref 0xfffffff007eefc20 (AppleSPMI/__const) |
| `0xfffffff00922f134` | `0xfffffff00922efb8` | driver.AppleSPMI | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00922efb8 ref 0xfffffff007eefc20 (AppleSPMI/__const) |
| `0xfffffff00922f1fc` | `0xfffffff00922efb8` | driver.AppleSPMI | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00922efb8 ref 0xfffffff007eefc20 (AppleSPMI/__const) |
| `0xfffffff00922f208` | `0xfffffff00922efb8` | driver.AppleSPMI | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff00922efb8 ref 0xfffffff007eefc20 (AppleSPMI/__const) |
| `0xfffffff0092e3f94` | `0xfffffff0092e3f60` | driver.AppleSmartIO2 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0092e3f60 ref 0xfffffff0092e3a90 (adrp+add, AppleSmartIO2/__text) |
| `0xfffffff0092e3ffc` | `0xfffffff0092e3fcc` | driver.AppleSmartIO2 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0092e3fcc ref 0xfffffff0092e3ab4 (adrp+add, AppleSmartIO2/__text) |
| `0xfffffff00933becc` | `0xfffffff00933be70` | driver.AppleT8110CLPC | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009356510 ref 0xfffffff007f28ce8 (AppleT8110CLPC/__const), 0xfffffff007f2d368 (AppleT8110CLPC/__const) |
| `0xfffffff00933fb80` | `0xfffffff00933fa68` | driver.AppleT8110CLPC | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00933fbac |
| `0xfffffff00935a8b0` | `0xfffffff009356510` | driver.AppleT8110CLPC | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009356510 ref 0xfffffff007f28ce8 (AppleT8110CLPC/__const), 0xfffffff007f2d368 (AppleT8110CLPC/__const) |
| `0xfffffff00935a8b8` | `0xfffffff009356510` | driver.AppleT8110CLPC | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009356510 ref 0xfffffff007f28ce8 (AppleT8110CLPC/__const), 0xfffffff007f2d368 (AppleT8110CLPC/__const) |
| `0xfffffff0094303e8` | `0xfffffff00942fe28` | driver.AppleUSBAudio | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009403a68 ref 0xfffffff007f46550 (AppleUSBAudio/__const), 0xfffffff007f470a8 (AppleUSBAudio/__const) |
| `0xfffffff009430858` | `0xfffffff00942fe28` | driver.AppleUSBAudio | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009403a68 ref 0xfffffff007f46550 (AppleUSBAudio/__const), 0xfffffff007f470a8 (AppleUSBAudio/__const) |
| `0xfffffff0094c5578` | `0xfffffff0094c5560` | driver.AudioDMAController-T8110 | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff0094c5560 |
| `0xfffffff0094cd454` | `0xfffffff0094ccd30` | driver.AudioDMAController-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0094ccd30 ref 0xfffffff007f62cd8 (AudioDMAController-T8110/__const) |
| `0xfffffff0094cd4a0` | `0xfffffff0094ccd30` | driver.AudioDMAController-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0094ccd30 ref 0xfffffff007f62cd8 (AudioDMAController-T8110/__const) |
| `0xfffffff0094cd548` | `0xfffffff0094ccd30` | driver.AudioDMAController-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0094ccd30 ref 0xfffffff007f62cd8 (AudioDMAController-T8110/__const) |
| `0xfffffff0094d5f50` | `0xfffffff0094d5cb4` | driver.AudioDMAController-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0094d5cb4 ref 0xfffffff007f62a48 (AudioDMAController-T8110/__const) |
| `0xfffffff0094d8078` | `0xfffffff0094d7f2c` | driver.AudioDMAController-T8110 | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0094ccd30 ref 0xfffffff007f62cd8 (AudioDMAController-T8110/__const) |
| `0xfffffff0099e9d04` | `0xfffffff0099e9c8c` | driver.DiskImages.UDIFDiskImage | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0099e6098 (dead ends: 2) ref 0xfffffff008011368 (UDIFDiskImage/__const) |
| `0xfffffff0099e9d74` | `0xfffffff0099e9c8c` | driver.DiskImages.UDIFDiskImage | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0099e6098 (dead ends: 2) ref 0xfffffff008011368 (UDIFDiskImage/__const) |
| `0xfffffff0099ea100` | `0xfffffff0099e9c8c` | driver.DiskImages.UDIFDiskImage | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0099e6098 (dead ends: 2) ref 0xfffffff008011368 (UDIFDiskImage/__const) |
| `0xfffffff0099ea12c` | `0xfffffff0099e9c8c` | driver.DiskImages.UDIFDiskImage | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0099e6098 (dead ends: 2) ref 0xfffffff008011368 (UDIFDiskImage/__const) |
| `0xfffffff0098dc1b0` | `0xfffffff0098dbff8` | driver.IOAudioCodecs | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0098dd1b8 (dead ends: 2) ref 0xfffffff007fd9e40 (IOAudioCodecs/__const) |
| `0xfffffff009ff315c` | `0xfffffff009ff2c2c` | filesystems.apfs | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009ff2c2c ref 0xfffffff009ff114c (adrp+add, apfs/__text) |
| `0xfffffff009ff3164` | `0xfffffff009ff2c2c` | filesystems.apfs | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009ff2c2c ref 0xfffffff009ff114c (adrp+add, apfs/__text) |
| `0xfffffff00a0d23b0` | `0xfffffff00a0d237c` | filesystems.apfs | R | reachable — IOKit com.apple.filesystems.apfs sel 12 (table 0xfffffff0080f0108; census (openability unproven)); path §3 |
| `0xfffffff0097bd088` | `0xfffffff0097bd03c` | iokit.IOAVFamily | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0097bd100 (dead ends: 14) ref 0xfffffff007f922b0 (IOAVFamily/__const), 0xfffffff007f93bf0 (IOAVFamily/__const) |
| `0xfffffff009914a00` | `0xfffffff0099148e0` | iokit.IODisplayPortFamily | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff0099148e0 ref 0xfffffff0099147bc (adrp+add, IODisplayPortFamily/__text) |
| `0xfffffff009914e6c` | `0xfffffff009914e50` | iokit.IODisplayPortFamily | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009914e50 ref 0xfffffff009914688 (adrp+add, IODisplayPortFamily/__text) |
| `0xfffffff009ae5c54` | `0xfffffff009ae5ad0` | iokit.IONVMeFamily | R | reachable — IOKit AppleEmbeddedNVMeTemperatureSensor sel 6 (table 0xfffffff008041108; openable-21); path §3 |
| `0xfffffff009d4d638` | `0xfffffff009d4d5b0` | iokit.IOUSBHostFamily | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009d4d5b0 ref 0xfffffff00809ae20 (IOUSBHostFamily/__const), 0xfffffff00809f2f0 (IOUSBHostFamily/__const) |
| `0xfffffff00a1f1258` | `0xfffffff00a1f1000` | kernel | R | reachable — BSD #405 msync_nocancel; mach trap #11 mach_vm_purgable_control_trap; path §3 |
| `0xfffffff00a1f1260` | `0xfffffff00a1f1000` | kernel | R | reachable — BSD #405 msync_nocancel; mach trap #11 mach_vm_purgable_control_trap; path §3 |
| `0xfffffff00a1f1290` | `0xfffffff00a1f1000` | kernel | R | reachable — BSD #405 msync_nocancel; mach trap #11 mach_vm_purgable_control_trap; path §3 |
| `0xfffffff00a1f12a4` | `0xfffffff00a1f1000` | kernel | R | reachable — BSD #405 msync_nocancel; mach trap #11 mach_vm_purgable_control_trap; path §3 |
| `0xfffffff00a1f135c` | `0xfffffff00a1f12c0` | kernel | R | reachable — BSD #435 pid_hibernate; path §3 |
| `0xfffffff00a1f18d8` | `0xfffffff00a1f1680` | kernel | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00a1f1680 |
| `0xfffffff00a1f18e0` | `0xfffffff00a1f1680` | kernel | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00a1f1680 |
| `0xfffffff00a1f1910` | `0xfffffff00a1f1680` | kernel | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00a1f1680 |
| `0xfffffff00a1f1924` | `0xfffffff00a1f1680` | kernel | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00a1f1680 |
| `0xfffffff00a1f19dc` | `0xfffffff00a1f1940` | kernel | N | not reachable (static): no caller; no reference of any kind (ptr/adrp/low32/movk) on any closure node — fn 0xfffffff00a1f1940 |
| `0xfffffff008e38744` | `0xfffffff008e37f84` | kext.AppleMatch | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff008e37f84 ref 0xfffffff0080ebc60 (sandbox/__auth_got) |
| `0xfffffff009f12834` | `0xfffffff009f12818` | plugin.IOgPTPPlugin | U | unknown (indirect-only): no BL/B caller; closure node 0xfffffff009ec2bb0 (dead ends: 12) ref 0xfffffff009ec1fb0 (adrp+add, IOgPTPPlugin/__text) |

## 3. Reachable paths (7 hits → 5 distinct paths; depth = BL hops from the root)

### IOKit AppleEmbeddedNVMeTemperatureSensor sel 6 (table 0xfffffff008041108; openable-21)

reaches `0xfffffff009ae5ad0` (depth 1), delivering hits: 0xfffffff009ae5c54

```
  0xfffffff009afc6e0
    bl@0xfffffff009afc818
    0xfffffff009ae5ad0
```

### IOKit com.apple.filesystems.apfs sel 12 (table 0xfffffff0080f0108; census (openability unproven))

reaches `0xfffffff00a0d237c` (depth 3), delivering hits: 0xfffffff00a0d23b0

```
  0xfffffff00a01e6b0
    bl@0xfffffff00a01eaa8
    0xfffffff00a10cd60
    bl@0xfffffff00a10d708
    0xfffffff00a0d1454
    bl@0xfffffff00a0d195c
    0xfffffff00a0d237c
```

### BSD #405 msync_nocancel

reaches `0xfffffff00a1f1000` (depth 6), delivering hits: 0xfffffff00a1f1258, 0xfffffff00a1f1260, 0xfffffff00a1f1290, 0xfffffff00a1f12a4

```
  0xfffffff00a741718  <msync_nocancel>
    bl@0xfffffff00a7417f0
    0xfffffff00a31773c
    bl@0xfffffff00a31784c
    0xfffffff00a32ba94
    bl@0xfffffff00a32c170
    0xfffffff00a2e96e0
    bl@0xfffffff00a2e97cc
    0xfffffff00a2e6d1c
    bl@0xfffffff00a2e6dbc
    0xfffffff00a2e61dc
    bl@0xfffffff00a2e6604
    0xfffffff00a1f1000
```

### mach trap #11 mach_vm_purgable_control_trap

reaches `0xfffffff00a1f1000` (depth 7), delivering hits: 0xfffffff00a1f1258, 0xfffffff00a1f1260, 0xfffffff00a1f1290, 0xfffffff00a1f12a4

```
  0xfffffff00a223948  <mach_vm_purgable_control_trap>
    bl@0xfffffff00a2239e0
    0xfffffff00a31a0b4
    bl@0xfffffff00a31a104
    0xfffffff00a343e4c
    bl@0xfffffff00a343ef8
    0xfffffff00a330c58
    bl@0xfffffff00a330d90
    0xfffffff00a2e9924
    bl@0xfffffff00a2e9a04
    0xfffffff00a2e6d1c
    bl@0xfffffff00a2e6dbc
    0xfffffff00a2e61dc
    bl@0xfffffff00a2e6604
    0xfffffff00a1f1000
```

### BSD #435 pid_hibernate

reaches `0xfffffff00a1f12c0` (depth 9), delivering hits: 0xfffffff00a1f135c

```
  0xfffffff00a74fe54  <pid_hibernate>
    bl@0xfffffff00a74feec
    0xfffffff00a778330
    bl@0xfffffff00a7783d8
    0xfffffff00a777220
    bl@0xfffffff00a777494
    0xfffffff00a289ca0
    bl@0xfffffff00a289e34
    0xfffffff00a31bdac
    bl@0xfffffff00a31c224
    0xfffffff00a3330dc
    bl@0xfffffff00a3336a8
    0xfffffff00a33a01c
    bl@0xfffffff00a33a138
    0xfffffff00a2e91dc
    bl@0xfffffff00a2e927c
    0xfffffff00a2e6ddc
    bl@0xfffffff00a2e6ef4
    0xfffffff00a1f12c0
```

Notes. The kernel paths are rooted in the sysent handlers `msync_nocancel` (#405,
narg=12) and `pid_hibernate` (#435, narg=4); every hop was re-decoded from the call-site
instruction. The IONVMe handler `0xfffffff009afc6e0` is selector 6 of the
`AppleEmbeddedNVMeTemperatureSensor` table at `0xfffffff008041108` (openable class,
uid-501-proven). The apfs handler `0xfffffff00a01e6b0` is selector 12 of the census table
`0xfffffff0080f0108`; apfs is not one of the 21 uid-501-openable services, so that root is
secondary evidence (see §7).

## 4. Unknown — indirect-only (110 hits, 49 closures)

For each closure: the hit function cannot be reached by any BL/B chain from any root; its
upward chain dead-ends at the function(s) listed, which are address-taken (pointer table,
PAC callback, or adrp+add computed) — an indirect inbound edge is possible but invisible
to a direct-branch graph. This is the "unknown: indirect call at <VA>" bucket.

| closure fn | kext | hits | dead end(s) | first reference(s) |
|---|---|---:|---|---|
| `0xfffffff00817a018` | AGXG14P | 2 | `0xfffffff00817a018` | 0xfffffff007c9e050 (ptr @node 0xfffffff00817a018) |
| `0xfffffff00827f65c` | driver.AppleALSColorSensor | 6 | `0xfffffff00827fa00` | 0xfffffff007cbea58 (ptr @node 0xfffffff00827fa00) |
| `0xfffffff00827fa00` | driver.AppleALSColorSensor | 2 | `0xfffffff00827fa00` | 0xfffffff007cbea58 (ptr @node 0xfffffff00827fa00) |
| `0xfffffff008283b2c` | driver.AppleALSColorSensor | 4 | `0xfffffff008283ed0` | 0xfffffff007cc04d0 (ptr @node 0xfffffff008283ed0) |
| `0xfffffff0082efbdc` | driver.AppleARMPMU | 1 | `0xfffffff0082eef88`, `0xfffffff0082efad4` | 0xfffffff0082ee904 (adrp+add @node 0xfffffff0082eef88); 0xfffffff0082ef0e0 (adrp+add @node 0xfffffff0082efad4) |
| `0xfffffff0082f114c` | driver.AppleARMPMU | 1 | `0xfffffff0082f114c` | 0xfffffff007cd3038 (ptr @node 0xfffffff0082f114c) |
| `0xfffffff0083257b8` | driver.AppleARMPlatform | 1 | `0xfffffff0083257b8` | 0xfffffff007ce27b0 (ptr @node 0xfffffff0083257b8) |
| `0xfffffff0086724ac` | driver.AppleBasebandPCIMAVPDP | 3 | `0xfffffff0086724ac` | 0xfffffff007d3b5e0 (ptr @node 0xfffffff0086724ac) |
| `0xfffffff008676b74` | driver.AppleBasebandPCIMAVPDP | 7 | `0xfffffff008676b74` | 0xfffffff007d3bec0 (ptr @node 0xfffffff008676b74) |
| `0xfffffff00878895c` | driver.AppleDockChannel | 1 | `0xfffffff00878895c` | 0xfffffff0087881cc (adrp+add @node 0xfffffff00878895c) |
| `0xfffffff0088c6e88` | AppleFSCompression.AppleFSCompressionTypeZlib | 4 | `0xfffffff0088ce65c` | 0xfffffff007daa5a8 (ptr @node 0xfffffff0088ce65c) |
| `0xfffffff008c66794` | driver.AppleInterruptControllerV2 | 1 | `0xfffffff008c66794` | 0xfffffff007e2d170 (ptr @node 0xfffffff008c66794) |
| `0xfffffff008c66974` | driver.AppleInterruptControllerV2 | 1 | `0xfffffff008c66974` | 0xfffffff007e2d178 (ptr @node 0xfffffff008c66974) |
| `0xfffffff008dc96d0` | driver.AppleM2ScalerCSCDriver | 4 | `0xfffffff008d38984` | 0xfffffff007e3b038 (ptr @node 0xfffffff008d38984) |
| `0xfffffff008e35088` | driver.AppleMCA2-T8110 | 3 | `0xfffffff008e35088` | 0xfffffff007e6d640 (ptr @node 0xfffffff008e35088) |
| `0xfffffff008e37f84` | kext.AppleMatch | 1 | `0xfffffff008e37f84` | 0xfffffff0080ebc60 (ptr @node 0xfffffff008e37f84) |
| `0xfffffff008f10b3c` | driver.AppleMultitouchDriver | 3 | `0xfffffff008f07b6c` | 0xfffffff007e86c20 (ptr @node 0xfffffff008f07b6c) |
| `0xfffffff008f118bc` | driver.AppleMultitouchDriver | 3 | `0xfffffff008f103a4` | 0xfffffff007e86c00 (ptr @node 0xfffffff008f103a4) |
| `0xfffffff008f6da8c` | driver.ApplePMGR | 1 | `0xfffffff008f6da8c` | 0xfffffff007e983e0 (ptr @node 0xfffffff008f6da8c) |
| `0xfffffff008f75e1c` | driver.ApplePMGR | 6 | `0xfffffff008f75e1c` | 0xfffffff007e98aa8 (ptr @node 0xfffffff008f75e1c) |
| `0xfffffff008f825a4` | driver.ApplePMGR | 1 | `0xfffffff008f75e1c` | 0xfffffff007e98aa8 (ptr @node 0xfffffff008f75e1c) |
| `0xfffffff008f8c518` | driver.ApplePMGR | 2 | `0xfffffff008f8c0e8` | 0xfffffff007e986c0 (ptr @node 0xfffffff008f8c0e8) |
| `0xfffffff008f9ec58` | driver.ApplePMGR | 1 | `0xfffffff008f732c4`, `0xfffffff008f88588`, `0xfffffff008f8c0e8` … | 0xfffffff007e983c0 (ptr @node 0xfffffff008f732c4); 0xfffffff007e986b8 (ptr @node 0xfffffff008f88588); 0xfffffff007e986c0 (ptr @node 0xfffffff008f8c0e8) … |
| `0xfffffff008f9f3d0` | driver.ApplePMGR | 1 | `0xfffffff008f732c4`, `0xfffffff008f9f21c` | 0xfffffff007e983c0 (ptr @node 0xfffffff008f732c4); 0xfffffff007e98a30 (ptr @node 0xfffffff008f9f21c) |
| `0xfffffff008f9fb24` | driver.ApplePMGR | 1 | `0xfffffff008f732c4`, `0xfffffff008f9f21c` | 0xfffffff007e983c0 (ptr @node 0xfffffff008f732c4); 0xfffffff007e98a30 (ptr @node 0xfffffff008f9f21c) |
| `0xfffffff008fa38c4` | driver.ApplePMGR | 2 | `0xfffffff008f8c0e8`, `0xfffffff008fa12b8`, `0xfffffff008fa3680` | 0xfffffff007e986c0 (ptr @node 0xfffffff008f8c0e8); 0xfffffff008fa11ec (adrp+add @node 0xfffffff008fa12b8); 0xfffffff008fa3658 (adrp+add @node 0xfffffff008fa3680) |
| `0xfffffff008fa39e0` | driver.ApplePMGR | 2 | `0xfffffff008fa12b8` | 0xfffffff008fa11ec (adrp+add @node 0xfffffff008fa12b8) |
| `0xfffffff008fa7688` | driver.ApplePMGR | 10 | `0xfffffff008fa7640`, `0xfffffff008fa8438`, `0xfffffff008fa855c` | 0xfffffff007e987c0 (ptr @node 0xfffffff008fa7640); 0xfffffff007e986a0 (ptr @node 0xfffffff008fa8438); 0xfffffff007e986a8 (ptr @node 0xfffffff008fa855c) |
| `0xfffffff008faabb8` | driver.ApplePMGR | 1 | `0xfffffff008faabb8` | 0xfffffff007e98ca0 (ptr @node 0xfffffff008faabb8) |
| `0xfffffff008fedebc` | driver.ApplePPMCPMS | 1 | `0xfffffff008fedebc` | 0xfffffff007eab030 (ptr @node 0xfffffff008fedebc) |
| `0xfffffff008ff88ec` | driver.ApplePPMCPMS | 1 | `0xfffffff008ff88ec` | 0xfffffff008ff88a0 (adrp+add @node 0xfffffff008ff88ec) |
| `0xfffffff009078a7c` | driver.ApplePhoneBTM | 4 | `0xfffffff009078a7c` | 0xfffffff0090791b0 (adrp+add @node 0xfffffff009078a7c) |
| `0xfffffff00922efb8` | driver.AppleSPMI | 4 | `0xfffffff00922efb8` | 0xfffffff007eefc20 (ptr @node 0xfffffff00922efb8) |
| `0xfffffff0092e3f60` | driver.AppleSmartIO2 | 1 | `0xfffffff0092e3f60` | 0xfffffff0092e3a90 (adrp+add @node 0xfffffff0092e3f60) |
| `0xfffffff0092e3fcc` | driver.AppleSmartIO2 | 1 | `0xfffffff0092e3fcc` | 0xfffffff0092e3ab4 (adrp+add @node 0xfffffff0092e3fcc) |
| `0xfffffff00933be70` | driver.AppleT8110CLPC | 1 | `0xfffffff009356510` | 0xfffffff007f28ce8 (ptr @node 0xfffffff009356510) |
| `0xfffffff009356510` | driver.AppleT8110CLPC | 2 | `0xfffffff009356510` | 0xfffffff007f28ce8 (ptr @node 0xfffffff009356510) |
| `0xfffffff00942fe28` | driver.AppleUSBAudio | 2 | `0xfffffff009403a68` | 0xfffffff007f46550 (ptr @node 0xfffffff009403a68) |
| `0xfffffff0094ccd30` | driver.AudioDMAController-T8110 | 3 | `0xfffffff0094ccd30` | 0xfffffff007f62cd8 (ptr @node 0xfffffff0094ccd30) |
| `0xfffffff0094d5cb4` | driver.AudioDMAController-T8110 | 1 | `0xfffffff0094d5cb4` | 0xfffffff007f62a48 (ptr @node 0xfffffff0094d5cb4) |
| `0xfffffff0094d7f2c` | driver.AudioDMAController-T8110 | 1 | `0xfffffff0094ccd30` | 0xfffffff007f62cd8 (ptr @node 0xfffffff0094ccd30) |
| `0xfffffff0097bd03c` | iokit.IOAVFamily | 1 | `0xfffffff0097bd100`, `0xfffffff0097bd10c`, `0xfffffff0097bd11c` … | 0xfffffff007f922b0 (ptr @node 0xfffffff0097bd100); 0xfffffff007f924c8 (ptr @node 0xfffffff0097bd10c); 0xfffffff007f922b8 (ptr @node 0xfffffff0097bd11c) … |
| `0xfffffff0098dbff8` | driver.IOAudioCodecs | 1 | `0xfffffff0098dd1b8`, `0xfffffff0098dd3dc` | 0xfffffff007fd9e40 (ptr @node 0xfffffff0098dd1b8); 0xfffffff007fd9dc0 (ptr @node 0xfffffff0098dd3dc) |
| `0xfffffff0099148e0` | iokit.IODisplayPortFamily | 1 | `0xfffffff0099148e0` | 0xfffffff0099147bc (adrp+add @node 0xfffffff0099148e0) |
| `0xfffffff009914e50` | iokit.IODisplayPortFamily | 1 | `0xfffffff009914e50` | 0xfffffff009914688 (adrp+add @node 0xfffffff009914e50) |
| `0xfffffff0099e9c8c` | driver.DiskImages.UDIFDiskImage | 4 | `0xfffffff0099e6098`, `0xfffffff0099e66d0` | 0xfffffff008011368 (ptr @node 0xfffffff0099e6098); 0xfffffff008011370 (ptr @node 0xfffffff0099e66d0) |
| `0xfffffff009d4d5b0` | iokit.IOUSBHostFamily | 1 | `0xfffffff009d4d5b0` | 0xfffffff00809ae20 (ptr @node 0xfffffff009d4d5b0) |
| `0xfffffff009f12818` | plugin.IOgPTPPlugin | 1 | `0xfffffff009ec673c`, `0xfffffff009ece89c`, `0xfffffff009edf8cc` … | 0xfffffff009ec1fb0 (adrp+add @node 0xfffffff009ec2bb0); 0xfffffff0080c6868 (ptr @node 0xfffffff009ec673c); 0xfffffff0080c6930 (ptr @node 0xfffffff009ece89c) … |
| `0xfffffff009ff2c2c` | filesystems.apfs | 2 | `0xfffffff009ff2c2c` | 0xfffffff009ff114c (adrp+add @node 0xfffffff009ff2c2c) |

Shape of the evidence (spot examples):

* The apfs validation-site function `0xfffffff009ff2c2c` (the known purgeable-OOB
  consumer, hits `0x9ff315c`/`0x9ff3164`) has no BL/B caller: it is computed and
  PAC-signed at `0x9ff114c` (adrp x16,#0x9ff2000; add x16,x16,#0xc2c; pacia x16,x17)
  and invoked with `blraa` by the purgeable-record iterator — an indirect PAC callback,
  gated upstream by the APFS ioctl per `apfs_purgeable_reachability_2026-11-25.md`.
* PMGR `0x8f6da8c` and Multitouch `0x8f07b6c` (and siblings) are referenced from 8-byte
  chained-pointer arrays in their kext `__const` (e.g. `0x7e983e0`, `0x7e86c20`) mixed
  with `com.apple.kernel` targets — driver ops/callback tables; an indirect caller is
  possible, so these stay unknown.
* Of the 110 unknown hits, 78 have their first referenced node referenced from
  8-byte chained-pointer tables in that node's own kext `__const` (e.g.
  AppleFSCompression, DiskImages), 16 from adrp+add-computed addresses, 16 from
  tables in sibling kexts or a pointer+adrp mix. For
  AppleFSCompression and DiskImages this matches the prior triage (compiler switch
  dispatch: ldr from table + `braa` with PAC diversifier), i.e. table-relative, not
  user-indexed, control flow.

## 5. Not reachable (static) — 18 hits, 6 functions

These hit functions live in closures with **no inbound reference of any kind**
(checked on every closure node, dead ends included):

| fn | kext | hits | what it is / why there is no edge |
|---|---|---:|---|
| `0xfffffff008dc935c` | driver.AppleM2ScalerCSCDriver | 10 | M2Scaler permutation-builder (taint scan says locally built); no static reference at all |
| `0xfffffff008fa9a44` | driver.ApplePMGR | 1 | PMGR helper (hardware kext, not app-openable) |
| `0xfffffff00933fa68` | driver.AppleT8110CLPC | 1 | CLPC helper; its caller-chain dead-ends one level up at 0xfffffff00933fbac — no static reference to either |
| `0xfffffff0094c5560` | driver.AudioDMAController-T8110 | 1 | AudioDMA helper (hardware kext) |
| `0xfffffff00a1f1680` | kernel | 4 | kernel fn next to the WKDM decompressor — no caller/ref |
| `0xfffffff00a1f1940` | kernel | 1 | kernel fn next to the WKDM decompressor — no caller/ref |

Negative checks executed for each of these functions (all re-verified):

1. BL/B scan of every executable section (per-section PC mapping) — 0 callers.
2. Whole-file BL/B scan with the constant-delta mapping (find_callers_bl style) — 0 callers.
3. 8-byte chained-fixup low32 / raw-pointer scan of every non-exec section — 0 refs.
4. adrp+add address-taken scan of all code — 0 refs.
5. Any 4-byte-aligned u32 == (VA − 0xfffffff007004000) anywhere in the image — 0 hits
   (catches 32-bit pointer tables and literal pools).
6. movz/movk construction tracker over all 7.3M executable instructions — 0 constructions.

The honest statement: **no static control-transfer or data reference to any
function in these closures exists in the image**. Runtime registration via a
mechanism that leaves no static trace
(e.g. an address synthesized by arithmetic the scan cannot follow, or patched in by the
loader) can never be excluded from statics alone, but there is no evidence for one.

## 6. Known-noise cross-check (per the standing triage notes)

* **kernel 0xa1f106c / WKDM** — reached (see §3): BSD #405 `msync_nocancel` and Mach #11
  `mach_vm_purgable_control_trap` both reach `0xfffffff00a1f1000`, the WKDM page
  decompressor; input invariant is the compressor's, per `vmcomp_wkdm_offset_2026-11-27.md`.
  Its neighbours `0xa1f1680`/`0xa1f1940` (5 hits) are the two functions with no static
  reference at all.
* **AppleM2ScalerCSCDriver** — 14 hits: 10 in `0x8dc935c` (no static inbound reference)
  and 4 in `0x8dc96d0` (indirect-only, refs in M2Scaler `__const`). This is consistent
  with the taint pass verdict (locally-built permutation table, index not derived from
  arguments) — reachability adds no new concern.
* **AppleFSCompression / DiskImages** — indirect-only (U): consistent with the prior
  compiler-switch-dispatch triage; their references are table entries, not a call path
  from any root.
* **Hardware kexts** (PMGR, SPMI, CLPC, InterruptControllerV2, BasebandPCIMAVPDP, MCA2,
  PhoneBTM, PPMCPMS, ALSColorSensor, DockChannel, ARMPMU, ARMPlatform, AppleMatch,
  AudioDMAController) — every hit U or N; none reached from any syscall/mach/trap/IOKit
  root; no uid-501-openable class is known for them.
* **apfs purgeable consumer** — unknown (indirect PAC callback; §4 exemplar).

## 7. IOKit root set — provenance and caveats (secondary surface)

Roots were seeded from three recovered sources, all tagged in the machine JSON:

* the curated openable-class tables of `openable_uc_audit_2026-11-25.md` (200 roots;
  classes from the uid-501-proven 21),
* every entry of `results/selmap_blindspot_2026-11-25/inventory.json` (142 roots; M2Scaler,
  IOSurface, Multitouch, DiskImages, SMC, IOGPUFamily, FairPlayIOKit, …),
* the validated stride-corrected census `kctriage_all_24A446_0x18_validated.json`
  (734 roots, restricted to kexts of the 135 hits + the openable-class kexts).

Caveats, stated plainly: (a) **no table was recovered for AppleKeyStore, AppleCLCD2,
AppleICA60, AppleM68Buttons, AppleMesaShim, AppleProxHIDEventDriver** (prior passes
found none); hits in their kexts would default to unknown — none of the 135 hits is in
those kexts. (b) 35 census "tables" inside `com.apple.kernel` were **excluded on purpose**:
inspection showed init-entry-set and ioctl-dispatch-like arrays that are not user-client
dispatches (one sits 8 bytes from `mach_trap_table`); including them would have fabricated
roots for kernel functions. (c) Only one hit (`0xa0d23b0`, apfs) actually depends on a
non-openable census root; it is reported as reachable-with-caveat, not as an app path.

## 8. Limits

* The graph is a **direct-branch** graph: BL/B to known function starts. Indirect calls,
  PAC-signed pointers, vtable dispatch and runtime-registered callbacks are invisible by
  construction — by policy any function whose closure dead-ends at a referenced function
  is labelled unknown, never unreachable.
* Tail `b` edges are included (over-approximates reachability slightly, never a false
  negative for "can be called").
* Closure walk caps: depth 10 / 4000 nodes — none of the 55 closures hit a cap
  (`capped` is empty for all).
* Scan domain: the 257 executable sections (all named `__text`). Targets must be
  LC_FUNCTION_STARTS entries (177,282).
* Caller index size: 328,713 edges; roots: 441 unique BSD handlers / 63 Mach / 727 IOKit.

## 9. Artifacts

* this report; machine data `results/byteidx_reachability_2026-11-27.build.json`
  (per-hit records incl. closure nodes, refs, paths, roots)
* `lab/kc/byteidx_reach_build.py` (new), `lab/kc/byteidx_reach_verify.py` (new; 0 failures)

## 10. Verdict

Of the 135 byte-index hits, **7 are reachable from app-drivable kernel entry points** —
all 7 land in already-triaged code (WKDM decompressor via `msync_nocancel`/purgable-control,
a hibernate-path kernel function via `pid_hibernate`, one IONVMe openable-class external
method, one apfs chain from an unproven-openability census table) and none is a new lead.
**110 hits are unknown, not unreachable**: their functions have no direct caller chain from
any root, but every one of them is pointer-referenced (dispatch/vtable/PAC-callback/table)
at a concrete site, so an indirect inbound edge is possible and statics cannot close it.
**18 hits sit in 6 functions with no inbound reference of any kind** (six independent scans:
BL/B, chained-fixup pointers, adrp+add, any-aligned 32-bit literals, movz/movk) — not
reachable in the static graph, which is the strongest negative statics can give. No hit in
this corpus sits on an app-reachable path that is not already accounted for.

