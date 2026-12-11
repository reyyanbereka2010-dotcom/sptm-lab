# `ptmxrace` device recheck — app-facing trigger unavailable

<!--
[INPUT]: depends on the existing installed SPBYHelper2, the MiPhone
         iPhone14,6 / iOS 27.0.1 / 24A446 device, and the `ptmxrace` command.
[OUTPUT]: records the bounded ptmx lifetime-race attempt and separates
          app-openability from the untested kernel UAF path.
[POS]: device-result note for the tty_ptmx kqueue lifetime lead. It records
       no kernel read/write result and does not promote a zero-call run.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Helper: already-installed `com.sptm-lab.SPBYHelper2`, uid 501  
Device action: relaunched the existing bundle only. No app install, IPSW flash,
restore, update, or new iOS image was used.

## Question

Does the uid-501 helper reach the `/dev/ptmx` kqueue lifetime-race path that
was changed in 27.2, and does the bounded run produce a kernel memory result?

## Run

The first attempt hit a stale SSH endpoint after the device had invalidated the
previous helper connection. The existing installed bundle was relaunched with
`devicectl`; the bridge then returned uid 501. The bounded probe was retried:

```text
ptmxrace 30 4 close
```

The helper reported:

```text
mode=close slots=4 scanners=4
run: joined (30s cap)
ptys ok=0 master_fail=411384 slave_fail=0 reg_fail=0
closes=0 scans=0 zero=0 err=0
survived=yes  (no kernel abort observed this run)
```

The helper's own oracle states that a panic in the 24A446 ptmx kqops range
would be the positive lifetime-race signal. No panic, reboot, helper loss, or
new kernel report occurred. The post-run `krwprep status` remained:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
uid=501 euid=501 gid=501
```

## Grade

**CLEAN NEGATIVE — app-facing reachability for this container.** Every
`/dev/ptmx` master-open attempt failed, so the run created zero pseudo-terminals
and made zero kqueue registrations, closes, or scanner calls. The device-side
ptmx UAF oracle was therefore not exercised; this is not a clean negative for
the kernel's internal lifetime logic when a permitted ptmx client exists.

The run produced no kernel read, kernel write, kernel pointer disclosure,
credential mutation, UID transition, or privilege transition. The earlier
`ptmxrace` lead remains closed for this uid-501 app-facing container, while
the static kernel lifetime hypothesis remains distinct and untested.

