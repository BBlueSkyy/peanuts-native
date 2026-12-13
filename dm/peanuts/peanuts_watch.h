// PEANUTS: optional, bounded diagnostics. No guest memory is written here.
#pragma once
#include <stdatomic.h>
#include <dlfcn.h>
#include <limits.h>

static inline int pn_watch_detail(void) {
    static _Atomic int enabled = -1;
    int v = atomic_load_explicit(&enabled, memory_order_relaxed);
    if (v < 0) { const char *e = getenv("DM_WATCH_DETAIL"); v = e && !strcmp(e, "1"); atomic_store_explicit(&enabled, v, memory_order_relaxed); }
    return v;
}

// Explicit build guard for user-supplied offsets, shared by probes and memory reads.
// Keep module enumeration optional for standalone hle_thread test/link units.
extern module_t *pn_diag_module(const char *name) __attribute__((weak));
static inline int pn_diag_build_ok(void) {
    const char *e = getenv("DM_DIAG_BUILD");
    if (!e || !*e) return 0;
    const char *c = strchr(e, ':'); if (!c || !c[1]) return 0;
    size_t n = (size_t)(c - e); char name[64];
    if (n >= sizeof name || !pn_diag_module) return 0;
    memcpy(name, e, n); name[n] = 0;
    module_t *m = pn_diag_module(name); return m && !strcmp(c + 1, m->build_id);
}

static inline uint64_t pn_watch_code(uint64_t pc) {
#if defined(__ANDROID__)
    // Same PAC normalization as the existing Android host-thread dump.
    if (!module_of((void *)(uintptr_t)pc) && pc >> 39) pc &= (1ull << 39) - 1;
#endif
    return pc;
}
static inline void pn_watch_symbol(uint64_t pc) {
    pc = pn_watch_code(pc);
    module_t *m = module_of((void *)(uintptr_t)pc); Dl_info di;
    if (m) fprintf(stderr, "%s+%#llx", m->name, (unsigned long long)(pc - (uint64_t)m->base));
    else if (dladdr((void *)(uintptr_t)pc, &di) && di.dli_fname && di.dli_fbase) {
        const char *s = strrchr(di.dli_fname, '/');
        fprintf(stderr, "%s+%#llx", s ? s + 1 : di.dli_fname, (unsigned long long)(pc - (uint64_t)di.dli_fbase));
    } else fprintf(stderr, "%#llx", (unsigned long long)pc);
}
static inline unsigned pn_watch_frames(uint64_t fp, uint64_t *out, unsigned cap) {
    unsigned n = 0;
    while (n < cap && fp && !(fp & 7)) {
        uint64_t fr[2]; if (plat_mem_read(fp, fr, sizeof fr)) break;
        out[n++] = fr[1];
        if (fr[0] <= fp || fr[0] - fp > 1024 * 1024) break;
        fp = fr[0];
    }
    return n;
}
static inline void pn_watch_chain(const char *kind, uint32_t h, const uint64_t *frames, unsigned n) {
    fprintf(stderr, "[dm] watch T=%x %s:", h, kind);
    for (unsigned i = 0; i < n; i++) { fputc(' ', stderr); pn_watch_symbol(frames[i]); }
    fputc('\n', stderr);
}
static const int pn_watch_candidates[] = {0, 19, 20, 21, 22};
typedef struct {
    plat_regs_t regs; uint64_t when, frames[24]; unsigned n;
    uint32_t resource[5][8]; unsigned readable;
    uint64_t wait_bt[16], wait_since, wait_sp; unsigned wait_n; int wait_depth;
} pn_watch_snapshot_t;
// Called while suspended: memory copies only; symbol lookup and printing follow resume.
static inline void pn_watch_take(pn_watch_snapshot_t *s, const plat_regs_t *st) {
    memset(s, 0, sizeof *s); s->regs = *st; s->when = now_ns();
    s->n = pn_watch_frames(st->fp, s->frames, 24);
    for (unsigned i = 0; i < 5; i++) {
        uint64_t a = st->x[pn_watch_candidates[i]];
        if (a >= 0x10000 && !plat_mem_read(a, s->resource[i], sizeof s->resource[i])) s->readable |= 1u << i;
    }
}
static inline void pn_watch_regs(uint32_t h, uint64_t id, uint64_t host, const pn_watch_snapshot_t *s) {
    const plat_regs_t *st = &s->regs;
    fprintf(stderr, "[dm] watch T=%x id=%#llx host=%#llx t=%.6f PC=", h, (unsigned long long)id, (unsigned long long)host, (s->when - g_t0_ns) / 1e9);
    pn_watch_symbol(st->pc);
    fprintf(stderr, " SP=%#llx FP=%#llx LR=", (unsigned long long)st->sp, (unsigned long long)st->fp); pn_watch_symbol(st->lr); fputc('\n', stderr);
    for (int r = 0; r < 29; r++) {
        if (!(r % 8)) fprintf(stderr, "[dm] watch T=%x regs", h);
        fprintf(stderr, " x%d=%#llx", r, (unsigned long long)st->x[r]);
        if (r % 8 == 7 || r == 28) fputc('\n', stderr);
    }
    pn_watch_chain("active frames (native and guest)", h, s->frames, s->n);
    // Register pointers are candidates, never asserted to be nn::os objects or owners.
    for (unsigned i = 0; i < 5; i++) if (s->readable & (1u << i)) {
        int reg = pn_watch_candidates[i];
        fprintf(stderr, "[dm] watch T=%x x%d resource candidate %#llx:", h, reg, (unsigned long long)st->x[reg]);
        for (int k = 0; k < 8; k++) fprintf(stderr, " %08x", s->resource[i][k]);
        fputc('\n', stderr);
    }
    if (s->wait_depth && s->wait_since) {
        fprintf(stderr, "[dm] watch T=%x outer native wait age=%.6f s entry-SP=%#llx depth=%d\n", h, (s->when - s->wait_since) / 1e9, (unsigned long long)s->wait_sp, s->wait_depth);
        pn_watch_chain("outer native wait entry frames", h, s->wait_bt, s->wait_n);
    } else if (s->wait_depth) fprintf(stderr, "[dm] watch T=%x native wait entry unavailable (no captured outer HLE wait)\n", h);
}

// label=module:offset[/offset...],bytes;... (hex offsets/sizes).
// Each slash dereferences the current address, then adds its offset. At most
// 16 regions, 4 dereferences and 256 bytes each; failed reads are just reported.
static inline int pn_watch_resolve(char *spec, uint64_t *address, size_t *length) {
    char *colon = strchr(spec, ':'), *comma = strrchr(spec, ',');
    if (!colon || !comma || colon >= comma) return 0;
    *colon = 0; *comma = 0;
    module_t *m = pn_diag_module ? pn_diag_module(spec) : NULL;
    if (!m) return 0;
    char *end; unsigned long long bytes = strtoull(comma + 1, &end, 16);
    if (end == comma + 1 || *end || !bytes || bytes > 256) return 0;
    char *p = colon + 1; uint64_t off = strtoull(p, &end, 16);
    if (end == p || (*end && *end != '/') || off > UINT64_MAX - (uint64_t)m->base) return 0;
    uint64_t a = (uint64_t)m->base + off; unsigned depth = 0;
    while (*end == '/') {
        if (++depth > 4) return 0;
        p = end + 1; off = strtoull(p, &end, 16);
        if (end == p || (*end && *end != '/')) return 0;
        uint64_t next;
        if (plat_mem_read(a, &next, sizeof next) || !next || off > UINT64_MAX - next) return 0;
        a = next + off;
    }
    if (bytes > UINT64_MAX - a) return 0;
    *address = a; *length = (size_t)bytes; return 1;
}
static inline void pn_watch_regions(void) {
    const char *e = getenv("DM_WATCH_READ"); if (!e || !*e) return;
    if (!pn_diag_build_ok()) { fprintf(stderr, "[dm] watch memory refused: DM_DIAG_BUILD missing or mismatched\n"); return; }
    char spec[4096]; size_t len = strlen(e);
    if (len >= sizeof spec) { fprintf(stderr, "[dm] watch memory refused: specification too long\n"); return; }
    memcpy(spec, e, len + 1);
    fprintf(stderr, "[dm] watch memory begin t=%.6f (sequential reads, not an atomic snapshot)\n", (now_ns() - g_t0_ns) / 1e9);
    char *save = NULL; unsigned count = 0;
    for (char *s = strtok_r(spec, ";", &save); s && count < 16; s = strtok_r(NULL, ";", &save), count++) {
        char *eq = strchr(s, '='); if (!eq) { fprintf(stderr, "[dm] watch malformed region\n"); continue; }
        *eq = 0; uint64_t a; size_t n; uint8_t raw[256];
        if (!pn_watch_resolve(eq + 1, &a, &n) || plat_mem_read(a, raw, n)) { fprintf(stderr, "[dm] watch %s unreadable or invalid\n", s); continue; }
        fprintf(stderr, "[dm] watch %s address=%#llx bytes=%#zx\n", s, (unsigned long long)a, n);
        for (size_t k = 0; k < n; k += 16) {
            fprintf(stderr, "[dm] watch %s+%03zx=", s, k);
            for (size_t j = k; j < n && j < k + 16; j++) fprintf(stderr, "%02x", raw[j]);
            fputc('\n', stderr);
        }
    }
    fprintf(stderr, "[dm] watch memory end t=%.6f\n", (now_ns() - g_t0_ns) / 1e9);
}

typedef struct { _Atomic uint64_t last; _Atomic unsigned seen; } pn_probe_rate_t;
static inline int pn_probe_sample(pn_probe_rate_t *r, uint64_t now, uint64_t interval) {
    atomic_fetch_add_explicit(&r->seen, 1, memory_order_relaxed);
    uint64_t old = atomic_load_explicit(&r->last, memory_order_relaxed);
    // Store now+1 so timestamp zero is still distinguishable from "never".
    if (old && (now < old - 1 || now - (old - 1) < interval)) return 0;
    return atomic_compare_exchange_strong_explicit(&r->last, &old, now + 1, memory_order_relaxed, memory_order_relaxed);
}

// Four recent hits per site, including hits whose printing was suppressed. A
// try-lock only: diagnostics drop a record rather than waiting in a SIGTRAP.
#define PN_PROBE_WORDS 12
typedef struct { _Atomic int busy; uint64_t seq, v[PN_PROBE_WORDS]; } pn_probe_record_t;
typedef struct { _Atomic uint64_t next, dropped; pn_probe_record_t slot[4]; } pn_probe_ring_t;
static inline void pn_probe_record(pn_probe_ring_t *r, const uint64_t v[PN_PROBE_WORDS]) {
    uint64_t seq = atomic_fetch_add_explicit(&r->next, 1, memory_order_relaxed) + 1;
    pn_probe_record_t *s = &r->slot[(seq - 1) % 4]; int zero = 0;
    if (!atomic_compare_exchange_strong_explicit(&s->busy, &zero, 1, memory_order_acquire, memory_order_relaxed)) {
        atomic_fetch_add_explicit(&r->dropped, 1, memory_order_relaxed); return;
    }
    if (s->seq > seq) { atomic_fetch_add_explicit(&r->dropped, 1, memory_order_relaxed); atomic_store_explicit(&s->busy, 0, memory_order_release); return; }
    s->seq = seq; memcpy(s->v, v, sizeof s->v);
    atomic_store_explicit(&s->busy, 0, memory_order_release);
}
static inline int pn_probe_record_read(pn_probe_record_t *s, uint64_t *seq, uint64_t v[PN_PROBE_WORDS]) {
    int zero = 0;
    if (!atomic_compare_exchange_strong_explicit(&s->busy, &zero, 1, memory_order_acquire, memory_order_relaxed)) return 0;
    *seq = s->seq; memcpy(v, s->v, sizeof s->v);
    atomic_store_explicit(&s->busy, 0, memory_order_release); return *seq != 0;
}
