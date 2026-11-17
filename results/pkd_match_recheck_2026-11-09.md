# PlugInKit match recheck — 2026-11-09

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446, sandboxed SPBY helper,
uid 501.

## Observation

The unentitled helper sent the read-only request:

```text
xpcsend com.apple.pluginkit.pkd request=match version=3 uuids=uuid:ECF19A187AA64141B4DCA2E5123B2B5C
```

The daemon accepted the message and returned a `matches` data object reported
as 7,913,472 bytes. The same response and the same catalog key were returned
for a different synthetic UUID:

```text
uuid:00112233445566778899AABBCCDDEEFF
```

The returned bytes identify the system `AlchemistInferenceProvider` extension.
The helper extracted the first 1.5 MiB for inspection; it is a binary property
list containing ordinary bundle metadata, paths, identifiers, and declared
system entitlements.

## Control

The referenced extension's public file was readable directly by the same
sandboxed helper:

```text
/System/Library/ExtensionKit/Extensions/AlchemistInferenceProvider.appex/Info.plist
```

That control means the PlugInKit response does not establish unauthorized data
disclosure. The response is catalog metadata, not a privileged file read.

## Verdict

Not a vulnerability and not suitable for an Apple security report. The
synthetic UUID is not used as a meaningful selector in this probe, and the
returned metadata is available through a public system bundle. No daemon crash,
state mutation, credential change, kernel read/write, or UID transition was
observed.
