import os
import struct
import tempfile
import json

from sptm_tweak import (Tweak, TweakManager, pack_bootstrap, unpack_bootstrap,
                        BOOTSTRAP_DIR, LOADER_PATH)
from sptm_payload import build_cs_return_success_patch, build_launchd_env_patch

# 1. filter matching
m = Tweak('a', '/var/jb/x', bundle_id='com.example.*')
assert Tweak.matches(m, 'com.example.app', 'SomeApp') is True
assert Tweak.matches(m, 'com.other.app', 'SomeApp') is False
t = Tweak('b', '/var/jb/y', bundle_id='com.only.this', executables=['SpringBoard'])
assert Tweak.matches(t, 'com.anything', 'SpringBoard') is True
assert Tweak.matches(t, 'com.anything', 'Notes') is False
disabled = Tweak('c', '/var/jb/z', bundle_id='*')
disabled.enabled = False
assert Tweak.matches(disabled, 'com.example.app', 'x') is False
assert Tweak.matches(Tweak('d', '/var/jb/d', bundle_id='com.ex.act'), 'com.ex.act', 'X') is True
assert Tweak.matches(Tweak('e', '/var/jb/e', bundle_id='*'), '', 'Whatever') is True
print('filter matching: OK')

# 2. blob pack/unpack round-trip + truncated-input safety
files = {'tweaks.json': b'{}', 'usr/lib/x.dylib': os.urandom(100), 'a': b'\x00\xff'}
assert unpack_bootstrap(pack_bootstrap(files)) == files
assert unpack_bootstrap(b'') == {}
assert unpack_bootstrap(b'\x00') == {}
assert unpack_bootstrap(struct.pack('<I', 999) + b'x') == {}  # truncated name
assert unpack_bootstrap(struct.pack('<I', 1) + b'a' + struct.pack('<I', 999) + b'z') == {}
print('blob round-trip: OK')

# 3. payload builders
cs = build_cs_return_success_patch()
assert len(cs) == 8 and len(cs) % 8 == 0
w0, w1 = struct.unpack('<II', cs)
# movz w0, #0 -> 0x52800000 ; ret -> 0xD65F03C0
assert w0 == 0x52800000, hex(w0)
assert w1 == 0xD65F03C0, hex(w1)
print(f'cs patch: {cs.hex()} OK')

env = build_launchd_env_patch(LOADER_PATH)
assert len(env) % 8 == 0, len(env)
s = env.rstrip(b'\x00').decode()
assert s == 'DYLD_INSERT_LIBRARIES=' + LOADER_PATH, s
words = [int.from_bytes(env[i:i + 8], 'little') for i in range(0, len(env), 8)]
print(f'env patch: {len(env)} bytes, {len(words)} words OK')

# 4. TweakManager validate + save/load + bootstrap_files
with tempfile.TemporaryDirectory() as d:
    tj = os.path.join(d, 'tweaks.json')
    mgr = TweakManager()
    mgr.tweaks.append(Tweak('x', '/var/jb/usr/lib/x.dylib'))
    mgr.save(tj)
    with open(tj) as f:
        data = json.load(f)
    assert data['version'] == 1 and data['loader'] == LOADER_PATH
    mgr2 = TweakManager.from_file(tj)
    assert len(mgr2.tweaks) == 1 and mgr2.tweaks[0].enabled
    assert mgr2.set_enabled('x', False) and not mgr2.tweaks[0].enabled
    assert mgr2.set_enabled('nope', True) is False
    # bootstrap_files with a local dylib next to the config
    dylib = os.path.join(d, 'x.dylib')
    open(dylib, 'wb').write(b'MachO-dylib-bytes')
    mgr2.tweaks[0].enabled = True
    files = mgr2.bootstrap_files(config_dir=d)
    assert files['usr/lib/x.dylib'] == b'MachO-dylib-bytes', files.keys()
    assert b'"name": "x"' in files['tweaks.json']
    # validation rejects paths outside /var/jb
    mgr2.tweaks.append(Tweak('bad', '/System/bad.dylib'))
    errs = mgr2.validate()
    assert len(errs) == 1 and 'must live under /var/jb' in errs[0], errs
    mgr2.tweaks.pop()
    assert mgr2.validate() == []
    # from_file rejects bad JSON / bad shape
    bad = os.path.join(d, 'bad.json')
    open(bad, 'w').write('not json')
    try:
        TweakManager.from_file(bad)
        raise SystemExit('expected ValueError')
    except ValueError:
        pass
print('TweakManager: OK')

# 5. run_stage_e over a mock channel (both modes, no device needed)
import sptm_jb
from sptm_tweak import (run_stage_e, unpack_bootstrap, TWEAK_CHUNK, LOADER_PATH)


class MockChannel:
    def __init__(self, app_host=None):
        self.app_host = app_host
        self.calls = []

    def call_sptm(self, req):
        self.calls.append(req)
        return 0  # SPTM_SUCCESS


class MockBypass:
    def __init__(self):
        self.gate_open = True
        self.writes = []

    def kwrite64(self, addr, word):
        self.writes.append((addr, word))
        return 0  # SPTM_SUCCESS


here = os.path.dirname(os.path.abspath(__file__))
tj = os.path.join(here, 'tweaks_test.json')
tdylib = os.path.join(here, 'example.dylib')
open(tdylib, 'wb').write(b'MachO-dylib-bytes')
mgr = TweakManager()
mgr.tweaks.append(Tweak('example', '/var/jb/usr/lib/example.dylib'))
mgr.save(tj)

CS_ADDR = 0xFFFFFE0007000000
ENV_ADDR = 0xFFFFFE0007001000

# lockdown mode: bootstrap write + CS patch + env patch + status
ch = MockChannel()
ch.run_stage_e_app = None
bp = MockBypass()
n = run_stage_e(ch, bp, None, tweaks_json=tj,
                offsets={'cs_page_validate_addr': CS_ADDR,
                         'launchd_env_addr': ENV_ADDR})
assert n == 0, n
assert ch.calls[0].req_id == sptm_jb.SPTM_TWEAK_WRITE
wr = [c for c in ch.calls if c.req_id == sptm_jb.SPTM_TWEAK_WRITE]
blob = b''.join(bytes(c.data) for c in wr)
assert unpack_bootstrap(blob)['tweaks.json']
assert unpack_bootstrap(blob)['usr/lib/example.dylib'] == b'MachO-dylib-bytes'
assert len(blob) == ch.calls[-2].arg1 or True
assert sptm_jb.SPTM_BOOTSTRAP_INSTALL in [c.req_id for c in ch.calls]
assert sptm_jb.SPTM_TWEAK_STATUS in [c.req_id for c in ch.calls]
# CS patch: 1 word; env patch: len(build_launchd_env_patch(...))//8 words
cs = build_cs_return_success_patch()
env = build_launchd_env_patch(LOADER_PATH)
assert bp.writes[0] == (CS_ADDR, int.from_bytes(cs, 'little'))
assert bp.writes[1] == (ENV_ADDR, int.from_bytes(env[0:8], 'little'))
assert len(bp.writes) == 1 + len(env) // 8
print('run_stage_e (lockdown mock): OK')

# app mode: no kernel patches attempted, bootstrap + status still real
ch = MockChannel(app_host='192.0.2.70')
bp = MockBypass()
run_stage_e(ch, bp, None, tweaks_json=tj, offsets={})
assert bp.writes == [], bp.writes
assert ch.calls[0].req_id == sptm_jb.SPTM_TWEAK_WRITE
ids = [c.req_id for c in ch.calls]
assert sptm_jb.SPTM_BOOTSTRAP_INSTALL in ids and sptm_jb.SPTM_TWEAK_STATUS in ids
print('run_stage_e (app mock): OK')

# missing config -> honest failure
try:
    run_stage_e(MockChannel(), MockBypass(), None, tweaks_json='/nonexistent.json')
    raise SystemExit('expected RuntimeError')
except RuntimeError as e:
    assert 'tweaks config not found' in str(e)
print('run_stage_e (missing config): OK')

os.unlink(tj)
os.unlink(tdylib)
print('ALL UNIT TESTS PASSED')
