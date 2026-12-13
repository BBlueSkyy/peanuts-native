// Opt-in conservative output protection. Replay thread only; no shader keys,
// size heuristics, GPU reads or resource invalidation. Queries never initialize
// history: only a recorded draw commits its first attachment frame.
#ifndef VKA_PSOPRODUCER_H
#define VKA_PSOPRODUCER_H
#include <stdint.h>
#include "vka_psosync.h"
enum { VKPG_CAP = 4096 };
typedef struct { uint64_t serial, first; uint32_t level, base, count; } vkpg_target;
typedef struct { vkpg_target target[VKPG_CAP]; uint64_t overflow; } vkpg_state;

static inline int vkpg_first(vkpg_state *s, uint64_t serial, uint32_t level, uint32_t base, uint32_t count, uint64_t frame, int recorded) {
    if (!s || s->overflow || !serial || !count) return 1; // unknown/allocation failure: preserve the output
    uint64_t h = serial * UINT64_C(0x9e3779b97f4a7c15) ^ (uint64_t)level << 32 ^ (uint64_t)base << 16 ^ count;
    for (unsigned n = 0; n < VKPG_CAP; n++) {
        vkpg_target *t = &s->target[(h + n) & (VKPG_CAP - 1)];
        if (!t->serial) {
            if (recorded) *t = (vkpg_target){serial, frame, level, base, count};
            return 1;
        }
        if (t->serial == serial && t->level == level && t->base == base && t->count == count) return frame <= t->first;
    }
    if (recorded) s->overflow++;
    return 1; // saturation protects all writes instead of repeatedly scanning a full table
}
static inline int vkpg_why(unsigned colors_written, int depth_stencil_written, int first_frame) {
    if (colors_written > 1) return VKPS_MRT;
    if (depth_stencil_written) return VKPS_DEPTH;
    if (first_frame) return VKPS_FRESH;
    return 0;
}
#endif
