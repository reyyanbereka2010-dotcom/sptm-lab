#pragma once
#include <stdint.h>

// In-process fault trap for the shading probe.
//
// Swift cannot call sigsetjmp/siglongjmp (returns_twice), so the trap lives in
// C and the probe calls it with a callback. fn(arg) runs with SIGSEGV, SIGBUS,
// SIGABRT and SIGILL trapped; if one fires, the handler records signal,
// si_addr and the full arm64 register state, then siglongjmps back here.
//
// Returns 0 when fn() returned normally, the caught signal number on a trapped
// fault, or -1 if the trap could not be installed.

int spby_catch_fault(void (*fn)(void *), void *arg);

// Register/context readout for the most recent trapped fault. All fields are
// zero until a fault is trapped. pc/fp/sp/lr are the values *at the faulting
// instruction* — i.e. the draw frame, not the probe frame.
typedef struct {
    int32_t signal;
    int32_t pad;
    uint64_t addr;   // siginfo si_addr
    uint64_t pc;     // faulting instruction
    uint64_t fp;     // x29 at fault
    uint64_t sp;     // sp at fault
    uint64_t lr;     // x30 at fault
    uint64_t x[29];  // x0..x28 at fault
} spby_fault_info;

const spby_fault_info *spby_last_fault_info(void);

// Convenience aliases (kept for callers that only need these).
int spby_last_fault_signal(void);
uint64_t spby_last_fault_addr(void);

// x[i] at the fault (0 <= i < 29). C fixed arrays import into Swift as
// tuples, so index through this accessor instead of info.pointee.x.
uint64_t spby_fault_x(int i);

// Fault-time frame snapshot.
//
// Arm with spby_arm_snapshot(base, nq) immediately before the trapped
// callback; the handler copies [base, base + 8*nq) into a static buffer
// *at the fault*, before siglongjmp. This matters because the stack region
// below the probe frame is reused by every call the probe makes after the
// longjmp (String(format:), allocate, vm_read_overwrite...), so reading the
// same addresses afterwards returns the probe's own scratch, not the draw's
// state. Only the handler-captured copy is fault-time ground truth.
#define SPBY_SNAPSHOT_MAX 4096

void spby_arm_snapshot(uint64_t base, int nq);
const uint64_t *spby_snapshot(void);
int spby_snapshot_words(void);
