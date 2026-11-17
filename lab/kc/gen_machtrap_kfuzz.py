#!/usr/bin/env python3
"""gen_machtrap_kfuzz.py — turn osfmk/kern/syscall_sw.c's mach_trap_table into the
C table that KFuzz.c drives.

Mach traps are the *other* kernel entry surface beside the BSD syscall table:
`syscall(-trap, args...)` routes to mach_syscall(), which indexes the 128-entry
mach_trap_table.  The table itself carries only a name and an argument count, so
the argument *kinds* (pointer / scalar / size / fd) come from the trap signatures
in osfmk/mach/mach_traps.h (the PAD_ARG_ structs).

Only a non-destructive subset is emitted as callable; every other slot (and
every kern_invalid) carries the SKIP flag.  The excluded set is, by design:

  * 10,11,12,14,15  vm_allocate / vm_purgable / vm_deallocate / vm_protect /
                    vm_map  — these mutate our own address space and can tear
                    the harness's mappings out from under it;
  * 16,18..25,41,42 port lifecycle / guard — mutate our port namespace;
  * 31,32,47       mach_msg*  — block on a NULL/zero timeout;
  * 36..39         semaphore_*wait*  — block;
  * 44,45          task_name_for_pid / task_for_pid — privileged, will always
                    fail for uid 501, no memory-safety reach;
  * 58             pfz_exit — exits the process;
  * 62,90          clock_sleep_trap / mach_wait_until_trap — block for an
                    attacker-chosen interval;
  * 77             mach_port_request_notification — mutates a port;
  * 88             _exclaves_ctl_trap — 8 args of exotic dispatch;
  * 96             debug_control_port_for_pid — privileged debug surface;
  * 100            iokit_user_client_trap — the IOKit fast path, already
                    audited for writes in §150.

Kinds emitted (match KFuzz.c's enum):
    0 none   1 ptr   2 int   3 size   4 fd   5 s64
Flags:
    bit2 skip

Usage: gen_machtrap_kfuzz.py <syscall_sw.c> <out.h>
"""
import re
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
SRC = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(_REPO, 'lab', 'tmp_work', 'xnu-main', 'osfmk', 'kern', 'syscall_sw.c')
OUT = sys.argv[2] if len(sys.argv) > 2 else \
    os.path.join(_REPO, 'JBApp', 'KFuzzMachTraps.h')

NONE, PTR, INT, SIZE, FD, S64, CNT = 0, 1, 2, 3, 4, 5, 6
SKIP = 4

# trap number -> argument kinds, for the callable subset.  Argument order is the
# PAD_ARG_ order in osfmk/mach/mach_traps.h, which is also the register order.
ALLOW = {
    13: [PTR, PTR],                     # task_dyld_process_info_notify_get_trap(names, count)
    26: [],                             # mach_reply_port
    27: [],                             # thread_self_trap
    28: [],                             # task_self_trap
    29: [],                             # host_self_trap
    33: [INT],                          # semaphore_signal_trap
    34: [INT],                          # semaphore_signal_all_trap
    35: [INT, INT],                     # semaphore_signal_thread_trap
    40: [INT, INT, INT, PTR, PTR],      # port_get_attributes(target,name,flavor,info,count)
    43: [INT, INT, PTR],                # mach_generate_activity_id(target,count,out)
    46: [INT, PTR],                     # pid_for_task(port, out_pid)
    48: [PTR, INT, INT, INT],           # macx_swapon(filename,...)
    49: [PTR, INT],                     # macx_swapoff(filename,flags)
    50: [],                             # thread_get_special_reply_port
    51: [INT, INT, INT, INT],           # macx_triggers
    52: [INT],                          # macx_backing_store_suspend
    53: [INT],                          # macx_backing_store_recovery
    59: [],                             # swtch_pri
    60: [],                             # swtch
    61: [INT, INT, INT],                # thread_switch
    63: [INT, PTR],                     # mach_vm_reclaim_update_kernel_accounting(target,out)
    70: [INT, PTR, SIZE, PTR],          # host_create_mach_voucher(host,recipe,size,out)
    72: [INT, INT, PTR, PTR],           # mach_voucher_extract_attr_recipe(voucher,key,recipe,size*)
    76: [INT, INT, PTR],                # port_type(target,name,out_type)
    89: [PTR],                          # mach_timebase_info_trap(out)
    91: [],                             # mk_timer_create_trap
    92: [INT],                          # mk_timer_destroy_trap
    93: [INT, S64],                     # mk_timer_arm_trap
    94: [INT, PTR],                     # mk_timer_cancel_trap
    95: [INT, S64, S64, S64],           # mk_timer_arm_leeway_trap
}

TRAP_RE = re.compile(r"^/\*\s*(\d+)\s*\*/\s*MACH_TRAP\(([A-Za-z0-9_]+),\s*(\d+),")


def parse(path):
    rows = {}
    with open(path) as f:
        for line in f:
            m = TRAP_RE.match(line)
            if not m:
                continue
            rows[int(m.group(1))] = (m.group(2), int(m.group(3)))
    return rows


def main():
    rows = parse(SRC)
    if len(rows) != 128:
        sys.exit("expected 128 mach traps, parsed %d" % len(rows))
    lines = []
    nallow = 0
    for i in range(128):
        name, narg = rows[i]
        if i in ALLOW:
            kinds = ALLOW[i]
            if len(kinds) != narg:
                sys.exit("trap %d %s: %d kinds for narg=%d"
                         % (i, name, len(kinds), narg))
            flags = 0
            nallow += 1
        else:
            kinds = [NONE] * 8
            flags = SKIP
        k = ", ".join(str(x) for x in kinds[:8])
        while len(kinds) < 8:
            kinds.append(NONE)
        k = ", ".join(str(x) for x in kinds[:8])
        lines.append('    { "%s", %d, {%s}, %d },' % (name, narg, k, flags))

    with open(OUT, "w") as f:
        f.write("// AUTO-GENERATED by lab/kc/gen_machtrap_kfuzz.py from\n"
                "// lab/tmp_work/xnu-main/osfmk/kern/syscall_sw.c (mach_trap_table) and\n"
                "// osfmk/mach/mach_traps.h (argument signatures) — do not edit.\n"
                "#pragma once\n#include <stdint.h>\n\n"
                "#define KFZ_MAX_TRAP 128\n\n"
                "// kfz_sysent_t is defined by KFuzzSyscalls.h (same field layout).\n"
                "static const kfz_sysent_t kfz_machtrap[KFZ_MAX_TRAP] = {\n")
        f.write("\n".join(lines))
        f.write("\n};\n")
    print("wrote %s: 128 traps, %d callable, %d skipped"
          % (OUT, nallow, 128 - nallow))


if __name__ == "__main__":
    main()
