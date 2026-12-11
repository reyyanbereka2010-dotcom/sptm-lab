/*
 * [INPUT]: depends on libSystem only (stdio, errno, string, sys/mman.h,
 *          pthread.h, mach/mach.h for the host page size). No entitlement is
 *          requested and no code is executed from the mappings it creates.
 * [OUTPUT]: exports `main`, which prints one line per executable-memory case:
 *          case name, return value, errno, and the resolved address. Build and
 *          run instructions live in jsc27/macos/README.md.
 * [POS]: the macOS counterpart of JBApp/JitProbe.swift Section B. It answers
 *        whether an unentitled process on this host can obtain executable
 *        memory, and under which API. It writes no file and calls no target;
 *        it is a rights measurement, not a JIT implementation.
 */

#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

/* --exec only: arm64e "mov w0, #7 ; ret" so a successful protection change can
 * be distinguished from a mapping the CPU refuses to fetch from. */
static const unsigned int STUB[2] = {0x528000e0u, 0xd65f03c0u};

#define PAGE 0x4000UL
#define LEN  PAGE

static void report(const char *name, void *p, int err) {
    if (p == MAP_FAILED) {
        printf("%-34s FAIL  errno=%d (%s)\n", name, err, strerror(err));
    } else {
        printf("%-34s OK    addr=%p\n", name, p);
    }
}

int main(int argc, char **argv) {
    int do_exec = (argc > 1 && strcmp(argv[1], "--exec") == 0);
    printf("page_size=%ld\n", sysconf(_SC_PAGESIZE));
    printf("pthread_jit_write_protect_supported_np=%d\n",
           pthread_jit_write_protect_supported_np());

    /* 1. anonymous RWX, no MAP_JIT */
    errno = 0;
    void *a = mmap(NULL, LEN, PROT_READ | PROT_WRITE | PROT_EXEC,
                   MAP_PRIVATE | MAP_ANON, -1, 0);
    report("mmap RWX (no MAP_JIT)", a, errno);

    /* 2. anonymous RW + MAP_JIT */
    errno = 0;
    void *b = mmap(NULL, LEN, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    report("mmap RW + MAP_JIT", b, errno);

    /* 3. anonymous RWX + MAP_JIT */
    errno = 0;
    void *c = mmap(NULL, LEN, PROT_READ | PROT_WRITE | PROT_EXEC,
                   MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    report("mmap RWX + MAP_JIT", c, errno);

    /* 4. anonymous RW, then mprotect RX */
    errno = 0;
    void *d = mmap(NULL, LEN, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANON, -1, 0);
    if (d != MAP_FAILED) {
        int r = mprotect(d, LEN, PROT_READ | PROT_EXEC);
        if (r != 0) report("mprotect RW->RX", MAP_FAILED, errno);
        else report("mprotect RW->RX", d, 0);
    } else {
        report("mprotect RW->RX (mmap failed)", d, errno);
    }

    /* 5. anonymous RW, then mprotect RWX */
    errno = 0;
    void *e = mmap(NULL, LEN, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANON, -1, 0);
    if (e != MAP_FAILED) {
        int r = mprotect(e, LEN, PROT_READ | PROT_WRITE | PROT_EXEC);
        if (r != 0) report("mprotect RW->RWX", MAP_FAILED, errno);
        else report("mprotect RW->RWX", e, 0);
    } else {
        report("mprotect RW->RWX (mmap failed)", e, errno);
    }

    /* 6. file-backed MAP_JIT is the shape a real JIT needs; skip content. */
    errno = 0;
    void *f = mmap(NULL, LEN, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANON | MAP_JIT | MAP_NORESERVE, -1, 0);
    report("mmap RW + MAP_JIT|NORESERVE", f, errno);

    if (do_exec) {
        errno = 0;
        void *g = mmap(NULL, LEN, PROT_READ | PROT_WRITE,
                       MAP_PRIVATE | MAP_ANON, -1, 0);
        if (g == MAP_FAILED) {
            report("exec: mmap RW", g, errno);
        } else {
            memcpy(g, STUB, sizeof STUB);
            __builtin___clear_cache((char *)g, (char *)g + sizeof STUB);
            errno = 0;
            if (mprotect(g, LEN, PROT_READ | PROT_EXEC) != 0) {
                report("exec: mprotect RX", MAP_FAILED, errno);
            } else {
                int (*fn)(void) = (int (*)(void))g;
                printf("%-34s called, returned %d\n",
                       "exec: mprotect RX then call", fn());
            }
        }
    }

    return 0;
}
