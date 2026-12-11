# G4 PKD real-plugin annotation callback recheck — clean bounded negative [O]

**Date:** 2026-11-22  
**Device:** MiPhone / iPhone14,6 / A15 / iOS 27.0.1 / build 24A446  
**Client:** `com.example.pkdannotatemiphone.20261122`, uid 501  
**Daemon:** `com.apple.pluginkit.pkd`  
**Recovered plug-in UUID:** `B0A3B2D5-92C6-51CC-A486-2AC341D34B62`

## Scope

This recheck used the recovered UUID of the real
`AlchemistInferenceProvider` plug-in. It did not use an invented UUID and it
did not replace the installed G7 observer or the resident helper.

The probe sent two protocol-v3 request shapes per launch:

1. `annotate` with the exact annotation keys `election`, `bootuuid`,
   `timestamp`, `extension`, and the one-element `uuids` array.
2. `bulk-annotate` with the same annotation object in an
   `annotations[uuid-string]` map.

The request contained the real plug-in UUID in both the single-request UUID
array and the bulk map. The probe did not interpret kernel addresses or
kernel values and did not attempt a file mutation.

## Device evidence

The corrected direct-libSystem XPC client ran three times. Every launch was
uid 501, exited with code 0, and produced both reply callbacks:

```text
pkd-real-annotation-probe uid=501
coremedia-anchor-valid=true
annotate-real: reply-received
bulk-annotate-real: reply-received
uuid=B0A3B2D5-92C6-51CC-A486-2AC341D34B62
no kernel address/value interpretation performed
```

The final two launches repeated the same output. No request timed out. No new
`pkd` crash report or device panic appeared. The only earlier crash reports
with `PKDAnnotateProbe` in the name came from the disposable client while its
own reply-description bridge was being repaired; the faulting thread was in
the probe's `xpc_copy_description`/reply-inspection path, not in `pkd`, and
those runs are excluded from the oracle.

## Verdict and boundary

**Clean bounded negative [O] for the exact real-UUID annotation request and
reply-liveness path.** On three corrected launches, `pkd` accepted both
message shapes far enough to invoke the reply handler and did not crash or
hang.

This does **not** close G4. The probe deliberately records callback receipt
instead of decoding the reply object, so it does not prove successful
annotation mutation or field-by-field semantic consumption. The entitlement-
gated `add` path and a successful mutation of an existing plug-in remain
untested. It also does not establish a kernel read, kernel write, arbitrary
kernel R/W, KASLR disclosure, or privilege transition.

