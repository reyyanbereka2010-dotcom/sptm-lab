# Device-side testing plan — CVE-2026-84495

> **Historical-target note:** This plan and its 2026-11-10 run targeted the
> historical `iPhone14,6` (`t8110` / iPhone SE 3) device (sibling/archived
> branch `ios-27.0.1-t8110-iphone14,6`). The active target on branch
> `ios-26.4.1-t8140-root-16e` is **iPhone 16e (`iPhone17,5`, `t8140` / A18,
> iOS 27.0.1 / `24A446`, `AiPhone`, UDID `<DEVICE_UDID_16E>`)**. All
> `24A446` VAs below remain `t8110`-specific provenance.

**Target:** iPhone SE 3 / A15 (`iPhone14,6`), iOS 27.0.1 (`24A446`), core kernel.
**Fixed reference:** iOS 27.2 (`24B119`); macOS 26.7.2 KDK as the symbol/fixed-code control.
**Scope of this session:** the two functions the static candidate matrix left as
`plausible`. Nothing else is a 84495 target here.

This plan turns the static result into the only thing that can move it forward —
a device run — without overclaiming. Read it with `docs/OPERATIONAL_TRUTH.md`.

> **Device run done (2026-11-10):** results in
> `results/device_test_84495_2026-11-10.md`. Short form — **H1 reachable and driven to
> ~16.3 M destroy-with-requests cycles, no panic**; **H2 unreachable** from a sandboxed
> app (`results/h2_unreachable_evidence_2026-11-10.md`); **no hit, no kernel corruption,
> no kernel read/write, no uid 0, no jailbreak**. The plan below is unchanged and still
> applies for deeper campaigns.

---

## 0. What is and is not established

The static work (see `results/cve_2026_84495_candidate_matrix_2026-11-10.md`)
established a *candidate*, not a bug you can drive. Stated plainly:

| Claim | Status |
|---|---|
| A kernel change exists at `_ipc_port_dnnotify` (24A446→24B119) | **evidence**: named function rewritten, guards added to a dead-name walk |
| A kernel change exists at `IOSKMapper::free` (24A446→24B119) | **evidence**: named lifetime function gains a release + `ldaddl -1` |
| Either change is a **use-after-free** | **hypothesis** — the delta *shape* fits a lifetime fix; no attacker-chosen store was found in either |
| Either change is **CVE-2026-84495** | **unresolved** — 84495 is not separable from 86916 in the 26.7.1→27.2 diff; no Apple text ties a function to 84495 |
| A controlled kernel write / read exists | **not established** — absence of evidence, not proof of absence |
| `uid 0` / jailbreak | **not in scope** — requires kern rw; nothing here produces it |

The two candidates are **not** the IOSurface notify UAF (CVE-2026-112477, the
`lck_mtx_lock(NULL)` panic in `results/panic_pulls_2026-11-07/`) and **not** the
request-table OOB index (CVE-2026-112507). The classifier below keeps all three
classes apart on purpose.

---

## 1. Success criterion and evidence bar

**Success = a kernel panic whose faulting PC lands in a 84495 candidate range.**

Because the probes only race kernel object lifetimes, a hit does not return a
userspace `kern_return_t` — it reboots the phone. The oracle is therefore the
panic report the device drops after reboot, and the answer is:

```sh
python3 lab/classify_84495_crash.py            # scans results/**/*.ips
```

which prints `HIT84495: yes` (exit 2) only when it maps a panic PC into:

| Range (static, 24A446) | Function | Class |
|---|---|---|
| `0xfffffff00a215e24–0xfffffff00a215f18` | `_ipc_port_dnnotify` | **84495 H1** |
| `0xfffffff00aa064c4–0xfffffff00aa065fc` | `IOSKMapper::free` | **84495 H2** |
| `0xfffffff00a21475c–0xfffffff00a21512c` | `ipc_port_request_{alloc,sparm,type,cancel}` | 112507 (not 84495) |
| `0xfffffff00a24a000–0xfffffff00a24a02c` | `lck_mtx_lock` | 112477 (not 84495) |

**What counts**

- A panic after a probe, with a `KernelCache slide` line, whose PC (and ideally
  LR/caller) map into an H1/H2 range above. The slide convention is
  `static = runtime − KernelCache slide` — *not* the `Kernel slide` field, which
  differs by `0x8000` (verified against the §268 ground truth in `STATUS.md`).

**What does not count**

- `uid=0`, a `kern_return_t`, a hang, or a userspace crash (SIGSEGV/SIGABRT).
- A panic anywhere else (e.g. the 11-01 AppleAVE2 store abort, the 11-07
  IOSurface null-lock). Those are real, but they are different bugs.
- **A clean run.** A survived probe falsifies nothing: the race window may just
  not have been hit. Never report "not vulnerable" from a clean run.

---

## 2. Hypotheses

| ID | Hypothesis | Command | Pass (hit) | Falsify |
|---|---|---|---|---|
| **H1** | `_ipc_port_dnnotify` walks a request table that is being mutated/freed, and 24A446 lacks the 27.2 liveness guards | `dnnotify 30 4` | panic PC in `0xa215e24–0xa215f18` | survived; or panic only in the 112507 band |
| **H2** | `IOSKMapper::free` races an outstanding unmap and 24A446 lacks the 27.2 release/refcount fix | `iokmap 30 4` | panic PC in `0xaa064c4–0xaa065fc` | survived; or panic only in a mapper-unrelated frame |

Both are bounded, non-destructive stressors: they allocate and free user-space
ports / IOKit connections for a fixed budget and then join. They do not write to
kernel memory, do not escalate privilege, and stop on their own.

### H1 — why this triggers `_ipc_port_dnnotify`

`ipc_port_dnnotify` only runs for an **inactive** port that still carries
outstanding dead-name / send-possible / no-senders requests. The probe:

1. registers `DEAD_NAME` + `SEND_POSSIBLE` + `NO_SENDERS` on a fresh receive
   port (sink send-once rights held),
2. destroys the port **with the requests still registered**, so
   `ipc_port_destroy → ipc_port_dnnotify` walks a live request table,
3. concurrently, a second class registers/cancels requests on the ports in the
   shared ring, freeing and reallocating request-table nodes across the walk,
4. a third class churns receive ports so the request nodes are recycled.

The 27.2 delta is a restructured walk with added liveness/NULL guards — the
fix shape for exactly this kind of freed-slot read.

### H2 — why this triggers `IOSKMapper::free`

`IOSKMapper` backs client memory maps. The 24A446→24B119 delta adds a release of
`[x19+0x18]` and an `ldaddl -1` on `[x19+0x10]` in `free`. The probe keeps a pool
of live `IOSurfaceRoot` connections and races two classes:

- **mapper**: `IOConnectMapMemory64` → read the first word (reachability proof) →
  `IOConnectUnmapMemory64`, repeatedly;
- **closer**: `IOServiceClose` a pooled connection (running `IOSKMapper::free`)
  while mapper threads may still be dropping mappings on it, then open a fresh
  connection to refill the pool.

A last-unmap-vs-destruction race is what the added release/refcount guards
protect against.

> **Device result (2026-11-10): H2 is unreachable from this app.** `IOSKMapper` is
> not an IOSurface object. It is a **skywalk** lifetime handle: the only path that
> constructs one from userland is `skmem_arena_mmap` →
> `IOSKMapperCreate` (`iokit/bsddev/skywalk/IOSkywalkSupport.cpp:1749`), reached only
> through **NECP** (`bsd/net/necp_client.c:10650`, `:10861`) or a **custom nexus
> channel bind** (`bsd/skywalk/nexus/nexus_adapter.c:2663`). Both require
> entitlements a sandboxed uid-501 app does not hold (`necp_skywalk_priv_check_cred`,
> `PRIV_NET_CUSTOM_PROTOCOL`, `com.apple.private.network.*`). Consequently every
> `IOConnectMapMemory64` in `iokmap` returns `0xe00002c2`
> (`kIOReturnBadArgument` — IOSurfaceRoot rejects literal memory types; a real
> surface ID is required) and `map ok=0`, so **no `IOSKMapper` is ever created and
> `free` is never executed**. The `IOSurfaceRoot` route was the wrong guess. H2 stays
> a static hypothesis until an entitled surface (a NECP/nexus platform client) is
> available (see §5).

---

## 3. Exact commands

### Build + install the probes (host)

```sh
# JBApp/LifetimeProbes.swift is new; the project is XcodeGen-generated.
xcodegen generate
./lab/install_spby.sh                 # builds, installs, launches, prints the iproxy hint
```

`install_spby.sh` uses `SPBY_UDID` (`<UDID>`) and bundle
`com.sptm-lab.SPBYHelper2` (product `VTDraw.app`).

### Reachability (host)

```sh
export SPBY_HOST=192.0.2.10          # cached IP; or: python3 lab/spby_remote.py discover
python3 lab/spby_remote.py --host "$SPBY_HOST" run "id"
python3 lab/spby_remote.py --host "$SPBY_HOST" run "help" | grep -E 'dnnotify|iokmap'
```

SSH (`:2224`, any credentials) only exists **while the app runs**; if it refuses,
open SPBY on the phone and tap *Start helper*.

### Run the session (host) — recommended

```sh
SPBY_SKIP_INSTALL=1 ./lab/run_84495_session.sh
# tune the budget:
DNN_SECS=120 DNN_THREADS=6 IOK_SECS=120 IOK_THREADS=6 ./lab/run_84495_session.sh
```

The driver runs H1 then H2, detects the SSH drop a panic causes, pulls any new
`panic*.ips` into `results/panic_pulls_84495_<stamp>/`, and classifies them.
Log: `results/run_84495_<stamp>.log`; summary: `results/run_84495_summary_<stamp>.md`.

### Or run a bounded H1 campaign (host) — preferred for long stress

A single long probe can outlast the SSH read timeout and leave the app's worker
pool degraded, which the one-shot driver can mis-read. Prefer many bounded rounds:

```sh
H1_ROUNDS=6 H1_DUR=75 H1_THREADS=4 ./lab/run_h1_campaign.sh
```

Each round is a `dnnotify` with a timeout budget well above the probe cap; a round
with no loop line but live SSH means a degraded app (relaunch), while SSH *gone*
after a round is the panic signal. It writes `results/h1_campaign_<stamp>.log` and
`results/h1_campaign_summary_<stamp>.md` and pulls + classifies at the end.

### Or run the probes one at a time (host)

```sh
python3 lab/spby_remote.py --host "$SPBY_HOST" run "dnnotify 60 4"
python3 lab/spby_remote.py --host "$SPBY_HOST" run "iokmap 60 4"
```

### After a panic (host)

The phone reboots and the app's SSH listener dies with it. Recover the report:

```sh
./lab/install_spby.sh                            # relaunch, or tap the app on the phone
PULL_ONLY=1 ./lab/run_84495_session.sh           # fetch new panics + classify
# or, already holding the .ips:
python3 lab/classify_84495_crash.py some.ips
```

Panics live at `/private/var/mobile/Library/Logs/CrashReporter/` on the device, but the
app **cannot read that directory itself** — its `ls`/`cat` there returns
`Operation not permitted` (the sandbox denies `opendir`, regardless of the app's
entitlements). The driver therefore pulls panics over **USB lockdown** with
`idevicecrashreport -k -u <UDID> <dir>`, which works even while the app is dead
after the reboot a panic causes:

```sh
idevicecrashreport -k -u <UDID> /tmp/pull
```

---

## 4. Safety and recovery

- The probes are **bounded** (`SECS` capped at 300, `THREADS` capped at 8) and
  **non-destructive**: no writes to kernel memory, no privilege change.
- A hit is a **kernel panic → reboot**. This is expected for this class of probe
  and is the evidence you want. Unsaved phone state is lost; nothing is
  bricked. Do not run while you need the device for anything else.
- If a probe hangs without panicking, the driver's timeout joins the workers and
  the remaining port/connection pool is cleaned up on return.
- If SSH stays up but the phone is unresponsive, force-reboot the phone; the
  panic (if any) is still in CrashReporter after it comes back.
- **App wedge (non-panic).** An over-long probe run can exhaust the app's GCD
  worker pool: probe loops then report `loops=0` while the main thread still
  answers commands. This is *not* a kernel fault. Recover with a process
  kill + relaunch:

  ```sh
  UDID=<UDID>
  pid=$(xcrun devicectl device info processes --device $UDID | grep -i vtdraw | awk '{print $1}')
  xcrun devicectl device process terminate --device $UDID --pid "$pid" --kill
  xcrun devicectl device process launch --device $UDID com.sptm-lab.SPBYHelper2 -- -startHelper
  ```

---

## 5. Gaps, and what this session does not settle

- **Attribution.** Even a hit in an H1/H2 range would prove *this build* is
  reachable through that function, **not** that the CVE is 84495. 84495 remains
  inseparable from 86916 in the 26.7.1→27.2 diff, and no Apple text names the
  function.
- **Primitive.** A panic establishes a lifetime fault at most; it does not by
  itself establish a controllable read/write. If a hit occurs, the next step is
  a targeted repro with controlled object contents, not a jump to "kern rw".
- **Coverage.** A clean run is a null result, not a negative. Budgets can be
  raised and thread counts varied; the static matrix already removed every
  candidate with a clearer primitive, so these two are the whole search space
  for a *reachable* 84495 change.
- **H2 is not reachable from this app (device-confirmed 2026-11-10).**
  `IOSKMapper::free` needs a live `IOSKMapper`, and the only userland construction
  path is `skmem_arena_mmap` via **NECP / a custom nexus client** — both gated by
  entitlements (`necp_skywalk_priv_check_cred`, `PRIV_NET_CUSTOM_PROTOCOL`,
  `com.apple.private.network.*`) that a sandboxed uid-501 helper cannot obtain.
  `IOSurfaceRoot` (the original guess) is the wrong object. H2 can only be driven
  from an entitled/network-extension or platform-signed client; it is **untested**,
  not disproven.
- **Probe robustness.** A single over-long `dnnotify` run (~300 s, 8 threads) can
  wedge the app: the GCD global pool stops scheduling probe workers while the main
  thread keeps seeding, so later runs report `loops=0`. Recovery is a process
  kill + relaunch (see §4). Run bounded rounds and relaunch on any wedge.
- **Fixed-side oracle.** On 27.2/`24B119` the corresponding expectation is an
  assertion (`brk`) instead of a silent UAF; running the 27.2 build is optional
  and not needed to interpret a 24A446 hit.
