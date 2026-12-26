// Effective Vulkan 1.3 texel-buffer alignment. The replay's placed buffers have
// BOTH uniform/storage texel usage, so a view must satisfy both requirements.
#ifndef VKA_TBUF_ALIGN_H
#define VKA_TBUF_ALIGN_H
#include <stdint.h>
static inline uint64_t vktb_alignment(int enabled, uint64_t legacy, uint64_t uniform_bytes, int uniform_single,
                                      uint64_t storage_bytes, int storage_single, uint32_t texel) {
    if (!legacy) legacy = 1;
    if (!enabled || !uniform_bytes || !storage_bytes || !texel) return legacy;
    // The spec uses a component for three-component formats (3, 6, 12, 24 bytes).
    uint64_t single = texel % 3 == 0 ? texel / 3 : texel;
    uint64_t u = uniform_single && single < uniform_bytes ? single : uniform_bytes;
    uint64_t s = storage_single && single < storage_bytes ? single : storage_bytes;
    return u > s ? u : s;
}
#endif
