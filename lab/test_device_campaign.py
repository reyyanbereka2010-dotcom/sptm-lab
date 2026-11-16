#!/usr/bin/env python3
"""Unit test for lab/kc/device_campaign.py — the §4 campaign runner's pure layer.

No device, no SSH: every check here runs the plan table, the command renderer, the
output classifier, and the summary aggregator on synthetic inputs.  The point is
that the *decision* logic (what counts as a hit / panic / clean) is pinned before
any device time is spent.

  python3 lab/test_device_campaign.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "kc"))

import device_campaign as DC                                # noqa: E402


def test_plan_is_14_rows_in_priority_order():
    rows = DC.plan_rows()
    assert [r["n"] for r in rows] == list(range(1, 15)), [r["n"] for r in rows]


def test_row14_probes_ppm_provider():
    # G19 (F2/F3): the decisive device test is opening the ApplePPMCPMS provider;
    # drivable in HEAD via the generic `probe <name> -types` sweep (no new case).
    r14 = DC.plan_rows([14])[0]
    assert r14["cmds"] == ["probe ApplePPMCPMS -types"], r14["cmds"]
    assert r14["oracle"] == "status", r14["oracle"]


def test_row1_is_bare_svcscan_all():
    r1 = DC.plan_rows([1])[0]
    assert r1["cmds"] == ["svcscan all"], r1["cmds"]
    # the cap footgun: no numeric argument in the row-1 command
    assert not any(c.split()[0] == "svcscan" and len(c.split()) > 2
                   for c in r1["cmds"]), "row 1 must not carry a node cap"


def test_row13_is_detached():
    r13 = DC.plan_rows([13])[0]
    assert r13["detached"] is True
    assert any(c.startswith("ksysfuzz all") for c in r13["cmds"]), r13["cmds"]


def test_row13_polls_status_and_hits():
    # the runbook requires polling after the detached start; the hit log -- not
    # the start-of-thread reply -- is what the fuzz oracle reads.
    r13 = DC.plan_rows([13])[0]
    assert r13.get("post") == ["ksysfuzz status", "ksysfuzz hits"], r13.get("post")
    assert r13.get("settle", 0) > 0, r13.get("settle")


def test_seed_substitution():
    r13 = DC.plan_rows([13])[0]
    rendered = [DC.render_command(c, seed="0xdead") for c in r13["cmds"]]
    assert "ksysfuzz all 400 0 0xdead" in rendered, rendered
    # default seed when none given
    rendered0 = [DC.render_command(c) for c in r13["cmds"]]
    assert any("400 0 0x" in c for c in rendered0), rendered0


def test_classify_clean():
    v = DC.classify("selsweep: sel0 ok kIOReturnSuccess\nsel1 ok\n", 0, "status")
    assert v["verdict"] == "CLEAN", v


def test_classify_hit():
    v = DC.classify("ksysfuzz: OOB at fd 7 len 4096\n", 0, "fuzz")
    assert v["verdict"] == "HIT", v


def test_classify_panic():
    v = DC.classify("panic(cpu 2 caller 0x...): Kernel trap ...\n", 0, "race")
    assert v["verdict"] == "PANIC", v


def test_classify_error_on_nonzero_rc():
    v = DC.classify("could not open service\n", 3, "status")
    assert v["verdict"] == "ERROR", v


def test_classify_drop_candidate():
    v = DC.classify("Connection to 192.0.2.60 closed by remote host.\n", 255, "race")
    assert v["verdict"] == "DROP-CANDIDATE", v


def test_classify_hit_beats_panic():
    v = DC.classify("OOB then panic(cpu 0)\n", 0, "fuzz")
    assert v["verdict"] == "HIT", v


def test_classify_empty_is_dt_candidate():
    v = DC.classify("", 0, "status")
    assert v["verdict"] == "DT-CANDIDATE", v


def test_summary_aggregates():
    vs = [DC.classify("ok run\n", 0, "status"),
          DC.classify("OOB found\n", 0, "fuzz"),
          DC.classify("panic(cpu 1)\n", 0, "race")]
    s = DC.verdict_summary(vs)
    assert s["headline"] == "HIT", s
    assert s["hit_any"] and s["panic_any"], s
    assert s["counts"]["CLEAN"] == 1 and s["counts"]["HIT"] == 1, s


def test_summary_all_clean():
    vs = [DC.classify("ok\n", 0, "status") for _ in range(3)]
    s = DC.verdict_summary(vs)
    assert s["headline"] == "CLEAN" and not s["hit_any"], s


def test_plan_json_dumps_and_returns_without_device():
    # `--plan-json` must be a pure host-side dump: it writes the plan and returns
    # WITHOUT falling through into the on-device campaign (a "dump the plan" call
    # must never launch fuzzing, nor hang in per-command discovery when offline).
    import json
    import tempfile
    orig_argv = sys.argv
    orig_run = DC.run_via_spby

    def _boom(*a, **k):
        raise AssertionError("campaign ran a device command off --plan-json")

    DC.run_via_spby = _boom
    try:
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "plan.json")
            sys.argv = ["device_campaign.py", "--plan-json", out]
            DC.main()          # must return, not run the campaign
            data = json.load(open(out))
            assert [r["n"] for r in data] == list(range(1, 15)), data
    finally:
        sys.argv = orig_argv
        DC.run_via_spby = orig_run


def test_classify_banner_marker_is_not_a_hit():
    # 2026-11-16 campaign row 4: "PoC F1OOB" in the tool banner read as OOB.
    v = DC.classify("f1test — IOSurface compressed-plane 32-bit wrap (PoC F1OOB)\n"
                    "verdict: wrap ACCEPTED, ctrlw rejected (yes)\n", 0, "status")
    assert v["verdict"] == "CLEAN", v


def test_classify_survived_line_is_not_a_panic():
    # row 10: "survived (no panic this window)" read as PANIC.
    v = DC.classify("imfrace5: 200 round(s)\n"
                    "  sel15 kr histogram: 0xe00002bc=1600\n"
                    "  uid=501 — survived (no panic this window)\n", 0, "race")
    assert v["verdict"] == "CLEAN", v


def test_classify_note_and_help_lines_are_not_markers():
    # row 11/13: "note: a hit is a panic/brk" and the ksysfuzz help line.
    v1 = DC.classify("ipc1race — entry-table grow race → request-table OOB index\n"
                     "  target A/24A446 oracle: panic PC in 0xfffffff00a214000\n"
                     "  survived=yes  (no kernel abort observed this run)\n"
                     "  note: a hit is a panic/brk, not a userspace kr. After reboot run\n"
                     "        `portcount` for the IPC table state and capture the panic log\n"
                     "        from the device console (the in-process state is gone).\n", 0, "race")
    v2 = DC.classify("ksysfuzz started mode=all\n"
                     "  after a panic reboot the culprit batch is in "
                     ".../ksysfuzz_journal.bin.prev\n", 0, "fuzz")
    assert v1["verdict"] == "CLEAN", v1
    assert v2["verdict"] == "CLEAN", v2


def test_classify_zero_counters_are_not_hits_nonzero_are():
    # row 13 status: "oob=0 weak_overrun=0 userfault=0" read as overrun HIT.
    assert DC.classify("  oob=0 weak_overrun=0 userfault=0 slow_calls=0\n",
                       0, "fuzz")["verdict"] == "CLEAN"
    v = DC.classify("  oob=3 weak_overrun=0 userfault=0\n", 0, "fuzz")
    assert v["verdict"] == "HIT", v
    # weak_overrun>N is also a hit even though \boverrun\b cannot match it
    v = DC.classify("  oob=0 weak_overrun=2 userfault=0\n", 0, "fuzz")
    assert v["verdict"] == "HIT", v


def test_classify_word_boundary_real_hits_still_fire():
    assert DC.classify("ksysfuzz: OOB at fd 7 len 4096\n", 0,
                       "fuzz")["verdict"] == "HIT"
    assert DC.classify("panic(cpu 2 caller 0x...): Kernel trap\n", 0,
                       "race")["verdict"] == "PANIC"


def test_spby_run_argv_forwards_timeout():
    argv = DC.spby_run_argv("selsweep secs=90", 300, host="192.0.2.30")
    assert "--timeout" in argv and argv[argv.index("--timeout") + 1] == "300", argv
    assert "--host" in argv and argv[argv.index("--host") + 1] == "192.0.2.30", argv


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    bad = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:
            bad += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"\n{len(tests) - bad}/{len(tests)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
