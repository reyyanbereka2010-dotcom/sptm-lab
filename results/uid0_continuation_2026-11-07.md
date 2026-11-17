# UID-0 continuation — IPSW/Ghidra + live AVE/NECP checks

Device: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446 / app uid 501.

## Exact live results

`ave probe` through the repo SSH command surface:

```text
AVE probe: session created (AppleAVE2 913.43.1 path [O])
AVE probe: N=16463 VTSessionSetProperty=0 readback=1
AVE probe: N=16463 prepare → noErr
AVE probe: INVALID — the session holds readback=1, not N=16463.
```

The set call succeeds but the session retains `NumberOfTemporalLayers = 1`.
Therefore the historical `N=16463` boundary and all larger-N AVE results are
not measurements of the intended count. No panic or kernel write was attempted.

`probe -types AppleAVE2Driver` found the service instance, but the app cannot
open the privileged client: type 0 returned `0xe00002bd`, types 1–5 returned
`0xe00002e2` (`kIOReturnNotPermitted`), and types 6–7 returned
`0xe00002bd`. A targeted registry query also showed no
`IOUserClientClass`/`IOUserClientEntitlements` property exposed to the app.
This matches the external repo's direct-access barrier. The repo command had a
separate reporting bug that appended `CONFIRMED` after an invalid readback; the
command now reports `NOT CONFIRMED` unless the requested count was actually
retained and teardown completed cleanly.

`necpfuzz` reached the repo's bounded resolver-signature probe. The strongest
return was `EINVAL`/`ENOENT`; no unexpected write signal, crash, or uid change
was observed. The process remained uid 501.

The bounded ANE registration check also stayed before the suspected sink:
`aneoob lc=1` opened `H1xANELoadBalancer` as uid 501, but Table-B selector 2
returned `0xe00002c2` (`kIOReturnBadArgument`) for the program-create shape.
`mlock` succeeded, while `prepare()` failed, so no program registry entry was
created and no `processInputBufferMappingInfo` OOB count was fired.

The external repository's direct `ANEExploit.c` path was checked against the
same device. Its required `H11ANEIn`/`AppleH16ANEInterface` service is present,
but every `IOServiceOpen` type 0–7 returned `0xe00002c7` (`Unsupported`), and
no `AppleH16ANEInterface` instance matched. Thus its selector-2/33 request
cannot be issued from this app on 24A446.

Two additional live probes tested the reachable A15 `H1xANELoadBalancer`
surface rather than the unavailable direct interface. An exact descriptor-shaped
selector-2 request (`anepdesc type=1`) returned `0xe00002c2`
(`kIOReturnBadArgument`) with no scalar or structure output. A one-buffer
asynchronous request (`aneprog type=1 set=20:1:4,81c:1:4 wait=30`) returned
`0xe00002f0`, produced no nonzero structure output, and had no asynchronous
completion within 30 ms. Both probes ran as uid 501. These results further
place the suspected mapping sink behind an unaccepted request format on this
device; they do not provide a kernel write primitive.

The external repository's AVE/DPB property matrix was then ported into a
bounded `ave dpb` helper command and run on the A15. The safe results were:

```text
baseline                     prepare=0 encode=0
EncoderUsage=1               set=0
EncoderUsage=16              set=-12900
RCMode=1 or 20               set=-12900
UserDPBFramesForFaceTime=16  set=-12900
DPBRequirements=4            set=-12900
DPBElem=4                    set=-12900
```

All eight fresh sessions prepared and submitted one frame without a crash. The
only accepted property was `EncoderUsage=1`; the DPB-specific settings needed
by the external pointer-write candidate are rejected on this device, so that
candidate did not become app-reachable. No high-NTL or panic-band value was
used.

A setter-only sweep of `EncoderUsage=0..16` narrowed this further: only values
0 and 1 return success; values 2 through 16 return `-12900`. The sweep created
and invalidated fresh HEVC sessions without preparing or encoding, so it did not
exercise the unsafe DPB path.

The A15 IPSW contains the same DPB defect class described by the external
repo, now localized directly in this kernelcache. `0xfffffff0083d014c`
accepts `num_ref_frame < 0x11` and stores it at `+0x2d8`, then loops while
`index <= num_ref_frame`, copying three pointer families per iteration into the
DPB object. Its caller at `0xfffffff008532470` obtains the count from
`0xfffffff00855719c`, which caps the result at 16. The count helper contains
the same special branch: session fields `+0x227c == 1` and `+0x2224 == 7`
produce 15. The 27.2 fix described by the external research (`count < 0xd`)
is absent from 24A446. This confirms a static A15 OOB-pointer candidate, but
not reachability: the safe live matrix rejected the private DPB knobs, and no
DPB/SVE branch was observed or triggered. It is therefore not yet a kernel
R/W primitive and cannot justify a uid-0 claim.

The accepted-public-property follow-up was run with live `AppleAVE2` syslog
capture. Fresh sessions for the baseline, `EncoderUsage=1`,
`BaseLayerFrameRate=30`, `Quality=0.70`, `ExpectedFrameRate=30`,
`SourceFrameCount=8`, `MaxKeyFrameInterval=24`, `Priority=1`, and their
combined setting all returned `set=0`, `prepare=0`, and `encode=0`. The
kernel's client summaries showed the public values being consumed, but every
case remained at `TemporalLayer: 1`; there were no `SVE DPB`, `failed to create
DPB`, or GOP/DPB-manager messages. The combined case produced a normal
encoder `-1015` process error in the kernel log after the one-frame probe, not
a memory-safety signal or privilege change.

An additional Ghidra listing scan searched all instructions for accesses using
`#0x2224`, `#0x227c`, and `#0x2228`. In the AppleAVE2 region the first two
offsets occur as loads in the DPB/count consumers and no stores were found;
the literal stores at those numeric offsets were in unrelated kernel
functions with different object bases. This leaves the static count-15 branch
without an identified application-controlled writer.

The repo's mediated CoreMedia path still works as a cross-sandbox descriptor
read, but not as a privilege transition: `fdleak sanity` established the FigXPC
memory-origin handshake and vended a descriptor for
`/private/var/mobile/Media/iTunes_Control/iTunes`; the process remained
`uid=501`. The explicit `uid0`/`tryroot` probes also returned `EPERM` for
`setuid(0)`, `seteuid(0)`, and `setreuid(0,0)`, with no task-port shortcut.

## IPSW/Ghidra evidence

Exact kernelcache: `lab/kc/kernel-24A446.decompressed`, SHA-256
`786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`.

Ghidra loaded the Mach-O fileset and scanned `com.apple.driver.AppleAVE2`.
Relevant 24A446 `__cstring` addresses:

- `0xfffffff0072ed9c5` — `AVE_Client_CheckInfo`
- `0xfffffff0072ecfed` — `number of sub layer is out of range`
- `0xfffffff0072ecd0e` — `layer number is out of range`
- `0xfffffff00730aa09` — `NumberOfTemporalLayers` diagnostic format
- `0xfffffff00730aa3c` — second `NumberOfTemporalLayers` diagnostic format

The exact 27.2 comparison artifact is present at
`lab/kc/kernel-24B119.decompressed`; the repo's existing diff work identifies
the added AVE `CheckInfo` bounds as a hardening change, not a demonstrated
write primitive.

The stripped 24A446 AppleAVE2 user-client vtable is also present in the symbol
map at `0xfffffff007d02ae8`. The only class-specific overrides against the
`IOUserClient` vtable are lifecycle/dispatch plumbing (including the override
at slot 14, `0xfffffff008577c70`); Ghidra did not expose a direct public
`NumberOfTemporalLayers` setter or an app-reachable service instance.

The existing IPSW function-diff map pairs old `0xfffffff00842c124` with new
`0xfffffff00845526c` (`196` vs `577` instructions). Ghidra on 24B119 shows
the added validator rejecting multiple `pInfo`-like fields before the worker
call: offsets `+0x4f0`, `+0x538`, `+0x1624`, `+0x1798`, `+0x179c`, `+0x410`,
`+0x420`, and `+0x1658`, with explicit bounds and allowed-value checks. This
is a real AVE hardening diff and a useful target for a daemon-facing malformed
configuration, but it is not itself an app-controlled write or a uid-0 path.

An exact Ghidra decompile of 24A446 `AVE_Client_CheckInfo` at
`0xfffffff00842a98c` closed the remaining AVE static lead. The function only
reads the supplied structure, validates view/layer/chroma/frame fields through
bounded helpers, logs invalid values, and returns status codes. It contains no
attacker-controlled store and no kernel pointer or credential mutation.

The 24A446 NECP resolver-signature rewrite target at
`0xfffffff00a51f4f4` was also decompiled. Its stores populate a freshly
allocated list node and associated socket/session state; the input side reads
two fixed words and a flag from the parameter record. No user-sized index,
length-derived destination, or direct `ucred`/kernel-pointer store appears in
the function. The live app probe additionally failed before this parser's
required MPTCP/resolver setup, so this remains an unproven advisory reachability
lead rather than a usable kernel-write primitive.

The remaining CLCD/IMF setup lead was rechecked live. `imfbringup` reached
AppleCLCD2 type 0 as uid 501: selectors 4, 7, 8, 18, and 25 returned success,
but selector 5 remained unavailable for versions 1–4 and selector 15 returned
`0xe00002bc` (`kIOReturnCannotLock`) even after the setup sequence. A bounded
100-round `imfrace5` run achieved 200/200 selector-5 calls but 0 selector-15
successes; all 800 selector-15 attempts returned `0xe00002bc`, and the process
survived at uid 501. This closes the current bring-up gap without producing a
provider-vtable or memory-corruption primitive.

The root-daemon inventory found 319 declared root Mach services, of which 48
resolve from the app's bootstrap namespace. Generic one-dictionary messages to
the previously identified reachable services were either rejected, interrupted,
or returned service-level errors; no command execution, descriptor write, or
credential transition was exposed. The app remained uid 501.

The 24A446→24B119→24C5037i three-way IPSW diff was used to look for a fresh
non-graphics kernel lead rather than repeating the closed AVE/ANE paths. The
only meaningful kernel-side bounds additions with a stable A/B function match
were: an ioctl-family parser around `0xfffffff00a4a34f4` (the command words are
`SIOCSIFADDR`/`SIOCAIFADDR`-family values, and the body already performs
length/range checks), a CPU system-register decoder at
`0xfffffff00a3c54b0`, and a kernel address-range predicate at
`0xfffffff00a3ac4a0`. None contains an identified arbitrary kernel-pointer
store or a credential mutation. The 27.3-only APFS candidate was likewise a
small output-copy helper whose added check is `w5 >= 8` before a fixed
`[x6]`→`[x4]` copy; it has no direct call reference in the 24A446 APFS text.

The repository's canary-backed ioctl campaign then covered all 13 descriptors
available to uid 501 (`inet`, `inet6`, Unix, route, PF_SYSTEM, `/dev/*`, and
`/dev/aes_0`): 13,728 calls completed, with 240 successes and 13,488 errors,
`oob=0`, `weak_overrun=0`, and `userfault=0`. The app stayed alive and the
post-campaign identity was still `uid=501`. This closes the currently reachable
ioctl surface as a uid-0 path.

The IPC request-table race was also measured after reducing the harness's port
retention. The first run terminated on the process's 131,072-port resource
limit (`EXC_RESOURCE/PORT_SPACE` in `VTDraw-2026-11-07-231214.ips`); two later
runs terminated with ordinary app-side `EXC_BREAKPOINT` SwiftUI text-layout
crashes (`VTDraw-2026-11-07-231429.ips` and
`VTDraw-2026-11-07-231626.ips`). No kernel panic, kernel fault, OOB canary,
or uid transition was observed. The harness changes in `JBApp/IpcRace1.swift`
are therefore test-stability fixes only, not an exploit result.

The NECP probe was then extended to exercise the prerequisite path identified
by the static call graph. On the device, private `TCP_MULTIPATH` option `0x20`
was accepted for modes 1, 2, and 3, and each loopback connection to the helper
port succeeded. Submitting the exact 16-byte resolver-signature shape on those
connected sockets still returned only `EINVAL`/`ENOENT` at `SOL_SOCKET` and
`ENOPROTOOPT` at `IPPROTO_TCP`, for all three modes and both byte-9 variants.
There was no crash, unexpected output, kernel fault, or uid change. This
confirms the MPTCP socket prerequisite is reachable but does not reach a
usable resolver-parser write primitive on 24A446.

A fresh bounded SPTM §4E run (`race 4 2 classic 4 64`) also completed on the
device. The hardware path produced 12/12 formations and 12/12 `pte`-labelled
trials, but `pte_structured` was false in every case; the harness explicitly
classified these as scaler-shadow false positives. All three timing deltas had
0/4 structured hits, 0 canary reads, and 0 faults. The subsequent `tryroot`
check remained `uid=501`; direct `setuid`/`seteuid`/`setreuid`, root-file opens,
task ports, and privileged host ports were all denied.

The external repository's private IOSurface notification arm was added as the
bounded `iosnotify` command and run for 64 rounds with two setter/remover
workers and 48 retained spray surfaces per round. Every round's initial
registration succeeded; after releasing the surface while its ID remained
registered, the stale `set` and `remove` calls also succeeded (64/64 each),
matching the external repo's stale-registration observation. No surface ID was
reused, no process or device fault occurred, and the final identity remained
`uid=501`. This validates the lifetime defect's observable state but does not
yet provide a controlled freed-object overwrite or a credential write.

A higher-pressure repeat (`iosnotify rounds=256 spray=128 workers=4`) produced
the same result: 256/256 stale registrations remained settable and removable,
with zero ID reuse, zero process/device faults, and final `uid=501`. The
private IOSurface arm is therefore confirmed as a lifetime anomaly on this
device, but still lacks an observable corruption target or an elevation step.

The corresponding 24A446 IPSW handler was rechecked at
`0xfffffff009c5c1c0`. Its insertion stores are the ordinary list-link writes
`[node] = oldHead`, `[oldHead+8] = node`, `[client+0x188] = node`, and
`[node+8] = client+0x188`; the compared keys come from the request's kernel
object and the client argument. Teardown at `0xfffffff009c613ac` loads the
surface pointer from `client+0xe8` and calls the unlink helper with it. This
matches the stale-notify lifetime defect and identifies the concrete write
sites, but the current userland trigger supplies neither a controlled node
pointer nor a controlled list head. PAC checks and the existing consistency
branch remain intact, so the static path is not yet a write-what-where or a
credential mutation.

The previously untested ANE userclient type-4 table was also exercised. Its
stateful selector sequence reached table-B selector 2 and selector 5, but
selector 2 returned `0xe00002c2` and the asynchronous program request returned
`0xe00002f0` with no completion or output. Supplying nonzero input/output
buffer counts and reference values did not change that result; the process
remained alive at uid 501. Thus the type-4 table is present and callable, but
the real program-registration state needed to reach
`processInputBufferMappingInfo` is still absent.

## Current conclusion

This branch still has no demonstrated kernel read/write primitive that reaches
`ucred`, so uid 0 was not obtained. The AVE validator and the ANE registration
precondition are now both falsified as direct app-to-write paths. Any further
progress requires a new, concrete daemon-mediated submission primitive or a
separate kernel bug with a reproducible userland trigger; the current live
identity remains `uid=501`.
