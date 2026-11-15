/*
 * CVE-2026-86950 harness — hardened build (arm64e PAC + MTE compile), lab use.
 *
 * Vendored from califio/publications MADBugs/CVE-2026-86950/trigger/render.c
 * (Calif, "CVE-2026-86950: The Great Glyph Grift", 2026-09-30) and rebuilt with:
 *   -arch arm64e                       PAC-protected call/return (pacibsp/autiasp)
 *   -march=armv8.5-a+memtag            MTE intrinsics available (arm64/mte.h)
 *   -mbranch-protection=pac-ret+bti    signed returns + BTI landing pads
 * The bug lives in the CoreGraphics shared cache (patch-state fingerprint in
 * aa_probe.c); MTE/PAC on the harness itself is measured in EXPLOIT_NOTES.md.
 */
#include <ImageIO/ImageIO.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "fonts/trigger.pdf";
    CFURLRef url = CFURLCreateFromFileSystemRepresentation(
        NULL, (const UInt8 *)path, strlen(path), false);
    CGImageSourceRef src = CGImageSourceCreateWithURL(url, NULL);
    CFRelease(url);
    if (!src) { fprintf(stderr, "CGImageSourceCreateWithURL failed\n"); return 1; }

    int sz = 256;
    CFStringRef k[] = { kCGImageSourceCreateThumbnailFromImageAlways,
                        kCGImageSourceThumbnailMaxPixelSize };
    CFTypeRef   v[] = { kCFBooleanTrue,
                        CFNumberCreate(NULL, kCFNumberIntType, &sz) };
    CFDictionaryRef opts = CFDictionaryCreate(NULL, (const void **)k,
        (const void **)v, 2, &kCFTypeDictionaryKeyCallBacks,
        &kCFTypeDictionaryValueCallBacks);

    fprintf(stderr, "creating thumbnail (arm64e/MTE build)...\n");
    CGImageRef img = CGImageSourceCreateThumbnailAtIndex(src, 0, opts);
    if (img) { fprintf(stderr, "survived (patched build): img=%p\n", (void *)img); return 0; }
    /* fallthrough: CG returns NULL */
    fprintf(stderr, "thumbnail failed\n");
    return 1;
}
