<!--
[INPUT]: target identity, build-specific kernelcache, device channel, and
         the lead tracker for the iPhone17,5 campaign.
[OUTPUT]: campaign charter, evidence boundary, and primitive gates.
[POS]: top-level map for the root16e module. It constrains every lead below it.
-->

# root16e — campaign charter

One objective: **a kernel read or write primitive on the connected iPhone 16e.**

This directory exists so the root effort has its own home, its own lead tracker,
and its own gates, separate from the general reverse-engineering lab. The git
branch `ios-26.4.1-t8140-root-16e` carries this work.


## Target

| field | value |
| --- | --- |
| device | iPhone 16e |
| device name | `AiPhone` |
| model | `iPhone17,5` |
| SoC | `t8140` (A18) |
| UDID | `<DEVICE_UDID_16E>` |
| OS | iOS `27.0.1` |
| build | `24A446` |
| kernel | `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5` |
| fix oracle (later, same model) | 27.2.1 `24B156`; 27.3b `24C5058a` / `24C5049f` / `24C5049d` / `24C5037i` (all `iPhone17,5`, under `lab/kc/`) |
| prior target (historical) | 26.4.1 `23E254` — wave-1 was briefed on it before the device update |
| device channel | `iproxy 2224 2224 -u <DEVICE_UDID_16E>`, helper via `lab/spby_remote.py --host 127.0.0.1 run "<cmd>"` |

## Hard rules

1. Never flash, restore, or reboot the device. Firmware diffing and modification
   are allowed; the target stays on `24A446`.
2. Same-model diffs only: `iPhone17,5` on both sides of every comparison.
3. Nearest-fix-first: prefer the smallest later build that contains a fix.
4. Adjudicate every supplied PoC against the live target before pursuing it.
5. Evidence or it did not happen: real command output, real disassembly, real
   file contents. Distinguish measured facts from hypotheses by name.

## Why `24A446` is a candidate, not a dead end

The defensive changes that matter are the ones that are *absent* on the target
and *present* in a later build. Every later iPhone17,5 kernelcache under
`lab/kc/` is a free oracle for what Apple hardened after 27.0.1. A missing bound
on an app-reachable surface is the lead.

**Rebase note (2026-12-04).** The wave-1 fan-out was briefed on `23E254`
(iOS 26.4.1) before the device was updated to `27.0.1`/`24A446`, so it used
`24A446` as the *fix* build. That inverted the target: every wave-1 lead written
as "present on 23E254, fixed in 24A446" describes a bug that is **already patched
on the current device**. The campaign is now rebased: `24A446` is the target, and
`24B156`/`24C50*` are the fix oracle. Only wave-1 results whose fix lands *after*
`24A446` (e.g. `CVE-2026-84595`, ANE OOB write) survive the rebase.

## Standing verdict

```
kread  backend: NONE
kwrite backend: NONE
```

Bounded kernel disclosure is observed on the target through the
`CVE-2026-43654` CMSG-padding path. It does not select a kernel address and is
not an arbitrary `kread` backend. A second bounded read is observed through
AppleM2Scaler selector 11, which copies a fixed provider descriptor.

No address-selectable kernel read and no kernel write has been demonstrated.
The stronger primitive still requires a caller-selected address path.
Allocations on this kernel are typed (`kalloc_type`), so a single OOB does not
hand over arbitrary access.

## Gates

- **Destructive triggers are held by the operator.** A crafted stream value that
  drives an index out of range is destructive and will not be submitted until
  the operator says go. Guard-only (in-range) probes are non-destructive and run
  without asking.

## Where the work is

- Lead tracker: `leads.md`
- Per-lead write-ups: `findings/`
- Lab receipts for the underlying analysis: `../results/`
- Append-only research log: `../STATUS.md`

