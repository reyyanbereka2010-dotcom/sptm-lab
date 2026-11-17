# ANE program-create gate recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446, helper uid 501.

## Live result

The installed helper opened `H1xANELoadBalancer` type 1 and completed selector
0 (`DoProgramConnectANE`) with `kr=0`. Selector 2 (`DoProgramCreate`) rejected
the request with `0xe00002c2` for the exact static sizes `0xd88` and `0xe8`.
The helper stayed alive and remained uid 501.

The same result held for the descriptor/parameter mode variations tested:

- descriptor byte `+0xd85`: `0x01`, `0x02`, `0x04`, `0x08`, and `0x10`;
- parameter bytes at `+0x00` and `+0x08` set to zero or `0x1000`;
- fill bytes `0x00` and `0x01`;
- ANE user-client types 1 and 4.

No B5/PIBMI call was made because selector 2 never produced a program object.

## Static gate

The 24A446 kernel handler `ANE_DoProgramCreate` at
`0xfffffff008a039e4` checks only the outer descriptor sizes before tail-calling
`0xfffffff0089fca98`. That helper constructs two `IOMemoryDescriptor` objects
for lengths `0xd88` and `0xe8`, then runs the descriptor validation/preparation
helpers at `0xfffffff0089fd040` and `0xfffffff0089fd1c4`. A failure in either
descriptor path returns before the program object is available to the table-B
request handler.

The static PIBMI indexed access remains downstream of this gate; it is not a
live escalation primitive until a valid program object can be created.

Evidence: `results/ane_program_create.txt`, `results/ane_b2_handler_full.txt`,
and the live `aneoob type=1 lc=1` rechecks recorded in this session.

