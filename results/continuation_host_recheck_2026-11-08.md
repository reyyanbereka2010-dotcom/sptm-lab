# Continuation host recheck — MiPhone unavailable

Date: 2026-11-08  
Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446

## Device availability

`xcrun devicectl list devices` reports both physical iPhone14,6 entries as
`unavailable`. At the start of this continuation the cached SPBYHelper
endpoint was unavailable; an existing `iproxy` listener later allowed the
bounded `ipc1race` and read-only daemon checks to run. After the scaler
follow-up, the local forward remained present but the remote helper port reset
immediately, so no further device-side command could be issued.

## IPC request-table sink recheck

The 13 call sites of `0xfffffff00a215050` were disassembled with the local
24A446 kernel. Every reachable caller loads the index from a kernel object
field (`[object + 0xc]`, or the corresponding request-entry field), tests it
for zero, clears it, and then calls the sink. No call site passes a direct
userspace index or userspace value into the sink.

The sink still contains the static check/store mismatch: it computes a
checked substitute pointer but performs the load and stores through the
original indexed pointer. The existing device campaigns did not produce an
out-of-range request index, so this remains a latent static bug shape rather
than a demonstrated kernel write.

## Scaler selector-10 recheck

The A15 scaler handler at `0xfffffff008d035ec` requires a `0x18`-byte input,
accepts only a first-word state below `4`, stores that state at client `+0x160`,
and copies the remaining 16 bytes to client `+0x168`. This explains why the
public `0xDEAD0001`/`0xBEEF0002` marker ABI cannot be used verbatim on 24A446.
The adapted bounded teardown sequence was already replayed on MiPhone and
survived; it did not yield a stale-object oracle, kernel R/W, or uid 0.

## Build verification

The current helper source still builds for iPhoneOS:

```text
xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
  -sdk iphoneos -configuration Debug \
  -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build
** BUILD SUCCEEDED **
```

## Additional host-side sink checks

The scaler kext's `LC_FUNCTION_STARTS` was decoded from the `__TEXT` segment
base (`0xfffffff00752c0b0`), which places all 10,262 starts inside
`__TEXT_EXEC`; using the `__TEXT_EXEC` base would misattribute functions. The
corrected trace shows the selector-10 value is later consumed as a bounded
scalar by the `0xfffffff008d02b18` path (`ldr w1, [x0, #0x160]`), not as a
pointer or address. The 16-byte `+0x168` copy has no observed route to an
attacker-selected kernel destination in this path.

The six `copyin` sites previously classified as memory-loaded destinations
were also rechecked against their enclosing functions. The apparent sites
resolve to a stack buffer, an allocated socket-option mbuf, an allocated
`sockargs` mbuf, an entitlement-only path, or unreachable helper code. None
provides a user-selected `copyin` destination.

The seven sites left in the classifier's `UNKNOWN` bucket were checked as
well. `0xfffffff00a22a40c` and `0xfffffff00a7669d8` are argument-swap/helper
thunks; `0xfffffff00a3b1290` receives its destination from a helper-produced
stack result; `0xfffffff00a52a2dc` follows a kernel allocation into the
destination register; and `0xfffffff00a7cf594` is called with stack buffers
(`sp+0xe0` or `sp+0x80`). The remaining two are internal bounded helpers, not
direct user-pointer destinations. This leaves no `copyin(user_src,
user_controlled_kernel_dst, len)` site in the 24A446 image.

## Same-version registration-store recheck

The remaining sandbox registration-array shape was checked against its full
writer and reference set. `0xfffffff009fa99b0` is a kext-init routine, not an
app-dispatch handler: it executes the two `ldaddal`/indexed-store pairs once
and registers exactly two fixed `__DATA_CONST` profile pointers. The counter
has no second registration writer, no direct caller, and no address-taken
runtime reference from an app-visible table. The consumer only folds the
current entries into a 16-bit mask. Therefore the apparent unbounded array
index cannot be driven past two by uid 501.

The lower-threshold A↔B guard/store scan produced no additional signatures
outside the already-triaged kernel/kext set. The new core-kernel rows resolve
to stack or metadata arrays with loop, enum, or fixed-offset bounds; the
AppleAVE2 rows use bounded loop counters and stack destinations. No new
attacker-selected kernel destination/value pair was found.

Evidence: `results/sandbox_registration_lead_2026-11-08.md` and the current
`STATUS.md` §156 closure.

## Live IPC race recheck

With the SSH bridge available again, the remaining IPC lead was exercised at
higher concurrency:

```text
ipc1race 30 12
```

The run crossed 43 entry-table growth windows (`final_size=34133`), completed
`13,644,727` allocations, `1,240,958` notify registrations, and `25,568`
`sparm` arm rounds. The helper survived; no A-side panic, B-side fail-safe
`brk`, malformed-index signal, or device loss occurred. The post-run identity
remained `uid=501(mobile) euid=501(mobile) gid=501(mobile)`. This is a stronger
negative producer-oracle result for the existing IPC sink, not a kernel-write
primitive.

## Upstream and root-broker recheck

The referenced `SKVLENT/iOS27-Research-Exploits` repository advanced from the
local `0d466ab` to remote `1941092`. Its new material demonstrates a sandbox
escape into other app/shared containers and MobileGestalt-cache writes on an
iPhone 17 Pro/A19, while its own status still says kernel read/write and a
jailbreak were not demonstrated. It does not add an A15 kernel primitive.

The supplied `IOMFB_bics_daemon` missing-authorization PoC was also checked
against MiPhone. The root daemon is present in the launchd inventory, but
`com.apple.iomfb_bics_daemon.migration` is absent from the 48 root Mach
services reachable by this uid-501 process. Both the migration and base service
returned `Connection invalid` to the read-only `GetMigrationState` request.
The candidate therefore has no app-reachable entry point on 24A446.

## Fresh upstream refresh

`SKVLENT/iOS27-Research-Exploits` advanced from `1941092` to
`875f2fbbc62641977c869a0fbeb37e77b30310da`. The new commit only changes the
Bench27 UI to warn when a card can crash a daemon or panic the device; it adds
no new research artifact, kernel primitive, or A15-specific reachability
result.

## Scaler teardown follow-up

The existing crash-only scaler replay was attempted at a bounded ten-iteration
count after the earlier three-iteration run survived. The SSH transport reset
before the helper returned a result; the local `iproxy` listener remained up,
but the remote port immediately reset on subsequent `id`/`helper status`
requests. `devicectl` still reported the phone as booted but unavailable, and
the host could not relaunch the helper because CoreDevice returned error 4016
with no assertable states.

The panic reports available from the device predate this attempt. The newest
one, at 15:02, is a kernel-task data abort with the same IOSurface/IOGPU-shaped
stack already attributed in the existing Bench27/IOSurface records; it does
not contain an AppleM2Scaler frame. No new scaler panic, stale marker, kernel
read/write, credential mutation, or uid-0 result can therefore be attributed
to the ten-iteration attempt. This is an interrupted device run, not a
positive scaler result.

## Verdict

No new kernel read/write primitive or uid-0 transition was found. The helper
was build-ready before the interrupted replay, but the SSH bridge is not
currently usable and CoreDevice cannot relaunch it. The next meaningful step
still requires a new reachable primitive rather than another replay of the
closed IPC path.
