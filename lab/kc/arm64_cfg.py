#!/usr/bin/env python3
"""Basic-block CFG + dominators over a linear ARM64 instruction stream.

Why this exists.  Two scanners in `lab/kc` used to reason about control flow
with "the instruction appears earlier in the listing", which is a linear
approximation of dominance and is wrong whenever the handler has more than one
path to the store (a check in a sibling arm of an `if` looks like it covers a
store it never guards).

This module is the single CFG/dominance implementation both callers share:

  handler_scan.py   bound dominance over a handler's LC_FUNCTION_STARTS extent
  ioctl_audit.py    taint fixpoint over a function's blocks

Blocks are built from direct branches only (`b`, `b.cond`, `cbz/cbnz`,
`tbz/tbnz`, `ret`, `br`/`braa`*, `blr`/`blraa`*); a `bl` is a call and falls
through.  Branch targets outside `[lo, hi)` (tail calls, PLT-style stubs) end
the block with no successor inside the function, which is what makes the
dominance result a statement about *this* function only.

Public API:
    build(insns, lo, hi)        -> (order, blocks);  blocks[addr] = Block
    dominators(order, blocks)   -> {addr: int bitmask}
    dominates(dom, idx, a, b)   -> bool: block a dominates block b
    can_reach(order, blocks, src, dst) -> bool
    reaching(order, blocks, target)    -> set of blocks that reach target
"""
import bisect

import capstone


class Block:
    """One basic block: `insns` in address order, `succ` = successor addrs."""

    __slots__ = ("addr", "insns", "succ", "term")

    def __init__(self, addr, insns, succ, term):
        self.addr = addr
        self.insns = insns
        self.succ = succ
        self.term = term

    def __repr__(self):
        return ("Block(%#x, n=%d, succ=%s, term=%r)"
                % (self.addr, len(self.insns),
                   [hex(x) for x in self.succ], self.term))


# Unconditional direct branch: no fallthrough.
_UNCOND = frozenset(("b",))
# Conditional direct branches: target + fallthrough.
_COND_EXACT = frozenset(("cbz", "cbnz", "tbz", "tbnz"))
# No successor inside the function.
_EXIT = frozenset(("ret", "retaa", "retab"))
# Register-target branches that do NOT fall through (a `blr` call does).
_INDIRECT_EXIT = frozenset(("br", "braa", "braaz", "braab", "brb", "braa"))


def is_cond_branch(m):
    """True for every conditional branch form capstone emits."""
    return m in _COND_EXACT or m.startswith("b.")


def is_uncond_branch(m):
    return m in _UNCOND


def is_indirect_branch(m):
    """Register-target branch or call (`br`, `braa`, `blr`, `blraa`, ...)."""
    return m in _INDIRECT_EXIT or m.startswith("blr") or m.startswith("blra")


def is_indirect_exit(m):
    """Register-target branch with no fallthrough (`br`, `braa`, ...)."""
    return m in _INDIRECT_EXIT


def is_call(m):
    return m == "bl" or m.startswith("blr") or m.startswith("blra")


def is_exit(m):
    return m in _EXIT


def ends_block(m):
    """True if `m` terminates a basic block (a call is *not* a terminator)."""
    if is_call(m):
        return False
    return is_uncond_branch(m) or is_cond_branch(m) or is_exit(m) \
        or is_indirect_exit(m)


def target_of(ins):
    """Direct branch target, or None.

    The target is the *last* operand: `cbz w0, L` and `tbz w0, #3, L` both put
    a register/immediate before it, so operand[0] is not the target.
    """
    if not ins.operands:
        return None
    op = ins.operands[-1]
    if op.type == capstone.arm64.ARM64_OP_IMM:
        return op.imm & ((1 << 64) - 1)
    return None


def build(insns, lo, hi):
    """Split `insns` (in address order, inside [lo, hi)) into basic blocks.

    Returns (order, blocks) with `order` the block addresses in address order
    and `blocks` a dict addr -> Block.
    """
    insns = [i for i in insns if lo <= i.address < hi]
    if not insns:
        return [], {}
    by_addr = {i.address: i for i in insns}
    leaders = {insns[0].address}
    prev = None
    for ins in insns:
        if prev is not None and ends_block(prev.mnemonic):
            leaders.add(ins.address)
        if ends_block(ins.mnemonic):
            t = target_of(ins)
            if t is not None and lo <= t < hi and t in by_addr:
                leaders.add(t)
        prev = ins
    order = sorted(leaders)
    blocks = {a: Block(a, [], [], None) for a in order}
    for ins in insns:
        a = order[bisect.bisect_right(order, ins.address) - 1]
        blocks[a].insns.append(ins)
    for a in order:
        b = blocks[a]
        b.term = b.insns[-1].mnemonic if b.insns else None
        i = bisect.bisect_right(order, a)
        fall = order[i] if i < len(order) else None
        succ = []
        if b.term is not None and is_cond_branch(b.term):
            t = target_of(b.insns[-1])
            if t in blocks:
                succ.append(t)
            if fall is not None:
                succ.append(fall)
        elif b.term == "b":
            t = target_of(b.insns[-1]) if b.insns else None
            if t in blocks:
                succ.append(t)
        elif b.term is not None and (is_exit(b.term) or is_indirect_exit(b.term)):
            pass
        elif fall is not None:
            succ.append(fall)
        b.succ = succ
    return order, blocks


def _index(order):
    return {a: i for i, a in enumerate(order)}


def predecessors(order, blocks):
    preds = {a: [] for a in order}
    for a in order:
        for s in blocks[a].succ:
            preds.setdefault(s, []).append(a)
    return preds


def reachable_from(order, blocks, src):
    """Blocks reachable from `src` (includes src)."""
    seen = {src}
    stack = [src]
    while stack:
        u = stack.pop()
        for v in blocks[u].succ:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def reaching(order, blocks, target):
    """Blocks that can reach `target` (includes target)."""
    preds = predecessors(order, blocks)
    seen = {target}
    stack = [target]
    while stack:
        u = stack.pop()
        for v in preds.get(u, ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def can_reach(order, blocks, src, dst):
    return dst in reachable_from(order, blocks, src)


def dominators(order, blocks):
    """Iterative dominator sets, one int bitmask per block address.

    Blocks unreachable from the entry get `{self}` only (they dominate nothing
    else), which is the conservative answer: an unreachable check must never be
    credited with guarding a store.
    """
    if not order:
        return {}
    idx = _index(order)
    preds = predecessors(order, blocks)
    live = reachable_from(order, blocks, order[0])
    full = (1 << len(order)) - 1
    dom = {}
    for a in order:
        if a == order[0]:
            dom[a] = 1 << idx[a]
        elif a in live:
            dom[a] = full
        else:
            dom[a] = 1 << idx[a]
    changed = True
    while changed:
        changed = False
        for a in order:
            if a == order[0] or a not in live:
                continue
            ps = [p for p in preds.get(a, ()) if p in live]
            if not ps:
                continue
            d = full
            for p in ps:
                d &= dom[p]
            d |= 1 << idx[a]
            if d != dom[a]:
                dom[a] = d
                changed = True
    return dom


def dominates(dom, idx, a, b):
    """Does block `a` dominate block `b`?"""
    if a == b:
        return True
    m = dom.get(b)
    if m is None:
        return False
    return bool(m & (1 << idx[a]))


def block_of(order, addr):
    """Address of the block containing `addr` (None if outside)."""
    if not order:
        return None
    i = bisect.bisect_right(order, addr) - 1
    return order[i] if i >= 0 else None


def _selftest():
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    # cbnz w0, +8 ; nop ; ret      (a join: 0x1004 does NOT dominate 0x1008)
    code = bytes.fromhex(
        "40000035"   # cbnz w0, #8
        "1f2003d5"   # nop
        "c0035fd6"   # ret
    )
    insns = list(md.disasm(code, 0x1000))
    order, blocks = build(insns, 0x1000, 0x100C)
    assert order == [0x1000, 0x1004, 0x1008], [hex(x) for x in order]
    assert blocks[0x1000].succ == [0x1008, 0x1004], blocks[0x1000].succ
    dom = dominators(order, blocks)
    idx = _index(order)
    assert dominates(dom, idx, 0x1000, 0x100C - 4)
    assert not dominates(dom, idx, 0x1004, 0x1008)
    print("arm64_cfg self-test: OK")


if __name__ == "__main__":
    _selftest()
