#include <stdint.h>

uint64_t get_caller_fp(void) {
    // return our caller's frame pointer (x29 saved in our frame = caller's fp)
    uint64_t fp;
    __asm__ volatile("ldr %0, [x29]" : "=r"(fp));
    return fp;
}
