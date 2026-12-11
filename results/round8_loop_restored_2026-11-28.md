# Round 8 — device loop restored; write primitive still absent

<!--
[INPUT]: MiPhone after the certificate was trusted on the device; the rebuilt
         helper (/tmp/krw_out, pinned commit cacdf228 + KRWRepeat overlay);
         results/decmpfs_vectors_regen and the 16-layout variant sweep.
[OUTPUT]: device-verified status/run path, a fail-closed guard for empty
          captures, and the measured refutation of 16 resource-fork layouts.
[POS]: restores the measurement loop on hardware and closes the vector-format
       question for this round; it does not create a write backend.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`, helper `com.sptm-lab.SPBYHelper2`

## 1. Device loop is live again

The launch failure from the previous round is gone: after the certificate was
trusted on the device, the rebuilt helper installs and starts, and the harness
talks to it:

```text
$ python3 lab/krw_repeat.py status
device: iPhone14,6 uid=501 ...
krw gate: build=24A446 pinned=24A446 MATCH
kread backend: NONE
kwrite backend: NONE
capability: decmpfs[bounded_disclosure]=available csops[bounded_disclosure]=absent
            address_select[address_select]=absent
candidates: 2 from Documents/krw_pin.json
```

Notes from this cycle, both real:

- The app had been **uninstalled by the system** between rounds (`ideviceinstaller
  list` no longer contained the bundle, launch returned OSStatus `-10814`
  `kApplicationNotFoundErr`). Reinstalling from the same signed product restored
  it; `Documents` is wiped on every reinstall, so the ledger starts empty again.
- `lab/krw_push_vectors.py` pushed 49 files in one go without error once the
  helper was alive; the earlier `kex_exchange_identification: read: Connection
  reset by peer` was the dead helper, not the transport.

## 2. The regenerated vectors do not decompress — 16 layouts tested

All 16 combinations were generated from one plaintext (128 KiB of zeros) and
swept in a single device pass:

```text
type 3 / type 4  x  table offset absolute / from end  x
entry size compressed / uncompressed  x  footer [num,off,magic] / [magic,num,off]

every config: stat size=131072 readback=0B expected=131072B
```

The kernel accepts the 16-byte xattr header (it reports the right `stat` size for
every variant, which settles the header layout) but the read returns nothing, so
the resource-fork payload is rejected by the decoder in all sixteen shapes. The
one branch not tested is the original codec: the surviving blob was type 4 with a
910-byte fork for the same 128 KiB, i.e. LZVN, and no LZVN encoder exists here.

Conclusion: the vector *format* is not recoverable by search from the data that
survived. Either the decoder is driven from an LZVN stream (needs an encoder), or
the layout differs in a way none of the sixteen probes covers.

## 3. New guard: an empty capture can never be graded

Previously an all-zero capture set produced `samples=4 ... grade:
NO_STABLE_OFFSET`, which reads like a negative result when in fact nothing was
measured. `capture_problem()` in `lab/krw_repeat.py` now refuses first:

```text
$ python3 lab/krw_repeat.py run --samples 3 --gap-ms 200
run: every sample is empty (3 file(s), 0 words) — the vector did not decompress;
     refusing to grade          [exit 2, no receipt written]
```

Covered by a unit test (`test_empty_capture_is_refused`, suite now 25 tests).

## 4. Write gate verified on hardware

The goal for this round is a repeatable *write*, so the refusal path was checked
explicitly rather than assumed:

```text
$ python3 lab/krw_repeat.py write64 0xfffffff007004000 0x41414141
  effect: no store was issued; kernel memory is unchanged
  next: a backend must pass the capability gate in `krw backends`
```

No store is issued and no address is dereferenced. `read64` behaves identically.
This is the fail-closed state, not a working primitive.

## 5. What a write backend still needs

For a *repeatable write* the chain is strictly longer than for a read:

1. an address-select backend (still absent — `copyout`/`copyin`/`uiomove` stay
   unanchored on 24A446, body shape 0.054, no gated callee-graph candidate);
2. a **store** endpoint reachable from an app-openable surface, with a
   caller-controlled destination — none of the 437 resolved kext→kernel targets
   is a copy endpoint, and no store-side target has been identified at all;
3. a verification path: write V to A, read A back, compare, repeat N times with
   parity — the harness already models this shape for reads, and
   `write64` refusal is covered by the existing 9-point selftest.

Until (1) and (2) exist, `kwrite backend: NONE` is the correct, verified state.

## 6. Reproduce

```sh
bash lab/krw_build.sh /tmp/krw_out
xcrun devicectl device install app --device <DEVICE_UDID_14_6> \
    /tmp/krw_out/dd/Build/Products/Release-iphoneos/VTDraw.app
xcrun devicectl device process launch --device <DEVICE_UDID_14_6> \
    com.sptm-lab.SPBYHelper2 -- -startHelper
python3 lab/krw_repeat.py status
python3 lab/krw_repeat.py write64 0xfffffff007004000 0x41414141   # refuses
python3 lab/krw_repeat.py run --samples 3 --gap-ms 200            # refuses: empty capture
```
