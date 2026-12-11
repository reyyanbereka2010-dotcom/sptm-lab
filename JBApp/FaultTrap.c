#include "FaultTrap.h"

#include <setjmp.h>
#include <signal.h>
#include <string.h>
#include <sys/ucontext.h>

#define SPBY_TRAP_MAX_SIG 4

static const int spbyTrapSigs[SPBY_TRAP_MAX_SIG] = {
    SIGSEGV, SIGBUS, SIGABRT, SIGILL,
};

static sigjmp_buf spbyTrapEnv;
static volatile sig_atomic_t spbyTrapArmed = 0;
static spby_fault_info spbyInfo;

// Fault-time frame snapshot, filled in the handler before siglongjmp.
static uint64_t spbySnap[SPBY_SNAPSHOT_MAX];
static uint64_t spbySnapBase;
static int spbySnapWords;

void spby_arm_snapshot(uint64_t base, int nq) {
    if (nq < 0) nq = 0;
    if (nq > SPBY_SNAPSHOT_MAX) nq = SPBY_SNAPSHOT_MAX;
    spbySnapBase = base;
    spbySnapWords = nq;
    memset(spbySnap, 0, sizeof(uint64_t) * (size_t)nq);
}

const uint64_t *spby_snapshot(void) {
    return spbySnap;
}

int spby_snapshot_words(void) {
    return spbySnapWords;
}

static void spbyTrapHandler(int sig, siginfo_t *info, void *uap) {
    if (!spbyTrapArmed) {
        // Not one of ours: return the signal to the default disposition so a
        // genuinely unexpected fault still crashes the app and leaves a report.
        signal(sig, SIG_DFL);
        raise(sig);
        return;
    }
    spbyTrapArmed = 0;
    memset((void *)&spbyInfo, 0, sizeof(spbyInfo));
    spbyInfo.signal = sig;
    spbyInfo.addr = info ? (uint64_t)(uintptr_t)info->si_addr : 0;
    if (uap) {
        const ucontext_t *uc = (const ucontext_t *)uap;
        spbyInfo.pc = (uint64_t)uc->uc_mcontext->__ss.__pc;
        spbyInfo.fp = (uint64_t)uc->uc_mcontext->__ss.__fp;
        spbyInfo.sp = (uint64_t)uc->uc_mcontext->__ss.__sp;
        spbyInfo.lr = (uint64_t)uc->uc_mcontext->__ss.__lr;
        for (int i = 0; i < 29; i++) {
            spbyInfo.x[i] = (uint64_t)uc->uc_mcontext->__ss.__x[i];
        }
    }
    // Fault-time frame copy: this is the only point at which the draw's frame
    // still holds what the faulting instruction saw. Everything below the
    // probe frame is reused once siglongjmp returns.
    if (spbySnapWords > 0) {
        const uint64_t *src = (const uint64_t *)(uintptr_t)spbySnapBase;
        for (int i = 0; i < spbySnapWords; i++) {
            spbySnap[i] = src[i];
        }
    }
    siglongjmp(spbyTrapEnv, 1);
}

int spby_catch_fault(void (*fn)(void *), void *arg) {
    struct sigaction sa;
    struct sigaction saved[SPBY_TRAP_MAX_SIG];
    int installed = 0;
    int caught = 0;

    memset(&sa, 0, sizeof(sa));
    sa.sa_sigaction = spbyTrapHandler;
    // SA_NODEFER keeps the other trapped signals deliverable while the handler
    // runs; SA_SIGINFO gives us si_addr and the ucontext register state.
    sa.sa_flags = SA_SIGINFO | SA_NODEFER;
    sigemptyset(&sa.sa_mask);

    for (int i = 0; i < SPBY_TRAP_MAX_SIG; i++) {
        if (sigaction(spbyTrapSigs[i], &sa, &saved[i]) != 0) {
            for (int j = 0; j < installed; j++) {
                sigaction(spbyTrapSigs[j], &saved[j], NULL);
            }
            return -1;
        }
        installed++;
    }

    memset((void *)&spbyInfo, 0, sizeof(spbyInfo));
    spbyTrapArmed = 1;

    if (sigsetjmp(spbyTrapEnv, 1) == 0) {
        fn(arg);
    } else {
        caught = spbyInfo.signal;
    }

    spbyTrapArmed = 0;
    for (int i = 0; i < installed; i++) {
        sigaction(spbyTrapSigs[i], &saved[i], NULL);
    }
    return caught;
}

const spby_fault_info *spby_last_fault_info(void) {
    return &spbyInfo;
}

int spby_last_fault_signal(void) {
    return spbyInfo.signal;
}

uint64_t spby_last_fault_addr(void) {
    return spbyInfo.addr;
}

uint64_t spby_fault_x(int i) {
    if (i < 0 || i >= 29) {
        return 0;
    }
    return spbyInfo.x[i];
}
