# G4 pkd typed XPC matrix — bounded negative, branch remains open

Date: 2026-11-21

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Client: temporary signed iOS probe, uid 501.

## Decisive-input coverage

The temporary probe sent 36 messages to com.apple.pluginkit.pkd. It used real
XPC UUIDs, UUID arrays, nested dictionaries, arrays of 256 values, 4 KiB data
objects, wrong types, and protocol-version zero. It exercised:

match, ready, access, annotate, bulk-annotate, find, remove, bulk, and add.

Observed reply classes were stable and request-specific:

- match: catalog matches dictionary with the known metadata object
- ready and access: no such plugin
- annotate and bulk-annotate: invalid request format, bad annotations dictionary
- find: Cannot locate PlugIn
- remove: invalid request format
- bulk: empty dictionary
- add: caller lacks entitlement for this operation
- version-zero variants: unsupported protocol version

There were no timeouts, XPC error events, probe crashes, or incomplete log
records. The probe wrote START and DONE markers around all 36 cases.

## Post-run oracle

After the probe exited, the resident helper sent another pkd request and got
Cannot locate PlugIn. The helper checks remained:

- uid/euid/gid 501/501/501
- target proof CLOSED
- kread backend NONE
- kwrite backend NONE

No credential mutation, privilege transition, kernel read, or kernel write was
observed.

## Grade

**CLEAN NEGATIVE for the 36 exercised typed pkd shapes [O].**

This is not a full G4 closure. The add path is entitlement-gated before its
request payload is consumed, and the valid annotation/bulk-annotation grammar
was not recovered. Therefore G4 remains later investigation rather than being
silently promoted to CLOSED.

## Required next condition

Recover one valid rules/annotations dictionary from the 24A446 protocol, then
run bounded mutations around that accepted schema while retaining the daemon
liveness and helper-identity oracles.
