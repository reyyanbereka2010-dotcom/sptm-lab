# G14 decmpfs `krwprep` device recheck — clean negative for arbitrary R/W

<!--
[INPUT]: depends on the current MiPhone SPBYHelper2 diagnostic output, the
six-run `g14_decmpfs_krwprep_2026-11-22` classifier, and the A446/B119
AppleFSCompressionTypeZlib call-graph review.
[OUTPUT]: records the current device-side readiness status and three bounded
decmpfs disclosure samples without promoting unstable residue to `kread` or
`kwrite`.
[POS]: device-result note for the decmpfs disclosure branch. It confirms the
bounded read-side result and keeps arbitrary R/W unresolved.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Device action: queried the already-running diagnostic helper through the
existing paired USB tunnel. No app install, IPSW flash, restore, update, or
new iOS image was used.

## Question

Does the current installed helper expose a controlled kernel address or write
backend after the decmpfs bounded disclosure is re-established?

## Device status

The status command returned:

```text
target proof: CLOSED until a controlled address change is observed
kread backend: NONE
kwrite backend: NONE
sandbox verdict: measurement only; no sandbox bypass
```

The helper remained uid 501 with uid/euid/gid 501. It reported successful
self `vm_read_overwrite`, readable system files, denied `/var/root`, and no
sandbox bypass. These are environment observations, not kernel-memory
access.

## Bounded device check

The exact read-only diagnostic command was:

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 90 run 'krwprep leak 3'
```

The helper passed the decmpfs xattr gate and returned three 131072-byte
buffers:

```text
r1 chunked-produce0-one: stat=131072 read=131072B kernel-data/other?=2 other=13 small-int=5 user-range=13 zero=16351
  KR: +0xaf90=0xffffffffffffffff +0xb030=0xffffffff00000001
r2 chunked-produce0-one: stat=131072 read=131072B other=5 user-range=6 zero=16373
r3 chunked-produce0-one: stat=131072 read=131072B other=2051 small-int=1 user-range=1 zero=14331
leak samples=3 kernel-shaped-qwords=2 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

The two kernel-shaped qwords appeared only in the first sample. No stable
offset, selected address, selected value, kernel pointer, write effect,
credential change, or UID transition was observed.

## Corroborating six-run classifier

The archived six-run `krwprep` classifier reports:

```text
kernel-range offsets: stable=[] union_size=11 per_run=[2, 0, 9, 0, 0, 0]
VERDICT: UNSTABLE-DISCLOSURE
```

None of the five later buffers matched the first byte-for-byte. The
kernel-shaped qword offsets moved between runs, so the result is consistent
with unstable uninitialized heap or stack residue. It is not an address
selector.

## Static sink boundary

The A446/B119 decode-path review found no `copyout`, no user-range destination,
no attacker-selected destination pointer, and no store of an attacker-selected
value through an attacker-selected address. The resolved helper callers pass
stack-local or internally allocated context. That review is limited to the
analyzed 24A446/24B119 topology.

## Classification

| lead | status | boundary |
|---|---|---|
| decmpfs under-produced output | CLEAN POSITIVE | bounded kernel-heap disclosure |
| current three-sample device check | CLEAN NEGATIVE | no stable address or R/W selector |
| direct arbitrary R/W sink in reviewed A446/B119 path | CLEAN NEGATIVE | no attacker-selected address/value sink |
| arbitrary `kread64` | NOT OBSERVED | `kread backend: NONE`; gate closed |
| arbitrary `kwrite` | NOT OBSERVED | `kwrite backend: NONE`; no write effect |

The decmpfs branch is therefore complete at the bounded read-side finding for
this reviewed path. It does not establish arbitrary kernel read or write. Any
future escalation requires a new controlled address-selection observation,
not another count of moving kernel-shaped qwords.

Receipts:

- `results/g14_decmpfs_krwprep_2026-11-22/classifier.txt`
- `results/g14_decmpfs_krwprep_2026-11-22/verdict.json`
- `results/decmpfs_rw_escalation_recheck_2026-11-22.md`
- current SPBYHelper2 output from `krwprep status` and `krwprep leak 3`

