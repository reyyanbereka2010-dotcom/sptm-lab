#!/usr/bin/env python3
"""gen_syscall_kfuzz.py — turn bsd/kern/syscalls.master into the C table that
KFuzz.c drives.

The on-device fuzzer needs, per BSD syscall number, how many arguments the
kernel will read and what each one is (pointer / scalar / size / fd).  The
kernel table itself (bsd_syscall_table, 558 entries on 24A446) carries narg in
the packed word, but the argument *kinds* are only available from the syscall
prototypes.  syscalls.master is the generator Apple's makesyscalls.sh consumes,
so its numbering is the ABI contract; we cross-check a handful of stable
numbers against the 24A446 table in syscall_surface.py.

Kinds emitted:
    0 none   1 ptr   2 int   3 size   4 fd   5 s64
Flags:
    bit0 fd-returning (close the returned fd), bit1 blocking, bit2 skip
      (process-/fd-destructive: never call from inside the SSH-serving app).

Usage: gen_syscall_kfuzz.py <syscalls.master> <out.h> [kernel]
"""
import re
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
MASTER = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(_REPO, 'lab', 'tmp_work', 'xnu-main', 'bsd', 'kern', 'syscalls.master')
OUT = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(_REPO, 'JBApp', 'KFuzzSyscalls.h')
KERNEL = sys.argv[3] if len(sys.argv) > 3 else \
    os.path.join(_HERE, 'kernel-24A446.decompressed')


def kernel_stub_indices(path, count):
    """Indices whose kernel sy_call is the shared nosys/enosys stub.

    These slots have no handler: calling one makes nosys() deliver SIGSYS (or
    return ENOSYS).  They carry no attack surface, and SIGSYS has the default
    fatal disposition, so a sweep that touches one dies.  The kernel table is
    authoritative here — the master's slot names can disagree with the build
    (e.g. a number the master marks real but this kernel maps to nosys).
    """
    try:
        sys.path.insert(0, _HERE)
        from syscall_surface import MachO, BSD_TABLE, fixup
        from collections import Counter
        m = MachO(path)
        tgts = [fixup(m.q(BSD_TABLE + i * 24)) for i in range(count)]
        c = Counter(t for t in tgts if t)
        stubs = {a for a, _ in c.most_common(2)}   # nosys and enosys
        return {i for i in range(count) if tgts[i] in stubs}
    except Exception as e:                          # noqa: BLE001
        sys.stderr.write("gen_syscall_kfuzz: kernel stub scan skipped (%s)\n" % e)
        return set()

# syscalls whose return value is a file descriptor we must close ourselves, so a
# sweep does not exhaust our own descriptor table.
FDRET = {
    "open", "open_nocancel", "openat", "openat_nocancel", "open_dprotected_np",
    "openat_dprotected_np", "openbyid_np", "socket", "socketpair", "accept",
    "accept_nocancel", "kqueue", "kqueue_workloop_ctl",
    "pipe", "dup", "dup2", "shm_open", "fcntl", "getattrlist", "fgetattrlist",
}
# calls that would tear down or clone our own descriptors / process, or reboot
# the phone, or reach arbitrary syscalls, or install a signal/thread state that
# later faults us: never invoked from the fuzzer.
SKIP = {
    # indirect dispatch + process lifecycle
    "syscall", "exit", "fork", "vfork", "execve", "__mac_execve",
    "posix_spawn", "posix_spawnp", "abort_with_payload",
    "terminate_with_payload", "bsdthread_create", "bsdthread_terminate",
    "bsdthread_ctl", "bsdthread_register", "__pthread_canceled",
    "__pthread_markcancel", "__pthread_chdir", "__pthread_fchdir",
    "setprivexec",
    # signals: installing handlers / masks / returning can fault the caller
    "kill", "__pthread_kill", "sigaction", "sigaltstack", "sigpending",
    "sigprocmask", "sigreturn", "sigsuspend", "sigsuspend_nocancel",
    "__sigwait", "__sigwait_nocancel", "__pthread_sigmask",
    "__disable_threadsignal", "sigwait", "sigtimedwait",
    # debug/test hooks that make the kernel kill or reject the caller
    "debug_syscall_reject", "sys_debug_syscall_reject_config", "ptrace",
    # os_fault_with_payload delivers a simulated EXC_GUARD (GUARD_TYPE_USER) to
    # the caller and is rate-limited at 5 per process; it is a self-kill, not a
    # bug oracle.
    "os_fault_with_payload",
    # the guarded-fd family: guarded_kqueue_np/guarded_open_* create descriptors
    # whose guard id is read from our 0x11-filled buffer, and any plain
    # close()/write() on such a descriptor raises EXC_GUARD (GUARD_TYPE_FD) and
    # kills the caller -- harness self-harm, not a kernel bug.
    "guarded_open_np", "guarded_open_dprotected_np", "guarded_kqueue_np",
    "guarded_close_np", "guarded_write_np", "guarded_writev_np",
    "guarded_pwrite_np",
    # code-signing state: csops(0, CS_OPS_MARKINVALID|MARKHARD|MARKKILL|...) can
    # invalidate our own signature (forself is allowed) -> the task is SIGKILLed
    # with "CODESIGNING" on the next executed page.
    "csops", "csops_audittoken", "sys_csops", "sys_csops_audittoken",
    # address-space rewrites
    "shared_region_check_np", "shared_region_map_and_slide_np",
    "shared_region_map_and_slide_2_np", "map_with_linking_np",
    "mmap", "mmap_nocancel", "mprotect", "munmap", "msync", "mremap_encrypted",
    "mremap_encrypted", "_kernelrpc_mach_vm_deallocate_trap",
    # descriptor teardown / cloning (the kernel names several of these sys_*)
    "close", "close_nocancel", "sys_close", "sys_close_nocancel",
    "dup", "dup2", "dup3", "sys_dup", "sys_dup2", "sys_fcntl", "sys_fcntl_nocancel",
    "fcntl", "fcntl_nocancel", "shutdown", "pid_shutdown_sockets",
    # deliberate kernel panic / cross-arch trap entry points (not bug oracles)
    "reboot", "sys_panic_with_data", "sys_crossarch_trap",
    # limits / timers we rely on
    "setitimer", "setrlimit", "proc_rlimit_control",
    # mounts and reboot
    "reboot", "mount", "fmount", "unmount", "funmount", "pivot_root",
    "graftdmg", "ungraftdmg", "__mac_mount", "__mac_get_mount",
    # pid control
    "pid_suspend", "pid_resume", "pid_hibernate", "pid_shutdown_begin",
    "pid_shutdown_end", "task_inspect_for_pid", "task_read_for_pid",
    "task_name_for_pid", "proc_uuid_policy",
    # file-attribute writes / data fork exchange
    "setattrlist", "fsetattrlist", "exchangedata", "setlogin",
    "kdebug_trace", "kdebug_trace_string", "kdebug_trace64",
    "kdebug_trace_exit", "csrctl",
    # blocking waits with no timeout of ours
    "__semwait_signal", "__semwait_signal_nocancel",
    # pselect/ppoll take a sigset_t pointer: our 0x11-filled canary is handed in
    # as the mask, which then blocks our SIGALRM backstop and wedges the thread.
    "pselect", "pselect_nocancel", "ppoll", "ppoll_nocancel",
    # blocking calls whose wait the SIGALRM backstop cannot break: the _nocancel
    # variants ignore signals by design, and several waits (select/poll/kevent
    # with a NULL timeout, vm_pressure_monitor) park in an uninterruptible sleep.
    # A NULL/zero timeout given our argument space wedges the fuzzing thread
    # until the iOS hang watchdog kills the whole app.  Confirmed on device:
    # "ksysfuzz one 407" (select_nocancel) kills the app in under 6 s.
    "select", "select_nocancel", "poll", "poll_nocancel",
    "kevent", "kevent64", "kevent_id",
    "vm_pressure_monitor",
    "ulock_wait", "ulock_wait2", "sys_ulock_wait", "sys_ulock_wait2",
    "sem_wait", "sem_wait_nocancel", "semop",
    "aio_suspend", "aio_suspend_nocancel",
    "msgsnd", "msgsnd_nocancel", "msgrcv", "msgrcv_nocancel",
    "connect", "connect_nocancel", "accept", "accept_nocancel",
}
# calls that can park the calling thread; the SIGALRM backstop breaks them, but
# they are also worth running with a zero timeout where the ABI allows.
BLOCK = {
    "read", "read_nocancel", "readv", "readv_nocancel", "recvfrom",
    "recvmsg", "recvfrom_nocancel", "recvmsg_nocancel", "select",
    "select_nocancel", "pselect", "pselect_nocancel", "poll", "kevent",
    "kevent64", "kevent_id", "wait4", "wait4_nocancel", "waitid",
    "waitid_nocancel", "ulock_wait", "ulock_wait2", "psynch_cvwait",
    "sys_ulock_wait", "sys_ulock_wait2", "mach_eventlink_signal_wait_until",
    "psynch_mutexwait", "psynch_rw_rdlock", "psynch_rw_wrlock", "connect",
    "connect_nocancel", "accept", "accept_nocancel", "msgrcv", "semop",
    "sendto", "sendmsg", "shm_open", "sigwait", "setsockopt", "getsockopt",
    "getpeername", "getsockname", "setitimer",
}
# name -> fd kind (socket fds are named s / socket / sock)
FD_NAMES = {"fd", "s", "socket", "sock", "sockfd", "sfd"}

NONE, PTR, INT, SIZE, FD, S64, CNT = 0, 1, 2, 3, 4, 5, 6

# argument names that are *element counts*, not byte sizes: the kernel writes
# count*element_size bytes, so a boundary rung built from them overflows even a
# correct kernel.
COUNT_TOKENS = ("count", "nfds", "iovcnt", "nummatches", "setsize",
                "nitems", "nlink", "nl")


def kind(typ, name, raw=""):
    t = typ.strip()
    n = name.strip()
    if n in FD_NAMES or n.endswith("_fd"):
        return FD
    if "*" in raw or "*" in t or "addr_t" in t or "caddr_t" in t:
        return PTR
    if any(tok in n for tok in COUNT_TOKENS):
        return CNT
    if ("size_t" in t or "user_size_t" in t or "socklen_t" in t
            or "size" in n or "len" in n or "nbyte" in n or "bufsize" in n):
        return SIZE
    if ("off_t" in t or "uint64_t" in t or "int64_t" in t or "user_ssize_t" in t
            or "value" in n or "offset" in n or "ext_id" in n or "arg" == n):
        return S64
    return INT


def parse_params(proto):
    # proto: "int name(type arg, type arg, ...)" possibly with NO_SYSCALL_STUB
    lp = proto.find("(")
    rp = proto.rfind(")")
    if lp < 0 or rp < 0:
        return []
    inner = proto[lp + 1:rp].strip()
    if inner == "" or inner == "void":
        return []
    # split at top-level commas (no function-pointer args exist in this file)
    parts = [p.strip() for p in inner.split(",")]
    out = []
    for p in parts:
        toks = p.split()
        if len(toks) == 1:
            out.append((toks[0], "", p))
            continue
        name = toks[-1].strip().replace("*", "")
        typ = " ".join(toks[:-1])
        out.append((typ, name, p))
    return out


def main():
    rows = {}
    with open(MASTER) as f:
        for line in f:
            m = re.match(r"^\s*(\d+)\s+AUE_\w+\s+\w+\s*\{(.*?)\}", line)
            if not m:
                continue
            num = int(m.group(1))
            proto = m.group(2).strip()
            fn = proto.split("(")[0].split()[-1] if "(" in proto else ""
            proto = re.sub(r"\bNO_SYSCALL_STUB\b", "", proto).strip()
            # keep the first real prototype for a number; a later duplicate is
            # usually the #else branch that maps the slot to nosys/enosys.
            if num in rows and fn in ("nosys", "enosys"):
                continue
            if num in rows and rows[num][0] not in ("nosys", "enosys"):
                continue
            params = parse_params(proto)
            rows[num] = (fn, params)

    maxn = max(rows)
    stubs = kernel_stub_indices(KERNEL, maxn + 1)
    lines = []
    lines.append("// AUTO-GENERATED by lab/kc/gen_syscall_kfuzz.py from")
    lines.append("// lab/tmp_work/xnu-main/bsd/kern/syscalls.master — do not edit.")
    lines.append("#pragma once")
    lines.append("#include <stdint.h>")
    lines.append("")
    lines.append("#define KFZ_MAX_SYSCALL %d" % (maxn + 1))
    lines.append("#define KFZ_F_FDRET 1")
    lines.append("#define KFZ_F_BLOCK 2")
    lines.append("#define KFZ_F_SKIP  4")
    lines.append("")
    lines.append("typedef struct { const char *name; uint8_t narg; "
                 "uint8_t k[8]; uint8_t flags; } kfz_sysent_t;")
    lines.append("")
    lines.append("static const kfz_sysent_t kfz_sysent[KFZ_MAX_SYSCALL] = {")
    unknown = []
    for n in range(maxn + 1):
        if n not in rows:
            lines.append('    { "nosys", 0, {0,0,0,0,0,0,0,0}, KFZ_F_SKIP },')
            unknown.append(n)
            continue
        fn, params = rows[n]
        ks = [kind(t, nm, raw) for (t, nm, raw) in params][:8]
        while len(ks) < 8:
            ks.append(0)
        fl = 0
        if fn in FDRET:
            fl |= 1
        if fn in BLOCK:
            fl |= 2
        if fn in SKIP:
            fl |= 4
        if n in stubs:
            fl |= 4        # kernel maps this slot to the nosys/enosys stub
        if n == 0:
            fl |= 4        # index 0 is the indirect syscall dispatcher
        ks_s = ",".join(str(x) for x in ks)
        lines.append('    { "%s", %d, {%s}, %d },' % (fn, len(params), ks_s, fl))
    lines.append("};")
    lines.append("")
    with open(OUT, "w") as f:
        f.write("\n".join(lines))
    print("wrote %s: %d entries (0..%d), %d empty slots" %
          (OUT, maxn + 1, maxn, len(unknown)))


main()
