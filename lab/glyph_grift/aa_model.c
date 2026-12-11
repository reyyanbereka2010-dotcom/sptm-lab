/*
 * aa_model.c — hardware-exact model of the 24A446 rasterizer arithmetic.
 *
 * Uses the real conversion instructions (not C casts, which the compiler may
 * constant-fold into something that does not match the device) to reproduce:
 *
 *   aa_moveto: (int32_t)(0.5 + 4096*x)      -> fcvtzs wd, dn   (saturates)
 *   aa_lineto: (int32_t)(int64_t)(0.5+4096*x)-> fcvtzs xd,dn ; xtn (wraps)
 *
 * then the aa_add_edges bbox update from the advisory, the width_px sizing the
 * renderer uses, and the resulting out-of-bounds span past the coverage buffer.
 *
 * Output is compared against the frame map from aa_live/aa_locate: offsets 0x40
 * (destination row pointer), 0x48 (stack canary), 0x50 (first saved register).
 */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

static inline int32_t cvt_moveto(volatile double v)
{
    int32_t out;
    __asm__ volatile("fcvtzs %w0, %d1" : "=r"(out) : "w"(v));
    return out;
}

static inline int32_t cvt_lineto(volatile double v)
{
    int64_t t;
    __asm__ volatile("fcvtzs %x0, %d1" : "=r"(t) : "w"(v));
    return (int32_t)(uint32_t)(uint64_t)t;      /* xtn: low 32 bits */
}

int main(int argc, char **argv)
{
    /* trigger font parameters (fonts/gen_font.py) */
    int     N     = argc > 1 ? atoi(argv[1]) : 9;
    double  DX    = argc > 2 ? atof(argv[2]) : 33.0;
    double  LINE  = argc > 3 ? atof(argv[3]) : 32000.0;
    double  UPM   = 16384.0, TF = 1024.0, SCALE = 32767.0 / 16384.0;

    double dev_leaf = LINE * TF / UPM;                  /* leaf at device scale */
    double dev_line = dev_leaf;
    for (int i = 0; i < N; i++) dev_line *= SCALE;      /* N composites, each ~x2 */
    double dev_bbox = (DX * TF / UPM);
    for (int i = 0; i < N; i++) dev_bbox *= SCALE;

    volatile double v_line = 0.5 + 4096.0 * dev_line;
    volatile double v_bbox = 0.5 + 4096.0 * dev_bbox;

    int32_t cur_x   = cvt_moveto(v_line);   /* moveto on the trigger point */
    int32_t new_x   = cvt_lineto(v_line);   /* lineto on the same coordinate */
    int32_t rect_x  = cvt_moveto(v_bbox);   /* the small rect contour */

    printf("device: leaf=%.0f px  chain=%.0f px  rect=%.3f px\n",
           dev_leaf, dev_line, dev_bbox);
    printf("fixed : 0.5+4096*chain = %.0f (0x%llX)\n", (double)v_line,
           (unsigned long long)(uint64_t)(int64_t)v_line);
    printf("convert: moveto(fcvtzs w)=%d   lineto(fcvtzs x+xtn)=%d   rect=%d\n",
           cur_x, new_x, rect_x);

    /* aa_add_edges: bbox starts empty, then the rect contour, then the line */
    int32_t min_x = INT32_MAX, max_x = INT32_MIN;
    struct { int32_t a, b; const char *why; } edges[] = {
        { 0, rect_x, "rect contour" },
        { cur_x, new_x, "trigger line" },
    };
    for (unsigned e = 0; e < 2; e++) {
        int32_t c = edges[e].a, nx = edges[e].b;
        int32_t dx = (int32_t)((uint32_t)nx - (uint32_t)c);   /* wrapping sub */
        if (dx < 1) {
            if (min_x > nx) min_x = nx;
            if (max_x < c)  max_x = c;
        } else {
            if (min_x > c)  min_x = c;
            if (max_x < nx) max_x = nx;
        }
        printf("  after %-14s [%d, %d]  dx=%d\n", edges[e].why, min_x, max_x, dx);
    }

    /* width_px = ((max_x + 4095) >> 12) - (min_x >> 12), arithmetic shifts */
    int32_t width_px = (int32_t)(((uint32_t)(max_x + 0xfff) >> 12) - ((uint32_t)min_x >> 12));
    if (min_x < 0) width_px = ((max_x + 0xfff) >> 12) - (min_x >> 12);
    long buf_bytes = 4L * ((long)width_px + 16);

    /* the true extent the renderer must walk: the chain coordinate in px */
    long true_px = (long)(dev_line + 0.5);
    long cols_oob = true_px - (long)width_px;
    long bytes_oob = cols_oob * 2;          /* 16-bit slot per column */

    printf("\nsizing : width_px=%d -> %s(%ld bytes)  [gate: >1015 = malloc]\n",
           width_px, width_px > 1015 ? "malloc" : "alloca", buf_bytes);
    printf("walk   : true extent %ld px, buffer holds %d px\n", true_px, width_px);
    printf("OOB    : %ld columns past end = %ld bytes\n", cols_oob, bytes_oob);

    printf("\nframe targets : row pointer +0x40 (64), canary +0x48 (72), "
           "first saved reg +0x50 (80)\n");
    if (cols_oob < 0)
        printf("result : no OOB — bbox is larger than the walked extent\n");
    else if (bytes_oob < 64)
        printf("result : stops before the row pointer (%ld < 64)\n", bytes_oob);
    else if (bytes_oob < 72)
        printf("result : reaches the row pointer, stops BEFORE the canary\n");
    else
        printf("result : crosses the canary (+0x48) — cannot reach saved regs "
               "without tripping __stack_chk_fail\n");
    return 0;
}
