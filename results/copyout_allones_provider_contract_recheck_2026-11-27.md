<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the generated copyout
        residual-row ledger, and direct VA disassembly of the paired functions
        and their indirect provider call.
[OUTPUT]: register-level correction of the all-ones length label and a precise
          disposition for the guarded copyout branch.
[POS]: host-only follow-up to the copyout residual audit. It prevents a linear
       analyzer label from being treated as either a clean negative or a
       confirmed disclosure.
-->

# Copyout all-ones provider-contract recheck — 24A446 versus 24B156

Date: 2026-11-27  
Scope: host-only static analysis. No MiPhone I/O, installation, firmware
operation, or trigger construction was performed.

## 1. Selected residual

The residual ledger contains one paired row whose inferred length is recorded
as `const:0xffffffffffffffff`:

| Build | Function | Copyout site | Source offset | Ledger status |
|---|---:|---:|---:|---|
| 24A446 | `0xfffffff00aa46834` | `0xfffffff00aa46ba4` | `0x48` | `undecidable-length` |
| 24B156 | `0xfffffff00aa8af84` | `0xfffffff00aa8b2f4` | `0x48` | `undecidable-length` |

The row is retained in the generated ledger. This receipt does not rewrite its
status or remove it from the aggregate OPEN count.

## 2. Register-level evidence

At the active copyout call in both builds:

- The source register is loaded from `[sp + 0x48]`.
- The user-output destination register is loaded from `[sp + 0x38]`.
- The length register is loaded from `[sp + 0x40]` immediately before the
  branch that selects the copyout call.
- The three stack slots are populated or consumed around an earlier indirect
  provider call through an authenticated function pointer.
- No `mov ..., #-1` or equivalent literal all-ones write reaches the length
  register at the active copyout call.

The earlier `mov w27, #-1` is a separate loop/status value. A linear
last-definition heuristic associated that value with the later copyout, but the
register-level trace shows that the active length comes from the provider-owned
slot at `[sp + 0x40]`.

## 3. Guarded-path adjudication

The earlier `g14_nonconstant_length_followup_2026-11-21.md` receipt provides
the stronger caller-contract proof for this exact site. The staging object is
allocated with its flag field at `+0x34` cleared. The following helper has no
store that sets that bit on this caller shape. The `tbnz` therefore selects the
bounded internal `memcpy` path, not the later `copyout` branch. Five eligible
MiPhone launches also preserved the expected canary and returned normally.

The indirect provider contract remains relevant to the dead branch's static
shape, but it does not make the branch reachable in this reviewed caller.

## 4. Verdict boundary

| Question | Result |
|---|---|
| Literal all-ones length at the active copyout call | **Not confirmed; analyzer label is a false attribution** |
| Provider-controlled source and length | **Present only on the guarded, unreachable branch in this caller** |
| Guarded `copyout` branch reachability | **CLEAN NEGATIVE for this caller shape** |
| Source over-read, disclosure, or kernel R/W | **Not demonstrated** |
| Residual row disposition | **Scoped clean negative; broader residual coverage remains separate** |

The provider's returned-length and backing-capacity contract is not needed to
classify this exact caller because the flag-gated copyout branch is unreachable.
This closes only the exact `0xfffffff00aa46ba4` / `0xfffffff00aa8b2f4` caller
shape. It does not close unrelated indirect providers or the broader copyout
residual ledger.

## 5. Required next evidence

Keep the indirect provider contract as a later static follow-up for other
callers. Do not reopen this exact row without evidence that the staging flag
can be set on this caller shape.

## 6. Reproduction anchors

```sh
python3 lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed \
  0xfffffff00aa46834 273
python3 lab/kc/va_disasm.py \
  .analysis/27.2.1_24B156/kernel-24B156.decompressed \
  0xfffffff00aa8af84 273
```

The paired build hashes and residual classification are recorded in
`results/copyout_residual_rows_2026-11-27.json`.

