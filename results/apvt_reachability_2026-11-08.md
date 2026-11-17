# AppleVideoToolboxParavirtualization reachability check — 24A446

Date: 2026-11-08
Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446

## Source lead

The repository archive `au_research/apvt_sel0_double_release_uaf_20260720.zip`
contains a confirmed uid-501 kernel UAF in
`AppleVideoToolboxParavirtualizationDriver` selector 0 on a macOS VMAPPLE
guest. Its own evidence limits the result to a macOS-VM local kernel UAF: it
does not demonstrate a controlled free, arbitrary write, controlled PC, or
guest-to-host escalation.

The archive's status table says the issue was fixed in iOS 27/iPadOS 27 build
24A944. The attached target is older, 24A446, so the class was checked rather
than rejected solely by version.

## Target checks

The target kernelcache contains both strings:

```
AppleVideoToolboxParavirtualization
AppleVideoToolboxParavirtualizationDriver
```

The live read-only service probe was:

```
probe AppleVideoToolboxParavirtualizationDriver
```

Result:

```
AppleVideoToolboxParavirtualizationDriver svc=0 (no instance matched)
```

No user-client connection was obtained, so the archived selector-0 POC was
not run against the phone. Static inclusion in the kernelcache is not evidence
that the service is registered or app-reachable on this target.

## Result

This branch is closed for the attached phone: no live APVT service instance,
no selector execution, no crash, no kernel R/W, and no uid-0 transition.
