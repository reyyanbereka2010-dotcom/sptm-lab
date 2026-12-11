#!/usr/bin/env python3
"""Regression tests pinning two shipped-scanner defects that were fixed.

Defect A (lab/kc/kext_delta_scan.py, lab/kc/ane_fix_diff.py):
    the "added guard" regex omitted ``tbz``/``tbnz``, so a fix that adds a
    single-bit test-and-branch guard was dropped from every candidate list
    (and from blinded_scan / guard_store_scan / crisp_fixes / guard_classify /
    kext_delta_3way, which read kext_delta_scan's JSON).

Defect B (lab/kc/ipc_port_request_table_scan.py):
    the stride-16 index predicate accepted only ``ubfiz #4,#0x20`` and the
    "table" marker was a bare ``movk #0xb9dc``.  Equal-semantics
    ``add Wd, Wn, Wm, uxtw #4`` / ``add Xd, Xn, Xm, lsl #4`` scalings were
    missed, and non-table functions that merely mention ``0xb9dc`` were
    false-positived.

Run with the project venv (capstone):
    ./venv/bin/python -m unittest -q test_scanner_tooling.py
"""

import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent
KC = REPO / "lab" / "kc"
KERNEL = KC / "kernel-24A446.decompressed"

SITE2 = 0xFFFFFFF00A21475C
SITE3 = 0xFFFFFFF00A214EAC
SITE1_READ = 0xFFFFFFF00A214FE4
KALLOC_HELPER = 0xFFFFFFF00A215638  # movk #0xb9dc but NOT a request-table fn
OTHER_PAC_AUTH = 0xFFFFFFF00A42B350   # movk #0xd6ef @ #0xd8! — different pointer


def _load(name):
    for p in (str(KC), str(REPO / "lab")):
        if p not in sys.path:
            sys.path.insert(0, p)
    path = next(p for p in (KC / f"{name}.py", REPO / "lab" / f"{name}.py")
                if p.exists())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class GuardRegexFixTests(unittest.TestCase):
    """Defect A: tbz/tbnz must count as added control-flow guards."""

    def test_kext_delta_scan_anyguard_accepts_tbz_tbnz(self):
        m = _load("kext_delta_scan")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA",
                  "cbz x0, 0xA", "cbnz x0, 0xA", "b.hi 0xA", "brk #0"):
            self.assertTrue(m.ANYGUARD.match(s), s)
        for s in ("mov x0, x1", "cmp w0, w1", "ldr x0, [x1]"):
            self.assertFalse(m.ANYGUARD.match(s), s)

    def test_ane_fix_diff_guard_accepts_tbz_tbnz(self):
        m = _load("ane_fix_diff")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "b.lo 0xA"):
            self.assertTrue(m.GUARD.match(s), s)
        self.assertFalse(m.GUARD.match("mov x0, x1"))

    def test_other_guard_detectors_accept_tbz_tbnz(self):
        # Same defect class as ANYGUARD in the sibling detectors.
        m = _load("kext_fix_diff")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "cbz x0, 0xA"):
            self.assertTrue(m.GUARD.match(s), s)
        b = _load("kext_bounds_diff")
        for s in ("tbz w9, #0, 0xA", "b.hi 0xA", "cbnz x0, 0xA"):
            self.assertTrue(b.GUARD.search(s), s)
        g = _load("memcmp_guards")
        for s in ("tbz w9, #0, 0xA", "tbnz w9, #6, 0xA", "b.ls 0xA"):
            self.assertTrue(g.BR.match(s), s)


class IpcScannerFixTests(unittest.TestCase):
    """Defect B: all stride-16 encodings + the writeback fingerprint."""

    @classmethod
    def setUpClass(cls):
        if not KERNEL.exists():
            raise unittest.SkipTest(f"missing {KERNEL}")
        cls.ipc = _load("ipc_port_request_table_scan")
        # Reuse the decoder setup from the scanner itself.
        data, text_va = cls.ipc.load_kernel_text(KERNEL)
        _n, sections, _r = cls.ipc.kext_sections(data, "com.apple.kernel")
        _, text = cls.ipc.get_section(data, sections, "__TEXT_EXEC", "__text")
        if not text:
            _, text = cls.ipc.get_section(data, sections, "__TEXT", "__text")
        _nm, _base, starts = cls.ipc.funcstarts.decode(data, "com.apple.kernel")
        starts = sorted(starts)
        md = cls.ipc.Cs(cls.ipc.CS_ARCH_ARM64, cls.ipc.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        cls._by = {}
        for i, va in enumerate(starts):
            nxt = starts[i + 1] if i + 1 < len(starts) else text_va + len(text)
            insns = cls.ipc.disasm_fn(md, text, text_va, va, nxt)
            if len(insns) >= 8:
                cls._by[va] = insns

    def test_ubfiz_encoding_detected(self):
        self.assertIn("ubfiz", self.ipc.fn_stride16_index(self._by[SITE1_READ]))

    def test_add_uxtw_encoding_detected(self):
        self.assertIn("add-uxtw", self.ipc.fn_stride16_index(self._by[SITE3]))

    def test_add_lsl_encoding_detected(self):
        self.assertIn("add-lsl", self.ipc.fn_stride16_index(self._by[SITE2]))

    def test_fingerprint_true_for_table_function(self):
        self.assertTrue(self.ipc.fn_rt_fingerprint(self._by[SITE2]))

    def test_bare_movk_is_not_a_fingerprint(self):
        # 0xa215638 carries movk #0xb9dc (+ lsl stride) but no table load; the
        # original scanner admitted it, the fingerprint must reject it.
        insns = self._by[KALLOC_HELPER]
        self.assertTrue(self.ipc.fn_has_b9dc_table(insns))   # weak marker present
        self.assertFalse(self.ipc.fn_rt_fingerprint(insns))  # strong marker absent

    def test_fingerprint_drops_when_writeback_load_removed(self):
        insns = [i for i in self._by[SITE2] if "#0x68]!" not in i.op_str]
        self.assertFalse(self.ipc.fn_rt_fingerprint(insns))

    def test_other_pac_diversifier_is_not_rt_fingerprint(self):
        # 0xa42b350 loads `ldr x16,[x17,#0xd8]!` and authenticates with
        # movk #0xd6ef — a *different* PAC-diversified pointer.  Requiring the
        # #0x68 offset AND the 0xb9dc diversifier must reject it; a bare
        # `autda`/`movk` test would wrongly admit it as a request-table fn.
        self.assertFalse(self.ipc.fn_rt_fingerprint(self._by[OTHER_PAC_AUTH]))


class BitGuardTriageTests(unittest.TestCase):
    """tbz/tbnz-only added guards must be told apart from bounds guards.

    Widening ANYGUARD recovered real control-flow guards, but a single-bit
    test-and-branch whose operand is a *loaded struct field* or a *call return*
    is a flag/state gate, not a bounds check.  triage_bitguards.classify_added
    must say so, or a tbz/tbnz-only candidate would be mistaken for a recovered
    bounds fix.
    """

    def test_struct_field_bit_test_is_bit_gate(self):
        t = _load("triage_bitguards")
        verdict, kinds = t.classify_added(
            KC / "kernel-24A446.decompressed", KC / "kernel-24B119.decompressed",
            0xFFFFFFF00A392A7C, 0xFFFFFFF00A3D3674, ["tbz w8, #0, #0xA"])
        self.assertEqual(verdict, "bit-gate")
        self.assertTrue(kinds and kinds[0][2].startswith("bit-gate"))

    def test_call_return_bit_test_is_bit_gate(self):
        t = _load("triage_bitguards")
        verdict, kinds = t.classify_added(
            KC / "kernel-24A446.decompressed", KC / "kernel-24B119.decompressed",
            0xFFFFFFF00A5214CC, 0xFFFFFFF00A562BD8, ["tbz w0, #0, #0xA"])
        self.assertEqual(verdict, "bit-gate")


class RegRenameCanonTests(unittest.TestCase):
    """register-canonicalizing diff must separate rename artifacts from deltas.

    A relink can reallocate registers with no code change (`mov x25, x4` ->
    `mov x24, x2`, `tbz w26, #b` -> `tbz w6, #b`).  The ordered-normalized
    scanners fold immediates but not renames, so such a function can appear as
    an "added guard" candidate.  regrename_audit.canon must canonicalise
    registers in *every* operand position (destination/source as well as memory
    base/index), or a pure rename is misreported as a real delta.
    """

    @staticmethod
    def _mk(mn, op):
        from types import SimpleNamespace
        return SimpleNamespace(mnemonic=mn, op_str=op)

    def test_pure_rename_canonicalises_equal(self):
        r = _load("regrename_audit")
        a = [self._mk("mov", "x25, x4"), self._mk("tbz", "w26, #0x3, #0xA"),
             self._mk("ldr", "x8, [x19, x9, lsl #3]"),
             self._mk("fadd", "v0.2d, v1.2d, v2.2d")]
        b = [self._mk("mov", "x24, x2"), self._mk("tbz", "w6, #0x3, #0xA"),
             self._mk("ldr", "x20, [x1, x3, lsl #3]"),
             self._mk("fadd", "v5.2d, v3.2d, v4.2d")]
        self.assertEqual(r.canon(a), r.canon(b))

    def test_real_delta_is_not_canonicalised_equal(self):
        r = _load("regrename_audit")
        a = [self._mk("mov", "x25, x4")]
        b = [self._mk("mov", "x24, x2"), self._mk("str", "x0, [x1]")]
        self.assertNotEqual(r.canon(a), r.canon(b))

    def test_hex_literal_is_not_read_as_register(self):
        # `0x19` must not be rewritten as a rename of x19, and `#0x3` folded.
        r = _load("regrename_audit")
        self.assertEqual(r.canon([self._mk("cmp", "x8, #0x19")]),
                         ["cmp Rx0, #0xA"])

    def test_stack_pointer_and_zr_are_preserved(self):
        r = _load("regrename_audit")
        self.assertEqual(r.canon([self._mk("stp", "x0, x1, [sp, #-0x20]")]),
                         ["stp Rx0, Rx1, [sp, #-0x20]"])

    def test_known_rename_artifact_pair_is_pure(self):
        # 0xa87d428 -> 0xa8c1404 (tbnz/tbz-only candidate) is a register-rename
        # artifact: identical once registers are canonicalised.
        r = _load("regrename_audit")
        if not (KC / "kernel-24A446.decompressed").exists():
            self.skipTest("missing kernel images")
        k = r.KCache()
        ia = k.insns(KC / "kernel-24A446.decompressed", 0xFFFFFFF00A87D428)
        ib = k.insns(KC / "kernel-24B119.decompressed", 0xFFFFFFF00A8C1404)
        self.assertIsNotNone(ia)
        self.assertIsNotNone(ib)
        self.assertEqual(r.canon(ia), r.canon(ib))


class GuardStoreIdxTests(unittest.TestCase):
    """guard_store_scan's write-shape predicate must catch every indexed store.

    Two false negatives were fixed here: the original STORE_IDX required an
    `x`-register index and listed only `str|stur|stp` (missed a write-shaped
    store via a `w` index, `str w8,[x10,w28,uxtw #2]`, and via `st1`/`stxr`/
    `stlxr`); then the list still omitted the byte/halfword stores, so a
    register-indexed `strb`/`strh` — the classic off-by-one OOB-write shape —
    was dropped. Membership now comes from `isa_mnem` (single source of truth).
    """

    def test_w_index_and_scalar_stores_match(self):
        g = _load("guard_store_scan")
        for s in ("str x11, [x10, x9, lsl #3]", "str x0, [x19, x8]",
                  "str w8, [x10, w28, uxtw #2]", "stxr w8, x9, [x10, x11, lsl #3]",
                  "stp x0, x1, [x2, x3, lsl #3]",
                  "strb w6, [x22, w4, uxtw]", "strh w9, [x23, x8]"):
            self.assertTrue(g.is_indexed_store(s), s)

    def test_immediate_offset_and_loads_do_not_match(self):
        g = _load("guard_store_scan")
        for s in ("str x9, [x10, #0x8]", "str x9, [x10]",
                  "str x9, [x8, #0x20]", "strb w0, [sp, #0x78]",
                  "ldr x9, [x10, x11, lsl #3]", "mov x0, x1"):
            self.assertFalse(g.is_indexed_store(s), s)


class BlindedTripleTests(unittest.TestCase):
    """blinded_scan's ANE-shape triple must accept every bound-load/compare form.

    The original predicate keyed on `ldr` and `cmp` only, so a check whose bound
    is `ldrh`/`ldrsw`/`ldur` or whose comparison is `subs`/`cmn` produced no
    triple (recall loss: 27 candidates across the fixed scan set).
    """

    def test_broadened_load_and_compare_forms_count(self):
        b = _load("blinded_scan")
        self.assertEqual(b.count_triples(
            ["ldrh R, [R, #0xA]", "subs R, R, R", "b.hs #0xA"]), 1)
        self.assertEqual(b.count_triples(
            ["ldr R, [R, #0xA]", "cmp R, R", "b.hs #0xA"]), 1)

    def test_missing_branch_or_bound_is_not_a_triple(self):
        b = _load("blinded_scan")
        self.assertEqual(b.count_triples(["ldr R, [R, #0xA]", "cmp R, R"]), 0)
        self.assertEqual(b.count_triples(
            ["mov R, R", "cmp R, R", "b.hs #0xA"]), 0)


class BlindedIdxStoreTests(unittest.TestCase):
    """blinded_scan's `idx_store_added` field must see byte/halfword stores.

    The field's inline regex listed only `str|stp|stur`, so a register-indexed
    `strb`/`strh` — the off-by-one OOB-write shape — reported
    `idx_store_added=False`.  Membership now comes from `isa_mnem`; the register
    fold turns every `x`/`w` reg into `R`, so an indexed address is `[R, R]`.
    Measured on the fixed scan set: 5 rows flip to True.
    """

    def test_byte_halfword_indexed_stores_detected(self):
        b = _load("blinded_scan")
        for s in ("str R, [R, R]", "str R, [R, R, lsl #3]",
                  "strb R, [R, R]", "strh R, [R, R]"):
            self.assertTrue(b._is_indexed_store(s), s)

    def test_immediate_offset_and_loads_rejected(self):
        b = _load("blinded_scan")
        for s in ("str R, [R, #0x8]", "strb R, [R, #0x2d]",
                  "str R, [sp, #0x78]", "ldr R, [R, R, lsl #3]"):
            self.assertFalse(b._is_indexed_store(s), s)


class BlindedBoundLoadTests(unittest.TestCase):
    """blinded_scan's bound-load predicate must accept every plain load form.

    Successive hand lists (`ldr`; then a longer alternation) each omitted real
    families -- `ldp` (pair), `ldrsb` (signed byte), the unscaled `ldurb`/`ldurh`,
    and the acquire loads (`ldarb`/`ldapr`/`ldapur`) -- so an ANE-shaped check
    whose bound came from one of them produced no triple.  Membership now comes
    from `isa_mnem` minus the atomic read-modify-write family (`ldadd`/`cas`/
    `swp`), which both reads and writes and is not a bounds load.  Measured on
    the fixed scan set: 24 rows change triple count, 31 triples added (80 -> 102
    retained kernel rows).
    """

    def test_plain_load_forms_are_bound_loads(self):
        b = _load("blinded_scan")
        for s in ("ldr R, [R, #0xA]", "ldp R, R, [R, #0xA]", "ldrsb R, [R]",
                  "ldurb R, [R]", "ldurh R, [R]", "ldarb R, [R]",
                  "ldapr R, [R]", "ldapur R, [R]"):
            self.assertTrue(b._is_bound_load(s), s)

    def test_atomic_rmw_and_nonmemory_are_not_bound_loads(self):
        b = _load("blinded_scan")
        for s in ("ldadd R, R, [R]", "cas R, R, [R]", "swp R, R, [R]",
                  "mov R, #1", "cmp R, R"):
            self.assertFalse(b._is_bound_load(s), s)

    def test_ldp_bound_load_counts_as_triple(self):
        b = _load("blinded_scan")
        self.assertEqual(b.count_triples(
            ["ldp R, R, [R, #0xA]", "cmp R, R", "b.hs #0xA"]), 1)
        # an atomic RMW is not a bound load, so no triple
        self.assertEqual(b.count_triples(
            ["cas R, R, [R]", "cmp R, R", "b.hs #0xA"]), 0)


class BlindedCompareTests(unittest.TestCase):
    """blinded_scan's compare predicate must accept the conditional chained forms.

    The ANE shape is a bound load feeding an arithmetic compare.  The conditional
    counterparts `ccmp`/`ccmn` (`cmp a,b; ccmp a,c,#2,hi; b.hi` is a two-sided
    bounds check) belong to the same family and were omitted, so 2 rows / 3
    triples were lost on the fixed scan set.  The logical flag-setters
    (`tst`/`ands`/`bics`) are deliberately excluded: they test bits, which is the
    flag-gate shape `triage_bitguards` separates from bounds checks.
    """

    def test_conditional_compares_count(self):
        b = _load("blinded_scan")
        self.assertEqual(b.count_triples(
            ["ldr R, [R, #0xA]", "ccmp R, R, #0xA, hi", "b.hi #0xA"]), 1)
        self.assertEqual(b.count_triples(
            ["ldr R, [R, #0xA]", "ccmn R, R, #0xA, eq", "b.eq #0xA"]), 1)

    def test_bit_test_flag_setters_do_not_count(self):
        b = _load("blinded_scan")
        for cmp_ in ("tst R, R", "ands R, R, R", "bics R, R, R"):
            self.assertEqual(b.count_triples(
                ["ldr R, [R, #0xA]", cmp_, "b.hs #0xA"]), 0, cmp_)


class MemBoundCmpTests(unittest.TestCase):
    """memcmp_guards must detect the *encodable* memory-loaded-bound shape.

    ARM64 `cmp`/`subs`/`ccmp` cannot take a memory operand, so the bound is
    loaded into a register first (`ldr w8,[x22,#0x48]; cmp w19,w8; b.hs`).  The
    original predicate tested for an unencodable `cmp ..., [..]` and so could
    never match any real instruction (structural false negative).
    """

    def test_ane_shape_load_feeds_compare(self):
        g = _load("memcmp_guards")
        added = ["ldr w8, [x22, #0x48]", "cmp w19, w8", "b.hs #0xA"]
        self.assertEqual(g.mem_bound_cmps(added), [("cmp w19, w8",
                                                   "ldr w8, [x22, #0x48]")])

    def test_compare_without_bound_load_is_not_flagged(self):
        g = _load("memcmp_guards")
        # x8 comes from a register move, not a memory bound load.
        self.assertEqual(g.mem_bound_cmps(["mov w8, w1", "cmp w19, w8"]), [])

    def test_unencodable_bracket_compare_does_not_match(self):
        g = _load("memcmp_guards")
        # `cmp w19, [x22, #0x48]` is not a real ARM64 instruction; ensure the
        # old (bracket-in-compare) reading is not what the tool keys on.
        self.assertEqual(g.mem_bound_cmps(["cmp w19, [x22, #0x48]",
                                           "b.hs #0xA"]), [])

    def test_bound_load_too_far_from_compare_is_dropped(self):
        g = _load("memcmp_guards")
        added = (["ldr w8, [x22, #0x48]"] + ["nop"] * 6 + ["cmp w19, w8"])
        self.assertEqual(g.mem_bound_cmps(added, window=4), [])


class HandlerBoundsOpsTests(unittest.TestCase):
    """handler_scan's bounds-op set must use mnemonics capstone emits.

    The historical tuple contained `cmpn`/`ubfm`/`sbfm`, none of which capstone
    ever prints (the negation compare is `cmn`; `ubfm`/`sbfm` are disassembled as
    the `ubfx`/`ubfiz`/`sbfx`/`sbfiz` alias).  It also omitted `cmn`/`subs`/
    `adds`, so a handler whose checks were only `cmn`/`subs` reported
    `bounds=0` and was under-ranked.  Measured effect on the kctriage handlers:
    ANE 68 -> 73 bounds-ops, FirmwareKit 3 -> 7 (same handler set).
    """

    def test_emit_accurate_forms_present(self):
        h = _load("handler_scan")
        for m in ("cmp", "cmn", "subs", "adds", "tst", "and", "ands",
                  "ubfx", "ubfiz", "sbfx", "sbfiz", "bfxil"):
            self.assertIn(m, h.BOUND_OPS, m)

    def test_phantom_mnemonics_absent(self):
        h = _load("handler_scan")
        for m in ("cmpn", "ubfm", "sbfm"):
            self.assertNotIn(m, h.BOUND_OPS, m)


class StateStoreCandidateTests(unittest.TestCase):
    """kext_delta_scan must see a *store-side* lifetime fix, not only branches.

    The candidate predicate was `len(added_guards) >= min_added`, so a fix whose
    only A->B delta is a new state-flag store (no branch) was dropped.  Measured
    on results/scanner_eval_2026-11-10_fixed/corpus.json: guard-only localizes
    3/5 positives; adding the store arm localizes 5/5 (adds `ios-purge` and
    `ios-purge_virtual`, both CVE-2026-112477).
    """

    def test_state_store_accepts_flag_writes(self):
        m = _load("kext_delta_scan")
        for s in ("strb w8, [x20, #0xf1]", "strb wzr, [x20, #0xf0]",
                  "strh w8, [x23, #0xdc]", "sturb wzr, [x20, #0x8]"):
            self.assertIsNotNone(m.state_store(s), s)

    def test_state_store_rejects_non_flag_writes(self):
        m = _load("kext_delta_scan")
        for s in ("str xzr, [x8, #0x700]",      # 64-bit, not a flag
                  "strb w23, [sp, #0x78]",       # stack slot
                  "strb w9, [wsp, #0x10]",       # stack slot (32-bit sp)
                  "stp w23, wzr, [sp, #0x78]",   # pair/stack
                  "ldr w8, [x21, #0xf1]",        # load, not store
                  "mov w8, #1"):
            self.assertIsNone(m.state_store(s), s)

    @staticmethod
    def _fn(va, norm):
        return {"va": va, "norm": list(norm),
                "mne": tuple(s.split(" ", 1)[0] for s in norm),
                "h": hash(tuple(norm))}

    # An unchanged body so a small added edit keeps the pair near-identical,
    # as in a real fix (the store arm requires ratio >= 0.8).
    BASE = ["nop"] * 50

    def test_diff_one_emits_store_only_candidate(self):
        m = _load("kext_delta_scan")
        fa = [self._fn(0x1000, self.BASE + ["ret"])]
        fb = [self._fn(0x2000, self.BASE + ["mov w8, #1",
                                            "strb w8, [x20, #0xf1]", "ret"])]
        c = m.diff_one(fa, fb, 1)
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["added_guards"], [])
        self.assertEqual(c[0]["added_store"], ["strb w8, [x20, #0xf1]"])
        self.assertEqual(c[0]["signal"], "store")

    def test_diff_one_still_emits_guard_candidate(self):
        m = _load("kext_delta_scan")
        fa = [self._fn(0x1000, ["ldr w8, [x21, #0xf1]", "ret"])]
        fb = [self._fn(0x2000, ["ldr w8, [x21, #0xf1]", "tbz w8, #0, 0xA",
                                "ret"])]
        c = m.diff_one(fa, fb, 1)
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["added_guards"], ["tbz w8, #0, 0xA"])
        self.assertEqual(c[0]["signal"], "guard")

    def test_diff_one_marks_guard_plus_store(self):
        m = _load("kext_delta_scan")
        fa = [self._fn(0x1000, self.BASE + ["ret"])]
        fb = [self._fn(0x2000, self.BASE + ["mov w8, #1",
                                            "strb w8, [x20, #0xf1]",
                                            "tbz w8, #0, 0xA", "ret"])]
        c = m.diff_one(fa, fb, 1)
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["signal"], "guard+store")

    def test_diff_one_drops_large_unrelated_store_diff(self):
        m = _load("kext_delta_scan")
        # a byte store buried in a large, low-similarity rewrite is not a fix
        a_body = [f"mov x{i}, x1" for i in range(40)] + ["ret"]
        b_body = ([f"mov x{i}, x2" for i in range(40)]
                  + ["strb w8, [x20, #0x8]", "ret"])
        self.assertEqual(
            m.diff_one([self._fn(0x1000, a_body)], [self._fn(0x2000, b_body)], 1),
            [])


class GuardStoreIndexedTests(unittest.TestCase):
    """guard_store_scan's store membership is now isa_mnem-driven."""

    def test_store_membership_is_isa_mnem_driven(self):
        g = _load("guard_store_scan")
        self.assertIs(g.isa_mnem.is_store("strb"), True)
        self.assertIs(g.isa_mnem.is_store("stp"), True)


class GuardClassifyWindowTests(unittest.TestCase):
    """guard_classify's window store/load membership must be isa_mnem-driven.

    The window after a candidate guard was filtered with hand lists
    `str|stur|stp|st1|stxr|stlxr` and `ldr|ldur|ldp|ld1|ldxr`, so a guard that
    dominates a byte/halfword store (the off-by-one write shape) was reported
    as gating nothing.  Measured on the fixed scan set: 25 of 157 guard windows
    change, e.g. `guard@B 0xfffffff008e746ec: b.lo` now reports
    `stores_after=['strb w9, [x23, #9]', 'strb w9, [x23, x8]']`.
    """

    def test_byte_halfword_stores_are_writes(self):
        g = _load("guard_classify")
        for s in ("strb w9, [x23, #9]", "strb w9, [x23, x8]",
                  "strh w8, [x20, #0xdc]", "sturh wzr, [x20, #0x8]"):
            self.assertTrue(g._is_store_w(s), s)

    def test_non_stores_are_not_writes(self):
        g = _load("guard_classify")
        for s in ("ldr w8, [x21, #0xf1]", "ldrb w8, [x26, #0xd30]",
                  "mov w8, #1", "cmp w19, w8", "nop"):
            self.assertFalse(g._is_store_w(s), s)


class WsAIndirectImageTests(unittest.TestCase):
    """wsA_indirect's NumPy VA arithmetic and truncating disassembler.

    Two defects in the committed HEAD of lab/kc/wsA_indirect.py:

    * `build_graph` computed ``va + sel.astype(np.int64) * 4`` where `va` is a
      kernel VA above INT64_MAX.  NumPy coerces the Python int to C long and
      raises ``OverflowError: Python int too large to convert to C long`` on the
      first ``__text`` region, so the tool produced no graph at all.  The fix
      keeps the PC arithmetic unsigned and converts at the graph boundary.
    * `Func.__init__` disassembled with ``MD.disasm``, which stops at the first
      undecodable word and silently drops the rest of the function -- 233 of the
      20,878 ``com.apple.kernel`` functions lose instructions this way.
    """

    @classmethod
    def setUpClass(cls):
        cls.w = _load("wsA_indirect")

    def test_build_graph_survives_kernel_va_arithmetic(self):
        img = self.w.Image(str(KERNEL))
        edges, raw = self.w.build_graph(img)   # raised OverflowError before fix
        self.assertGreater(raw, 0)
        self.assertTrue(edges)

    def test_disasm_all_does_not_truncate_at_undecodable_word(self):
        import capstone
        img = self.w.Image(str(KERNEL))
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        fn = 0xFFFFFFF00A1F4210      # 91 insns via disasm_all, 8 via disasm
        code = img.rd(fn, img.end_of(fn) - fn)
        n_all = sum(1 for _ in self.w.disasm_all(md, code, fn))
        n_bare = sum(1 for _ in md.disasm(code, fn))
        self.assertGreater(n_all, n_bare)


class WsAMovImmediateNegativeTests(unittest.TestCase):
    """A plain ``mov Xd, #imm`` must resolve to `unknown`, not to an immediate.

    capstone folds ``movz``/``movn`` into ``mov``, so the ``m in ("movz",
    "movn")`` branch in `resolve` is dead and those instructions currently reach
    the generic `unknown` fallback.  Broadening the branch to match ``mov #imm``
    (the obvious "fix") was measured to be a *regression*: the classifier maps a
    resolved immediate to ``imm_target`` and reports the immediate itself as a
    branch target, so 529 null-object PAC-dispatch sites (``mov xN, #0`` used as
    a load base, e.g. ``ldr x16,[x21]; ldr x8,[x16,#0x28]!; blraa x8,x16``) flip
    from ``unknown`` to ``imm_target`` with target ``0x0`` / PAC-tag garbage --
    exactly 0 of them a real in-image target.  This pins the branch as dead.
    """

    def test_mov_immediate_is_not_resolved_to_an_immediate(self):
        m = _load("wsA_indirect")
        import capstone
        import struct

        class _Stub:
            def __init__(self, code, base):
                self.code, self.base = code, base

            def end_of(self, fn):
                return self.base + len(self.code)

            def rd(self, fn, n):
                return self.code[:n]

        code = struct.pack("<II", 0xD2800015, 0xD503201F)  # mov x21,#0 ; nop
        f = m.Func(_Stub(code, 0x1000), 0x1000)
        r = f.resolve(capstone.arm64.ARM64_REG_X21, 1)
        self.assertEqual(r[0], "unknown")
        self.assertNotEqual(r[0], "imm")


class CandidateMatrixBoundFlipTests(unittest.TestCase):
    """candidate_matrix must recover a localized *predicate-flip* bound fix.

    `bounds` was assigned only when a compare was *net added* plus a new branch
    (`bnd_add and cfg_add`).  A real bound fix can instead *replace* the compare
    -- widen the checked quantity and invert the branch sense, e.g.
    `cmp w9,w10; b.lo` -> `cmp x10,w9,uxtw; b.hi` -- so the compare mnemonic
    count is unchanged and the row fell to `codegen`/`unknown`.  Measured on the
    24A446->24B119 kernel scan, `bound_flip` reassigns exactly 6 rows: the two
    corpus positives (kern-msum16 0xfffffff00a7b9394, kern-madjsum16
    0xfffffff00a7b9148) plus 4 same-shape localized edits, and pulls in none of
    the wholesale rewrites (net +/-32..77) that an ungated rule admitted.
    """

    class _I:
        def __init__(self, mnemonic):
            self.mnemonic = mnemonic

    @classmethod
    def _body(cls, *mnemonics):
        return [cls._I(m) for m in mnemonics]

    def test_recovers_localized_predicate_flip(self):
        m = _load("candidate_matrix")
        # kern-msum16: `cmp w9,w10; b.lo` -> `cmp x10,w9,uxtw; b.hi`
        self.assertTrue(m.bound_flip(
            {"mov": 1, "b.hi": 1}, {"b.lo": 1},
            self._body("cmp", "b.lo", "ret"),
            self._body("cmp", "b.hi", "ret"), net=1))
        # kern-madjsum16: same shape, three times
        self.assertTrue(m.bound_flip(
            {"add": 3, "b.hi": 3}, {"b.lo": 3},
            self._body("cmp", "b.lo"), self._body("cmp", "b.hi"), net=3))

    def test_rejects_wholesale_rewrite_with_incidental_branch_swap(self):
        m = _load("candidate_matrix")
        # a large rewrite that happens to swap a branch is not a bound fix
        self.assertFalse(m.bound_flip(
            {"bti": 26, "mov": 26, "b": 26, "b.eq": 1},
            {"movk": 1, "b.ne": 1},
            self._body("cmp"), self._body("cmp"), net=77))

    def test_rejects_added_branch_without_replacement(self):
        m = _load("candidate_matrix")
        self.assertFalse(m.bound_flip(
            {"b.hi": 1}, {}, self._body("cmp"), self._body("cmp", "b.hi"), net=1))

    def test_rejects_when_no_bound_op_in_body(self):
        m = _load("candidate_matrix")
        self.assertFalse(m.bound_flip(
            {"b.hi": 1}, {"b.lo": 1},
            self._body("mov", "b.lo"), self._body("mov", "b.hi"), net=0))

    def test_rejects_when_net_size_delta_too_large(self):
        m = _load("candidate_matrix")
        self.assertFalse(m.bound_flip(
            {"b.hi": 1}, {"b.lo": 1, "mov": 5, "add": 5},
            self._body("cmp"), self._body("cmp"), net=-10))


class IOSurfacePurgeGateTests(unittest.TestCase):
    """`iosurface_purge_gate.py` must not report stack slots as client fields.

    The +0xf0 census answers "does teardown write the purge-gate field?".  A
    `[sp, #0xf0]` (or `[x29, #0xf0]`) store is a stack frame slot, so counting
    it would report an unrelated prologue/save as a write to the gate.
    """

    @staticmethod
    def _insns(words, addr=0x1000):
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        out = []
        for w in words:
            out.extend(md.disasm(w.to_bytes(4, "little"), addr))
            addr += 4
        return out

    def test_stack_store_is_not_a_client_field_store(self):
        m = _load("iosurface_purge_gate")
        # `stp x27, x28, [sp, #0xf0]` (stack) then `str wzr, [x0, #0xf0]` (field)
        insns = self._insns([0xA90F73FB, 0xB900F01F])
        rows = m.report_lines(insns)
        self.assertEqual(rows, ["STORE +0xf0  0x1004  str wzr, [x0, #0xf0]"])

    def test_frame_pointer_store_is_not_a_client_field_store(self):
        m = _load("iosurface_purge_gate")
        # `str w0, [x29, #0xf0]` — same offset, frame-pointer base.
        insns = self._insns([0xB900F3A0])
        self.assertEqual(m.report_lines(insns), [])

    def test_real_scan_excludes_every_stack_base_row(self):
        m = _load("iosurface_purge_gate")
        with open(KERNEL, "rb") as fh:
            data = fh.read()
        rows = []
        for f0, f1, va, kn, sn in m.kext_regions(data):
            if kn != "com.apple.iokit.IOSurface" or not sn.endswith("__text"):
                continue
            rows += m.report_lines(list(m.disasm_all(m.MD, data[f0:f1], va)))
        store_rows = [r for r in rows if r.startswith("STORE")]
        self.assertTrue(store_rows, "expected at least one +0xf0 field store")
        for r in store_rows:
            self.assertNotIn("[sp,", r)
            self.assertNotIn("[x29,", r)
            self.assertNotIn("[fp,", r)

    def test_preindex_writeback_clears_are_recovered(self):
        m = _load("iosurface_purge_gate")
        # The purge walk's gate clear is a pre-indexed head-pointer idiom:
        #   ldr x16, [x21, #0xf8]!   ; x21 += 0xf8
        #   sturb wzr, [x21, #-8]    ; clears *(x20 + 0xf0)
        # A literal `disp == 0xf0` filter misses it, so fold the base write-back
        # into the effective offset.
        insns = self._insns([0xF84F8EB0, 0x381F82BF])
        self.assertEqual(
            m.report_lines(insns),
            ["STORE +0xf0  0x1004  sturb wzr, [x21, #-8]"])

    def test_preindex_shift_is_dropped_when_base_is_rewritten(self):
        m = _load("iosurface_purge_gate")
        # `mov x21, x0` after the pre-index load replaces x21, so the trailing
        # `[x21, #-8]` no longer folds to +0xf0 (would be a stale-shift FP).
        insns = self._insns([0xF84F8EB0, 0xAA0003F5, 0x381F82BF])
        self.assertEqual(m.report_lines(insns), [])

    def test_real_scan_recovers_the_purge_virtual_gate_clear(self):
        m = _load("iosurface_purge_gate")
        with open(KERNEL, "rb") as fh:
            data = fh.read()
        rows = []
        for f0, f1, va, kn, sn in m.kext_regions(data):
            if kn != "com.apple.iokit.IOSurface" or not sn.endswith("__text"):
                continue
            rows += m.report_lines(list(m.disasm_all(m.MD, data[f0:f1], va)))
        # 0x9c613dc is the A-side `purge_virtual` gate clear, encoded as
        # `sturb wzr, [x21, #-8]` after `ldr x16, [x21, #0xf8]!`.
        self.assertIn(
            "STORE +0xf0  0xfffffff009c613dc  sturb wzr, [x21, #-8]", rows)


class WatcherBatteryCoverageTests(unittest.TestCase):
    """The unlock watcher must keep exercising the newest on-device tooling.

    `lab/watch_unlock_oracle.sh` is the only path that runs the on-device battery
    autonomously, so an arm silently dropped from it means that tooling is never
    tested on the phone. The two CVE-2026-84495 lifetime probes (`dnnotify`/
    `iokmap`) were added to the battery after the AVE arm; pin every required arm
    so a later edit cannot drop one without failing here.
    """

    SCRIPT = REPO / "lab" / "watch_unlock_oracle.sh"

    # (label, literal substring that must appear in a `run_cmd` arm)
    REQUIRED_ARMS = [
        ("id", "run_cmd \"id\""),
        ("uname", "run_cmd \"uname\""),
        ("portcount", "run_cmd \"portcount\""),
        ("uid0", "run_cmd \"uid0\""),
        ("ipc1race", "run_cmd \"ipc1race 20 4\""),
        ("ave-ntl-exact", "run_cmd \"ave ntl-exact\""),
        ("dnnotify", "run_cmd \"dnnotify 20 4\""),
        ("iokmap", "run_cmd \"iokmap 20 4\""),
        ("112611", "run_cmd \"112611\""),
        ("iosclirace", "run_cmd \"iosclirace secs=12 churn=2 storm=4 sel17=24\""),
        ("iosclirace-double", "run_cmd \"iosclirace secs=8 churn=2 storm=2 double\""),
    ]

    def test_battery_keeps_every_required_arm(self):
        text = self.SCRIPT.read_text()
        for label, literal in self.REQUIRED_ARMS:
            with self.subTest(arm=label):
                self.assertIn(literal, text)

    def test_84495_probes_run_last(self):
        # A hit panics/reboots the phone, so the arms whose results we still need
        # must precede the panic-prone ones, and the closed-path 112477 DoS arms
        # (see results/iosurface_notify_lifetime_verdict_2026-11-10.md) must be
        # last of all so their expected panic costs nothing.
        text = self.SCRIPT.read_text()
        self.assertLess(text.index("run_cmd \"uid0\""),
                        text.index("run_cmd \"ipc1race 20 4\""))
        self.assertLess(text.index("run_cmd \"ave ntl-exact\""),
                        text.index("run_cmd \"dnnotify 20 4\""))
        self.assertLess(text.index("run_cmd \"dnnotify 20 4\""),
                        text.index("run_cmd \"iokmap 20 4\""))
        self.assertLess(text.index("run_cmd \"iokmap 20 4\""),
                        text.index("run_cmd \"112611\""))
        self.assertLess(text.index("run_cmd \"112611\""),
                        text.index("run_cmd \"iosclirace secs=12 churn=2 storm=4 sel17=24\""))
        self.assertLess(text.index("run_cmd \"iosclirace secs=12 churn=2 storm=4 sel17=24\""),
                        text.index("run_cmd \"iosclirace secs=8 churn=2 storm=2 double\""))
        self.assertNotIn("iosnotify", text)

    def test_readiness_gate_rejects_transport_failures(self):
        # probe_ok() decides when the battery is safe to fire. A hung forwarder
        # surfaces as a *timeout* / *connection closed*, not only a reset; if
        # those were accepted the watcher would run the battery against a dead
        # link and log a bogus "oracle complete".
        text = self.SCRIPT.read_text()
        gate = text.split("probe_ok()", 1)[1].split("}", 1)[0]
        for marker in ("reset by peer", "kex_exchange", "timed out",
                       "Connection closed"):
            with self.subTest(marker=marker):
                self.assertIn(marker, gate)

    def test_watcher_flags_a_stale_bundle(self):
        # The battery installs a DerivedData bundle and its comment claims that
        # means "current sources". On 2026-11-11 the bundle was an hour older
        # than the ShadingProbe fix, so the comment was false and the run would
        # have tested the buggy verifier. Pin the mtime guard.
        text = self.SCRIPT.read_text()
        self.assertIn("-newer", text)
        self.assertIn("STALE", text)
        self.assertIn("stale-source", text)

    def test_battery_log_is_adjudicated_at_the_end(self):
        # The last run's log was over-read by hand. The watcher must reduce it to
        # per-arm labels so only a parsed HIT can be cited as a primitive.
        text = self.SCRIPT.read_text()
        self.assertIn("battery_verdict.py", text)
        self.assertIn("==== battery verdict", text)
        self.assertLess(text.index('run_cmd "112611"'),
                        text.index("battery_verdict.py"))

    def test_battery_includes_the_designed_kern_write_path(self):
        # `race noCopyDrain` is the repo's only designed kernel-write path
        # (DART/GPU stale-mapping TOCTOU). The 112611 arm only reaches it if the
        # CG callback fires (got_exec), which it does not on the standing build,
        # so the battery must run the write path directly -- and before the
        # closed-path 112477 arms so a panic there costs nothing above it.
        text = self.SCRIPT.read_text()
        self.assertIn('run_cmd "race 8 2 noCopyDrain 16 384"', text)
        # The other two documented §4B reclaim primitives (same §4D oracle) run
        # with the write path, before the closed-path 112477 arms.
        self.assertIn('run_cmd "race 6 2 pressureios"', text)
        self.assertIn('run_cmd "race 6 2 maphold"', text)
        self.assertLess(text.index('run_cmd "race 8 2 noCopyDrain 16 384"'),
                        text.index('run_cmd "iosclirace secs=12'))
        self.assertLess(text.index('run_cmd "race 6 2 pressureios"'),
                        text.index('run_cmd "iosclirace secs=12'))
        self.assertLess(text.index('run_cmd "race 6 2 maphold"'),
                        text.index('run_cmd "iosclirace secs=12'))
        # An independent end-state uid check after the kern-write arms: the
        # `uid0` arm runs before them, so this is the one that confirms an
        # elevation from any attack arm (and sits above the closed-path arms).
        self.assertGreaterEqual(text.count('run_cmd "id"'), 2)
        self.assertLess(text.rindex('run_cmd "id"'),
                        text.index('run_cmd "iosclirace secs=12'))
        self.assertGreater(text.rindex('run_cmd "id"'),
                           text.index('run_cmd "race 6 2 maphold"'))

    def test_watcher_falls_back_to_lan_when_loopback_forwarder_stalls(self):
        # The :2224 USB forwarder can stay stale while the phone is reachable
        # (2026-11-11: it kept LISTENing while the device was gone). A silently
        # lost unlock window is the worst outcome, so the watcher must try LAN
        # discovery once per round before giving up on the round.
        text = self.SCRIPT.read_text()
        self.assertIn('HOST="${SPBY_HOST:-127.0.0.1}"', text)
        self.assertIn('--host "$HOST"', text)
        self.assertIn("discover", text)
        self.assertIn("loopback forwarder stale", text)

    def test_every_battery_arm_maps_to_a_dispatch_case(self):
        # A arm whose command word the helper no longer implements answers
        # "builtin: unknown command '<word>'", which the log would report as a
        # clean run. Pin the shell arms against the helper's dispatch table so a
        # rename on either side fails here instead of on the phone.
        import re
        shell = self.SCRIPT.read_text()
        helper = (REPO / "JBApp" / "SSHServer.swift").read_text()
        words = re.findall(r'^\s*run_cmd\s+"([^"\s]+)', shell, re.M)
        self.assertGreaterEqual(len(words), 10)
        cases = set(re.findall(r'^ {8}case "([^"]+)":', helper, re.M))
        self.assertTrue(cases, "dispatch table not found in SSHServer.swift")
        for w in words:
            with self.subTest(word=w):
                self.assertIn(w, cases)


class ShellDriverTimeoutTests(unittest.TestCase):
    """`spby_remote.py run` takes the SSH read timeout as `--timeout N`.

    A bare numeric positional after the remote command (e.g.
    `run "$1" "${2:-60}"`) is joined into the command string, so the timeout
    silently stays at its 120 s floor and the driver's own budget is ignored
    (`lab/run_h1_campaign.sh` did exactly this, defeating the very
    timeout-budgeting it exists for). The timeout must be a `--timeout` flag,
    as every other driver already passes it.
    """

    LAB = REPO / "lab"
    # A numeric / arithmetic / parameter-expansion token directly after the
    # quoted remote command, i.e. a positional where `--timeout` was intended.
    BAD = [
        re.compile(r'\brun\s+"\$1"\s+"\$\{?[0-9]'),        # run "$1" "${2:-60}"
        re.compile(r'\brun\s+"[^"]*"\s+\$\(\('),           # run "…" $((…))
        re.compile(r'\brun\s+"[^"]*"\s+"\$\{?[0-9]'),      # run "…" "${…}"
        # run "…" 60, but not a redirect (`2>&1`, `2>>log`, `2>/dev/null`)
        re.compile(r'\brun\s+"[^"]*"\s+[0-9]+\b(?!\s*>)'),
    ]

    def test_no_driver_passes_timeout_as_a_positional(self):
        files = sorted(self.LAB.glob("*.sh"))
        self.assertTrue(files, "no lab/*.sh drivers found")
        checked = 0
        for sh in files:
            text = sh.read_text().replace("\\\n", " ")  # join continuations
            for n, line in enumerate(text.splitlines(), 1):
                if "spby_remote.py" not in line or " run " not in line:
                    continue
                checked += 1
                for rx in self.BAD:
                    m = rx.search(line)
                    if m is not None:
                        self.fail(
                            f"{sh.name}:{n}: timeout passed positionally "
                            f"({m.group(0)!r}); use `--timeout N` before `run`")
        # The tracked watcher always invokes `spby_remote.py run`, so a scan of
        # zero calls would mean the drivers moved and this check went vacuous.
        self.assertGreaterEqual(checked, 1)


class ShadingProbeParityTests(unittest.TestCase):
    """`ShadingProbe.c` must not report its own fake-page fill as an OOB write.

    `spby_shading_112611()` fills the fake page (even 8-byte slots -> blended-zero
    signature, odd slots -> address diversity) and then sets
    `oob_confirmed = (changed > 0)`. The shipped verifier recomputed every slot
    with the address-diversity variant, so all even slots mismatched the blended
    fill and `oob_confirmed` was deterministically true. This compiles and runs
    the host C regression (deterministic ptrauth stubs) that pins the shared
    parity-aware helper used by both the filler and the verifier.
    """

    C_TEST = KC / "shading_probe_parity_test.c"

    def test_fake_page_verifier_matches_the_documented_fill(self):
        import shutil
        import subprocess
        import tempfile

        cc = shutil.which("clang") or shutil.which("cc")
        if cc is None:
            self.skipTest("no C compiler available")
        with tempfile.TemporaryDirectory() as td:
            exe = str(Path(td) / "sp_parity")
            build = subprocess.run(
                [cc, "-I", str(REPO), "-O0", "-o", exe, str(self.C_TEST)],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertIn("PASS", run.stdout)
            self.assertEqual(run.returncode, 0,
                             run.stdout + run.stderr)


class BatteryVerdictTests(unittest.TestCase):
    """`lab/battery_verdict.py` must not turn noise into a primitive claim.

    The standing verdict is "no kernel read, no kernel write, no uid 0", so the
    adjudicator has to be conservative: only a recognisable uid-0 / code-exec /
    panic line may be a HIT, a dead SSH link must read as
    ERROR rather than as a fact dump, and a clean arm's own wording (e.g.
    "survived: no panic") must not trip the panic rule.

    The 112611 arm's `bytes=N first=+0x…` line ("CoreGraphics wrote our fake
    page") is a *userspace* signal that fires on every run, so it is NOTABLE,
    not a HIT -- otherwise the battery would report "PRIMITIVE CLAIMED" every
    time. Its endgame (`CODE EXECUTION CONFIRMED` / `uid=0`) stays a HIT.
    """

    @staticmethod
    def _log(*sections):
        out = []
        for label, body in sections:
            out.append(f"--- {label} ---")
            out.append(body)
        return "\n".join(out) + "\n"

    def test_uid_zero_is_a_hit(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("uid0", "uid 501 → 0 — the ucred patch is live")))
        self.assertEqual(rep["hits"], 1)
        self.assertEqual(rep["sections"][0]["status"], "HIT")

    def test_uid_501_is_not_a_hit(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(("id", "uid=501(spby) gid=501 groups=501")))
        self.assertEqual(rep["hits"], 0)

    def test_no_panic_wording_is_not_a_panic(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("iosclirace", "  survived: no panic. The race did not fire "
                           "in this window;")))
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(rep["sections"][0]["status"], "NEGATIVE")

    def test_transport_failure_is_error_not_info(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("id", "kex_exchange_identification: read: Connection reset by peer")))
        self.assertEqual(rep["sections"][0]["status"], "ERROR")

    def test_unknown_command_is_error_not_a_clean_verdict(self):
        # A renamed/removed battery command makes the helper print
        # "builtin: unknown command '<word>'". That must not be reported as a
        # clean run: the arm did not run.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("dnnotify 20 4",
             "builtin: unknown command 'dnnotify' (try 'help')")))
        self.assertEqual(rep["sections"][0]["status"], "ERROR")
        self.assertNotIn("standing verdict stands", m.render(rep))

    def test_only_the_latest_run_is_adjudicated(self):
        # The watcher appends every run to one log (and restarts happen), so a
        # prior run's HIT must not leak into the verdict for a later clean run.
        m = _load("battery_verdict")
        text = (
            "==== oracle run 2026-11-11 03:00:00 ====\n"
            "--- race 8 2 noCopyDrain 16 384 ---\n"
            "     §4D pages: canary=1 structured=4 other=0 of 4\n"
            "==== battery verdict 2026-11-11 03:05:00 ====\n"
            "verdict: PRIMITIVE CLAIMED — inspect every HIT before believing it\n"
            "==== oracle run 2026-11-11 04:00:00 ====\n"
            "--- race 8 2 noCopyDrain 16 384 ---\n"
            "     §4D pages: canary=1 structured=0 other=0 of 1\n"
            "   §4E: no hits yet — write path armed\n")
        rep = m.adjudicate(text)
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(len(rep["sections"]), 1)
        self.assertEqual(rep["sections"][0]["status"], "NEGATIVE")

    def test_hit_survives_a_mid_arm_transport_drop(self):
        # A primitive marker is evidence the moment it arrives. If the link
        # drops after the helper printed it, the section holds both the marker
        # and a transport string; it must read HIT, not ERROR (which the verdict
        # reports as "did not run to completion" and would discard the hit).
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "     §4D pages: canary=1 structured=3 other=0 of 4\n"
             "ssh: command timed out")))
        self.assertEqual(rep["sections"][0]["status"], "HIT")
        self.assertEqual(rep["hits"], 1)
        self.assertIn("PRIMITIVE CLAIMED", m.render(rep))

    def test_arm_refusal_reads_error_not_clean(self):
        # A DMA preflight failure means the arm never exercised its path. That
        # must not be reported as a clean "standing verdict stands": the `race`
        # kern-write arm could refuse and the battery would still imply the
        # write path was tested. Reads ERROR, like a transport failure.
        m = _load("battery_verdict")
        for body in (
            "race — §4C/§6 campaign on-device (iterations 8, rounds 2, mode noCopyDrain)\n"
            "  REFUSED: real DMA preflight failed — no MTLDevice\n"
            "  (no stub AppDmaClient fallback; fix client or mode)",
            "jrace — §4B/§4E JPEG campaign (iterations 4, rounds 2, mode dontneed-dst)\n"
            "  preflight failed: Fault(reason: \"JPEG session start refused\")",
            "race — §4C/§6 campaign on-device\n  core failed: fireRead aborted",
        ):
            rep = m.adjudicate(self._log(("race 8 2 noCopyDrain 16 384", body)))
            self.assertEqual(rep["sections"][0]["status"], "ERROR", body[:40])
            self.assertEqual(rep["hits"], 0)
            self.assertIn("did not run to completion", m.render(rep))

    def test_preflight_ok_is_not_error(self):
        # The success wording (`preflight OK`) must not trip the refusal rule.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "  fire path: metal-blit-agx — preflight OK (formation noCopyDrain)\n"
             "     §4D pages: canary=1 structured=0 other=0 of 1\n"
             "   §4E: no hits yet — write path armed")))
        self.assertEqual(rep["sections"][0]["status"], "NEGATIVE")
        self.assertIn("standing verdict stands", m.render(rep))

    def test_112611_cg_page_write_is_notable_not_a_primitive_hit(self):
        # The real on-device 112611 section (2026-11-11, current build). The
        # `bytes=N first=+0x…` line means in-process CoreGraphics wrote the
        # app's OWN fake page -- a userspace OOB-write signal, not kernel R/W,
        # and it fires on every run (8/8). It must read NOTABLE, and the battery
        # must NOT report a primitive claim for it.
        m = _load("battery_verdict")
        body = (
            "112611 — CVE-2026-112611 exploit chain\n"
            "pdf=2994b page=0x121ec8000 tried=1 exec=no pac_sigill=no uid=501 "
            "fault_addr=0xc000000001034885\n"
            "fault caught but callback did not fire (fake page not reached)\n"
            "  fault_page=0x0000000121ec8000 bytes=1 first=+0x20\n"
            "  sample: 006d480301000000c06d480301000000c06d480301000000c06d48")
        rep = m.adjudicate(self._log(
            ("112611 (CG Type-5 OOB write -> fake-page callback; verifier-FP fix in situ)", body)))
        self.assertEqual(rep["sections"][0]["status"], "NOTABLE")
        self.assertEqual(rep["hits"], 0)
        self.assertIn("standing verdict stands", m.render(rep))
        self.assertNotIn("PRIMITIVE CLAIMED", m.render(rep))

    def test_112611_code_execution_is_still_a_hit(self):
        # The arm's endgame still overturns the verdict: a fired callback or a
        # uid-0 result must stay a HIT even though the page-write line is not.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("112611", "112611 — CVE-2026-112611 exploit chain\n"
                       "★★★ CODE EXECUTION CONFIRMED ★★★\n"
                       "  sp_privilege_callback() fired\n"
                       "  fault_page=0x0000000121ec8000 bytes=1 first=+0x20")))
        self.assertEqual(rep["hits"], 1)
        self.assertEqual(rep["sections"][0]["status"], "HIT")
        self.assertIn("PRIMITIVE CLAIMED", m.render(rep))

    def test_112611_uid_zero_is_a_hit(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("112611", "  uid=0 ← setuid(0) succeeded — ROOT ACHIEVED via 112611 direct path")))
        self.assertEqual(rep["hits"], 1)

    def test_map_ok_nonzero_is_notable_not_hit(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("iokmap 20 4", "  map ok=3 fail=7 head_reachable=3\n  survived=yes")))
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(rep["sections"][0]["status"], "NOTABLE")

    def test_double_close_both_took_client_is_notable(self):
        m = _load("battery_verdict")
        hit = self._log(
            ("iosclirace double",
             "  racing double-close cycles: 40, successful closes: 80"))
        rep = m.adjudicate(hit)
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(rep["sections"][0]["status"], "NOTABLE")

        normal = self._log(
            ("iosclirace double",
             "  racing double-close cycles: 40, successful closes: 40"))
        rep = m.adjudicate(normal)
        self.assertNotEqual(rep["sections"][0]["status"], "NOTABLE")

    def test_stable_same_offset_is_a_hit(self):
        # The only kread-candidate marker. No current battery arm emits it (the
        # decmpfs leak oracle is exhausted: stable-same-offset=0 across 3/4/8-
        # sample runs), so this rule is defensive — but it must stay live so a
        # future arm producing it is never read as a negative.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("krwprep leak 3",
             "leak samples=3 kernel-shaped-qwords=2 stable-same-offset=0\n"
             "leak verdict: unstable/absent; kread gate remains CLOSED")))
        self.assertEqual(rep["hits"], 0)
        rep2 = m.adjudicate(self._log(
            ("krwprep leak 3",
             "leak samples=3 kernel-shaped-qwords=2 stable-same-offset=2")))
        self.assertEqual(rep2["sections"][0]["status"], "HIT")

    def test_structural_page_is_a_hit(self):
        # `race` (§4C/§4D) is the only designed kernel-write path. Its milestone
        # is a structural page (device wrote PTE bytes into a page we map):
        # `§4D pages: canary=N structured=M others=K of P` with M>0.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "   §4D pages: canary=1 structured=2 other=0 of 4\n"
             "   §4D wide readback: 2 structured page(s) total; peak 2/4 in one trial")))
        self.assertEqual(rep["sections"][0]["status"], "HIT")

    def test_wide_readback_hit_in_an_earlier_trial_is_a_hit(self):
        # The per-page `§4D pages:` line is emitted for only the LAST trial, so a
        # structured page found in an earlier trial survives only in the wide
        # aggregate line. If the last trial is clean, the per-page line reads
        # `structured=0` (a NEGATIVE marker) and the aggregate is the sole hit
        # evidence -- it must be a HIT (this is the exact case the §4D wide
        # readback scan was built to catch).
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "  fire path: metal-blit-agx — preflight OK (formation noCopyDrain)\n"
             "     §4D wide readback: 1 structured page(s) total; peak 1/16 in one trial\n"
             "        §4D pages: canary=16 structured=0 other=0 of 16\n"
             "   — per-trial log @ delta=0.0 (16 rows) —\n"
             "   trial 1: verdict=pte pte_structured=false sleep=0.0s duration=0.1s\n"
             "   delta=0.0: hits=0/16 verdicts(canary=14 pte=2)\n"
             "   §4E: no hits yet — write path armed, waiting for pte-structured hit to fire")))
        self.assertEqual(rep["sections"][0]["status"], "HIT")
        self.assertEqual(rep["hits"], 1)
        self.assertIn("PRIMITIVE CLAIMED", m.render(rep))

    def test_wide_readback_zero_is_not_a_hit(self):
        # The same aggregate line with 0 structured pages is a clean marker and
        # must not trip the new rule.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "   §4D wide readback: 0 structured page(s) total; peak 0/16 in one trial\n"
             "      §4D pages: canary=16 structured=0 other=0 of 16\n"
             "   §4E: no hits yet — write path armed")))
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(rep["sections"][0]["status"], "NEGATIVE")

    def test_pa_leak_sample_is_a_hit(self):
        # PAs are extracted only from structured pages, so a non-empty sample is
        # hit evidence even if the aggregate line were truncated.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "     PA leak sample: 0xfffffff00a215e24 0xfffffff00a215e40")))
        self.assertEqual(rep["sections"][0]["status"], "HIT")

    def test_pte_structured_trial_hit_and_clean(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "   trial 1: verdict=pte pte_structured=true sleep=0.0 duration=0.2")))
        self.assertEqual(rep["sections"][0]["status"], "HIT")
        clean = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "   §4D pages: canary=1 structured=0 other=0 of 1\n"
             "   §4E: no hits yet — write path armed, waiting for pte-structured hit to fire")))
        self.assertEqual(clean["sections"][0]["status"], "NEGATIVE")

    def test_write_fired_without_elevation_is_notable(self):
        # A hostile DMA write that did not land the ucred patch is a question,
        # not a root: it must read NOTABLE, never HIT and never a clean negative.
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("race 8 2 noCopyDrain 16 384",
             "   §4E: 1 elevation attempt(s), 1 PTE pivot(s) built, 1 write(s) fired, uid unchanged")))
        self.assertEqual(rep["sections"][0]["status"], "NOTABLE")

    def test_missing_arms_are_reported(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(("uid0", "still uid 501")),
                           expected=["uid0", "dnnotify 20 4"])
        self.assertEqual(rep["missing"], ["dnnotify 20 4"])

    def test_clean_battery_keeps_the_standing_verdict(self):
        m = _load("battery_verdict")
        rep = m.adjudicate(self._log(
            ("id", "uid=501(spby) gid=501 groups=501"),
            ("ipc1race 20 4", "  entry-table grows completed=3 rounds=40\n"
                              "  survived=yes  (no kernel abort observed this run)"),
            ("112611", "no fault — trigger did not fire on this build/version")),
            expected=["id", "ipc1race 20 4", "112611"])
        self.assertEqual(rep["hits"], 0)
        self.assertEqual(rep["missing"], [])
        self.assertIn("standing verdict stands", m.render(rep))


class ClassifierHitPathTests(unittest.TestCase):
    """`classify_84495_crash.py` has only ever seen negatives in-repo.

    A broken hit path would read a real 84495 panic as `no-candidate-range` —
    a silent false negative, the worst failure mode for the device oracle. These
    tests synthesise panic reports that land in each static range and pin the
    verdict + precedence.
    """

    SLIDE = 0x3E24C000
    # Minimal stand-in: in-range addresses never reach func_index, and the
    # outside-core case only needs an empty function map.
    INDEX = {"meta": {"text_lo": 0xFFFFFFF007004000,
                      "text_hi": 0xFFFFFFF00B000000,
                      "kernel_a": "24A446", "kernel_b": "24B119"},
             "a": {}, "b": {}}

    def _classify(self, static_pc):
        import tempfile
        m = _load("classify_84495_crash")
        rt = static_pc + self.SLIDE
        text = (
            '{"bug_type":"210","os_version":"iPhone OS 27.0.1 (24A446)",'
            '"timestamp":"t"}\n{\n'
            # Real newlines, not literal `\\n`: `RE_PC`/`RE_CALLER` anchor on `\b`,
            # so a preceding 'n' would suppress the match and silently move these
            # addresses onto a different role.
            '  "panicString" : "panic(cpu 0 caller 0x%x): cb\n'
            'KernelCache slide: 0x%x\nKernelCache base: 0x%x\n'
            'at pc 0x%x\ncaller 0x%x\n",\n'
            '  "product" : "iPhone14,6"\n}\n'
            % (rt, self.SLIDE, static_pc, rt, rt))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "synth.ips"
            p.write_text(text)
            return m.classify_file(self.INDEX, str(p))

    def test_h1_pc_is_a_84495_hit(self):
        lo = 0xFFFFFFF00A215E24
        rec = self._classify(lo + 0x1C)
        self.assertEqual(rec["verdict"], "HIT-84495")
        self.assertEqual(rec["hit"], "_ipc_port_dnnotify")

    def test_h2_pc_is_a_84495_hit(self):
        lo = 0xFFFFFFF00AA064C4
        rec = self._classify(lo + 0x40)
        self.assertEqual(rec["verdict"], "HIT-84495")
        self.assertEqual(rec["hit"], "IOSKMapper::free")

    def test_112507_band_wins_its_own_label(self):
        rec = self._classify(0xFFFFFFF00A21482C + 0x10)
        self.assertEqual(rec["verdict"], "112507-class")

    def test_112477_null_lock_frame(self):
        rec = self._classify(0xFFFFFFF00A24A014)
        self.assertEqual(rec["verdict"], "112477-class")

    def test_112477_lck_only_in_backtrace_is_not_112477(self):
        # `112477-null-lock` is the *generic* `lck_mtx_lock` function. Matched on a
        # non-PC frame it would re-label any DART/GPU panic that merely holds a
        # mutex; only the faulting PC is a 112477 marker (the real 11-07 panic had
        # lck_mtx_lock as its pc). A panic whose pc is elsewhere and whose only
        # backtrace hit is lck_mtx_lock must read no-candidate-range.
        import tempfile
        m = _load("classify_84495_crash")
        pc = 0xFFFFFFF00AA7B358           # core text, not a candidate range
        lr = 0xFFFFFFF00A24A014           # lck_mtx_lock, non-PC frame only
        text = (
            '{"bug_type":"210","os_version":"iPhone OS 27.0.1 (24A446)",'
            '"timestamp":"t"}\n{\n'
            '  "panicString" : "panic(cpu 0 caller 0x%x): cb\n'
            'KernelCache slide: 0x%x\nKernelCache base: 0x%x\n'
            'at pc 0x%x\ncaller 0x%x\nlr: 0x%x\n",\n'
            '  "product" : "iPhone14,6"\n}\n'
            % (pc + self.SLIDE, self.SLIDE, pc, pc + self.SLIDE,
               pc + self.SLIDE, lr + self.SLIDE))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dart.ips"
            p.write_text(text)
            rec = m.classify_file(self.INDEX, str(p))
        self.assertEqual(rec["verdict"], "no-candidate-range")

    def test_outside_core_text_is_not_a_hit(self):
        rec = self._classify(0xFFFFFFF001000000)
        self.assertEqual(rec["verdict"], "no-candidate-range")

    def test_missing_slide_is_unparseable(self):
        import tempfile
        m = _load("classify_84495_crash")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "noslide.ips"
            p.write_text('{\n  "panicString" : "panic(cpu 0): x\\n",\n'
                         '  "product" : "iPhone14,6"\n}\n')
            rec = m.classify_file(self.INDEX, str(p))
        self.assertEqual(rec["verdict"], "unparseable")


class StoreShapeTaggingTests(unittest.TestCase):
    """Pins the three store-scan defect fixes (B8/B9/B10).

    * B8: a comparison's operands must count as reads (capstone marks cmp's
      first operand WRITE because it is a subs alias), otherwise no bound is
      ever seen on the index register.
    * B9: a callee only receives taint through the parameters it actually
      reads, otherwise a stale x2 (the ioctl data pointer) in a caller makes
      every `bl` result tainted.
    * B10: `ldr x1,[sp,#imm]` is a stack slot, not an object pointer; the MEM
      class must split by the load's base register.
    """

    def test_cmp_operand_is_a_read(self):
        h = _load("handler_scan")
        ins = next(h.MD.disasm(bytes.fromhex("1f0500f1"), 0x1000))  # cmp x8,#1
        self.assertIn(8, h._reads(ins))

    def test_mem_base_split_obj_vs_stack(self):
        c = _load("copyin_dst")
        md = c.Cs(c.CS_ARCH_ARM64, c.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        self.assertEqual(c._mem_base(next(md.disasm(
            bytes.fromhex("e10b40f9"), 0x1000))), "sp")        # ldr x1,[sp,#0x10]
        self.assertEqual(c._mem_base(next(md.disasm(
            bytes.fromhex("010940f9"), 0x1000))), "x8")        # ldr x1,[x8,#0x10]

    def test_param_mask_ignores_unread_registers(self):
        a = _load("ioctl_audit")
        md = a.MD
        insns = list(md.disasm(bytes.fromhex("e00301aa"), 0x1000))  # mov x0,x1
        self.assertEqual(a.param_mask(insns), 0x2)
        # mov w0,#1 ; bl #-4 ; ret  -> x0 written before use, no parameter read
        insns = list(md.disasm(bytes.fromhex("2000805200000094"),
                               0x1000))
        self.assertEqual(a.param_mask(insns), 0x0)

    def test_cfg_dominance_not_linear_order(self):
        c = _load("arm64_cfg")
        md = c.capstone.Cs(c.capstone.CS_ARCH_ARM64,
                           c.capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        # cbnz w0,+8 ; nop ; ret : 0x1004 must not dominate 0x1008
        insns = list(md.disasm(bytes.fromhex("400000351f2003d5c0035fd6"),
                               0x1000))
        order, blocks = c.build(insns, 0x1000, 0x100C)
        dom = c.dominators(order, blocks)
        idx = {a: i for i, a in enumerate(order)}
        self.assertTrue(c.dominates(dom, idx, 0x1000, 0x1008))
        self.assertFalse(c.dominates(dom, idx, 0x1004, 0x1008))


if __name__ == "__main__":
    unittest.main()
