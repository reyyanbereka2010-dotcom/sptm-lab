#!/usr/bin/env python3
"""
[INPUT]: the 24A446 fileset kernelcache via lab/kc/kcfileset.load_kernel; raw
         struct parsing only (no device, no network).
[OUTPUT]: a structural map of com.apple.IOTextEncryptionFamily — segments,
          sections, LC_SYMTAB nlist symbols when present, __cstring inventory,
          and ADRP+ADD xref sites for a set of caller-supplied VAs. This names
          the crypter registration table and the per-file create callback that
          mremap_encrypted() reaches through text_crypter_create().
[POS]: one-shot recon for the IPA-decryption lane. It answers "which function in
       the code-decryption kext decides whether a given vnode may be decrypted",
       which is the only remaining gate between the hotd0g fid= token and a
       plaintext __TEXT dump. Sibling of lab/kc/adrp_add_scan.py, scoped to one
       kext and to string xrefs instead of the whole image.
"""
import struct
import sys

sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')

from kcfileset import load_kernel          # noqa: E402
from funcstarts import decode as fs_decode  # noqa: E402

KC = '/path/to/sptm-lab/lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'
KEXT = 'com.apple.IOTextEncryptionFamily'


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def u64(d, o):
    return struct.unpack_from('<Q', d, o)[0]


def main():
    data, ks = load_kernel(KC)
    k = ks[KEXT]
    print(f'{KEXT}: base_va={k.base_va:#x} base_off={k.base_off:#x}')
    for seg, vmaddr, vmsize, fo, fs in k.segments:
        print(f'  seg {seg:<16} va={vmaddr:#x} vsz={vmsize:#x} fo={fo:#x} fsz={fs:#x}')

    text = None
    for seg, sn, addr, sz, fo in k.sections:
        if sn == '__text':
            text = (seg, sn, addr, sz, fo)
    if text is None:
        raise SystemExit('no __text section in this kext')
    cstr = k.section('__TEXT', '__cstring') or k.section('__TEXT_EXEC', '__cstring')
    const = k.section('__DATA_CONST', '__const') or k.section('__DATA', '__const')
    print(f'\n__text     va={text[2]:#x} sz={text[3]:#x} fo={text[4]:#x}')
    if cstr:
        print(f'__cstring  va={cstr[2]:#x} sz={cstr[3]:#x} fo={cstr[4]:#x}')
    if const:
        print(f'__const    va={const[2]:#x} sz={const[3]:#x} fo={const[4]:#x}')

    # nlist symbols, if the kext kept a symtab
    syms = []
    ncmds = u32(data, k.base_off + 16)
    off = k.base_off + 32
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x2:  # LC_SYMTAB
            symoff, nsyms = u32(data, off + 8), u32(data, off + 12)
            stroff = u32(data, off + 16)
            print(f'\nLC_SYMTAB symoff={symoff:#x} nsyms={nsyms} stroff={stroff:#x}')
            for i in range(nsyms):
                so = symoff + i * 16
                n_strx = u32(data, so)
                n_type = data[so + 4]
                n_sect = data[so + 5]
                n_desc = struct.unpack_from('<H', data, so + 6)[0]
                n_value = u64(data, so + 8)
                nm = data[stroff + n_strx:].split(b'\0')[0].decode('utf-8', 'replace')
                syms.append(nm)
                print(f'  {n_value:#018x} type={n_type:#x} sect={n_sect} {nm}')
        off += size
    if not syms:
        print('\nLC_SYMTAB: none (stripped)')

    # cstring inventory, filtered to the words that matter for this lane
    print('\n--- __cstring hits ---')
    keys = ('crypt', 'Crypt', 'unfree', 'null', 'priv', 'Fair', 'fair', 'sinf',
            'decrypt', 'Decrypt', 'protect', 'Protect', 'vnode', 'proc')
    if cstr:
        cva, csz, cfo = cstr[2], cstr[3], cstr[4]
        blob = data[cfo:cfo + csz]
        p = 0
        while p < len(blob):
            q = blob.find(b'\0', p)
            if q < 0:
                break
            s = blob[p:q]
            if s and any(w.encode() in s for w in keys):
                print(f'  {cva + p:#x}  {s.decode("utf-8", "replace")}')
            p = q + 1

    # function starts
    nm, text_base, starts = fs_decode(data, KEXT)
    starts = sorted(starts)
    print(f'\nfunction starts: {len(starts)}  first={starts[0]:#x} last={starts[-1]:#x}')

    # xref scan for caller-named VAs
    for spec in sys.argv[1:]:
        target = int(spec, 0)
        print(f'\n--- xrefs to {target:#x} ---')
        tfo = text[4]
        tva = text[2]
        tsz = text[3]
        code = data[tfo:tfo + tsz]
        words = struct.unpack_from(f'<{len(code) // 4}I', data, tfo)
        pages = {}
        for i, w in enumerate(words):
            pc = tva + i * 4
            if (w & 0x9F000000) == 0x90000000:
                immlo = (w >> 29) & 3
                immhi = (w >> 5) & 0x7ffff
                imm = (immhi << 2) | immlo
                if imm & (1 << 20):
                    imm -= 1 << 21
                pages[w & 0x1f] = (pc & ~0xfff) + (imm << 12)
                continue
            # ADD (imm) xD, xN, #imm  /  LDR (unsigned) xD, [xN, #imm]
            rd = w & 0x1f
            rn = (w >> 5) & 0x1f
            if rn not in pages:
                continue
            base = pages[rn]
            if (w & 0x7F000000) == 0x11000000:      # add imm
                sh = (w >> 22) & 1
                imm = ((w >> 10) & 0xfff) << (12 if sh else 0)
                if base + imm == target:
                    print(f'  ADD  {pc:#x} -> {target:#x}')
            elif (w & 0xFFC00000) == 0xF9400000:     # ldr x, [x, #imm]
                imm = ((w >> 10) & 0xfff) * 8
                if base + imm == target:
                    print(f'  LDR  {pc:#x} -> {target:#x}')
        for r in sorted(pages):
            pass

    print('\nfunction containing each xref site:')
    def bounds(a):
        i = 0
        lo = None
        for s in starts:
            if s <= a:
                lo = s
            else:
                break
        return lo
    return starts, text


if __name__ == '__main__':
    main()
