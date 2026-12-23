import os
import struct

import sptm_payload as sp

HERE = os.path.dirname(os.path.abspath(__file__))
ASM_DIR = os.path.join(HERE, 'lab')

# 1. 24A446 target pins re-verified against the on-disk disassembly dumps (when present)
if os.path.isfile(os.path.join(ASM_DIR, 'old_uat_init.asm')):
    pins = sp.verify_24a_targets(ASM_DIR)
    assert len(pins) == 10, pins
    assert sp.TARGET_BUILD == '24A446'
    assert sp.UAT_KNOB_OFFSET == 0x80
    print(f'24A446 target pins ({len(pins)}): OK')

    # retype entry, knob load, knob gate and merge point are pinned in order
    assert pins[0][0] == 0x0270e8d9c and pins[0][1] == 0xD503237F      # sptm_retype
    assert pins[1][0] == 0x0270e8f9c and pins[1][1] == 0x3942012A      # ldrb w10,[x9,#0x80]
    assert pins[2][0] == 0x0270e8fa0 and pins[2][1] == 0x3600024A      # tbz w10,#0 -> skip
    assert pins[4][0] == 0x0270e8fe8 and pins[4][1] == 0x7940C388      # merge point
    print('pin addresses/words: OK')

    # a tampered instruction word must be rejected
    bad = [(a, (w + 1) & 0xFFFFFFFF, f, d) for (a, w, f, d) in sp._PINS[:1]] + sp._PINS[1:]
    try:
        sp.verify_24a_targets(ASM_DIR, pins=bad)
        raise SystemExit('expected PinError for tampered word')
    except sp.PinError:
        pass
    # an address that is not in the dump must be rejected
    try:
        sp.verify_24a_targets(
            ASM_DIR,
            pins=[(0xdeadbeef, 0xD503237F, 'old_sptm_retype.asm', 'x')] + sp._PINS)
        raise SystemExit('expected PinError for missing address')
    except sp.PinError:
        pass
    print('pin tamper rejection: OK')
else:
    print('[skip] lab/old_uat_init.asm not present — skipping disassembly pin check')

# 2a. stage B verify stub (legacy 4-instruction form) — unchanged
v = sp.build_verify_stub()
assert len(v) == 16
wv = struct.unpack('<4I', v)
magic = sp.PAYLOAD_MAGIC
assert magic == 0x53504259
# movz w0, #0x4259 | movk w0, #0x5350, lsl #16 | str w0,[x0] | ret
assert wv[0] == 0x52800000 | ((magic & 0xFFFF) << 5), hex(wv[0])
assert wv[1] == 0x72800000 | (1 << 21) | ((magic >> 16) << 5), hex(wv[1])
assert wv[2] == 0xB9000000, hex(wv[2])
assert wv[3] == 0xD65F03C0, hex(wv[3])
print(f'stage B verify stub (legacy): {v.hex()} OK')

# 2b. stage B ucred payload (8-instruction form) — new default build_stage_b_payload()
b = sp.build_stage_b_payload()
assert b == sp.build_stage_b_ucred_payload(), "build_stage_b_payload() must equal build_stage_b_ucred_payload()"
assert len(b) == 32, f"expected 32 bytes, got {len(b)}"
wu = struct.unpack('<8I', b)
# movz w1, #0x4259
assert wu[0] == 0x52800000 | ((magic & 0xFFFF) << 5) | 1, hex(wu[0])
# movk w1, #0x5350, lsl#16
assert wu[1] == 0x72800000 | (1 << 21) | ((magic >> 16) << 5) | 1, hex(wu[1])
# str w1, [x0, #0]   — stores magic (w1) to scratch[0], x0 preserved
assert wu[2] == 0xB9000001, hex(wu[2])
# mrs x1, tpidr_el1  — 0xD538D080 | Rt=1
assert wu[3] == 0xD538D081, hex(wu[3])
# ldr x1, [x1, #0x410]  — thread→thread_ro; pimm=0x82
assert wu[4] == 0xF9400000 | (0x82 << 10) | (1 << 5) | 1, hex(wu[4])
# ldr x1, [x1, #0x8]   — thread_ro→tro_cred; pimm=1
assert wu[5] == 0xF9400000 | (1 << 10) | (1 << 5) | 1, hex(wu[5])
# str x1, [x0, #8]     — ucred→scratch[8]; pimm=1
assert wu[6] == 0xF9000000 | (1 << 10) | (0 << 5) | 1, hex(wu[6])
# ret
assert wu[7] == 0xD65F03C0, hex(wu[7])
print(f'stage B ucred payload: {b.hex()} OK')

# 3. stage D NOP sled: 4 words of arm64 NOP by default
n = sp.build_nop_patch()
assert n == struct.pack('<4I', *([0xD503201F] * 4))
assert sp.build_nop_patch(insns=2) == struct.pack('<2I', 0xD503201F, 0xD503201F)
print(f'stage D nop sled: {n.hex()} OK')

# 4. stage E patches
cs = sp.build_cs_return_success_patch()
assert cs == struct.pack('<2I', 0x52800000, 0xD65F03C0)   # movz w0,#0 ; ret
from sptm_tweak import LOADER_PATH
env = sp.build_launchd_env_patch(LOADER_PATH)
assert len(env) % 8 == 0
assert env.rstrip(b'\x00') == ('DYLD_INSERT_LIBRARIES=' + LOADER_PATH).encode()
assert env[:len('DYLD_INSERT_LIBRARIES=')] == b'DYLD_INSERT_LIBRARIES='
print(f'stage E patches: cs={cs.hex()} env={len(env)} bytes OK')

# 5. JPEG entitlement bypass pins — verified against lab/kc/kernel-24A446.decompressed
KC_PATH = os.path.join(HERE, 'lab', 'kc', 'kernel-24A446.decompressed')
if os.path.isfile(KC_PATH):
    jpeg_pins = sp.verify_jpeg_ent_patches(KC_PATH)
    assert len(jpeg_pins) == 4, jpeg_pins
    # Check (va, patch_word, description) structure
    addrs  = [va for va, _, _ in jpeg_pins]
    patches = [pw for _, pw, _ in jpeg_pins]
    assert addrs == [
        0xfffffff008c7b104,
        0xfffffff008c7b114,
        0xfffffff008c7b148,
        0xfffffff008c7b158,
    ], addrs
    # Patch words: NOP, mov w8,#1, NOP, mov w8,#1
    assert patches == [sp.NOP, sp._MOV_W8_1, sp.NOP, sp._MOV_W8_1], patches
    assert sp._MOV_W8_1 == 0x52800028, hex(sp._MOV_W8_1)  # movz w8, #1
    assert sp.NOP       == 0xD503201F

    # build_jpeg_ent_patches returns (addr, patch_word) pairs
    kw_pairs = sp.build_jpeg_ent_patches(KC_PATH)
    assert len(kw_pairs) == 4
    for i, (va, pw) in enumerate(kw_pairs):
        assert va == addrs[i]
        assert pw == patches[i]
    print(f'JPEG ent pins ({len(jpeg_pins)}): OK')

    # Tamper: flip one original word — verifier must reject
    orig_va, orig_word, orig_patch, orig_desc = sp._JPEG_ENT_PINS[0]
    # Temporarily corrupt one entry
    sp._JPEG_ENT_PINS[0] = (orig_va, orig_word ^ 1, orig_patch, orig_desc)
    try:
        sp.verify_jpeg_ent_patches(KC_PATH)
        raise SystemExit('expected PinError for tampered JPEG pin')
    except sp.PinError:
        pass
    sp._JPEG_ENT_PINS[0] = (orig_va, orig_word, orig_patch, orig_desc)  # restore

    # Tamper: wrong VA (out-of-file offset) — verifier must reject
    sp._JPEG_ENT_PINS[0] = (0xfffffff00000000, orig_word, orig_patch, 'bad')
    try:
        sp.verify_jpeg_ent_patches(KC_PATH)
        raise SystemExit('expected PinError for out-of-range JPEG pin VA')
    except sp.PinError:
        pass
    sp._JPEG_ENT_PINS[0] = (orig_va, orig_word, orig_patch, orig_desc)  # restore

    print('JPEG ent tamper rejection: OK')

    # KC base VA constant
    assert sp.KC_BASE_VA == 0xfffffff007004000
    # File-offset round-trip: VA - base = expected byte offset
    for va, _, _ in jpeg_pins:
        off = va - sp.KC_BASE_VA
        assert 0 < off < os.path.getsize(KC_PATH), f'offset {off:#x} out of range for {va:#x}'
    print('JPEG ent KC offsets: OK')
else:
    print(f'JPEG ent pins: SKIP (KC not present at {KC_PATH})')

# Missing KC path — PinError, not FileNotFoundError
try:
    sp.verify_jpeg_ent_patches('/nonexistent/kernel.decompressed')
    raise SystemExit('expected PinError for missing KC path')
except sp.PinError:
    pass
print('JPEG ent missing-KC rejection: OK')

print('ALL PAYLOAD TESTS PASSED')
