# Device-day tooling — static audit (2026-11-16)

Scope: every host-side tool that device day will execute (`lab/spby_remote.py`,
`lab/kc/device_campaign.py`, `lab/kc/leak_classify.py`, `lab/avc_corpus_gen.py`,
`lab/astc_corpus_gen.py`, the new readiness gate) plus the on-device consumers
they drive, audited **read-only at HEAD** (`JBApp/SSHServer.swift`,
`JBApp/AstcProbe.swift` — the dirty dispatch file was not edited).

Method: line-level review of the chunk/verify/error paths against the actual
device-side semantics pinned from HEAD (not from help text), plus a readiness
gate (`lab/device_readiness.py`) that rebuilds every generated artifact and
re-runs the six offline suites. No device was needed for any fix; all new
tests are device-free (monkeypatched `ssh_run`).

## Findings and dispositions

| ID | Tool | Severity | Finding | Disposition |
|----|------|----------|---------|-------------|
| P1 | `spby_remote.push` | **high** | No end-to-end size verification: success printed the *local* byte count and trusted it. A silently-short `appendfile` would leave a truncated device file that consumers parse as a plausible-but-wrong negative (a corpus that fails to load reads as "no hits"; a truncated PDF reads as a MISS). | **FIXED**: post-push `statfile` verify against the local count; mismatch is a hard error naming the PARTIAL-file possibility; success line now says `statfile-verified`. 4 new tests (roundtrip+verify, silent truncation caught, empty/one-token refusals, usage-reply caught). `test_spby_pull` 12/12. |
| P2 | `spby_remote.push` | medium | `usage:` replies counted as success. Device `writefile` requires ≥2 args (`guard args.count >= 2`), so a 0-byte push sends `writefile <name>` → `usage:` reply, which matched neither `failed` nor `bad base64` → push printed success over a nonexistent file. | **FIXED**: `usage:` added to the failure check; 0-byte files refused locally with the real reason (the device cannot express an empty file — documented). |
| P3 | `spby_remote.push` | medium | Whitespace in the remote path silently misparses: the device dispatcher splits the request on whitespace, so `a b.bin` becomes name `a` + b64 fragment `b.bin`. | **FIXED**: one-token guard (spaces/quotes rejected before any SSH call). |
| P4 | `spby_remote run` | low | `run` with no command reached ssh with an empty command string (confusing error). | **FIXED**: usage guard. |
| P5 | runbook §2.3 | medium | Generated corpora were slated for `results/astc_corpus` — a new `results/` directory adds an untracked entry to the protected dirty set (the count must return to 681 after every commit). | **FIXED** (runbook): all generated corpora build in `$TMPDIR/spby_inputs` (`$SC`); invariant note added at the top of §2.3; committed generators remain the record. |
| P6 | `device_readiness` | low (caught pre-commit) | `check_corpora`/`check_suites` returned raw booleans instead of PASS/FAIL state strings → rows printed wrong and crashed the table formatter (`{state:4s}` on a bool). | **FIXED** before first commit; `test_device_readiness` 6/6 catches it. |
| D1 | `spby_remote.push` | accepted | On chunk failure the device may hold a PARTIAL file until the next push; retry is safe because chunk 0 (`writefile`) truncates/creates (HEAD `cmdWriteFile`). Cannot be exercised without a device. | Documented in the failure message and here. |
| D2 | `spby_remote.discover` | accepted | "ONLINE" from `discover` is a TCP-open signal, not identity: any LAN host with :2224 open reads as found. Identity proof is an exec round-trip. | Documented. Verified this turn: `--host 192.0.2.30 run env` returned the SPBYHelper2 container env (`CFFIXED_USER_HOME=…712CCE55…`, `UIKitApplication:com.sptm-lab.SPBYHelper2`). |
| D3 | `spby_remote.pull` | accepted | `readfile` at/over EOF returns an empty base64 line; pull writes what it got and warns on stderr (`read-back != statfile`). Data + warning, not silent. | Documented. |
| D4 | corpus generators | accepted | `remote_rel` values come from generator-controlled names (no metachars); the push guard (P3) covers the human-typed case. | Documented. |
| D5 | `device_campaign.classify` | accepted | HIT markers are substrings (`HIT`, `hit:`, `leak:`); an ordinary reply containing e.g. an uppercase blob could false-positive. Receipts keep each row's raw output as a `.txt`, so every verdict is manually checkable. | Documented. |

## On-device consumer audit (HEAD, read-only)

- `avcLoadCorpus` (~8303): u16/u32 readers are bounds-checked (`o+1 < b.count`,
  `o+3 < b.count`); truncated entries return early with what parsed; the count
  loop is bounded by the data. A corrupt AVCF cannot over-read. OK.
- `avcSplit` (~8215): 3- and 4-byte start-code split, byte-accumulating. OK.
- `cmdWriteFile` (~3199): `createDirectory(withIntermediateDirectories: true)` —
  the fact §2.3's `astc_vectors/<name>` destinations rely on; the reply embeds
  the byte count (`writefile: N bytes -> path`), which the new push verify
  cross-checks via `statfile`.
- `cmdReadFile` (~3169): offset seek + length cap; over-EOF reads return empty
  (D3). OK.
- `AstcProbe.run`: enumerates every non-hidden file flat under
  `Documents/astc_vectors`, limit 40, CGImageSource status histogram — the
  manifest-stays-host-side rule is confirmed necessary (a pushed manifest.json
  would itself be parsed as a candidate).
- `fontprobe`: relative args resolve against the app CWD — §2.3 already
  instructs reading `docDir` from `env` and passing the absolute path.

## Readiness gate result (this turn, full run)

```
[artifacts]  7/7 PASS (push_inputs 3 media, shading PDFs with %PDF+%%EOF, fonts)
[corpora]    2/2 PASS (AVCF rebuild 34 entries NAL[7,8,5]; 24 flat files)
[suites]     6/6 PASS (avc 9/9, astc 8/8, spby_pull 12/12, campaign 16/16,
             leak_classify all, gen_svc_sweep all)
[info]       device ONLINE 192.0.2.30 (verified SPBYHelper2 via exec env);
             git dirty 686 (681 + this turn's 5 paths, restored by the commit)
READY: GO — device-side tests ready (no device claim)
```

A GO here is a readiness statement only: no device claim, no primitive claim,
standing gate unchanged (no static primitive; kread `NONE`; kwrite `NONE`;
uid 501).

## Verdict

Statically audited; P1–P6 fixed with device-free tests; D1–D5 documented.
Remaining risk is device-gated (D1 partial-file residue) or bounded by
receipts (D5). Next gate run before any device session:
`python3 lab/device_readiness.py`.
