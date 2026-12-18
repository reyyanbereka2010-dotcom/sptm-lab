/**
 * [INPUT]: `Hotd0gShim.h` from the vendored hotd0g shim; libSystem
 *          `syscall()` and `unistd.h`.
 * [OUTPUT]: imports the hotd0g C shim into Swift and exposes
 *           `hd_mremap_encrypted(addr,len,cryptid,cputype,cpusubtype)`, the
 *           arm64 variadic-ABI wrapper for SYS_mremap_encrypted (489).
 * [POS]: bridging surface for the headless and unseal Swift views. The wrapper
 *        exists because a fixed-arity Swift function pointer to variadic
 *        `syscall()` corrupts the stack-passed arguments on arm64.
 */
#import "Hotd0gShim.h"

#include <unistd.h>

// libSystem's syscall() is variadic; on arm64 it reads its variable
// arguments from the stack. Calling it through a fixed-arity Swift
// function pointer passes garbage, so this C wrapper performs the call
// with the real variadic ABI.
static inline int hd_mremap_encrypted(unsigned long long addr,
                                      unsigned long long len,
                                      unsigned int cryptid,
                                      unsigned int cputype,
                                      unsigned int cpusubtype) {
    return (int)syscall(489, addr, len, cryptid, cputype, cpusubtype);
}
