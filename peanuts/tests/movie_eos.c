// Synthetic decoded pictures, no game code/data. The production worker, pump,
// input/output ownership and resets run unchanged; only the AVC backend is fake.
#include "../../dm/host/hle.h"
#undef HLE_FORCE
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#include "../../dm/host/hle_movie.c"
#include <assert.h>

__thread _Atomic int dm_host_work;
uint64_t dm_guest_unmapped(uintptr_t a, size_t n) { (void)a; (void)n; return 0; }
uint64_t now_ns(void) { return 1000000000; }
void dm_host_lock(pthread_mutex_t *m) { assert(!pthread_mutex_lock(m)); }
void dm_host_helper_qos(plat_qos_t q) { (void)q; }
void plat_thread_set_name(const char *n) { (void)n; }
void *dm_guest_thread_spawn(void (*fn)(void *), void *arg, int prio, size_t stack) {
    (void)fn; (void)arg; (void)prio; (void)stack; return NULL;
}
int plat_mem_read(uint64_t p, void *out, size_t n) { memcpy(out, (void *)(uintptr_t)p, n); return 0; }
void *guest_sym(const char *n) { (void)n; abort(); }
int nvn_host_write_texture(const void *t, const void *p, int w, int h, size_t row, int *tw, int *th) {
    (void)t; (void)p; (void)w; (void)h; (void)row; (void)tw; (void)th; abort();
}
int nvn_host_signal_sync(void *s) { (void)s; abort(); }
typedef struct { uint8_t data[384]; int off, size; } buffer;
static void *data(const void *p) { return (void *)((const buffer *)p)->data; }
static size_t capacity(const void *p) { (void)p; return 384; }
static void range(void *p, int off, int size) { ((buffer *)p)->off = off; ((buffer *)p)->size = size; }

struct mavc { int64_t time[64]; int n, delayed, fps; };
mavc *mavc_new(void) { return calloc(1, sizeof(mavc)); }
void mavc_free(mavc *a) { free(a); }
void mavc_param_sets(mavc *a, const uint8_t *p, size_t n) { assert(n == 1); a->fps = p[0]; }
void mavc_avcc(mavc *a, const uint8_t *p, size_t n) { mavc_param_sets(a, p, n); }
void mavc_set_rgba(mavc *a) { (void)a; }
int mavc_decode(mavc *a, const uint8_t *p, int n, int64_t pts) {
    assert(n == 1 && a->n < 64); if (p[0]) a->time[a->n++] = pts; return 0;
}
int mavc_take(mavc *a, int flush, uint8_t *dst, int w, int h, int64_t *pts) {
    if (!a->n || (a->delayed && !flush)) return 0;
    *pts = a->time[0]; memmove(a->time, a->time + 1, --a->n * sizeof *a->time);
    memset(dst, 23, (size_t)w * h * 3 / 2); return 1;
}
int mavc_queued(const mavc *a) { return a->n; }
int mavc_frame_rate(const mavc *a) { return a ? a->fps : 0; }
void mavc_drop(mavc *a) { a->n = 0; }
int mavc_colour(const mavc *a, int *bt709, int *full) { (void)a; (void)bt709; (void)full; return 0; }
maac *maac_new(int *r, int *c, const uint8_t *p, int n) { (void)r; (void)c; (void)p; (void)n; abort(); }
void maac_free(maac *a) { (void)a; abort(); }
int maac_decode(maac *a, const uint8_t *p, int n, int64_t t, int16_t *v, int c) {
    (void)a; (void)p; (void)n; (void)t; (void)v; (void)c; abort();
}

static void init(mdec_t *d, int slots) {
    *d = (mdec_t){.type = MD_TYPE_AVC, .fmt = MD_FMT_NV12, .nout = slots,
                  .started = 1, .fmt_sent = 1, .w = 16, .h = 16, .ninfree = MD_NIN};
    pthread_mutex_init(&d->mu, NULL); pthread_mutex_init(&d->dmu, NULL);
    pthread_mutex_init(&d->wmu, NULL); pthread_cond_init(&d->wcv, NULL);
    for (int i = 0; i < MD_NIN; i++) { d->in[i] = calloc(1, 128); d->in[i][0] = 1; d->infree[i] = i; }
    d->avc = mavc_new(); assert(!pthread_create(&d->wk, NULL, md_worker, d));
}
static void finish(mdec_t *d) {
    md_defer_drop(d); md_job(d, MDJ_QUIT); pthread_join(d->wk, NULL);
    for (int i = 0; i < MD_NIN; i++) free(d->in[i]);
    for (int i = 0; i < MD_NOUT; i++) free(d->out[i].frm);
    pthread_cond_destroy(&d->wcv); pthread_mutex_destroy(&d->wmu);
    pthread_mutex_destroy(&d->mu); pthread_mutex_destroy(&d->dmu);
}
static void send(mdec_t *d, int size, int64_t pts, uint32_t flags) {
    void *self[2] = {NULL, d}; int i, left;
    assert(!h_movie_AcqIn(self, &i, &left));
    assert(!h_movie_SendIn(self, i, 0, size, pts, flags));
}
static int take(mdec_t *d, int64_t expected, int picture, uint32_t flags) {
    void *self[2] = {NULL, d}; int i, left; int64_t pts; uint32_t f;
    assert(!h_movie_AcqOut(self, &i, &pts, &f, &left));
    assert(pts == expected && f == flags && d->out[i].pic == picture && d->out[i].cli);
    if (picture && d->type == MD_TYPE_AVC) {
        buffer b = {0}; assert(!h_movie_GetOut(self, i, &b));
        assert(b.off == 0 && b.size == 384 && b.data[0] == 23 && b.data[383] == 23);
        assert(d->out[i].cli); // CPU readback does not release the index
    }
    return i;
}
static void release(mdec_t *d, int i) {
    void *self[2] = {NULL, d}; assert(!h_movie_RelOut(self, i));
}
static void terminal(int slots, int delayed, int eos_data) {
    mdec_t d; init(&d, slots); d.avc->delayed = delayed;
    // Delayed outputs have their own timestamps, independent of the EOS input.
    for (int i = 0; i < 3; i++) {
        send(&d, 1, 1000 + i * 1000, 0);
        if (!delayed) release(&d, take(&d, 1000 + i * 1000, 1, 0));
    }
    md_defer_drop(&d); // prior input-ready notifications have been delivered
    send(&d, eos_data, eos_data ? 4000 : 0, 4);
    if (delayed) for (int i = 0; i < 3; i++) release(&d, take(&d, 1000 + i * 1000, 1, 0));
    if (eos_data) release(&d, take(&d, 4000, 1, 0));
    release(&d, take(&d, eos_data ? 4000 : 3000, 0, 4));
    assert(!d.noutq && !d.npend && !d.avc_drain && d.ninfree == MD_NIN);
    int outputs = 0, inputs = 0;
    for (int k = 0; k < g_ndfq; k++) if (g_dfq[k].d == &d) {
        assert(g_dfq[k].due == now_ns());
        outputs += g_dfq[k].ev == 1; inputs += g_dfq[k].ev == 0;
    }
    assert(outputs == 1 && inputs == 0); // ready events coalesce; no input event after EOS
    // Flush keeps the codec's last valid output; Stop creates a new codec.
    md_reset(&d, 0); send(&d, 0, 999999, 4); release(&d, take(&d, eos_data ? 4000 : 3000, 0, 4));
    md_reset(&d, 1); send(&d, 0, 999999, 4); release(&d, take(&d, 0, 0, 4));
    finish(&d);
}
static void negative_time(void) {
    mdec_t d; init(&d, 2);
    send(&d, 1, 8000, 0); release(&d, take(&d, 8000, 1, 0));
    send(&d, 1, -1000, 0); release(&d, take(&d, -1000, 1, 0));
    // A non-picture packet's time never replaces the last output time.
    for (int k = 0; k < MD_NIN; k++) d.in[k][0] = 0;
    send(&d, 1, 999999, 0); assert(!d.noutq);
    send(&d, 0, 0, 4); release(&d, take(&d, 8000, 0, 4)); finish(&d);
}
static void seek_time(void) {
    mdec_t d; init(&d, 2);
    send(&d, 1, 9000, 0); release(&d, take(&d, 9000, 1, 0));
    md_reset(&d, 0);
    send(&d, 1, 1000, 0); release(&d, take(&d, 1000, 1, 0));
    send(&d, 0, 999999, 4); release(&d, take(&d, 1000, 0, 4)); finish(&d);
}
static void zero_times(void) {
    mdec_t d; init(&d, 1); d.avc->delayed = 1;
    for (int k = 0; k < 3; k++) send(&d, 1, 0, 0);
    send(&d, 0, 777, 4);
    for (int k = 0; k < 3; k++) release(&d, take(&d, 0, 1, 0));
    release(&d, take(&d, 0, 0, 4)); finish(&d);
    init(&d, 1);
    send(&d, 1, -1000, 0); release(&d, take(&d, -1000, 1, 0));
    send(&d, 0, 777, 4); release(&d, take(&d, 0, 0, 4)); finish(&d);
}
static void consecutive_players(void) {
    mdec_t a, b; init(&a, 16); init(&b, 16);
    send(&a, 1, 12566666, 0); release(&a, take(&a, 12566666, 1, 0));
    send(&a, 0, 0, 4);
    int i = take(&a, 12566666, 0, 4);
    uint64_t delta = (uint64_t)a.out[i].pts - 12566666u; release(&a, i);
    // Model only the unsigned time predicate, not a patched guest player.
    assert(!((uint64_t)(66666u + (uint64_t)(0 - 12566666ull)) < 82695944ull));
    int held[16];
    for (int n = 0; n < 16; n++) { send(&b, 1, 66666 + n * 33333, 0); held[n] = take(&b, 66666 + n * 33333, 1, 0); }
    for (int n = 0; n < MD_NIN; n++) send(&b, 1, 600000 + n * 33333, 0);
    assert(b.npend == MD_NIN && !b.noutq); // backpressure must retain all held buffers
    for (int n = 0; n < 16; n++) {
        assert((uint64_t)b.out[held[n]].pts + delta < 82695944ull);
        release(&b, held[n]);
    }
    assert(!b.npend && b.noutq == MD_NIN);
    for (int n = 0; n < MD_NIN; n++) release(&b, take(&b, 600000 + n * 33333, 1, 0));
    finish(&a); finish(&b);
}
static void audio_unchanged(void) {
    for (int t = MD_TYPE_AAC; t <= MD_TYPE_VORBIS; t++) {
        mdec_t d; init(&d, 2); d.type = t;
        send(&d, 0, 456, 4); release(&d, take(&d, 456, 0, 4)); finish(&d);
    }
}
static void vpx_video(int type) {
    // Same synthetic libvpx keyframes as t_movie_vpx.c, generated with ffmpeg.
    static const uint8_t vp8[] = {
        0xf0,0x02,0x00,0x9d,0x01,0x2a,0x10,0x00,0x10,0x00,0x00,0x47,0x08,0x85,0x85,0x88,
        0x85,0x84,0x88,0x02,0x02,0x02,0x75,0xaa,0x03,0xf8,0x03,0xfa,0x02,0x0d,0x4d,0x18,
        0x00,0xfe,0xfd,0x6e,0xf3,0xff,0xe3,0x99,0x37,0x30,0xc4,0xff,0x8e,0x6d,0xff,0xf1,
        0x61,0x3c,0x0e,0x28,0xc8,0xff,0xf1,0x51,0x00,
    };
    static const uint8_t vp9[] = {
        0x82,0x49,0x83,0x42,0x00,0x00,0xf0,0x00,0xf6,0x00,0x38,0x24,0x1c,0x18,0x4a,0x00,
        0x00,0x30,0x60,0x00,0x00,0x10,0xbf,0xff,0xf7,0x1d,0xaf,0xff,0xff,0xff,0x5f,0xdf,
        0xff,0xff,0xff,0xf2,0x2a,0xc0,0x00,
    };
    mdec_t d; init(&d, 2); d.type = type;
    int n = type == MD_TYPE_VP8 ? sizeof vp8 : sizeof vp9;
    for (int k = 0; k < MD_NIN; k++) memcpy(d.in[k], type == MD_TYPE_VP8 ? vp8 : vp9, n);
    send(&d, n, 4567, 0);
    int i = take(&d, 4567, 1, 0); assert(d.out[i].frm[0] >= 80 && d.out[i].frm[0] <= 83);
    release(&d, i); send(&d, 0, 0, 4); release(&d, take(&d, 4567, 0, 4)); finish(&d);
}
// Run the real Configure and both format entry points, before any decoded image.
// The fake backend supplies only its parsed-SPS result; SPS parsing itself is in
// t_movie_rate, and the existing EOS/ownership cases still use this same worker.
typedef struct { int fps, have_fps, fps_reads, fps_writes, w, h, ch, rate; buffer *csd, *avcc; } format;
static int find_i32(const void *p, const char *k, int *v) {
    format *f = (format *)p;
    if (!strcmp(k, "frame-rate")) { f->fps_reads++; *v = f->fps; return f->have_fps; }
    if (!strcmp(k, "width")) { *v = f->w; return 1; }
    if (!strcmp(k, "height")) { *v = f->h; return 1; }
    if (!strcmp(k, "channel-count")) { *v = f->ch; return 1; }
    if (!strcmp(k, "sample-rate")) { *v = f->rate; return 1; }
    return 0;
}
static void set_i32(void *p, const char *k, int v) {
    format *f = p;
    if (!strcmp(k, "frame-rate")) { f->have_fps = 1; f->fps = v; f->fps_writes++; }
    if (!strcmp(k, "channel-count")) f->ch = v;
    if (!strcmp(k, "sample-rate")) f->rate = v;
}
static void set_rect(void *p, const char *k, int l, int t, int r, int b) { (void)p; (void)k; (void)l; (void)t; (void)r; (void)b; }
static int find_buf(const void *p, const char *k, void **out) {
    const format *f = p; *out = !strcmp(k, "csd-0") ? f->csd : !strcmp(k, "avcc") ? f->avcc : NULL; return *out != NULL;
}
static size_t buf_size(const void *p) { return (size_t)((const buffer *)p)->size; }
static void check_rate(mdec_t *d, int fps) {
    void *self[2] = {NULL, d}; format out = {0};
    assert(!h_movie_OutFmt(self, &out));
    assert(out.have_fps == (fps > 0) && out.fps == fps && out.fps_writes == (fps > 0));
    out = (format){0}; assert(!h_movie_BufFmt(self, 0, &out));
    assert(out.have_fps == (fps > 0) && out.fps == fps && out.fps_writes == (fps > 0));
}
static void video_metadata(void) {
    G.find_i32 = find_i32; G.set_i32 = set_i32; G.set_rect = set_rect; G.find_buf = find_buf; G.size = buf_size;
    mdec_t d; init(&d, 2); d.fmt_sent = 0; void *self[2] = {NULL, &d};
    buffer csd = {.data = {24}, .size = 1};
    format in = {.have_fps = 1, .fps = 25, .w = 16, .h = 16, .csd = &csd};
    assert(!h_movie_Configure(self, &in) && in.fps_reads == 1); check_rate(&d, 25); // metadata wins over SPS
    send(&d, 1, 1000, 0); release(&d, take(&d, 1000, 1, 0)); check_rate(&d, 25);
    md_reset(&d, 0); check_rate(&d, 25); // seek retains the same stream's metadata
    md_reset(&d, 1); check_rate(&d, 0); // Stop/Reset cannot leak the previous rate
    in = (format){.fps = 99, .w = 16, .h = 16}; // failed lookup may leave garbage in the caller's output
    assert(!h_movie_Configure(self, &in)); check_rate(&d, 0); // never a default 30
    for (int invalid = -1; invalid <= 0; invalid++) {
        in = (format){.have_fps = 1, .fps = invalid, .csd = &csd};
        assert(!h_movie_Configure(self, &in)); check_rate(&d, 24); // Configure's CSD, before decoding
    }
    in = (format){.avcc = &csd}; csd.data[0] = 50;
    assert(!h_movie_Configure(self, &in)); check_rate(&d, 50); // avcC path
    d.avc->fps = 60; send(&d, 1, 2000, 0); release(&d, take(&d, 2000, 1, 0)); check_rate(&d, 60); // in-band SPS update
    d.avc->fps = 0; send(&d, 1, 3000, 0); release(&d, take(&d, 3000, 1, 0)); check_rate(&d, 0); // unknown timing stays absent
    for (int type = MD_TYPE_VP8; type <= MD_TYPE_VP9; type++) {
        d.type = type; in = (format){.have_fps = 1, .fps = 50};
        assert(!h_movie_Configure(self, &in) && in.fps_reads == 1); check_rate(&d, 50);
        in = (format){0}; assert(!h_movie_Configure(self, &in)); check_rate(&d, 0);
    }
    for (int type = MD_TYPE_AAC; type <= MD_TYPE_VORBIS; type++) {
        d.type = type; in = (format){.have_fps = 1, .fps = 60, .ch = 2, .rate = 44100};
        assert(!h_movie_Configure(self, &in) && !in.fps_reads);
        format out = {0}; assert(!h_movie_OutFmt(self, &out));
        assert(!out.have_fps && out.ch == 2 && out.rate == 44100);
    }
    finish(&d);
    puts("movie metadata: Configure precedence, CSD/avcC, in-band SPS, unknown rate, seek/reset, VP8/VP9 and audio passed");
}
int main(void) {
    G.data = data; G.cap = capacity; G.set_range = range;
    for (int slots = 1; slots <= 16; slots *= 2)
        for (int delayed = 0; delayed <= 1; delayed++)
            for (int data = 0; data <= 1; data++) terminal(slots, delayed, data);
    negative_time(); seek_time(); zero_times(); consecutive_players(); audio_unchanged();
    vpx_video(MD_TYPE_VP8); vpx_video(MD_TYPE_VP9);
    video_metadata();
    puts("movie EOS: passed 20 drain/reset cases, invalid PTS, seek, two players, 16 held slots, VP8/VP9 and audio");
}
