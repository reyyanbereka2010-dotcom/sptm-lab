# ANE archive MiPhone replay — 2026-11-08

Target: `MiPhone` / `iPhone14,6` / A15 / iOS 27.0.1 / build `24A446`.

## Adaptation and deployment

The archive’s service-reachability intent was adapted to the existing SPBY
Helper IOKit harness (`anetype`, `anefuzz`, and `anemapio`), which is already
signed for the connected MiPhone. The helper rebuilt, installed, and launched
successfully with `bash lab/install_spby.sh`.

The archive’s heap-spray function was not imported or executed. The archive
contains no model resources or entitlement capable of making its direct
H11/H16 path valid on this device.

## Live results

Archive service-name equivalents, type 1:

```text
H11ANEIn              -> open failed 0xe00002c7
H13ANEIn..H16ANEIn    -> service not present
AppleH11..AppleH16In  -> service not present
ANECompilerService    -> service not present
AppleNeuralEngine     -> service not present
```

The local ANE service behaved as follows:

```text
H1xANELoadBalancer type 1/4 -> opened, uid=501
Table-A sel 0/1              -> 0x00000000
Table-A sel 2..10            -> 0xe00002c2
Table-B sel 2                -> 0xe00002c2
Table-B sel 5/6              -> 0xe00002f0
Table-B sel 10               -> 0x00000000
IOConnectMapMemory64 0..20  -> 0xe00002c2
```

Post-run identity:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

## Verdict

The archive is not portable to MiPhone. Its required H11/H16 control-plane
service is absent or unsupported, and the reachable A15 data-plane client
does not accept the request format needed to reach program creation or the
candidate indexed path. No kernel read/write, credential mutation, crash
oracle, or uid-0 transition was observed.
