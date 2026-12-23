#!/usr/bin/env python3
"""Wrapper: run kext_lifetime_scan on an explicit A/B pair.

kext_lifetime_scan reads kext_delta_scan.A_PATH/B_PATH module globals, which have
no CLI flag; this sets them before invoking main(). Usage:
    _run_lifetime.py <out.json> <A> <B> [only]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kext_delta_scan as KDS
import kext_lifetime_scan as KLS

outf, A, B = sys.argv[1], sys.argv[2], sys.argv[3]
KDS.A_PATH = A
KDS.B_PATH = B
KLS.A_PATH = A
KLS.B_PATH = B
sys.argv = [sys.argv[0], outf] + sys.argv[4:]
KLS.main()
