# External ANE direct-trigger replay — A15 / 24A446

Date: 2026-11-08  
Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446  
Source: `/tmp/ios27-research.mitvf4/repo/app/Sources/ANEExploit.c`

## External request shape

The external source is a direct `IOConnectCallStructMethod` trigger for the
H16/A19 ANE path. It looks up `H11ANEIn`, falls back to
`AppleH16ANEInterface`, opens type 1 (then type 0), builds a `0x3020`-byte
request with `usageType=1`, `totInputBuffers=200`, 200 input/output entries,
and calls selector 2 (then selector 33).

## Device replay

The matching services are not available to this A15 app:

```text
anetype H11ANEIn 1              -> open failed 0xe00002c7
anetype AppleH16ANEInterface 1  -> not present
anefuzz H11ANEIn                -> cannot open
```

The local A15 service is `H1xANELoadBalancer`, not either external target.
Replaying the closest local request shape through `aneoob` and `anecall`
reached the local dispatch boundary but returned `0xe00002c2` before program
creation; no crash, write signal, or privileged result occurred.

```text
aneoob type=1 lc=1   -> H1xANELoadBalancer type1, sel2 0xe00002c2
aneoob type=1 lc=20  -> H1xANELoadBalancer type1, sel2 0xe00002c2
anecall ... sel2     -> baseline 0xe00002c2
anecall ... sel5     -> baseline 0xe00002c2
```

## Verdict

The external ANE trigger is not portable to the target: its required H11/H16
service is absent, and the A15 H1xANELoadBalancer equivalent rejects the
request before the candidate parser path. This is not a kernel write or uid-0
result; the live helper remains uid 501.
