#!/usr/bin/env python3
"""Single source of truth for "is this ARM64 instruction a memory write/read?".

Several scanners in `lab/kc` decided store membership from a hand-enumerated
mnemonic list.  Those lists silently omitted whole instruction families, which
produced *false negatives* in audits that concluded "no store here":

  * the SVE/SME stores  -- `st1b/st1h/st1w/st1d/st1q`, `st2w`, `st3w`,
    `st4b/st4w`, `stnt1b/stnt1d`, `stzg/st2g/stz2g`, `stsmin/stsmax`, `stumax/stumin`
  * the non-SVE multiple-structure stores -- `st1/st2/st3/st4`
  * the ordered/exclusive stores -- `stlr/stlrb/stlrh`, `stxr/stlxr`, `stxp/stlxp`
  * the **atomic read-modify-write writes** whose mnemonic starts with `ld`,
    `cas`, or `swp` -- `ldadd/ldset/ldclr/ldeor/ldsmax/ldsmin/ldumax/ldumin`,
    `cas/casa/casal/casl/casb/cash`, `swp/swpa/swpl/swpal`

The last family is the subtle one: `openable_idxstore.py` "fixed" the SVE/SME
omission with a `startswith("st")` test, which is still blind to the atomic RMW
writes (`ldadd`, `cas`, `swp`) because their mnemonics begin with `ld`/`cas`/`swp`.

Every ARM64 mnemonic that writes a data memory location is captured by prefix
`st`, or by one of the atomic-RMW families below.  Nothing else in the A64 ISA
writes general memory with a mnemonic that avoids those prefixes (`prfm` and the
cache-maintenance `dc/ic` ops do not carry the value semantics we audit).
"""

ATOMIC_RMW_PREFIXES = (
    "ldadd", "ldset", "ldclr", "ldeor", "ldsmax", "ldsmin", "ldumax", "ldumin",
    "cas", "swp",
)

# Pair-shaped memory instructions: one mnemonic moving two data registers.
#   * pair load/store            -- stp/ldp, stnp/ldnp
#   * pair exclusive             -- stxp/stlxp, ldxp/ldaxp
#   * pair compare-and-swap      -- casp/caspa/caspl/caspal (+b/h forms)
# `casp` is matched by prefix because the size/order suffixes (caspb, caspal,
# casph, ...) are numerous and all carry the pair semantics; every other name is
# exact.
_PAIR_MEM_EXACT = (
    "stp", "ldp", "stnp", "ldnp", "stxp", "stlxp", "ldxp", "ldaxp",
)


def is_atomic_rmw(mnemonic):
    """True for the atomic read-modify-write family.

    These both read and write memory, and their mnemonic starts with `ld`,
    `cas`, or `swp`; `cas...` also covers the pair form `casp...`.
    """
    return mnemonic.startswith(ATOMIC_RMW_PREFIXES)


def is_pair_memory(mnemonic):
    """True for a memory instruction that moves two data registers at once."""
    return mnemonic in _PAIR_MEM_EXACT or mnemonic.startswith("casp")


def is_store(mnemonic):
    """True if the instruction writes a data memory location.

    Superset of every historical hand list; measured deltas are reported as
    extra candidate rows, never as removed ones.
    """
    return mnemonic.startswith("st") or is_atomic_rmw(mnemonic)


def is_load(mnemonic):
    """True if the instruction reads a data memory location.

    Includes the atomic RMW reads (`ldadd`/`cas`/`swp`) and every `ld*` form
    (scalar, pair, vector/SVE, ordered/exclusive).
    """
    return mnemonic.startswith("ld") or is_atomic_rmw(mnemonic)


def is_memory_op(mnemonic):
    return is_store(mnemonic) or is_load(mnemonic)


def _selftest():
    stores = ["str", "strb", "stur", "stp", "stnp", "st1b", "st1h", "st1w",
              "st1d", "st1q", "st2w", "st4b", "st4w", "stnt1b", "stnt1d",
              "stzg", "st2g", "stz2g", "stsmin", "stsmax", "stumax", "stumin",
              "st1", "st2", "st3", "st4", "stlr", "stlrb", "stxr", "stlxr",
              "stxp", "stlxp", "ldadd", "ldaddal", "ldset", "ldclr", "ldeor",
              "ldsmax", "ldsmin", "ldumax", "ldumin", "cas", "casa", "casal",
              "casl", "casb", "cash", "swp", "swpa", "swpl", "swpal"]
    loads = ["ldr", "ldrb", "ldrh", "ldrsw", "ldur", "ld1", "ld2", "ld3", "ld4",
             "ldxr", "ldaxr", "ldar", "ldapr", "ldp", "ldpsw", "ldadd", "cas",
             "swp"]
    nonmem = ["nop", "mov", "cmp", "add", "sub", "bl", "ret", "prfm", "mrs",
              "pacibsp", "autda", "brk", "csel", "ubfx"]
    for m in stores:
        assert is_store(m), ("missed store", m)
    for m in loads:
        assert is_load(m), ("missed load", m)
    for m in nonmem:
        assert not is_store(m), ("false store", m)
        assert not is_load(m), ("false load", m)

    rmw = ["ldadd", "ldaddb", "ldaddh", "ldaddal", "ldset", "ldclr", "ldeor",
           "ldsmax", "ldsmin", "ldumax", "ldumin", "cas", "casa", "casal",
           "casb", "cash", "casp", "caspa", "caspl", "caspal", "swp", "swpb",
           "swph", "swpa", "swpl", "swpal"]
    for m in rmw:
        assert is_atomic_rmw(m), ("missed rmw", m)
        assert is_store(m) and is_load(m), ("rmw not mem", m)
    for m in ("ldr", "str", "stp", "ldp", "nop", "csel"):
        assert not is_atomic_rmw(m), ("false rmw", m)

    pairs = ["stp", "ldp", "stnp", "ldnp", "stxp", "stlxp", "ldxp", "ldaxp",
             "casp", "caspal", "caspb"]
    for m in pairs:
        assert is_pair_memory(m), ("missed pair", m)
    for m in ("str", "ldr", "ldur", "stur", "cas", "ldadd", "nop"):
        assert not is_pair_memory(m), ("false pair", m)
    print("isa_mnem self-test: OK")


if __name__ == "__main__":
    _selftest()
