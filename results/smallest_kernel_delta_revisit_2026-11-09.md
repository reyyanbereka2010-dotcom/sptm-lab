# Smallest kernel/driver delta revisit — A15 / 24A446

## Scope

This pass rechecked the smallest 24A446→24B119 guard-delta candidates after
the tooling fixes. The objective was to separate tiny stubs, fixed-object
stores, selector hardening, and a genuinely kernel-write-shaped path. Static
addresses below are build-specific and are not treated as live pointers.

## Results

| Candidate | Evidence | Grade |
|---|---|---|
| `AppleH11ANEInterface` `0xfffffff008a83568` / `0x570` | A-side entries are `bti; brk #1` stubs. `kext_callers.py` found no direct callers and only one `__const` reference for each. | Not a sink; pairing/stub noise. |
| `IOHIDPowerSource` `0xfffffff009a70f4c` | The target has no direct callers and one `__const` reference. The surrounding body is a constructor/destructor-style fixed-object path, not an input/address/value store. | Not a sink; internal lifecycle code. |
| `AGXG14P` `0xfffffff0081ce7cc` → `0xfffffff0081da9c0` | A writes `w1` to three fixed fields (`this+0x1b24`, an internal subobject, and `subobject+0xa8`). B adds `0x64 <= w1 <= 100 * internal_count` before the same fixed-field stores. No app-controlled destination or arbitrary address materialization appears. The exact candidate has no direct BL callers; two same-kext code references point to callback/registration setup. | Hardening of an internal scalar; no kread/kwrite. |
| `IOMobileGraphicsFamily-DCP` `0xfffffff009a9a7fc` → `0xfffffff009ad78b8` | B adds `cmp w2,#0xbc; b.ls` before the authenticated vtable lookup at `this+0xa10`, returning `0xe00002c2` for larger indices. A performs the lookup without that upper bound. Four A-side `__const` references are indirect dispatch-table references; there are no direct BL callers. | Likely selector/index upper-bound hardening; pre-patch OOB dispatch/read shape, but not a write primitive. |
| `com.apple.kernel` IPC request-table `0xfffffff00a215050` → `0xfffffff00a255120` | A computes a request-table slot from an index and performs the slot read/zero/store sequence. B checks the computed range and traps on failure. A-side static scan finds 13 callers, all internal kernel code. Existing bounded `ipcfuzz`/`ipc1race` runs exercised related allocation/notification activity without an A-side panic or uid transition. | Strongest kernel-write-shaped lead, but producer/provenance remains unpinned; no demonstrated arbitrary address/value control. |

## Device-side boundary check

The current MiPhone remained reachable as a sandboxed `uid=501` process. Two
separate bounded calls were made against `AppleCLCD2`:

```text
selsweep svc=AppleCLCD2 sel=188 pats=1 secs=6
selsweep svc=AppleCLCD2 sel=189 pats=1 secs=6
```

Both reported `85 shapes, 0 calls, 0 reached`, because those indices are not
in the app-openable shape table. Direct zero-argument calls were then made:

```text
ioscall 188 svc=AppleCLCD2 si=0 st=0 so=0 sto=0
ioscall 189 svc=AppleCLCD2 si=0 st=0 so=0 sto=0
```

Both opened the service and returned `0xe00002c2` (`BadArgument`). This is
reachability of the service and an error-path observation only; it does not
prove that the internal `w2` DCP index reached the patched thunk.

## Verdict

The smallest driver candidates do not supply a kernel read/write primitive.
The DCP change is the clearest small security-boundary fix found in this
revisit, while the IPC request-table family remains the only candidate with
an actual A-side kernel write-shaped access. That candidate still lacks a
demonstrated app-controlled invalid request-table index and paired arbitrary
read. No uid-0 transition, arbitrary kernel read, or arbitrary kernel write
was observed.

Validation: `guard_store_scan.py` reported 8 indexed-store signatures and the
existing host/device test suites remained green before this report was added.
