# Workqueue lifetime oracle — app-reachability negative (2026-11-21)

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: `com.sptm-lab.SPBYHelper2`, uid 501.

## Run

The bounded workqueue race probe ran with:

```text
wdqrace 10 4 1
wdqscan 128
```

The race probe's self-control succeeded, but no child process could be
created. The device returned `EPERM` for every spawn attempt:

```text
spawned=0 reaped=0 calls=0 ok=0 ebusy=0 esrch=0 eperm=0
other=[:] spawnErr=[1: 57050]
observed max nthreads=0 run=0 blocked=0 states=[:]
uid=501 survived=yes
```

The foreign-pid scan likewise produced no full workqueue records:

```text
ok=0 esrch=0 errnoHist=[:] short=[0: 128]
okPids=[] epermPids=[]
self=ok(nthreads=7 run=2 blocked=0 state=0) uid=501
```

The resident helper remained responsive after both probes. `krwprep status`
remained `target proof=CLOSED`, `kread backend=NONE`, `kwrite backend=NONE`,
with uid/euid/gid `501/501/501`.

## Grade

**CLEAN NEGATIVE — app-facing reachability for this workqueue oracle.** The
uid-501 container could not create a second process and could not obtain a
foreign process's 16-byte `PROC_PIDWORKQUEUEINFO` record. The race had zero
target calls, so this is not a negative for the kernel's internal UAF logic
when a valid foreign process exists. It is a clean negative for the required
app-reachable trigger in this container, and it establishes no kernel read,
kernel write, or privilege transition.

