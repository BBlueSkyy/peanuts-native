// Included by vka_exec.c. Called only inside the bounded DM_MOVIE_TRACE window.
// Inspect recorded metadata, not texture contents or shader code. The renderer executes each command normally.
static void movie_tex(const char *role, const tex_t *t, const view_t *v) {
    if (!t) { vka_movie_log("%s: no texture", role); return; }
    vka_movie_log("%s: serial %llu storage %p pool-offset %lld size %#llx %ux%ux%u target %u format %#x flags %#x; view format %#x level %u layers %u+%u",
        role, (unsigned long long)t->serial, (void *)t->mem, (long long)t->off, (unsigned long long)t->L.size,
        t->d.width, t->d.height, t->d.depth, t->d.target, t->d.format, t->d.flags,
        v && v->set_format ? v->format : t->d.format, v && v->set_levels ? v->base_level : 0,
        v && v->set_layers ? v->min_layer : 0, v && v->set_layers ? v->nlayers : 0);
}
static void movie_targets(void) {
    for (int i = 0; S.has_rt && i < S.rt.n && i < 8; i++) {
        char role[24]; snprintf(role, sizeof role, "colour %d", i);
        movie_tex(role, S.rt.color[i], S.rt.has_cview[i] ? &S.rt.cview[i] : NULL);
    }
    if (S.has_rt && S.rt.depth) movie_tex("depth", S.rt.depth, S.rt.has_dview ? &S.rt.dview : NULL);
}
static void movie_program(const prog_t *p, unsigned stage) {
    if (!p) { vka_movie_log("stage %u: no program", stage); return; }
    for (unsigned i = 0; i < p->nstage && i < 6 && vka_movie_trace_on(); i++) {
        uint8_t key[8]; char hex[17] = {0};
        // Never resolve or hash a missing key: tracing must not prepare shaders or repair a skipped draw.
        if (!prog_key_ready(p, i) || !prog_key(p, i, key)) {
            vka_movie_log("stage %u program %llu shader %u: key not cached", stage, (unsigned long long)p->serial, i); continue;
        }
        for (int j = 0; j < 8; j++) snprintf(hex + j * 2, 3, "%02x", key[j]);
        vka_movie_log("stage %u program %llu shader %u key %s", stage, (unsigned long long)p->serial, i, hex);
    }
}
static void movie_record(uint32_t op, const void *a, uint32_t size, int depth) {
    switch (op) {
    case OP_SET_RT: case OP_CLEAR_COLOR: case OP_CLEAR_DS: case OP_BIND_PROGRAM: case OP_COPY_B2T: case OP_COPY_T2B:
    case OP_COPY_T2T: case OP_CLEAR_TEX: case OP_DRAW: case OP_DRAW_IDX: case OP_DISPATCH: case OP_DRAW_TEX:
    case OP_RENDER_COND: case OP_BARRIER: case OP_WAIT_EVENT: case OP_SIGNAL_EVENT: case OP_WAIT_SYNC: case OP_FENCE_SYNC: break;
    default: return;
    }
    vka_movie_log("frame %llu submission %llu queue %llu depth %d op %u cb %d render-skip %d GPU-condition %d",
        (unsigned long long)g_frame, (unsigned long long)g_n_sub, (unsigned long long)S.serial, depth, op, g_cb != 0, S.rc_skip, S.rcg.on);
    #define MOVIE_REC(type) if (size < 8 + sizeof(type)) { vka_movie_log("short diagnostic record: %u bytes", size); break; } const type *c = a
    switch (op) {
    case OP_SET_RT: { MOVIE_REC(p_set_rt);
        for (int i = 0; i < c->n && i < 8; i++) { char role[24]; snprintf(role, sizeof role, "set colour %d", i); movie_tex(role, c->color[i], c->has_cview[i] ? &c->cview[i] : NULL); }
        if (c->depth) movie_tex("set depth", c->depth, c->has_dview ? &c->dview : NULL);
        break; }
    case OP_CLEAR_COLOR: case OP_CLEAR_DS: movie_targets(); break;
    case OP_BIND_PROGRAM: { MOVIE_REC(p_bind_program); vka_movie_log("bind program %llu stages %#x", (unsigned long long)(c->prog ? c->prog->serial : 0), (unsigned)c->stages); break; }
    case OP_COPY_B2T: case OP_COPY_T2B: { MOVIE_REC(p_copy_b2t);
        movie_tex(op == OP_COPY_B2T ? "B2T destination" : "T2B source", c->tex, c->has_view ? &c->view : NULL);
        vka_movie_log("%s buffer %#llx region %d,%d,%d %dx%dx%d row-stride %lld image-stride %lld flags %#x",
            op == OP_COPY_B2T ? "B2T source" : "T2B destination", (unsigned long long)c->src,
            c->r.xoffset, c->r.yoffset, c->r.zoffset, c->r.width, c->r.height, c->r.depth,
            (long long)S.copy_stride, (long long)S.copy_img_stride, (unsigned)c->flags); break; }
    case OP_COPY_T2T: { MOVIE_REC(p_copy_t2t);
        movie_tex("T2T source", c->src, c->has_sv ? &c->sv : NULL); movie_tex("T2T destination", c->dst, c->has_dv ? &c->dv : NULL); break; }
    case OP_CLEAR_TEX: { MOVIE_REC(p_clear_tex); movie_tex("clear texture", c->tex, c->has_view ? &c->view : NULL); vka_movie_log("clear mask %#x", (unsigned)c->mask); break; }
    case OP_DRAW: case OP_DRAW_IDX: case OP_DISPATCH: case OP_DRAW_TEX:
        movie_targets();
        if (op == OP_DISPATCH) movie_program(S.d.cprog, 5);
        else { movie_program(S.d.bst[0], 0); movie_program(S.d.bst[1], 1); }
        vka_movie_log("draw state: raster-discard %d cull %u depth-test %u depth-write %u viewport %g,%g %gx%g scissor %d %d,%d %dx%d",
            S.d.rast_discard, (unsigned)S.d.poly.cull, (unsigned)S.d.ds.dt, (unsigned)S.d.ds.dw,
            S.d.vp[0][0], S.d.vp[0][1], S.d.vp[0][2], S.d.vp[0][3], S.has_sc, S.sc.x, S.sc.y, S.sc.w, S.sc.h);
        break;
    case OP_RENDER_COND: { MOVIE_REC(p_render_cond); vka_movie_log("render condition mode %d counter address %#llx (decision follows)", c->mode, (unsigned long long)c->addr); break; }
    case OP_BARRIER: if (size >= 12) { uint32_t bits; memcpy(&bits, a, 4); vka_movie_log("barrier bits %#x", bits); } break;
    case OP_WAIT_EVENT: case OP_SIGNAL_EVENT: { MOVIE_REC(p_wait_event); vka_movie_log("event word %p mode %u value %u (recorded order; no diagnostic wait)", (const void *)c->val, c->mode, c->value); break; }
    case OP_WAIT_SYNC: case OP_FENCE_SYNC: { MOVIE_REC(p_wait_sync); vka_movie_log("sync object %p (recorded order; no diagnostic wait)", (const void *)c->sync); break; }
    default: break;
    }
    #undef MOVIE_REC
}
