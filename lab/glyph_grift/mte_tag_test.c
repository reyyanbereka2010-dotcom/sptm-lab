/* xzone malloc MTE engagement test: pure-data malloc under checked-allocations.
 * Measures whether blocks are actually tagged (read back the memory tag) and
 * whether the OOB increments fault. Run plain vs signed (entitlement) builds. */
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <sys/sysctl.h>
#include <arm64/mte.h>

static void handler(int sig, siginfo_t *si, void *uc){
    (void)uc;
    printf("      child FAULT: sig=%d si_code=%d addr=%p\n", sig, si->si_code, si->si_addr);
    _exit(42);
}
int main(void){
    long f=0; size_t l=sizeof f;
    sysctlbyname("hw.optional.arm.FEAT_MTE",&f,&l,NULL,0);
    printf("[mte] hw.optional.arm.FEAT_MTE=%ld\n", f);
    struct sigaction sa = {0}; sa.sa_sigaction = handler; sa.sa_flags = SA_SIGINFO;
    sigaction(SIGSEGV,&sa,NULL); sigaction(SIGBUS,&sa,NULL);
    /* pure-data block: uint16_t coverage buffer, no pointers (matches CG's) */
    enum { BUFSZ = 4096 };                       /* 4*(width+16), xzone-tagged size */
    uint16_t *cov = malloc(BUFSZ);               /* TMO: pure-data inference */
    memset(cov, 0, BUFSZ);
    uint8_t tag = (uint8_t)((uintptr_t)mte_load_tag(cov) >> 56);
    printf("[mte] malloc(%d) @%p memory-tag=%#x -> blocks are %s\n",
           BUFSZ, (void*)cov, tag, tag ? "TAGGED (MTE active)" : "untagged");
    fflush(stdout);
    for (int cols = 8; cols <= 4096; cols += cols) {     /* 8,16,...,4096 cols */
        printf("[mte] walking +%d cols (%d bytes)...\n", cols, cols*2);
        fflush(stdout);
        volatile uint16_t *p = (volatile uint16_t *)cov;
        for (int i = BUFSZ/2; i < cols; i++)
            p[i] = (uint16_t)(p[i] + 0x1555);
        printf("[mte]   survived\n"); fflush(stdout);
    }
    printf("[mte] all walks survived\n");
    return 0;
}
