// Included after the production command-memory implementation by
// test_nvn_command_memory.py. All records, allocation and ownership are real.
static unsigned callback_calls;
static int callback_mode, sdk_major = 4;
static size_t callback_grant = 256;
static _Alignas(8) uint8_t callback_mem[8][256];
static NVNmemoryPool callback_pools[8];
static uint64_t callback_minimum;
static void *callback_cookie;

static void memory_callback(NVNcommandBuffer *c, NVNcommandBufferMemoryEvent event, size_t minimum, void *data) {
    assert(event == NVN_COMMAND_BUFFER_MEMORY_EVENT_OUT_OF_COMMAND_MEMORY);
    assert(data == callback_cookie);
    callback_minimum = minimum;
    unsigned i = callback_calls++;
    assert(i < 8);
    if (!callback_mode) return;
    pool_t *p = (pool_t *)&callback_pools[i];
    p->mem = callback_mem[i]; p->size = sizeof callback_mem[i];
    h_nvnCommandBufferAddCommandMemory(c, &callback_pools[i], 0, callback_grant);
}

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "check failed at %d: %s\n", __LINE__, #x); abort(); } } while (0)
static void init(NVNcommandBuffer *c) {
    memset(c, 0xa5, sizeof *c);
    CHECK(h_nvnCommandBufferInitialize(c, NULL));
    CHECK(CB(c)->command_callback_disabled == 0);
    CHECK(CB(c)->initial_pool_count == 0);
    callback_cookie = &callback_calls;
    h_nvnCommandBufferSetMemoryCallback(c, memory_callback);
    h_nvnCommandBufferSetMemoryCallbackData(c, callback_cookie);
}
static void expect_op(const uint8_t *p, uint32_t op, uint32_t size) {
    op_hdr h; memcpy(&h, p, sizeof h);
    CHECK(h.op == op && h.size == size);
}
static const dpool_t *pool_at(const uint8_t *p) {
    const dpool_t *pool; memcpy(&pool, p + 8, sizeof pool); return pool;
}
static void expect_initial_prefix(const uint8_t *p, const NVNtexturePool *tp, const NVNsamplerPool *sp, int reverse) {
    expect_op(p, reverse ? OP_SET_SAMP_POOL : OP_SET_TEX_POOL, 16);
    expect_op(p + 16, reverse ? OP_SET_TEX_POOL : OP_SET_SAMP_POOL, 16);
    CHECK(pool_at(p) == (reverse ? (const dpool_t *)sp : (const dpool_t *)tp));
    CHECK(pool_at(p + 16) == (reverse ? (const dpool_t *)tp : (const dpool_t *)sp));
}
static void scissor(NVNcommandBuffer *c) { h_nvnCommandBufferSetScissor(c, 1, 2, 3, 4); }
static void callbacks(int enabled) {
    NVNcommandBuffer c; init(&c); callback_mode = 1;
    if (enabled >= 0) h_nvnCommandBufferSetCommandMemoryCallbackEnabled(&c, (uint32_t)enabled);
    h_nvnCommandBufferBeginRecording(&c); scissor(&c);
    NVNcommandHandle handle = h_nvnCommandBufferEndRecording(&c);
    const uint8_t *p = (const uint8_t *)(uintptr_t)handle;
    expect_op(p, OP_SCISSOR, 24); expect_op(p + 24, OP_END, 8);
    CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 32);
    CHECK(!h_nvnCommandBufferIsRecording(&c));
    CHECK(callback_calls == (enabled == 0 ? 0u : 1u));
    if (enabled == 0) CHECK(g_nhostseg == 1);
    else { CHECK(g_nhostseg == 0); CHECK(p == callback_mem[0]); CHECK(callback_minimum == 40); }
    h_nvnCommandBufferFinalize(&c); CHECK(CB(&c)->magic == 0);
    expect_op(p, OP_SCISSOR, 24); expect_op(p + 24, OP_END, 8); // recorded handles stay alive
}
static void fallback(void) {
    NVNcommandBuffer c; init(&c); callback_mode = 0;
    h_nvnCommandBufferBeginRecording(&c); scissor(&c);
    CHECK(callback_calls == 2 && g_nhostseg == 1);
    const uint8_t *p = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&c);
    expect_op(p, OP_SCISSOR, 24); expect_op(p + 24, OP_END, 8);
    CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 32);
}
static void disabled_chain(void) {
    NVNcommandBuffer c; init(&c); callback_mode = 1; callback_grant = 64;
    h_nvnCommandBufferBeginRecording(&c); scissor(&c); scissor(&c);
    CHECK(callback_calls == 1 && cmd_remaining(CB(&c)) == OP_RESERVE);
    h_nvnCommandBufferSetCommandMemoryCallbackEnabled(&c, 0); scissor(&c);
    CHECK(callback_calls == 1 && g_nhostseg == 1);
    const uint8_t *p = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&c);
    CHECK(p == callback_mem[0]);
    expect_op(p, OP_SCISSOR, 24); expect_op(p + 24, OP_SCISSOR, 24); expect_op(p + 48, OP_JUMP, 16);
    const uint8_t *next; memcpy(&next, p + 56, sizeof next);
    CHECK(next == g_hostseg[0].mem); expect_op(next, OP_SCISSOR, 24); expect_op(next + 24, OP_END, 8);
    CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 96); // includes the guest JUMP
    CHECK(callback_mem[0][64] == 0xa5); // the host did not write past the guest grant
}
static void deferred_pair(int reverse, int end_only) {
    NVNcommandBuffer c; NVNtexturePool tp = {0}; NVNsamplerPool sp = {0}; uint8_t ctl[128];
    init(&c); callback_mode = 1;
    h_nvnCommandBufferAddControlMemory(&c, ctl, sizeof ctl);
    h_nvnCommandBufferBeginRecording(&c);
    if (reverse) { h_nvnCommandBufferSetSamplerPool(&c, &sp); h_nvnCommandBufferSetTexturePool(&c, &tp); }
    else { h_nvnCommandBufferSetTexturePool(&c, &tp); h_nvnCommandBufferSetSamplerPool(&c, &sp); }
    CHECK(callback_calls == 0 && CB(&c)->cur == NULL && CB(&c)->initial_pool_count == 2);
    CHECK(CB(&c)->tex_base == 11 && CB(&c)->samp_base == 22);
    CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 0);
    if (!end_only) scissor(&c);
    const uint8_t *p = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&c);
    CHECK(callback_calls == 1 && CB(&c)->initial_pool_count == 0);
    expect_initial_prefix(p, &tp, &sp, reverse);
    if (end_only) { expect_op(p + 32, OP_END, 8); CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 40); }
    else { expect_op(p + 32, OP_SCISSOR, 24); expect_op(p + 56, OP_END, 8); CHECK(h_nvnCommandBufferGetCommandMemoryUsed(&c) == 64); }
}
static void gating(void) {
    NVNcommandBuffer c; NVNtexturePool tp = {0}; NVNsamplerPool sp = {0}; uint8_t ctl[128];
    init(&c); callback_mode = 1;
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // not recording
    h_nvnCommandBufferBeginRecording(&c);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // no control grant
    h_nvnCommandBufferAddControlMemory(&c, ctl, sizeof ctl);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 3));
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 5));
    h_nvnCommandBufferSetMemoryCallback(&c, NULL);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4));
    h_nvnCommandBufferSetMemoryCallback(&c, memory_callback);
    h_nvnCommandBufferSetCommandMemoryCallbackEnabled(&c, 0);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4));
    h_nvnCommandBufferSetCommandMemoryCallbackEnabled(&c, 1);
    CHECK(cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4));
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // duplicate op
    CHECK(cmd_defer_initial_pool(CB(&c), OP_SET_SAMP_POOL, (const dpool_t *)&sp, 4));
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // third op
    scissor(&c); CHECK(callback_calls == 1);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // command memory exists
    h_nvnCommandBufferEndRecording(&c);
    h_nvnCommandBufferInitialize(&c, NULL);
    h_nvnCommandBufferSetMemoryCallback(&c, memory_callback);
    h_nvnCommandBufferAddControlMemory(&c, ctl, sizeof ctl);
    h_nvnCommandBufferAddCommandMemory(&c, &callback_pools[0], 0, 256);
    h_nvnCommandBufferBeginRecording(&c);
    CHECK(!cmd_defer_initial_pool(CB(&c), OP_SET_TEX_POOL, (const dpool_t *)&tp, 4)); // preallocated memory
}
static void sdk5_and_finalize(void) {
    NVNcommandBuffer c; NVNtexturePool tp = {0}; NVNsamplerPool sp = {0}; uint8_t ctl[128];
    init(&c); callback_mode = 1; sdk_major = 5;
    h_nvnCommandBufferAddControlMemory(&c, ctl, sizeof ctl); h_nvnCommandBufferBeginRecording(&c);
    h_nvnCommandBufferSetTexturePool(&c, &tp);
    CHECK(callback_calls == 1 && CB(&c)->initial_pool_count == 0);
    h_nvnCommandBufferSetSamplerPool(&c, &sp);
    const uint8_t *p = (const uint8_t *)(uintptr_t)h_nvnCommandBufferEndRecording(&c);
    expect_initial_prefix(p, &tp, &sp, 0); expect_op(p + 32, OP_END, 8);
    h_nvnCommandBufferFinalize(&c); CHECK(callback_calls == 1);
    sdk_major = 4; init(&c); h_nvnCommandBufferAddControlMemory(&c, ctl, sizeof ctl);
    h_nvnCommandBufferBeginRecording(&c); h_nvnCommandBufferSetTexturePool(&c, &tp);
    CHECK(CB(&c)->initial_pool_count == 1 && callback_calls == 1);
    h_nvnCommandBufferFinalize(&c); CHECK(CB(&c)->magic == 0 && callback_calls == 1); // no allocator callback on destruction
    h_nvnCommandBufferInitialize(&c, NULL);
    CHECK(CB(&c)->initial_pool_count == 0 && CB(&c)->cb == NULL && CB(&c)->command_callback_disabled == 0);
    h_nvnCommandBufferSetCommandMemoryCallbackEnabled(&c, 1);
}
int main(int argc, char **argv) {
    CHECK(argc == 2); unsetenv("DM_NVN_CMDSTAT"); unsetenv("DM_NVN_CBLOG");
    memset(callback_mem, 0xa5, sizeof callback_mem);
    const char *name = argv[1];
    if (!strcmp(name, "default")) callbacks(-1);
    else if (!strcmp(name, "enabled")) callbacks(1);
    else if (!strcmp(name, "disabled")) callbacks(0);
    else if (!strcmp(name, "fallback")) fallback();
    else if (!strcmp(name, "disabled-chain")) disabled_chain();
    else if (!strcmp(name, "pair")) deferred_pair(0, 0);
    else if (!strcmp(name, "reverse-pair")) deferred_pair(1, 0);
    else if (!strcmp(name, "end-only")) deferred_pair(0, 1);
    else if (!strcmp(name, "gating")) gating();
    else if (!strcmp(name, "sdk5-finalize")) sdk5_and_finalize();
    else abort();
    for (int i = 0; i < g_nhostseg; i++) free(g_hostseg[i].mem);
    free(g_hostseg);
    printf("ok %s\n", name);
    return 0;
}
