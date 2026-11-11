#!/usr/bin/env python3
"""Regression tests for lab/spby_remote.py discovery.

`discover()` used to seed its candidate list with the host's *own* LAN
address: `local_subnets()` excluded only the literal `127.0.0.1`, so every
private /24 of this Mac expanded to include the Mac's own IP.  Because a
local forwarder (`iproxy`) binds `*:PORT`, a TCP probe of the host's own
address succeeds against the local forwarder, so `discover()` reported the
Mac as the device and cached it as `last_ip`; `wait` then printed
`up: <mac>:2224` and returned immediately with no device attached.

The fix excludes the host's own addresses (and keeps the loopback /24 out of
the subnets so no 127.0.0.0/24 host is probed) while still honouring an
explicit `--host`.
"""

import time
import unittest
from unittest.mock import patch

from lab import spby_remote as S


class DiscoveryCandidateTests(unittest.TestCase):
    def test_host_own_address_is_not_a_candidate(self):
        cands = S.discovery_candidates("192.0.2.10", ["192.0.2.0/24"],
                                       {"192.0.2.10", "127.0.0.1"})
        self.assertNotIn("192.0.2.10", cands)
        self.assertNotIn("127.0.0.1", cands)
        self.assertIn("192.0.2.1", cands)

    def test_cached_non_own_ip_is_kept_and_tried_first(self):
        cands = S.discovery_candidates("192.0.2.99", ["192.0.2.0/24"],
                                       {"192.0.2.10"})
        self.assertEqual(cands[0], "192.0.2.99")

    def test_cached_own_ip_is_dropped(self):
        self.assertEqual(S.discovery_candidates("192.0.2.10", [],
                                                {"192.0.2.10"}), [])

    def test_loopback_network_is_not_expanded(self):
        with patch.object(S.subprocess, "run") as run:
            run.return_value.stdout = (
                "lo0: flags=8049\n"
                "\tinet 127.0.0.1 netmask 0xff000000\n"
                "en0: flags=8863\n"
                "\tinet 192.0.2.10 netmask 0xffffff00\n")
            nets, own = S.local_addresses()
        self.assertEqual(nets, ["192.0.2.0/24"])
        self.assertIn("127.0.0.1", own)
        self.assertIn("192.0.2.10", own)

    def test_discover_ignores_own_address_even_when_port_is_open(self):
        """The regression proper: only the Mac's own IP answers, so the honest
        answer is 'no device', not the Mac."""
        with patch.object(S, "load_state", return_value={"last_ip": "192.0.2.10"}), \
             patch.object(S, "local_addresses",
                          return_value=(["192.0.2.0/24"], {"192.0.2.10"})), \
             patch.object(S, "_port_open",
                          side_effect=lambda ip, *a, **k: ip == "192.0.2.10"):
            self.assertEqual(S.discover(1.0), [])

    def test_slow_subnet_does_not_raise(self):
        # A slow/filtered /24 must not raise cf.TimeoutError out of discover():
        # the watcher's LAN fallback runs `discover --timeout 5 2>/dev/null`, so
        # an exception would be invisible and the fallback silently skipped.
        def slow_open(ip, *a, **k):
            time.sleep(0.2)
            return False

        with patch.object(S, "load_state", return_value={"last_ip": None}), \
             patch.object(S, "local_addresses",
                          return_value=(["192.0.2.0/24"], {"192.0.2.10"})), \
             patch.object(S, "_port_open", side_effect=slow_open):
            self.assertEqual(S.discover(0.05), [])

    def test_slow_subnet_still_returns_a_fast_answer(self):
        # A candidate that answers before the timeout is reported even if other
        # probes are still running when it elapses.
        def mixed_open(ip, *a, **k):
            if ip == "192.0.2.99":
                return True
            time.sleep(0.3)
            return False

        with patch.object(S, "load_state", return_value={"last_ip": None}), \
             patch.object(S, "local_addresses",
                          return_value=(["192.0.2.0/24"], {"192.0.2.10"})), \
             patch.object(S, "_port_open", side_effect=mixed_open):
            self.assertEqual(S.discover(0.1), ["192.0.2.99"])


if __name__ == "__main__":
    unittest.main()
