# DCP `map_block_buf` / `set_block` R/W recheck — 24A446 vs 24B156

<!--
[INPUT]: depends on the extracted iOS 27.0.1/24A446 and iOS 27.2.1/24B156
IOMobileGraphicsFamily-DCP kexts and REA function evidence.
[OUTPUT]: records the static verdict for the changed map_block_buf/set_block
path and its remaining provenance limits.
[POS]: result record for the DCP kernel-R/W investigation. It complements the
AppleCLCD2 selector-27 caller scan and does not close the broader G1 fork.
-->

## Scope

This is a host-only, non-flashing comparison of the DCP helper path associated
with the 27.0.1 AppleCLCD2/DCP investigation. It checks whether the
`map_block_buf` / `set_block` delta exposes an attacker-selected kernel
address, value, or copyout destination that could extend the existing DCP
denial-of-service or the bounded decmpfs disclosure into arbitrary kernel R/W.

Artifacts:

| Build | Artifact | SHA-256 |
|---|---|---|
| 24A446 | `com.apple.iokit.IOMobileGraphicsFamily-DCP` | `8daf52ca52da4949908e58cd7a6253a3c889f0e5db904032974150bbbf8456c2` |
| 24B156 | `com.apple.iokit.IOMobileGraphicsFamily-DCP` | `afec529dca8d5e517c0da81c41da17f5eb189529cc80e3a686990e194e6ba9b9` |

REA used Ghidra 12.1.4 on the shipped kext bytes. The complete kernelcache
function analysis was not used for this conclusion because it exceeded the
available analysis window; the standalone kexts provide the relevant function
bodies and exact A/B identities.

## Observed data flow

### `map_block_buf`

The 24A446 body is `0xfffffff009a99924`, 704 bytes, and the 24B156 body is
`0xfffffff009ad68f8`, 896 bytes. Both functions:

1. obtain the block-layout table for the selected `pbt`;
2. find the matching block identifier;
3. calculate `need = max(addr_offs + 8, size_offs + 4)`;
4. reject `block_size < need` with `0xe00002bc`;
5. only then read the 64-bit address and 32-bit size fields from the supplied
   block; and
6. pass those values to the external `withAddressRange` path before the normal
   prepare/map sequence.

The new 24B156 strings make the rejection and later mapping failures more
visible. The A446 pseudocode already contains the same minimum-size test and
the same two bounded block-field reads. Therefore the 27.2 change is a logging
and error-path change here, not the introduction of a missing bounds check.

The `withAddressRange` call is the observed boundary for the user-provided
address and length. In the helper body, there is no direct dereference of that
value as a kernel pointer, no `copyout`, and no store through it. The writes
observed in the helper update the internal mapping descriptor at `param_2`
and the temporary-buffer state.

Evidence:

- A446 function dossier: `ev_6d52fe8029ead00a90ad847ee78e89e2b24f1c6568b1b1b0a8bd718621fa25b4`
- B156 function dossier: `ev_19215e7c2b7417084d9d40c478073986908c358fca9165dd81f4f57b0a4e193d`
- A/B comparison dossier: `ev_9bd72deae66a98101ecf206066dd1b6342bb812eaa36b06118dae4a4f7025512`

The comparison reports changed pseudocode, assembly, references, strings, and
CFG because 24B156 adds diagnostics and rearranges failure handling. It does
not by itself prove semantic equivalence; the conclusion above is based on the
observed pseudocode and the exact A446 instruction sequence for the guard and
the two field loads.

### `set_block`

The A446 `set_block` body is `0xfffffff009a99da4`; the B156 body is
`0xfffffff009ad6e38`. Both pass the caller's block pointer and block size to
`map_block_buf` before invoking the DCP object's virtual operation. The B156
body adds an explicit log on map failure and a reset-in-progress rejection.
The alternate `pbt == 2` branch builds metadata in the function's stack frame
and sends it to an external asynchronous helper; the reviewed body does not
materialize an attacker-selected kernel destination.

Evidence:

- A446 `set_block` dossier: `ev_2f93d132f455ac8f26b0428b2030749bb2f137c46ccf330b4c20e97a27075ba8`
- B156 `set_block` dossier: `ev_3ea82ef7bf8593e60c972e8466376fcef9e67868305f65212ff9752cc827dcc1`
- A/B comparison dossier: `ev_c5c046ea8ec1b75dd770165e4c348394f5a5c373734c556fd44c620514491ab5`

## Verdict

**Clean static negative for direct arbitrary kernel R/W in the changed
`map_block_buf` / `set_block` path.** The path contains a block-size guard in
both builds, reads only the caller-supplied block fields, and hands the result
to an address-range mapping API. No attacker-selected kernel destination,
attacker-selected kernel value, arbitrary `copyout`, or direct kernel-address
deref was observed.

This does **not** establish any of the following:

- that every indirect DCP virtual caller is safe;
- that a privileged or non-app task can never reach a different mapping path;
- that the unrelated 24B156 dual-pipe changes are memory-safe; or
- that arbitrary `kread` or `kwrite` exists nowhere else in the kernel.

The broader kernel-R/W objective therefore remains open. No device test was
run for this static negative, and MiPhone was not flashed, restored, updated,
or otherwise given a new iOS image.

## Reproduction anchors

```text
24A446 map_block_buf: 0xfffffff009a99924
24B156 map_block_buf: 0xfffffff009ad68f8
24A446 set_block:     0xfffffff009a99da4
24B156 set_block:     0xfffffff009ad6e38
```

