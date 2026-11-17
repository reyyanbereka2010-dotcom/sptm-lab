# ANE B5/B6 stateful mapping recheck — 2026-11-11

Target: `MiPhone` / `iPhone14,6` / A15 / iOS 27.0.1 / build `24A446`.
The helper was rebuilt, installed, and launched successfully; the SSH helper
reported `uid=501`.

## Probe shape

`JBApp/SSHServer.swift`'s `anemapio state` branch performs the following
bounded sequence on one type-1 `H1xANELoadBalancer` connection:

1. selector 0 to initialize/populate the client-side descriptor-table path;
2. `IOConnectMapMemory64` checks for types `0`, `1`, and `4`;
3. selector 5 (B5) with the exact `0x828`-byte structure shape;
4. selector 6 (B6) with the same shape;
5. the same bounded map checks after B6.

The default request fields were `f800=0`, `f808=0`, `f810=1`, `f818=0`,
`f820=0`, with scalar 0 set to `1`. Returned mapping addresses are not
dereferenced. No unmap call is attempted unless a real mapping is returned.

## Live receipt

```text
[spby] /bin/sh unavailable (posix_spawn EPERM) — built-in interpreter active
anemapio: sel0 kr=0x00000000 (populate descriptor table)
  sel0 output[0..7]: 00 00 00 00 00 00 00 00
anemapio: stateful B5/B6 on same type=1 connection uid=501 scalar0=0x1 f800=0 f808=0 f810=0x1 f818=0 f820=0
  pre type=0 map=0xe00002c2 mapped=0 size=0
  pre type=0x1 map=0xe00002c2 mapped=0 size=0
  pre type=0x4 map=0xe00002c2 mapped=0 size=0
  sel5 B5 map kr=0xe00002f0 scalarOutCnt=1 scalarOut[0]=0 request=f800=0 f808=0 f810=0x1 f818=0 f820=0
  sel6 B6 unmap kr=0xe00002f0 request=f800=0 f808=0 f810=0x1 f818=0 f820=0
  post-B6 type=0 map=0xe00002c2 mapped=0 size=0
  post-B6 type=0x1 map=0xe00002c2 mapped=0 size=0
  post-B6 type=0x4 map=0xe00002c2 mapped=0 size=0
anemapio: stateful probe complete; mapped addresses intentionally not dereferenced
```

## Interpretation

- `sel0=0` did not create a program or expose a descriptor: all three map
  checks remained `0xe00002c2` (no descriptor / bad argument).
- B5 and B6 both returned `0xe00002f0` (`kIOReturnNotFound`), with no scalar
  handle and no request-state transition visible to the helper.
- This matches the statically identified program-handle registry miss before
  `processInputBufferMappingInfo`; the B5/B6 mapping/lifetime sink was not
  reached.
- Because no mapping was returned, there was no map–unmap ordering or lifetime
  test to run. No kernel-shaped value was treated as a pointer, and no kernel
  read/write or privilege change was demonstrated.

This is a negative receipt for the zero-state/default request, not proof that
an independently obtained valid program state could never reach B5/B6. The
app-reachable path still has no demonstrated source of that state.

Artifacts:

- raw device receipt: `results/krw_probe_2026-11-11j/anemapio_state.txt`
- build/install/launch receipt: `results/krw_probe_2026-11-11j/anemapio_state_install.log`
- implementation: `JBApp/SSHServer.swift` (`cmdANEMapIO`, stateful branch)

Standing verdict: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, helper identity `uid/euid/gid=501/501/501`.
