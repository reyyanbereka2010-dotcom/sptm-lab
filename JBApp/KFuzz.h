#pragma once
#include <stddef.h>
#include <stdint.h>

// KFuzz — on-device BSD syscall / sysctl / VFS-attribute fuzz campaign.
//
// Why this exists: every static route to an app-reachable kernel write on
// 24A446 came back negative (§150–§153).  The remaining blind spot is the
// indirect-dispatch surface — the 558-entry bsd_syscall_table — which a
// version delta cannot see into (a same-version bug is present in A and B
// alike).  This drives that surface directly from the uid-501 app with
// structured, canary-guarded arguments and a crash-surviving journal.
//
// Oracles, weakest to strongest:
//   * returned errno distribution (coverage sanity only)
//   * a canary byte outside the buffer the kernel was told about changed
//     (copyout overran the declared size) -> "weak"
//   * the head/tail guard around a boundary-placed buffer changed
//     (the kernel wrote past data_len) -> "OOB", the real signal
//   * kernel panic / device reboot: the last committed journal batch names
//     the culprit call; `ksysfuzz journal` reads it and `ksysfuzz bisect`
//     replays it one call at a time to pinpoint.

// Start (or restart) the campaign on a detached thread.  Returns 0 on start,
// -1 if a campaign is already running or arguments were rejected.
//   mode: "sweep" | "rand" | "all" | "sysctl" | "attr" | "proc" | "mach"
//         | "ioctl" | "one:<n>" | "tone:<n>"
//   maxn: highest syscall number for sweep/rand (clamped to KFZ_MAX_SYSCALL-1)
//   iters: total call budget, 0 = mode default
//   seed: xorshift64 seed (0 -> time derived)
int spby_ksysfuzz_start(const char *journal_path, const char *mode,
                        int maxn, long iters, uint64_t seed);

// Stop the running campaign (idempotent).
int spby_ksysfuzz_stop(void);

// 1 while a campaign thread is active.
int spby_ksysfuzz_running(void);

// Enumerate the descriptors the ioctl phase ("ioctl" / "all") will drive:
// opens the candidate socket/device set, formats one "fd=N name" line per
// descriptor into out, closes them, and returns the count.
int spby_kfuzz_fdprobe(char *out, size_t outlen);

// Deliver SIGALRM to the fuzzing thread from the caller's thread (diagnostic:
// verifies that a thread-directed signal breaks a blocked syscall).
void spby_kfuzz_poke(void);

// Format a human status block into out (NUL terminated).  Returns strlen.
size_t spby_ksysfuzz_status(char *out, size_t outlen);

// Decode the last last_n committed journal records into out.  Returns the
// number of characters that would be written (like snprintf); if it exceeds
// outlen the output is truncated at outlen-1.  last_n <= 0 means 40.
size_t spby_kfuzz_journal_dump(const char *path, int last_n,
                               char *out, size_t outlen);

// Replay the journal range [seq_lo, seq_hi] one call at a time.  Each replayed
// call is committed to <journal>.bisect and msync'd *before* it runs, and the
// buffer bases recorded in <journal>.bases are used to rebase pointer
// arguments, so a replay that kills the process still leaves the exact culprit
// in <journal>.bisect.  Runs on a detached thread like start().  This is the
// pinpoint pass after a panic narrowed the culprit to one batch.
int spby_kfuzz_bisect(const char *journal_path, uint64_t seq_lo,
                      uint64_t seq_hi);
