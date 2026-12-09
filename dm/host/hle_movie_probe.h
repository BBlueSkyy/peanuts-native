#ifndef HLE_MOVIE_PROBE_H
#define HLE_MOVIE_PROBE_H
#include <stddef.h>
#include <stdint.h>

typedef struct { unsigned lo[3], hi[3]; } md_nv12_ranges;

// Bounded samples of the visible pixels, not the stride or slice padding.
// A range is evidence of variation, not proof that the whole frame is valid.
static inline int md_probe_nv12(const uint8_t *p, size_t len, int w, int h, int stride, int slice, md_nv12_ranges *r) {
    if (!p || !r || w < 2 || h < 2 || (w & 1) || (h & 1) || stride < w || slice < h ||
        (size_t)slice > len / (size_t)stride) return 0;
    size_t uv = (size_t)stride * (size_t)slice;
    if ((size_t)(h / 2) > (len - uv) / (size_t)stride) return 0;
    for (int c = 0; c < 3; ++c) { r->lo[c] = 255; r->hi[c] = 0; }
    for (unsigned y = 0; y < 16; ++y) for (unsigned x = 0; x < 16; ++x) {
        size_t py = (size_t)((uint64_t)(unsigned)h * y / 16), px = (size_t)((uint64_t)(unsigned)w * x / 16);
        size_t a = py * (size_t)stride + px;
        size_t b = uv + (py / 2) * (size_t)stride + (px & ~(size_t)1);
        unsigned v[3] = {p[a], p[b], p[b + 1]};
        for (int c = 0; c < 3; ++c) { if (v[c] < r->lo[c]) r->lo[c] = v[c]; if (v[c] > r->hi[c]) r->hi[c] = v[c]; }
    }
    return 1;
}
#endif
