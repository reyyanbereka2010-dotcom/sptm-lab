#!/usr/bin/env python3
"""Resolve ADRP+ADD (and ADRP+LDR) pairs in an llvm-objdump disassembly and
report instructions whose computed target matches interesting addresses.

Usage: asm_xref.py <disasm.asm> <address> [<address>...]
"""
import re
import sys


def main() -> int:
    asm_path = sys.argv[1]
    targets = {int(a, 0): a for a in sys.argv[2:]}

    pat_addr = re.compile(r"^([0-9a-f]+):")
    pat_adrp = re.compile(r"\tadrp\t(\w+), (0x[0-9a-f]+)")
    pat_add = re.compile(r"\tadd\t(\w+), (\w+), (0x[0-9a-f]+|#\d+)")
    # simple forward scan: track adrp pages per register, reset at labels won't
    # matter much for a one-shot report
    reg_page = {}

    with open(asm_path) as fh:
        for lineno, line in enumerate(fh, 1):
            m = pat_addr.match(line)
            if not m:
                continue
            addr = m.group(1)
            insn = line.split("\t")[-1] if "\t" in line else line
            insn = line[len(m.group(0)):].strip()
            # insn == "<opcode-hex>  <mnemonic> <args...>"
            insn = re.sub(r"^[0-9a-f]{8}\s+", "", insn)
            toks = insn.split()
            if not toks:
                continue
            op = toks[0]
            fields = [f.strip().rstrip(",") for f in insn[len(op):].split(",")] if len(toks) > 1 else []
            if op == "adrp" and len(fields) >= 2:
                reg, val = fields[0], fields[1].split(" ")[0].split("<")[0]
                reg_page[reg] = int(val, 16)
            elif op == "add" and len(fields) >= 3 and fields[1] in reg_page:
                reg, src, imm = fields[0], fields[1], fields[2]
                if imm.startswith("#"):
                    resolved = reg_page[src] + int(imm[1:], 0)
                    if resolved in targets:
                        print(f"{addr}: {insn:<50} -> {targets[resolved]}")
            elif op == "ldr" and len(fields) >= 2 and fields[1] in reg_page:
                # ldr xN, [xM, #imm] — resolve but only note target
                m2 = re.search(r"\[(\w+)(?:, (0x[0-9a-f]+)|, (#\d+))?\]", insn)
                if m2:
                    src = m2.group(1)
                    if src in reg_page:
                        imm = m2.group(2) or m2.group(3) or "0"
                        resolved = reg_page[src] + int(imm.lstrip("#"), 0)
                        if resolved in targets:
                            print(f"{addr}: {insn:<50} -> {targets[resolved]} (ldr)")
            else:
                # if the destination reg of adrp is overwritten, drop it
                if fields and fields[0] in reg_page and op not in ("", "add", "ldr"):
                    pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
