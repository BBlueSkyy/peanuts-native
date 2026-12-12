// Bounded, observational provenance for work skipped during pipeline compilation.
// No Vulkan calls, guest reads, allocations or rendering decisions. Replay thread only.
#ifndef VKA_PSOTRACE_H
#define VKA_PSOTRACE_H
#include <stdint.h>
#include <stddef.h>

enum { VKPT_CAP = 2048, VKPT_LINES = 16384 };
typedef struct { uint64_t image, addr, bytes; } vkpt_ref;
typedef struct {
    vkpt_ref ref;
    uint64_t key, first, last, skips, copies, pass;
    unsigned stage, seen;
    int live;
} vkpt_record;
typedef struct { vkpt_record r[VKPT_CAP]; unsigned used; uint64_t lost; } vkpt_state;

// 1: same image generation. 2: overlapping guest storage, a possible alias only.
// Views/subresources and whether a shader actually samples a bound input must
// still be checked in the event log or a targeted A/B; this is not a taint proof.
static inline int vkpt_match(vkpt_ref a, vkpt_ref b) {
    if (a.image && a.image == b.image) return 1;
    if (!a.addr || !b.addr || !a.bytes || !b.bytes) return 0;
    return (a.addr <= b.addr ? b.addr - a.addr < a.bytes : a.addr - b.addr < b.bytes) ? 2 : 0;
}
static inline int vkpt_mark(vkpt_state *s, vkpt_ref ref, uint64_t key, unsigned stage, uint64_t frame, uint64_t pass, int *fresh) {
    int vacant = -1;
    *fresh = 0;
    if (!ref.image && (!ref.addr || !ref.bytes)) return -1;
    for (unsigned i = 0; i < s->used; i++) {
        vkpt_record *r = &s->r[i];
        if (!r->live) { if (vacant < 0) vacant = (int)i; continue; }
        if (r->key == key && r->stage == stage && r->ref.image == ref.image && r->ref.addr == ref.addr && r->ref.bytes == ref.bytes) {
            r->last = frame; r->skips++; return (int)i;
        }
    }
    if (vacant < 0) {
        if (s->used == VKPT_CAP) { s->lost++; return -1; }
        vacant = (int)s->used++;
    }
    s->r[vacant] = (vkpt_record){.ref = ref, .key = key, .first = frame, .last = frame, .skips = 1, .pass = pass, .stage = stage, .live = 1};
    *fresh = 1;
    return vacant;
}
static inline int vkpt_copy_mark(vkpt_state *s, vkpt_ref ref, uint64_t key, unsigned stage, uint64_t frame, uint64_t pass, int *fresh) {
    int i = vkpt_mark(s, ref, key, stage, frame, pass, fresh);
    if (i >= 0) { s->r[i].skips--; s->r[i].copies++; }
    return i;
}
// First bound consumer in the producer's frame and first one in a later frame.
static inline int vkpt_use(vkpt_record *r, vkpt_ref ref, uint64_t frame) {
    if (!r->live || (r->seen & 3u) == 3u || frame < r->first) return 0;
    unsigned bit = frame > r->last ? 2u : 1u;
    if (r->seen & bit) return 0;
    int match = vkpt_match(r->ref, ref);
    if (!match) return 0;
    r->seen |= bit;
    return match;
}
// Retire only a known whole-image clear, never a partial write or storage alias.
static inline unsigned vkpt_clear(vkpt_state *s, uint64_t image, int whole) {
    unsigned n = 0;
    if (!image || !whole) return 0;
    for (unsigned i = 0; i < s->used; i++) if (s->r[i].live && s->r[i].ref.image == image) { s->r[i].live = 0; n++; }
    return n;
}
// Strict comma-separated hex keys. An invalid list selects nothing, including
// a valid prefix before the typo; a diagnostic must not silently broaden a wait.
static inline int vkpt_key_selected(const char *text, uint64_t key) {
    int hit = 0, any = 0;
    const unsigned char *p = (const unsigned char *)text;
    if (!p || !key) return 0;
    for (;;) {
        while (*p == ' ' || *p == '\t') p++;
        if (!*p) return any && hit;
        if (p[0] == '0' && (p[1] == 'x' || p[1] == 'X')) p += 2;
        uint64_t n = 0; unsigned digits = 0;
        for (;;) {
            unsigned d = *p >= '0' && *p <= '9' ? (unsigned)(*p - '0') : *p >= 'a' && *p <= 'f' ? *p - 'a' + 10u : *p >= 'A' && *p <= 'F' ? *p - 'A' + 10u : 16u;
            if (d == 16) break;
            if (++digits > 16) return 0;
            n = (n << 4) | d; p++;
        }
        if (!digits || !n) return 0;
        any = 1; hit |= n == key;
        while (*p == ' ' || *p == '\t') p++;
        if (!*p) return hit;
        if (*p++ != ',') return 0;
        const unsigned char *q = p;
        while (*q == ' ' || *q == '\t') q++;
        if (!*q) return 0;
    }
}
#endif
