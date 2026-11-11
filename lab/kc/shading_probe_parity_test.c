/* Host regression test for JBApp/ShadingProbe.h's fake-page slot signature.
 *
 * On plain arm64 macOS the ptrauth intrinsics lower to no-ops, so the real
 * functions cannot tell discriminators apart here. Inject deterministic stubs
 * instead. The invariant under test is the one that made the shipped verifier
 * report a false positive:
 *
 *   spby_shading_112611() fills the fake page (even 8-byte slots -> blended-zero
 *   signature, odd slots -> address diversity) and then counts bytes that
 *   differ from what it *would* store, setting oob_confirmed = (changed > 0).
 *
 * The original verifier recomputed every slot with the address-diversity variant
 * only, so all even slots mismatched the blended fill and oob_confirmed was
 * always true. This test pins the fixed shared helper (sp_fake_page_changed),
 * which selects the variant per slot parity exactly like the filler.
 *
 * Build/run (driven by test_scanner_tooling.ShadingProbeParityTests):
 *   clang -I <repo-root> -O0 lab/kc/shading_probe_parity_test.c -o t && ./t
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Deterministic ptrauth stubs: sign() must depend on the discriminator so a
 * parity mismatch changes the bytes (a no-op sign would hide the defect). */
static uintptr_t stub_blend(void *slot) {
    return (uintptr_t)slot * 0x2545F4914F6CDD1Dull + 0x9E3779B97F4A7C15ull;
}
static void *stub_sign(void *cb, uintptr_t disc) {
    return (void *)((uintptr_t)cb ^ (disc * 0x9E3779B97F4A7C15ull)
                    ^ 0xA5A5A5A5A5A5A5A5ull);
}
#define SP_PTRAUTH_BLEND(slot) stub_blend(slot)
#define SP_PTRAUTH_SIGN(cb, disc) stub_sign((cb), (disc))

#include "JBApp/ShadingProbe.h"

/* Independent implementation of the documented fill semantics: every 8-byte
 * slot signed with address diversity, then the even slots overwritten with the
 * blended-zero variant. Deliberately does NOT call sp_fake_slot_ptr(), so it
 * pins the shared verifier against the real two-pass fill rather than against
 * itself. */
static void fill_documented(uint8_t *page, size_t size, void *cb) {
    for (size_t off = 0; off + 8 <= size; off += 8) {
        void *s = stub_sign(cb, (uintptr_t)(page + off));
        memcpy(page + off, &s, 8);
    }
    for (size_t off = 0; off + 8 <= size; off += 16) {
        void *s = stub_sign(cb, stub_blend(page + off));
        memcpy(page + off, &s, 8);
    }
}

int main(void) {
    enum { N = 256 };
    uint8_t page[N];
    void *cb = (void *)(uintptr_t)0x1234;
    int first = -2;

    memset(page, 0xCC, sizeof(page));
    fill_documented(page, sizeof(page), cb);

    size_t changed = sp_fake_page_changed(page, sizeof(page), cb, &first);
    printf("fresh page: changed=%zu first=%d\n", changed, first);
    if (changed != 0 || first != -1) {
        printf("FAIL: verifier flags its own fill as changed\n");
        return 1;
    }

    /* Negative control: a genuine single-byte change must be detected. Compute a
     * value guaranteed different from both the expected byte and the ignored
     * 0xCC sentinel. */
    uint64_t sig;
    void *s = sp_fake_slot_ptr(cb, page, 0);
    memcpy(&sig, &s, sizeof(sig));
    uint8_t expected0 = ((uint8_t *)&sig)[0];
    uint8_t poked = (uint8_t)(expected0 ^ 0x5A);
    if (poked == 0xCC) poked ^= 0x01;
    page[0] = poked;

    changed = sp_fake_page_changed(page, sizeof(page), cb, &first);
    printf("poked page: changed=%zu first=%d\n", changed, first);
    if (changed == 0 || first != 0) {
        printf("FAIL: verifier missed a real change\n");
        return 1;
    }

    printf("PASS\n");
    return 0;
}
