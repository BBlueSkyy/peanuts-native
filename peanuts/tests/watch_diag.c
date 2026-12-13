// PEANUTS: exercise the real read-only diagnostic helpers with bounded memory.
#define _GNU_SOURCE
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
typedef struct { const char *name; uint8_t *base; char build_id[33]; } module_t;
typedef struct { uint64_t x[29], fp, lr, sp, pc, cpsr; } plat_regs_t;
static uint8_t image[128], player[128], inner[128];
static uint64_t frames[3][2];
static module_t modules[] = {{"main", image, "32fc35df1c50e1f139b180e1c938db97"}};
static module_t *g_mod = modules;
static int g_nmod = 1;
static uint64_t g_t0_ns;
static uint64_t now_ns(void) { return 1000000000; }
static module_t *module_of(const void *p) { uintptr_t a = (uintptr_t)p; return a >= (uintptr_t)image && a - (uintptr_t)image < sizeof image ? modules : NULL; }
static int plat_mem_read(uint64_t a, void *out, size_t n) {
    struct { void *p; size_t n; } ranges[] = {{image, sizeof image}, {player, sizeof player}, {inner, sizeof inner}, {frames, sizeof frames}};
    for (unsigned i = 0; i < sizeof ranges / sizeof ranges[0]; i++) {
        uint64_t b = (uint64_t)(uintptr_t)ranges[i].p;
        if (a >= b && a - b <= ranges[i].n && n <= ranges[i].n - (a - b)) { memcpy(out, (void *)(uintptr_t)a, n); return 0; }
    }
    return -1;
}
#include "../../dm/peanuts/peanuts_watch.h"
module_t *pn_diag_module(const char *name) { for (int i = 0; i < g_nmod; i++) if (!strcmp(name, g_mod[i].name)) return &g_mod[i]; return NULL; }
static int resolve(const char *s, uint64_t *a, size_t *n) { char b[512]; snprintf(b, sizeof b, "%s", s); return pn_watch_resolve(b, a, n); }
static pn_probe_rate_t rate;
static pn_probe_ring_t ring;
static _Atomic unsigned printed, writers;
static void *writer(void *arg) {
    uint64_t base = (uintptr_t)arg * 100000;
    for (unsigned i = 0; i < 2000; i++) {
        if (pn_probe_sample(&rate, 100, 2000)) atomic_fetch_add(&printed, 1);
        uint64_t v[PN_PROBE_WORDS]; for (unsigned k = 0; k < PN_PROBE_WORDS; k++) v[k] = base + i * 16 + k;
        pn_probe_record(&ring, v);
    }
    atomic_fetch_sub(&writers, 1); return NULL;
}
int main(void) {
    uint64_t ptr = (uintptr_t)player; memcpy(image + 0x10, &ptr, 8);
    ptr = (uintptr_t)inner; memcpy(player + 0x20, &ptr, 8);
    for (unsigned i = 0; i < sizeof inner; i++) inner[i] = (uint8_t)i;
    uint8_t before[sizeof inner]; memcpy(before, inner, sizeof before);
    uint64_t a; size_t n;
    assert(resolve("main:10/20/4,10", &a, &n) && a == (uintptr_t)inner + 4 && n == 16);
    assert(resolve("main:0,80", &a, &n) && a == (uintptr_t)image && n == 128);
    const char *bad[] = {"other:0,4", "main:,4", "main:0,0", "main:0,101", "main:0,4junk", "main:10/,4", "main:70/0,4", "main:ffffffffffffffff/0,4", "main:10/ffffffffffffffff,4", "main:0z,4", "main:10/20/0/0/0,4"};
    for (unsigned i = 0; i < sizeof bad / sizeof bad[0]; i++) assert(!resolve(bad[i], &a, &n));
    unsetenv("DM_DIAG_BUILD"); assert(!pn_diag_build_ok());
    setenv("DM_DIAG_BUILD", "main:wrong", 1); assert(!pn_diag_build_ok());
    setenv("DM_DIAG_BUILD", "main:32fc35df1c50e1f139b180e1c938db97", 1); assert(pn_diag_build_ok());
    for (unsigned i = 0; i < 3; i++) { frames[i][0] = i < 2 ? (uintptr_t)frames[i + 1] : 0; frames[i][1] = (uintptr_t)image + i * 4; }
    uint64_t bt[8]; assert(pn_watch_frames((uintptr_t)frames, bt, 8) == 3);
    assert(pn_watch_frames(1, bt, 8) == 0);
    frames[0][0] = (uintptr_t)frames; assert(pn_watch_frames((uintptr_t)frames, bt, 8) == 1);
    frames[0][0] = (uintptr_t)frames[1];
    plat_regs_t st = {.fp = (uintptr_t)frames, .pc = (uintptr_t)image, .sp = (uintptr_t)frames, .lr = (uintptr_t)image + 4}; st.x[0] = (uintptr_t)inner;
    pn_watch_snapshot_t snapshot; pn_watch_take(&snapshot, &st); pn_watch_regs(0xaa1, 0x55, 0xff, &snapshot);
    setenv("DM_WATCH_READ", "valid=main:10/20/4,10;invalid=main:70/0,4", 1); pn_watch_regions();
    assert(!memcmp(before, inner, sizeof inner));
    pn_probe_rate_t zero = {0}; assert(pn_probe_sample(&zero, 0, 10)); assert(!pn_probe_sample(&zero, 9, 10)); assert(pn_probe_sample(&zero, 10, 10)); assert(!pn_probe_sample(&zero, 5, 10));
    pthread_t threads[8]; atomic_store(&writers, 8);
    for (uintptr_t i = 0; i < 8; i++) assert(!pthread_create(&threads[i], NULL, writer, (void *)(i + 1)));
    while (atomic_load(&writers)) for (unsigned i = 0; i < 4; i++) {
        uint64_t seq, v[PN_PROBE_WORDS];
        if (pn_probe_record_read(&ring.slot[i], &seq, v)) for (unsigned k = 1; k < PN_PROBE_WORDS; k++) assert(v[k] == v[0] + k);
    }
    for (unsigned i = 0; i < 8; i++) pthread_join(threads[i], NULL);
    assert(atomic_load(&printed) == 1 && atomic_load(&rate.seen) == 16000);
    assert(atomic_load(&ring.next) == 16000);
    assert(!pn_probe_sample(&rate, 2099, 2000)); assert(pn_probe_sample(&rate, 2100, 2000));
    pn_probe_ring_t blocked = {0}; atomic_store(&blocked.slot[0].busy, 1);
    uint64_t v[PN_PROBE_WORDS] = {0}; pn_probe_record(&blocked, v); assert(atomic_load(&blocked.dropped) == 1);
    puts("watch diagnostics: guarded pointer reads, bounded frames, zero-time sampling, 16000 concurrent hits and nonblocking ring passed");
}
