// Conservative byte bounds of stores through one SPIR-V storage-buffer binding. No shader rewriting or Vulkan dependency.
// Unknown arithmetic, escaping pointers, unsupported layouts and indirect dispatch dimensions retain the whole descriptor.
#ifndef VKA_SSBO_RANGE_H
#define VKA_SSBO_RANGE_H
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

typedef struct { uint64_t lo, hi; int known; } vksw_range; // half-open byte range; known + hi == 0 means no stores
// Integer ranges are inclusive, unsigned 32-bit bit patterns. Full is a safe value for every unsupported expression.
typedef struct { uint32_t lo, hi; } vksw_int;
typedef struct {
    const uint32_t *w, **def; size_t nw; uint32_t bound, root, glsl, local[3], groups[3];
    uint32_t *load_value; uint8_t *local_ok; unsigned work;
} vksw_ctx;
static inline vksw_int vksw_full(void) { return (vksw_int){0, UINT32_MAX}; }
static inline int vksw_type(const vksw_ctx *c, uint32_t id, unsigned op) { return id < c->bound && c->def[id] && (c->def[id][0] & 65535) == op; }
static inline int vksw_u32(const vksw_ctx *c, const uint32_t *p) { return p && vksw_type(c, p[1], 21) && c->def[p[1]][2] == 32; }
static inline int vksw_local(const vksw_ctx *c, uint32_t id) {
    return vksw_type(c, id, 59) && c->def[id][3] == 7; // OpVariable, Function
}
static inline int vksw_dec(const vksw_ctx *c, uint32_t id, uint32_t member, unsigned dec, uint32_t *value) {
    int found = 0;
    for (size_t i = 5; i < c->nw; i += c->w[i] >> 16) {
        const uint32_t *p = c->w + i; unsigned op = p[0] & 65535, n = p[0] >> 16;
        int match = member == UINT32_MAX ? op == 71 && n == 4 && p[1] == id && p[2] == dec
                                        : op == 72 && n == 5 && p[1] == id && p[2] == member && p[3] == dec;
        if (match) { uint32_t v = p[n - 1]; if (found && *value != v) return 0; *value = v; found = 1; }
    }
    return found;
}
static inline uint32_t vksw_root(const vksw_ctx *c, uint32_t id, unsigned depth) {
    if (depth > 32) return UINT32_MAX;
    if (!id || id >= c->bound || !c->def[id]) return 0;
    const uint32_t *p = c->def[id]; unsigned op = p[0] & 65535;
    if (op == 59) return id;
    if (op == 65 || op == 66 || op == 83) return vksw_root(c, p[3], depth + 1);
    return 0;
}
static inline vksw_int vksw_eval(vksw_ctx *c, uint32_t id, unsigned depth);
static inline vksw_int vksw_builtin(vksw_ctx *c, uint32_t var, unsigned component) {
    uint32_t bi = 0;
    if (!vksw_type(c, var, 59) || c->def[var][3] != 1 || !vksw_dec(c, var, UINT32_MAX, 11, &bi)) return vksw_full();
    uint64_t n = 0;
    if (bi == 29) { // LocalInvocationIndex
        n = (uint64_t)c->local[0] * c->local[1];
        if (!n || n > UINT32_MAX || !c->local[2] || n > UINT32_MAX / c->local[2]) return vksw_full();
        n *= c->local[2];
    } else if (component < 3) {
        if (bi == 28 && c->local[component] && c->groups[component]) n = (uint64_t)c->local[component] * c->groups[component]; // GlobalInvocationId
        else if (bi == 27) n = c->local[component]; // LocalInvocationId
        else if (bi == 26) n = c->groups[component]; // WorkgroupId
        else if (bi == 24 && c->groups[component]) return (vksw_int){c->groups[component], c->groups[component]}; // NumWorkgroups
    }
    return n && n <= UINT32_MAX ? (vksw_int){0, (uint32_t)n - 1} : vksw_full();
}
static inline vksw_int vksw_component(vksw_ctx *c, uint32_t id, unsigned component, unsigned depth) {
    if (!id || id >= c->bound || !c->def[id] || depth > 32) return vksw_full();
    const uint32_t *p = c->def[id]; unsigned op = p[0] & 65535, n = p[0] >> 16;
    if (op == 61 && vksw_type(c, p[3], 59)) return vksw_builtin(c, p[3], component);
    if ((op == 44 || op == 80) && 3 + component < n) return vksw_eval(c, p[3 + component], depth + 1); // constant/composite construct
    return vksw_full();
}
static inline vksw_int vksw_eval(vksw_ctx *c, uint32_t id, unsigned depth) {
    if (!id || id >= c->bound || !c->def[id] || depth > 32 || ++c->work > 4096) return vksw_full();
    const uint32_t *p = c->def[id]; unsigned op = p[0] & 65535, n = p[0] >> 16;
    if (!vksw_u32(c, p)) return vksw_full();
    if (op == 43 && n == 4) return (vksw_int){p[3], p[3]}; // constants only, never specialization defaults
    if (op == 46) return (vksw_int){0, 0};
    if ((op == 83 || op == 124) && n == 4) return vksw_eval(c, p[3], depth + 1); // copy / bitcast of int32
    if (op == 61 && n >= 4) {
        uint32_t ptr = p[3];
        if (vksw_local(c, ptr) && c->local_ok[ptr] && c->load_value[id]) return vksw_eval(c, c->load_value[id], depth + 1);
        if (vksw_type(c, ptr, 59)) return vksw_builtin(c, ptr, 0);
        if ((vksw_type(c, ptr, 65) || vksw_type(c, ptr, 66)) && c->def[ptr][0] >> 16 == 5) {
            const uint32_t *a = c->def[ptr]; vksw_int k = vksw_eval(c, a[4], depth + 1);
            if (k.lo == k.hi && k.hi < 3 && vksw_type(c, a[3], 59)) return vksw_builtin(c, a[3], k.lo);
        }
        return vksw_full();
    }
    if (op == 81 && n == 5) return vksw_component(c, p[3], p[4], depth + 1);
    if (op == 169 && n == 6) { // select: union both arms, regardless of condition
        vksw_int a = vksw_eval(c, p[4], depth + 1), b = vksw_eval(c, p[5], depth + 1);
        return (vksw_int){a.lo < b.lo ? a.lo : b.lo, a.hi > b.hi ? a.hi : b.hi};
    }
    if (op == 245 && n >= 5 && (n & 1)) { // phi: union incoming values; cycles become full
        vksw_int r = {UINT32_MAX, 0};
        for (unsigned i = 3; i < n; i += 2) { vksw_int a = vksw_eval(c, p[i], depth + 1); if (a.lo < r.lo) r.lo = a.lo; if (a.hi > r.hi) r.hi = a.hi; }
        return r;
    }
    if (op == 12 && n >= 7 && p[3] == c->glsl && c->glsl) {
        vksw_int a = vksw_eval(c, p[5], depth + 1), b = vksw_eval(c, p[6], depth + 1);
        if (p[4] == 38 && n == 7) return (vksw_int){a.lo < b.lo ? a.lo : b.lo, a.hi < b.hi ? a.hi : b.hi}; // GLSL UMin
        if (p[4] == 41 && n == 7) return (vksw_int){a.lo > b.lo ? a.lo : b.lo, a.hi > b.hi ? a.hi : b.hi}; // UMax
        if (p[4] == 44 && n == 8) { // UClamp, only when every possible min/max pair is ordered
            vksw_int h = vksw_eval(c, p[7], depth + 1);
            if (b.hi <= h.lo) {
                uint32_t lo = a.lo > b.lo ? a.lo : b.lo, hi = a.hi > b.hi ? a.hi : b.hi;
                return (vksw_int){lo < h.lo ? lo : h.lo, hi < h.hi ? hi : h.hi};
            }
        }
        return vksw_full();
    }
    if (n != 5) return vksw_full();
    vksw_int a = vksw_eval(c, p[3], depth + 1), b = vksw_eval(c, p[4], depth + 1);
    uint64_t hi;
    switch (op) {
    case 128: hi = (uint64_t)a.hi + b.hi; if (hi <= UINT32_MAX) return (vksw_int){a.lo + b.lo, (uint32_t)hi}; break;
    case 130: if (a.lo >= b.hi) return (vksw_int){a.lo - b.hi, a.hi - b.lo}; break;
    case 132: hi = (uint64_t)a.hi * b.hi; if (hi <= UINT32_MAX) return (vksw_int){a.lo * b.lo, (uint32_t)hi}; break;
    case 134: if (b.lo) return (vksw_int){a.lo / b.hi, a.hi / b.lo}; break;
    case 137: if (b.lo) return (vksw_int){0, b.hi - 1 < a.hi ? b.hi - 1 : a.hi}; break;
    case 194: if (b.lo == b.hi && b.hi < 32) return (vksw_int){a.lo >> b.lo, a.hi >> b.lo}; break;
    case 196: if (b.lo == b.hi && b.hi < 32 && a.hi <= (UINT32_MAX >> b.hi)) return (vksw_int){a.lo << b.lo, a.hi << b.lo}; break;
    case 199: return (vksw_int){0, a.hi < b.hi ? a.hi : b.hi}; // every bitwise-AND result <= each operand
    default: break;
    }
    return vksw_full();
}
static inline uint64_t vksw_bytes(const vksw_ctx *c, uint32_t type) {
    if (vksw_type(c, type, 21) || vksw_type(c, type, 22)) { uint32_t bits = c->def[type][2]; return bits == 8 || bits == 16 || bits == 32 || bits == 64 ? bits / 8 : 0; }
    if (vksw_type(c, type, 23)) { const uint32_t *t = c->def[type]; if (t[3] < 2 || t[3] > 4) return 0; if (!vksw_type(c, t[2], 21) && !vksw_type(c, t[2], 22)) return 0; return vksw_bytes(c, t[2]) * t[3]; }
    return 0;
}
typedef struct { uint64_t lo, hi; uint32_t type; int known; } vksw_ptr;
static inline vksw_ptr vksw_pointer(vksw_ctx *c, uint32_t id, unsigned depth) {
    vksw_ptr bad = {0};
    if (depth > 32 || !id || id >= c->bound || !c->def[id]) return bad;
    const uint32_t *p = c->def[id]; unsigned op = p[0] & 65535, n = p[0] >> 16;
    if (!vksw_type(c, p[1], 32)) return bad;
    if (id == c->root) return (vksw_ptr){0, 0, c->def[p[1]][3], 1};
    if (op == 83) return vksw_pointer(c, p[3], depth + 1);
    if (op != 65 && op != 66) return bad;
    vksw_ptr r = vksw_pointer(c, p[3], depth + 1); if (!r.known) return bad;
    for (unsigned i = 4; i < n; i++) {
        vksw_int k = vksw_eval(c, p[i], 0); uint32_t stride = 0; uint64_t off = 0;
        if (vksw_type(c, r.type, 30)) { // a struct member: its explicit Offset, never inferred C packing
            const uint32_t *t = c->def[r.type];
            if (k.lo != k.hi || k.hi >= (t[0] >> 16) - 2 || !vksw_dec(c, r.type, k.lo, 35, &stride)) return bad;
            off = stride; r.type = t[2 + k.lo];
        } else if (vksw_type(c, r.type, 28) || vksw_type(c, r.type, 29) || vksw_type(c, r.type, 23)) {
            const uint32_t *t = c->def[r.type];
            if (vksw_type(c, r.type, 23)) stride = (uint32_t)vksw_bytes(c, t[2]);
            else if (!vksw_dec(c, r.type, UINT32_MAX, 6, &stride)) return bad;
            // Signed negative indices cannot be represented by this positive-offset proof. No clamping to array length or declared size.
            const uint32_t *ix = p[i] < c->bound ? c->def[p[i]] : NULL;
            if (!stride || !vksw_u32(c, ix) || (c->def[ix[1]][3] && k.hi > INT32_MAX)) return bad;
            uint64_t lo = (uint64_t)k.lo * stride, hi = (uint64_t)k.hi * stride;
            if (r.lo > UINT64_MAX - lo || r.hi > UINT64_MAX - hi) return bad;
            r.lo += lo; r.hi += hi; r.type = t[2]; continue;
        } else return bad;
        if (r.lo > UINT64_MAX - off || r.hi > UINT64_MAX - off) return bad;
        r.lo += off; r.hi += off;
    }
    if (c->def[p[1]][3] != r.type) return bad;
    return r;
}
static inline int vksw_scan(const uint32_t *w, size_t nw, unsigned set, unsigned binding, const uint32_t groups[3], vksw_range *out) {
    *out = (vksw_range){0};
    if (nw < 5 || nw > (1u << 20) || w[0] != 0x07230203 || !w[3] || w[3] > (1u << 18)) return 0;
    vksw_ctx c = {.w = w, .nw = nw, .bound = w[3]}; int ok = 0;
    uint32_t *last = NULL, *label = NULL;
    c.def = calloc(c.bound, sizeof *c.def); c.load_value = calloc(c.bound, sizeof *c.load_value); c.local_ok = calloc(c.bound, 1);
    last = calloc(c.bound, sizeof *last); label = calloc(c.bound, sizeof *label);
    if (!c.def || !c.load_value || !c.local_ok || !last || !label) goto done;
    if (groups) memcpy(c.groups, groups, sizeof c.groups);
    // Validate framing first; types are indexed before typed result instructions. No specialization constant is treated as its default.
    for (size_t i = 5; i < nw;) {
        unsigned n = w[i] >> 16, op = w[i] & 65535;
        if (!n || n > nw - i) goto done;
        unsigned min = 1;
        switch (op) {
        case 19: case 20: case 30: min = 2; break;
        case 22: case 29: case 41: case 42: case 46: case 48: case 49: min = 3; break;
        case 21: case 23: case 28: case 32: case 43: case 50: case 59: case 61: case 65: case 66: case 83: case 124: min = 4; break;
        case 62: case 228: min = 3; break;
        case 128: case 130: case 132: case 134: case 137: case 194: case 196: case 199: case 81: case 245: min = 5; break;
        case 169: min = 6; break;
        default: if (op >= 227 && op <= 242) min = 6; break;
        }
        if (n < min) goto done;
        if (op >= 19 && op <= 38) { if (n < 2 || !w[i + 1] || w[i + 1] >= c.bound || c.def[w[i + 1]]) goto done; c.def[w[i + 1]] = w + i; }
        i += n;
    }
    uint32_t main = 0, block = 0; int body = 0, local_unknown = 0, main_seen = 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        const uint32_t *p = w + i; unsigned op = p[0] & 65535, n = p[0] >> 16;
        if (op == 11 && n >= 6 && !memcmp(p + 2, "GLSL.std.450", sizeof "GLSL.std.450")) c.glsl = p[1];
        if (op == 15) { if (n < 4 || main) goto done; main = p[2]; }
        if (op == 16 && n == 6 && p[2] == 17) { c.local[0] = p[3]; c.local[1] = p[4]; c.local[2] = p[5]; }
        if ((op == 331 && n >= 3 && p[2] == 38) || (op == 71 && n == 4 && p[2] == 11 && p[3] == 25)) local_unknown = 1;
        if (op == 54) { if (n < 5 || body) goto done; body = 1; if (p[2] == main) main_seen = 1; }
        if ((body || (op >= 41 && op <= 52) || op == 59) && n >= 3 && p[1] < c.bound && c.def[p[1]] && (c.def[p[1]][0] & 65535) >= 19 && (c.def[p[1]][0] & 65535) <= 38) {
            if (!p[2] || p[2] >= c.bound || c.def[p[2]]) goto done;
            c.def[p[2]] = p;
        }
        if (op == 59) { if (n < 4 || !vksw_type(&c, p[1], 32)) goto done; if (p[3] == 7) c.local_ok[p[2]] = 1; }
        if (op == 248) { if (n != 2) goto done; block = p[1]; }
        if (op == 62 && n >= 3 && vksw_local(&c, p[1])) { last[p[1]] = p[2]; label[p[1]] = block; }
        if (op == 61 && n >= 4 && vksw_local(&c, p[3]) && label[p[3]] == block) c.load_value[p[2]] = last[p[3]];
        if (op == 56) { if (!body) goto done; body = 0; block = 0; }
    }
    if (!main || !main_seen || body) goto done;
    if (local_unknown) memset(c.local, 0, sizeof c.local);
    for (uint32_t id = 1; id < c.bound; id++) if (vksw_type(&c, id, 59)) {
        const uint32_t *p = c.def[id]; uint32_t s = 0, b = 0;
        if (p[3] != 2 && p[3] != 12) continue;
        if (vksw_dec(&c, id, UINT32_MAX, 34, &s) && s == set && vksw_dec(&c, id, UINT32_MAX, 33, &b) && b == binding) {
            if (c.root) goto done;
            c.root = id;
        }
    }
    if (!c.root) goto done;
    // Validate every use of a target/local pointer before proving anything. Pointer calls, phi/select, copies and casts not handled here fail closed.
    body = 0;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        const uint32_t *p = w + i; unsigned op = p[0] & 65535, n = p[0] >> 16;
        if (op == 54) body = 1;
        if (!body || op == 8 || op == 317 || (op >= 246 && op <= 253)) continue;
        unsigned first = n >= 3 && p[1] < c.bound && c.def[p[1]] && (c.def[p[1]][0] & 65535) >= 19 && (c.def[p[1]][0] & 65535) <= 38 ? 3 : 1;
        for (unsigned j = first; j < n; j++) {
            // Literal shuffle/extract indices, memory flags/alignment and instruction numbers are not pointer uses.
            if ((op == 12 && j == 4) || (op == 54 && j == 3) || (op == 59 && j == 3) ||
                (op == 61 && j > 3) || (op == 62 && j > 2) || (op == 79 && j > 4) ||
                (op == 81 && j > 3) || (op == 82 && j > 4)) continue;
            uint32_t id = p[j];
            if (vksw_local(&c, id) && !((op == 61 && j == 3) || (op == 62 && j == 1))) c.local_ok[id] = 0;
            uint32_t root = vksw_root(&c, id, 0); if (root == UINT32_MAX) goto done;
            if (root != c.root) continue;
            int allowed = ((op == 65 || op == 66 || op == 83 || op == 68) && j == 3) || (op == 62 && j == 1) || (op == 228 && j == 1) || (op >= 227 && op <= 242 && op != 228 && j == 3);
            if (op == 61 && j == 3 && !vksw_type(&c, p[1], 32)) allowed = 1;
            if (!allowed) goto done;
        }
        if (op == 56) body = 0;
    }
    *out = (vksw_range){UINT64_MAX, 0, 1};
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        const uint32_t *p = w + i; unsigned op = p[0] & 65535, n = p[0] >> 16; uint32_t ptr = 0;
        if ((op == 62 || op == 228) && n >= 3) ptr = p[1];
        else if (op >= 229 && op <= 242 && n >= 6) ptr = p[3];
        if (!ptr) continue;
        uint32_t root = vksw_root(&c, ptr, 0); if (root == UINT32_MAX) goto done;
        if (root != c.root) continue;
        c.work = 0; vksw_ptr r = vksw_pointer(&c, ptr, 0); uint64_t bytes = r.known ? vksw_bytes(&c, r.type) : 0;
        if (!bytes || r.hi > UINT64_MAX - bytes) goto done;
        if (r.lo < out->lo) out->lo = r.lo;
        if (r.hi + bytes > out->hi) out->hi = r.hi + bytes;
    }
    if (!out->hi) out->lo = 0;
    ok = 1;
 done:
    if (!ok) *out = (vksw_range){0};
    free(c.def); free(c.load_value); free(c.local_ok); free(last); free(label); return ok;
}
#endif
