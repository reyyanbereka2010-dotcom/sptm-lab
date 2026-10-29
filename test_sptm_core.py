import json
import os
import struct
import tempfile

import sptm_core as sc
from lab import sptm_toctou_sim as sim
from sptm_core import (Fault, RaceTrigger, StubDmaClient, DmaClient, DapfFilter,
                       DapfSlice, classify_readback, content_class,
                       is_kern_pte, make_tag, run_campaign, scan_for_ptes,
                       scan_tripwires)

# 1. schema v2 is shared with the sim, not duplicated
assert sc.SCHEMA_VERSION == sim.SCHEMA_VERSION == 2
assert sc.VERDICT_CANARY == sim.VERDICT_CANARY == 'canary'
assert sc.VERDICT_PTE == sim.VERDICT_PTE == 'pte'
assert sc.VERDICT_FAULT == sim.VERDICT_FAULT == 'fault'
assert sc.ALL_VERDICTS == sim.ALL_VERDICTS
assert sc.RETYPE_PAGE_TYPES == (11, 17, 35, 37)
sim_report = sim.run_experiment(iterations=1, rounds=1, seed=1, modes=('both',))
assert sc.SECURITY_PROPERTY == sim_report['security_property']
assert sc.SEPARATE_PRIMITIVE_REQUIRED == sim_report['separate_primitive_required']
# the sim's fixed canary must never collide with a per-trial tag prefix
assert sim.CANARY[:len(sc.CANARY_PREFIX)] != sc.CANARY_PREFIX
print(f'schema v2 parity with sim (SCHEMA_VERSION={sc.SCHEMA_VERSION}): OK')

# 2. per-trial canary tags (§4D): right shape, deterministic per rng
import random
r1, r2 = random.Random(1), random.Random(1)
assert make_tag(r1) == make_tag(r2)
assert len(make_tag(r1)) == 16 and make_tag(r1).startswith(sc.CANARY_PREFIX)
print('per-trial canary tags: OK')

# 3. conservative arm64 16K PTE structural check [I]
pte = (0x4000 * 1234) | 0b11
assert is_kern_pte(pte)
assert not is_kern_pte(0)                       # no valid bit
assert not is_kern_pte(0x4000)                  # bits[1:0] != 0b11
assert not is_kern_pte((sc.VM_LIMIT + 0x4000) | 0b11)   # above VM limit
# bits above the PA field [14:47] disqualify a descriptor (docstring promise)
assert not is_kern_pte(pte | (1 << 48))
assert not is_kern_pte(pte | (1 << 63))
# bits inside the descriptor but below the PA field don't disqualify
assert is_kern_pte(pte | 0x3FFC)                # bits [2:13] (attributes)
print('pte structural check: OK')

# 4. §4B/§4D PT-content detector
pt_page = b''.join(struct.pack('<Q', (0x4000 * (7 + i)) | 0b11)
                   for i in range(4096 // 8))
canary_page = make_tag(random.Random(42)) * (4096 // 16)
assert scan_for_ptes(pt_page)
assert not scan_for_ptes(canary_page)
assert not scan_for_ptes(b'\x00' * 4096)
assert not scan_for_ptes(pt_page[:0])           # empty is not a HIT
print('PT-content detector: OK')

# 5. §4D verdict attribution
tag = make_tag(random.Random(0))
v, s = classify_readback(tag * 256, tag)
assert v == sc.VERDICT_CANARY and s is False
v, s = classify_readback(pt_page, tag)
assert v == sc.VERDICT_PTE and s is True
# non-canary, non-structured content: still verdict=pte, but the
# structural check disagrees — the verdict name alone is NOT a hit
junk = b'\x01' * 4096
v, s = classify_readback(junk, tag)
assert v == sc.VERDICT_PTE and s is False
cc = content_class(pt_page)
assert len(cc) == 16 and cc != content_class(canary_page)
print('readback classification: OK')

# 6. §3.2 DAPF geometry: containment, overlap, summary, json round-trip
dapf = DapfFilter('dart-pmp', [DapfSlice(sc.DAPF_PMP_COVER_LOW, 0x2002C4000),
                               DapfSlice(*sc.DAPF_PMP_LARGEST),
                               DapfSlice(0x211EEDF06, sc.DAPF_PMP_COVER_HIGH + 1)])
assert dapf.contains(sc.DAPF_PMP_COVER_LOW)
assert dapf.first_slice_containing(0x2002C5000) is not None
assert not dapf.contains(sc.DAPF_PMP_COVER_HIGH + 0x10)
assert dapf.overlaps(0x200000000, 0x2002C4001) is not None
assert dapf.overlaps(0x0, 0x1000) is None
assert dapf.summary()['slice_count'] == 3
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
    json.dump({'dart': 'dart-pmp',
               'slices': [{'start': s.start, 'end': s.end} for s in dapf.slices]},
              f)
    dapf_path = f.name
assert DapfFilter.from_json(dapf_path).summary() == dapf.summary()
os.unlink(dapf_path)
print('DAPF geometry: OK')

# 7. §6 tripwires (ROOT_CAUSE / BYPASS_DESIGN §6 patterns)
log = ('usb x: deadline\n'
       'apple_SR_SM: iommu_read_refcnt mismatch for FTE 0x0xdeadbeef\n'
       'panic: VIOLATION_T8110_DART_DAC_FAULT\n'
       'just a normal line\n')
hits = scan_tripwires(log)
assert len(hits) == 2, hits
assert hits[0][0] == 'fte_iommu_read_refcnt' and hits[0][1] == 2
assert hits[1][0] == 'violation_t8110_dart' and hits[1][1] == 3
assert scan_tripwires('nothing here\n') == []
print('tripwire scanning: OK')

# 8. §4C trigger wiring on the stub: canary-only, ordered timestamps
trig = RaceTrigger(StubDmaClient())
outcome = trig.fire(random.Random(7), delta=0.0)
assert outcome.verdict == sc.VERDICT_CANARY
assert outcome.pte_structured is False
assert outcome.content_len == sc.PAGE_SIZE
assert 0 <= outcome.ts_capture <= outcome.ts_groom <= outcome.ts_fire \
    <= outcome.ts_readback
# the three timing quantities are distinct and non-negative
assert outcome.sleep_delay >= 0.0
assert outcome.trial_duration >= outcome.sleep_delay
print('race trigger on stub client: OK')

# 9. §6 campaign loop: stub reports are honest wiring checks
try:
    run_campaign(5, 10, 1, [0.0], StubDmaClient())
    raise SystemExit('expected iterations < rounds to fail')
except ValueError:
    pass
report = run_campaign(20, 5, 0x20261022, [0.0, 0.05], StubDmaClient())
assert report['schema_version'] == 2
assert report['synthetic'] is False
assert report['hardware_measurement'] is False
assert report['trigger'] == 'stub'
assert sorted(report['results']) == ['delta=0.0', 'delta=0.05']
r = report['results']['delta=0.0']
assert r['iterations'] == 20 and r['hits'] == 0 and r['hit_rate'] == 0.0
assert r['pte_verdicts'] == 0
assert r['iterations_to_first_hit'] is None
assert r['verdict_counts'] == {'canary': 20, 'pte': 0, 'fault': 0}
assert len(r['round_hit_rates']) == 5 and len(r['round_spread']) == 4
assert len(report['trials']['delta=0.0']) == 20
assert report['trials']['delta=0.0'][0]['verdict'] == 'canary'
# same derivation contract as the sim: master seed -> per-round seeds
_rng = random.Random(0x20261022)
assert report['configuration']['round_seeds'] == \
    [_rng.getrandbits(64) for _ in range(5)]
assert report['configuration']['round_seeds'] == \
    sim.run_experiment(iterations=5, rounds=5, seed=0x20261022,
                       modes=('vulnerable',)
                    )['configuration']['round_seeds']
print('campaign loop on stub: OK')

# 10. verdict accounting with explicit test doubles (NOT hardware claims)
# a scripted client lets the loop see pte and fault outcomes end-to-end


class ScriptedClient(DmaClient):
    name = 'test-double'
    is_hardware = False

    def __init__(self, verdicts):
        self.verdicts = list(verdicts)
        self.tag = b''

    def capture(self, tag):
        self.tag = tag
        return tag

    def free_groom(self, handle):
        pass

    def fire_read(self, handle):
        v = self.verdicts.pop(0)
        if v == 'fault':
            raise Fault('mapping drained / DAPF-blocked (§3.2)')
        if v == 'pte':
            return pt_page
        if v == 'junk':
            # non-canary content that is NOT PTE-structured
            return b'\x01' * 4096
        return handle

    def flush(self):
        pass


c = ScriptedClient(['canary', 'pte', 'fault', 'canary'])
rep = run_campaign(4, 2, 1, [0.0], c)
assert rep['results']['delta=0.0']['hits'] == 1
assert rep['results']['delta=0.0']['verdict_counts'] == \
    {'canary': 2, 'pte': 1, 'fault': 1}
assert rep['results']['delta=0.0']['iterations_to_first_hit'] == 2
pte_rows = [t for t in rep['trials']['delta=0.0'] if t['verdict'] == 'pte']
assert pte_rows and pte_rows[0]['pte_structured'] is True
c = ScriptedClient(['fault'] * 4)
rep = run_campaign(4, 2, 1, [0.0], c)
assert rep['results']['delta=0.0']['verdict_counts']['fault'] == 4
assert rep['results']['delta=0.0']['iterations_to_first_hit'] is None
# a pte verdict WITHOUT structure must NOT inflate the hit count:
# 'junk' reads back non-canary unstructured content
c = ScriptedClient(['canary', 'junk', 'pte', 'fault'])
rep = run_campaign(4, 2, 1, [0.0], c)
assert rep['results']['delta=0.0']['hits'] == 1
assert rep['results']['delta=0.0']['pte_verdicts'] == 2
assert rep['results']['delta=0.0']['verdict_counts'] == \
    {'canary': 1, 'pte': 2, 'fault': 1}
assert rep['results']['delta=0.0']['iterations_to_first_hit'] == 3
assert rep['results']['delta=0.0']['round_hit_rates'] == [0.0, 0.5]
print('campaign verdict accounting (test doubles): OK')

# 11. campaign plan is a plan, never a claim
plan = sc.build_plan([0.0, 0.05], 100, 10, 1)
assert plan['state'] == 'NOT RUN — awaiting operator go-ahead'
assert plan['variant'] == sc.VARIANT_W
assert plan['dart'] == 'dart-usb' and plan['sid'] == 0
assert plan['retype_page_types'] == [11, 17, 35, 37]
assert plan['candidates'][0]['node'] == 'dart-usb'
assert plan['candidates'][0]['dart_id'] == 0x04
print('campaign plan: OK')

print('ALL CORE TESTS PASSED')

