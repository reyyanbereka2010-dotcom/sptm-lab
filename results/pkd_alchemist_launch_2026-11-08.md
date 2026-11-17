# PlugInKit Alchemist launch/access follow-up — 2026-11-08

## Target

- Device: iPhone14,6 / A15 / t8110
- OS: iOS 27.0.1, build 24A446
- Client: rebuilt `com.sptm-lab.SPBYHelper2`
- External comparison: `SKVLENT/iOS27-Research-Exploits` commit
  `5950f8962163504f44f1a04916e598fd9f42f425`

## Live launch result

The corrected PlugInKit request used the discovery-instance UUID recovered from
the match metadata:

```text
version=3 request=ready uuids=[B0A3B2D5-92C6-51CC-A486-2AC341D34B62]
```

`pkd` accepted the request and returned a `pidarray`. The device process list
then identified the returned process as:

```text
PID 1422  /System/Library/ExtensionKit/Extensions/AlchemistInferenceProvider.appex/AlchemistInferenceProvider
```

Repeated launches returned new PIDs (1410, 1413, 1418, 1420, 1422). The
helper itself stayed alive and remained uid 501. `task_for_pid` and
`proc_pidinfo(PROC_PIDT_SHORTBSDINFO)` against the launched PID were denied by
the app sandbox; no task port or process credentials were obtained.

## Access grant inspection

The matching `access` request returned one sandbox-extension token scoped to:

```text
com.apple.app-sandbox.read
/System/Library/ExtensionKit/Extensions/AlchemistInferenceProvider.appex
```

Consuming that token inside the helper allowed read-only access to the
extension's `Info.plist` and executable. The plist identifies:

```text
CFBundleIdentifier = com.apple.AlchemistInferenceProvider
EXExtensionPointIdentifier = com.apple.modelmanager.inferenceprovider
InferenceProviderIdentifier = alchemist-inference-provider
CFBundlePackageType = XPC!
```

The executable imports `AlchemistService.framework` and
`ModelManagerServices.framework`, and exposes the Swift
`InferenceProviderExtension` entry point. No standalone Mach service name was
present in the inspected binary. The access token did not grant write access,
task access, credential access, or a root shell.

## Launch-field gates

- `environment=dict:SPBY_TEST=probe` was rejected with the explicit requirement
  for `com.apple.developer.pluginkit.provide-environment`.
- An unavailable `persona` was rejected by the persona-selection gate.
- `preferredlanguages` and the ordinary `sandboxoverride` field did not change
  the returned PID or the helper's identity.

## Result

This is a real privileged-system extension launch and a usable read-only
PlugInKit access grant, but it is not a privilege-escalation primitive. The
authoritative helper check remained:

```text
uid=501 euid=501 gid=501
setuid(0) rc=-1 errno=1
```

No kernel read/write, credential mutation, task port, or uid-0 transition was
demonstrated.
