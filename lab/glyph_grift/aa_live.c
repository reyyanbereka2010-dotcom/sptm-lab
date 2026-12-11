/*
 * aa_live.c — in-process resolver for the CVE-2026-86950 rasterizer.
 *
 * Resolves everything at runtime from the live process image: which dyld
 * shared-cache image is CoreGraphics, where its __TEXT is, whether the
 * aa_double_to_fixed conversion pair is the vulnerable saturate/wrap split or
 * clamped, and the stack frame geometry around the coverage-buffer alloca.
 *
 * No addresses, no symbol names, no fixed offsets are baked in: candidates are
 * found from instruction encodings and the frame map is read out of the
 * function's own prologue, so the same binary works on any build / boot hash.
 *
 * Build (macOS):  clang -arch arm64e -O2 -o aa_live aa_live.c
 * Build (iOS):    clang -target arm64e-apple-ios27.0 -isysroot $(xcrun --sdk
 *                 iphoneos --show-sdk-path) -O2 -o aa_live_ios aa_live.c
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <dlfcn.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <mach-o/nlist.h>

/* ---- instruction encodings (masks ignore register operands) ------------- */
#define M_FCVTZS_W(w)  (((w) & 0xFFFFFC00u) == 0x1E780000u)   /* wN <- dM  */
#define M_FCVTZS_V(w)  (((w) & 0xFFFFFC00u) == 0x4EE1B800u)   /* v.2d ->   */
#define M_XTN(w)       (((w) & 0xFFFFFC00u) == 0x0EA12800u)   /* v.2s      */
#define GATE           1015u
#define M_CMP_GATE(w)  (((w) & 0xFFFFFC1Fu) == (0x71000000u | (GATE << 10) | 31u))
#define IS_PACIBSP(w)  ((w) == 0xD503237Fu)
#define M_STP_PRE(w)   (((w) & 0xFFC00000u) == 0xA9800000u)   /* [sp,#-N]! */
#define M_STP_OFF(w)   (((w) & 0xFFC00000u) == 0xA9000000u)   /* [sp,#N]   */
#define M_SUB_SP(w)    (((w) & 0xFFC003FFu) == 0xD10003FFu)
#define M_MOV_SP(w)    (((w) & 0xFFC003FFu) == 0x9100003Fu)

#define MAX_SAVES 8

struct frame {
    unsigned frame_size;
    unsigned locals_size;
    unsigned nsaves;
    struct { unsigned off; int rt, rt2; } saves[MAX_SAVES];
};

static const uint64_t CLAMP_POS = 0x41CFFFF800800000ull;  /* +1073737729.0 */
static const uint64_t CLAMP_NEG = 0xC1CFFFF800800000ull;  /* -1073737729.0 */

static int find_coregraphics(uintptr_t *text, size_t *size, char *name, size_t nlen)
{
    uint32_t n = _dyld_image_count();
    for (uint32_t i = 0; i < n; i++) {
        const char *nm = _dyld_get_image_name(i);
        if (!nm || !strstr(nm, "/CoreGraphics.framework/"))
            continue;
        const struct mach_header_64 *mh = (const struct mach_header_64 *)_dyld_get_image_header(i);
        if (!mh || mh->magic != MH_MAGIC_64)
            return 0;
        const uint8_t *p = (const uint8_t *)mh + sizeof(*mh);
        for (uint32_t c = 0; c < mh->ncmds; c++) {
            const struct load_command *lc = (const struct load_command *)p;
            if (lc->cmd == LC_SEGMENT_64) {
                const struct segment_command_64 *sg = (const struct segment_command_64 *)p;
                if (!strcmp(sg->segname, "__TEXT")) {
                    *text = (uintptr_t)mh;      /* __TEXT vmaddr == image header */
                    *size = (size_t)sg->vmsize;
                    snprintf(name, nlen, "%s", nm);
                    return 1;
                }
            }
            p += lc->cmdsize;
        }
    }
    return 0;
}

/* Prologue walk: frame size, static locals, then the dynamic alloca that
 * carves the coverage buffer immediately below the locals region. */
static int read_frame(const uint32_t *ins, size_t n, size_t start, struct frame *f)
{
    memset(f, 0, sizeof(*f));
    int have_frame = 0;
    for (size_t i = start; i < start + 18 && i < n; i++) {
        uint32_t w = ins[i];
        if (M_STP_PRE(w)) {
            unsigned imm7 = (w >> 15) & 0x7F;
            unsigned mag = (imm7 & 0x40) ? (0x80 - imm7) : imm7;
            if (!have_frame) {
                f->frame_size = mag * 8u;
                f->saves[f->nsaves].off = 0;
                have_frame = 1;
            } else {
                f->saves[f->nsaves].off = mag * 8u;
            }
            f->saves[f->nsaves].rt = w & 0x1F;
            f->saves[f->nsaves].rt2 = (w >> 10) & 0x1F;
            if (f->nsaves < MAX_SAVES - 1) f->nsaves++;
        } else if (have_frame && M_STP_OFF(w) && f->nsaves < MAX_SAVES) {
            unsigned imm7 = (w >> 15) & 0x7F;
            f->saves[f->nsaves].off = imm7 * 8u;
            f->saves[f->nsaves].rt = w & 0x1F;
            f->saves[f->nsaves].rt2 = (w >> 10) & 0x1F;
            f->nsaves++;
        }
        if (have_frame && M_SUB_SP(w)) {
            f->locals_size = ((w >> 10) & 0xFFF);
            return 1;
        }
    }
    return 0;
}

int main(void)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    uintptr_t text = 0; size_t size = 0; char name[512] = {0};

    printf("== aa_live: runtime CoreGraphics resolver ==\n");
    if (!find_coregraphics(&text, &size, name, sizeof(name))) {
        /* In a rendering process CG is already mapped; standalone, load it so
         * the resolver exercises the same dyld path. */
        void *h = dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics",
                         RTLD_LAZY | RTLD_NOLOAD);
        if (!h)
            h = dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics",
                       RTLD_LAZY);
        if (!h) {
            printf("[cg] not present and dlopen failed: %s\n", dlerror());
            return 2;
        }
        if (!find_coregraphics(&text, &size, name, sizeof(name))) {
            printf("[cg] dlopen succeeded but image not in the list\n");
            return 2;
        }
    }
    printf("[cg] %s\n     resolved __TEXT=%p size=%#zx\n", name, (void *)text, size);

    const uint32_t *ins = (const uint32_t *)text;
    size_t n = size / 4;

    size_t conv_w = 0, conv_v = 0, pairs = 0, gates = 0, clamps = 0;
    size_t gate_idx = 0;
    int have_gate = 0;
    for (size_t i = 0; i < n; i++) {
        uint32_t w = ins[i];
        if (M_FCVTZS_W(w)) conv_w++;
        if (M_FCVTZS_V(w) && i + 1 < n && M_XTN(ins[i + 1])) {
            conv_v++;
            /* saturating partner = nearest preceding 32-bit convert */
            for (size_t j = i; j > 0 && i - j < 0x600 / 4; j--)
                if (M_FCVTZS_W(ins[j])) { pairs++; break; }
        }
        if (M_CMP_GATE(w)) { gates++; if (!have_gate) { have_gate = 1; gate_idx = i; } }
    }
    for (size_t i = 0; i + 1 < n; i += 2) {
        uint64_t v; memcpy(&v, &ins[i], 8);
        if (v == CLAMP_POS || v == CLAMP_NEG) clamps++;
    }

    printf("[scan] text=%zu insns  fcvtzs.w=%zu  fcvtzs.v.2d+xtn=%zu  pairs=%zu\n",
           n, conv_w, conv_v, pairs);
    printf("[scan] 1015-gates=%zu  clamp-fp64-literals=%zu\n", gates, clamps);
    printf("[verdict] %s\n",
           (pairs && conv_v && clamps == 0) ? "VULNERABLE (saturate/wrap split, no clamp)"
                                            : "PATCHED (clamp present or wrap path gone)");

    if (have_gate) {
        size_t s = gate_idx;
        while (s > 0 && gate_idx - s < 1200) {
            if (IS_PACIBSP(ins[s]) && s + 1 < n &&
                (M_STP_PRE(ins[s + 1]) || M_SUB_SP(ins[s + 1])))
                break;
            s--;
        }
        struct frame f;
        if (read_frame(ins, n, s, &f)) {
            printf("[frame] gate@+%#zx from image base, prologue@+%#zx, frame=%#x locals=%#x\n",
                   gate_idx * 4, s * 4, f.frame_size, f.locals_size);
            for (unsigned k = 0; k < f.nsaves; k++) {
                unsigned d = f.locals_size + f.saves[k].off;
                int lr = (f.saves[k].rt == 30 || f.saves[k].rt2 == 30);
                printf("        buffer_end+%#04x  x%d,x%d  %s\n", d,
                       f.saves[k].rt2, f.saves[k].rt,
                       lr ? "return address (PAC-signed)"
                          : "callee-saved data (unsigned)");
            }
        } else {
            printf("[frame] could not derive prologue for the first gate\n");
        }
    }
    return 0;
}
