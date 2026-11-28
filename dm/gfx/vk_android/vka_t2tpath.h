// How a texture-to-texture copy is done on Vulkan (vka_exec.c copy_t2t)
#ifndef VKA_T2TPATH_H
#define VKA_T2TPATH_H
enum {
    T2T_COPY = 1,     // vkCmdCopyImage: same size, no mirror, same block size and sample count
    T2T_BLIT,         // vkCmdBlitImage: scaled or mirrored, between formats of one kind
    T2T_DEPTH_DRAW,   // a full-viewport draw that samples the source and writes gl_FragDepth
    T2T_NONE,         // unsupported copy
    T2T_DS_PLANES,    // scaled depth/stencil via separate raw integer color planes
};
// exact: a plain copy is possible; skind, dkind: vka_fmt.kind of the source and destination (0 float / unorm / snorm, 1 uint, 2 sint, 3 depth, 4 stencil, 5 depth-stencil);
// compressed: either is block-compressed; ms: either is multisampled; blit_dst: the destination's VkFormat has VK_FORMAT_FEATURE_BLIT_DST_BIT (optimal tiling).
// A blit into a format without BLIT_DST is invalid, and Vulkan does not require it for depth formats: Adreno 830's system driver has none for D16, D32, D24S8 or D32S8. A depth
// destination is then drawn; combined depth/stencil and stencil-only copies can use raw transfer planes instead.
static inline int t2t_path(int exact, int skind, int dkind, int compressed, int ms, int blit_dst) {
    if (exact) return T2T_COPY;
    if (skind != dkind || (skind && skind < 3) || compressed || ms) return T2T_NONE;
    if (!blit_dst) return dkind == 3 ? T2T_DEPTH_DRAW : (dkind == 4 || dkind == 5) ? T2T_DS_PLANES : T2T_NONE;
    return T2T_BLIT;
}
// Vulkan buffer copies encode depth/stencil as separate planes. Validate each 2D
// rectangle before allocating scratch storage or recording any destination writes.
static inline int t2t_plane_rect(int x, int y, int w, int h, unsigned iw, unsigned ih) {
    return x >= 0 && y >= 0 && w > 0 && h > 0 && (unsigned)x <= iw && (unsigned)y <= ih &&
           (unsigned)w <= iw - (unsigned)x && (unsigned)h <= ih - (unsigned)y;
}
#endif
