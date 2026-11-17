# Current kernel frontier and MiPhone gate — 2026-11-10

## Scope

This is a read-only continuation pass for the iPhone SE (3rd generation),
`iPhone14,6`, iOS 27.0.1 build `24A446`. It re-runs the smallest remaining
IOHID caps-table classifier and checks the connected device identity. It does
not send malformed descriptors, increase race pressure, alter credentials, or
attempt kernel memory corruption.

## Static result

Command:

```text
venv/bin/python lab/kc/iohid_caps_table_scan.py \
  lab/kc/kernel-24A446.decompressed lab/kc/kernel-24B119.decompressed
```

Observed:

```text
24A446: caps-table-shaped functions=8, gated=4, unguarded=4
24B119: caps-table-shaped functions=8, gated=8, unguarded=0
```

The four A446 unguarded functions are the already localized IOHID
report-summary family. The B119 counterparts add the secondary-table count
comparison/null path before the `index * 0x14 + 8` load. The load’s result is
copied into an internally allocated HID record; no attacker-selected kernel
destination, `copyout`, or write primitive appears in the reviewed path.

The repository probe `JBApp/DuperLeadsProbe.swift` performs only
`IOServiceOpen` checks for `IOHIDEventService`, `IOHIDEventDriver`, and
`AppleHIDKeyboard`. It does not construct or deliver the required kernel-side
`"hid "` preparsed descriptor. Existing provenance work identifies the
descriptor parser’s producer as the entitlement-gated `IOHIDDevice`/
`IOHIDUserDevice` path, not the inert uid-501 fast-path client.

## MiPhone state

The read-only `devicectl device info details` check reported:

```text
device: MiPhone / iPhone SE (3rd generation) / iPhone14,6
OS: iOS 27.0.1 / 24A446
transport: wired; state: connected; pairing: paired; boot: booted
developer mode: enabled; architecture: arm64e
```

No new app probe was justified: repeating `IOServiceOpen` or the inert
fast-path selector calls cannot deliver the missing descriptor and would not
answer the KRW question.

## Verdict

This pass confirms a real A446-to-B119 IOHID OOB-read hardening family, but it
does not establish sandbox delivery, a kernel pointer disclosure, arbitrary
kernel read, or arbitrary kernel write. The current state remains:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
uid/euid/gid: 501/501/501
```

The next useful step requires a new, authorized descriptor-producing input
path or a different unclosed A15 kernel candidate; blind device retesting is
not informative.
