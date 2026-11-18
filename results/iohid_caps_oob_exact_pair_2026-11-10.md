# IOHID caps-table exact pair — A446 to B119

> **Corrected 2026-11-18 — see
> `iohid_caps_false_positive_check_2026-11-18.md`.** Three statements below are
> superseded: (1) the index is not an arbitrary descriptor value but a
> monotonic caps-range watermark written only by the Feature appender
> `0x9a17154`; (2) the 27.2 fix is `cmp index, [x20,#0x40] ; b.ge` (a
> `index < caps_count` bail), not count+null+zero; (3) the family has **8**
> reader sites, not 6, and the residual boundary is `index == count`, not an
> arbitrary overrun. The `0x9a0cd14`/`0x9a0cc28` mechanism description here
> should be read as superseded by the corrected record.

## Scope

This is a static, non-destructive follow-up to the IOHIDFamily candidate
listed in `results/duper_leads_test_20261104.md`. It checks one of the four
24A446 functions that lack an `idx < count` gate, and traces its direct caller
chain far enough to distinguish an out-of-bounds read from a kernel write or
an app-reachable kread interface.

Inputs:

- A446: `lab/kc/kernel-24A446.decompressed`
- B119: `lab/kc/kernel-24B119.decompressed`
- Kext: `com.apple.iokit.IOHIDFamily`

No malformed HID descriptor was supplied, no crash pressure was added, and no
device state was changed.

## Exact A/B change

The paired functions are:

| Build | Function |
|---|---:|
| 24A446 | `0xfffffff009a0cd14` |
| 24B119 | `0xfffffff009a49bcc` |

Both first validate non-null arguments and the `"hid "` container tag. Both
use the container count at `input+0x10` to drive a loop and write fixed-size
records into the kernel object at the first argument.

The security-relevant difference is the per-record secondary-table index:

- **A446:** loads the signed index from the current 0x28-byte source record at
  `record+8`, computes `index * 0x14 + 8`, and reads from the secondary table
  without comparing the index to that table's count. The loaded word is copied
  into the output record, alongside other fixed metadata.
- **B119:** loads the secondary-table count from `input+0x40`, compares the
  signed per-record index against it, checks the secondary-table pointer at
  `input+0x38`, and substitutes zero when the index is invalid or the table is
  absent. Only an in-range index is used for the `index * 0x14 + 8` read.

The A446 read is therefore a credible bounded-object OOB-read shape. It is not
an arbitrary write: the stores at the end of the loop target the newly built
HID element record array (`x0 + record_index * 0x1c`), not a caller-supplied
kernel address, and the copied value is read from the secondary table.

## Sibling-pair consistency check

The same A446-to-B119 pattern is present in the other three unguarded A446
functions identified by the prior census. Their B119 counterparts add the
secondary-table count/null path and a zero fallback before the indexed read:

| A446 | B119 | Result |
|---:|---:|---|
| `0xfffffff009a078ec` | `0xfffffff009a4475c` | same OOB-read hardening shape |
| `0xfffffff009a07b50` | `0xfffffff009a449d8` | same OOB-read hardening shape |
| `0xfffffff009a0cc28` | `0xfffffff009a49ac8` | same count/null guard; internal output copy |

This raises confidence that the delta is a systematic fix for a family of
unchecked secondary-table indices. It does not change the impact assessment:
the reviewed writes still populate internal HID records, and no user-output
path or attacker-controlled kernel destination has been established.

## Reachability and impact

The direct caller is `0xfffffff009a5a4c0`, with its caller chain continuing
through `0xfffffff009a59d88` and `0xfffffff009a59bcc`. The chain constructs
HID state and passes an internal descriptor/container into the caps parser; the
candidate is not itself an IOUserClient external-method entry point.

The existing MiPhone census established that a uid-501 app can open the
IOHIDEventService/IOHIDEventDriver type-2 surface, but the tested fast-path
selectors fail or remain gated before this descriptor parse. The earlier
device result therefore proves surface existence, not delivery of a
caller-controlled `"hid "` container. The remaining likely trigger is a HID
device/report-descriptor path, which is a different principal from a sandboxed
app.

No `copyout` or user-output operation is established in this call chain. The
observed consequence is an OOB read whose value is copied into an internal HID
object. That can support an information-disclosure hypothesis if a later
HID-report path returns the affected field, but the current evidence does not
independently prove a kernel pointer leak or a general kernel read primitive.

## Verdict

- **Confirmed statically:** A446 has an unchecked secondary-table index in this
  caps-parser pair; B119 adds the missing count and null checks.
- **Not confirmed:** sandbox delivery of an attacker-controlled descriptor,
  a user-visible disclosure, a kernel pointer/KASLR leak, or arbitrary kernel
  read/write.
- **Device action:** no new MiPhone run is justified until a concrete,
  non-destructive descriptor source is available. Repeating IOServiceOpen or
  the inert fast-path selector calls cannot answer that question.

The separate advisory-only CVE-2026-112665 (“determine kernel memory layout”)
still has no localized function or caller in this checkout. This IOHID pair is
the localized CVE-2026-112515 family and must not be relabeled as 112665.
