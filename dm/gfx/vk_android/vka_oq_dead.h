// Bounded command-stream proof that a samples-passed epoch is overwritten unread.
// This is independent of shader identities, game builds and past report history.
#ifndef VKA_OQ_DEAD_H
#define VKA_OQ_DEAD_H
#include <stddef.h>
#include <string.h>
#include "../nvn/nvn_obj.h"

static inline int vka_oq_overwritten(const void *records, size_t bytes) {
    const unsigned char *p = records;
    for (unsigned n = 0; n < 128 && bytes >= sizeof(op_hdr); n++) {
        op_hdr h; memcpy(&h, p, sizeof h);
        if (h.size < 8 || (h.size & 7) || h.size > bytes) return 0;
        switch (h.op) {
        case OP_RESET_COUNTER: {
            uint64_t type;
            if (h.size < 16) return 0;
            memcpy(&type, p + 8, sizeof type);
            return type == NVN_COUNTER_TYPE_SAMPLES_PASSED;
        }
        // These records cannot consume a query result or change replay control
        // flow. ReportValue publishes an explicit payload, not a samples count.
        case OP_BEGIN: case OP_REPORT_VALUE: case OP_BARRIER:
        case OP_SET_RT: case OP_VIEWPORTS: case OP_SCISSOR: case OP_DEPTH_RANGE:
        case OP_BIND_PROGRAM: case OP_BIND_STATE: case OP_BIND_VATTR:
        case OP_BIND_VSTREAM: case OP_BIND_VBUF: case OP_BIND_VBUF1:
        case OP_BIND_UBO: case OP_BIND_UBO_SMALL: case OP_BIND_SSBO:
        case OP_BIND_TEX: case OP_BIND_TEX1: case OP_BIND_SAMP: case OP_BIND_IMG:
        case OP_STENCIL: case OP_POLY_OFFSET: case OP_SET_TEX_POOL: case OP_SET_SAMP_POOL:
        case OP_BLEND_COLOR: case OP_DEPTH_CLAMP: case OP_RAST_DISCARD:
        case OP_VP_SWIZZLE: case OP_PRIM_RESTART: case OP_ALPHA_REF: case OP_PUSH_CONST:
        case OP_DRAW: case OP_DRAW_IDX: break;
        // Any report, call/jump/end, wait/signal/fence, dispatch, transfer or
        // unknown opcode invalidates the proof. Never scan another submission.
        default: return 0;
        }
        p += h.size; bytes -= h.size;
    }
    return 0;
}
#endif
