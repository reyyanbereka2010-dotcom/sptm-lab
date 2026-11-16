#!/usr/bin/env python3
"""Dump the raw dart-pmp dapf-instance-0 blob as u32 words, annotated with
PA-like addresses, to pin the 52-byte entry layout."""
import os
import struct
from pathlib import Path
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lab.dapf_dump import parse_node_raw, walk

buf = Path('reports/recon-24A446/DeviceTree.24A446.dtree').read_bytes()
root, _ = parse_node_raw(buf, 0)
nodes = []
walk(root, nodes)
for node in nodes:
    p = node['props']
    if str(p.get('name', b''), errors='replace').rstrip('\x00') == 'dart-pmp':
        v = p['dapf-instance-0']
        print(f'dart-pmp: {len(v)} bytes ({len(v)//52} entries x 52)')
        for i in range(0, len(v), 4):
            n = min(4, (len(v)-i)//4)
            words = struct.unpack_from('<' + 'I'*n, v, i)
            print(f'@{i:4d}: ' + ' '.join(f'0x{w:08x}' for w in words))
