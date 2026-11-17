# AppleAVE2 producer-artifact audit — 2026-11-10

## Question

The remaining AVE uncertainty is not the existence of the A446 unchecked
parameter-set count. It is whether a sandboxed VideoToolbox request can
populate the private `pInfo`/`psPSContext` fields that feed that code. This
pass checked the current workspace for the artifacts needed to answer that
producer question.

## Artifact inventory

- No extracted `mediatoolboxd`, `VideoToolbox`, or `MediaToolbox` executable
  is present in the workspace. The only matching build products are the
  locally built probe and SDK/module-cache records.
- The local 27.2.1 inspection has both
  `firmware_27_2_1/inspection/components/base/AppleAVE2FW_H14.im4p` and
  `.../new/AppleAVE2FW_H14.im4p`. They are byte-identical:

  ```text
  SHA-256 9ed307907d376602e1a36d6c2a0311cccfc73b0b48ec6c854b70759089c13115
  ```

  `cmp` returned success, so this firmware pair adds no AVE-side delta to
  inspect. The H14 firmware artifact also does not contain the daemon-side
  VideoToolbox producer.

## Consequence

The available evidence still permits only the following static statement:

```text
24A446 AVE_PSInfo_Make: count comes from private context and feeds a
16-byte context-relative store; 24B119 adds the count check.
public sandbox property -> private pInfo producer: not mapped
```

The existing MiPhone receipt confirms ordinary auxiliary-array properties
reach the hardware encoder, but it cannot establish that they populate the
missing `pInfo+0x420`/session-configuration fields. Without the daemon or a
traceable producer artifact, another public-property sweep would repeat the
same bounded path and add no evidence toward a kernel write.

## Verdict

This is an artifact/reachability blocker, not a new vulnerability finding.
No MiPhone test was justified by this inventory, and no kernel R/W, pointer
leak, corruption, or uid transition was observed.
