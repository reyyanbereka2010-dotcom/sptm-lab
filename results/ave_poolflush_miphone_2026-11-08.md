# AVE pool-flush device pass — MiPhone

Date: 2026-11-08
Target: MiPhone, iPhone SE (3rd generation), iPhone14,6/A15, iOS 27.0.1 (24A446)

## Command

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 180 run 'race 2 1 poolflush'
```

## Observed result

- The AVE/Videotoolbox hardware path completed its preflight.
- Pool-flush formation completed with `churn=16x64`.
- Six fire decodes were observed across the bounded campaign.
- The report marked `hardware_measurement=true`.
- The six readout attempts produced no canary in output and no reference-tag hits (`0/6`).
- All reported `pte` verdicts were explicitly `pte_structured=false`; they were classified by the helper as non-hits.
- Hits were `0/2` at each tested delay (`0.0`, `0.05`, and `0.1` seconds).
- No physical addresses or structured PTE observations were returned.
- The write path remained unarmed because the required structured-PTE condition was absent.

The follow-up identity check returned:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)
```

## Verdict

This is a device-backed negative for the AVE pool-flush route on 24A446. It demonstrates hardware-backed pool churn and normal decoder activity, but not a kernel read, kernel write, physical-address disclosure, credential modification, or uid 0. No unverified kernel write path was invoked.
