"""Exercise production SSBO invalidation, including writes outside the declared buffer."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VKA = REPO / 'dm/gfx/vk_android'


def function(source, head):
    start = re.search(r'^' + re.escape(head) + r'[^;\n]*\{', source, re.M).start()
    return source[start:source.index('\n}\n', start) + 3]


PRELUDE = r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <pthread.h>
#define XXH_INLINE_ALL
#include "../../third_party/zstd-zbic/lib/common/xxhash.h"
#define VLOG(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define NVN_TEXTURE_TARGET_BUFFER 11
#define NVN_TEXTURE_TARGET_3D 3
#define NVN_TEXTURE_FLAGS_LINEAR 1
#define NVN_TEXTURE_FLAGS_LINEAR_RENDER_TARGET 2
#define RS_WHY_UPLOAD 0
#define VKA_ENV(k, d) (d)
typedef struct { uint64_t low64, high64; } gw_hash_t;
typedef int VkCommandBuffer;
typedef struct { int target, flags; } desc;
typedef struct { uint64_t size; } layout;
typedef struct { const uint8_t *mem; desc d; layout L; } tex_t;
typedef struct {
    const uint8_t *mem; layout L; desc d;
    int track, vpool, gpu_owned, wt, is_video, cpu_dirty, pdead, rsc, gw_hash_valid;
    const void *span; uint64_t stamp, gw_hash[2], gw_seen, serial;
    struct { int z; } m;
    struct { unsigned bw, bh, bpb, kind; } f;
    uint32_t w, h, depth, levels, layers;
} vka_img;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic uint64_t g_gw_other, g_gwseq_atom = 1, g_up_ns, g_up_bytes;
static _Atomic int g_gw_tb, g_ngw_atom;
static int g_gwf, g_gwtbf, dirty, unmapped, partial, race, uploads;
static uint64_t hazard_addr, hazard_size, completed = 10;
static uint8_t image[4096];
static struct { int skip; } vka_rs_st;
static void vka_tbuf_wrote(uint64_t a, uint64_t n) { hazard_addr = a; hazard_size = n; }
static void gwf_add(int *f, uint64_t a, uint64_t b) { (void)f; (void)a; (void)b; }
static uint64_t dm_guest_unmapped(uintptr_t a, uint64_t n) { (void)a; (void)n; return unmapped; }
static int nvn_dirty_since_span(const void *s, const void *a, uint64_t n, uint64_t t) { (void)s; (void)a; (void)n; (void)t; return dirty; }
static uint64_t vka_done(void) { return completed; }
static uint64_t now_ns(void) { return 0; }
static int rs_set_locked(vka_img *im, VkCommandBuffer cb, int a, int b, int c) { (void)im; (void)cb; (void)a; (void)b; (void)c; return 1; }
static int img_own(vka_img *im, VkCommandBuffer cb) { (void)im; (void)cb; return 1; }
static void upload_(vka_img *im, const tex_t *t, VkCommandBuffer cb, uint64_t *nb) {
    (void)im; (void)cb; uploads++; memcpy(image, t->mem, (size_t)t->L.size);
    *nb = partial ? 128 : 1024; if (race) dirty = 1;
}
'''

MAIN = r'''
int main(void) {
    uint8_t memory[4096] = {0}; uint64_t a = (uint64_t)(uintptr_t)memory;
    vka_img im = {.mem = memory, .L.size = 1024, .track = 1, .span = memory, .w = 16, .h = 16, .depth = 1, .levels = 1, .layers = 1, .f = {1, 1, 4, 0}};
    tex_t t = {.mem = memory, .L.size = 1024};
    upload(&im, &t, 1); assert(im.gw_hash_valid && uploads == 1);
    // A four-byte declaration still covers the whole descriptor, both for hazards and completion.
    vka_tex_gw_ssbo(a - 256, 4, 4096, 1);
    assert(hazard_addr == a - 256 && hazard_size == 4096);
    assert(g_ngw == 1 && g_gw[0].lo == a - 256 && g_gw[0].hi == a + 3840 && g_gw[0].wide_lo == a - 252);
    assert(g_gw_tb == 1 && g_gw[0].value == 1);
    assert(!gw_tail_clean(&im, &g_gw[0], completed)); // unsubmitted stores are unknown
    g_gw[0].fence = 11;
    assert(!gw_tail_clean(&im, &g_gw[0], completed)); // unfinished stores remain hazards
    g_gw[0].fence = 10;
    assert(gw_tail_clean(&im, &g_gw[0], completed)); // unchanged texture: no second upload
    assert(im.gw_seen == g_gwseq - 1 && uploads == 1);
    // The GPU can really write beyond the declaration: an interior byte, not a head or edge sample.
    memory[513] = 0x91;
    assert(!gw_tail_clean(&im, &g_gw[0], completed));
    upload(&im, &t, 1); assert(im.gw_hash_valid && image[513] == 0x91 && uploads == 2);
    assert(gw_tail_clean(&im, &g_gw[0], completed));
    memory[1023] = 0x42;
    assert(!gw_tail_clean(&im, &g_gw[0], completed));
    upload(&im, &t, 1); assert(image[1023] == 0x42);
    // Even a matching fingerprint cannot hide a declared overlap or an ordinary opaque write.
    gw_t w = g_gw[0]; w.wide_lo = a + 1;
    assert(!gw_tail_clean(&im, &w, completed));
    w.wide_lo = 0; assert(!gw_tail_clean(&im, &w, completed));
    w = g_gw[0];
    vka_tex_gw_ssbo(a, 4, 2048, 1);
    assert(!gw_tail_clean(&im, &w, completed)); // later overlapping pending writer
    g_gw[1].fence = 10;
    assert(gw_tail_clean(&im, &w, completed));
    // CPU races, unmapped pages and image-owned content take the existing upload path.
    dirty = 1; assert(!gw_tail_clean(&im, &w, completed)); dirty = 0;
    unmapped = 1; assert(!gw_tail_clean(&im, &w, completed)); unmapped = 0;
    im.gpu_owned = 1; assert(!gw_tail_clean(&im, &w, completed)); im.gpu_owned = 0;
    im.vpool = 1; assert(!gw_tail_clean(&im, &w, completed)); im.vpool = 0;
    im.track = 0; assert(!gw_tail_clean(&im, &w, completed)); im.track = 1;
    im.cpu_dirty = 1; assert(!gw_tail_clean(&im, &w, completed)); im.cpu_dirty = 0;
    im.pdead = 1; assert(!gw_tail_clean(&im, &w, completed)); im.pdead = 0;
    im.rsc = 1; assert(!gw_tail_clean(&im, &w, completed)); im.rsc = 0;
    im.wt = 1; assert(!gw_tail_clean(&im, &w, completed)); im.wt = 0;
    im.is_video = 1; assert(!gw_tail_clean(&im, &w, completed)); im.is_video = 0;
    // Failed/partial uploads and a CPU writer during the upload cannot validate a fingerprint.
    partial = 1; upload(&im, &t, 1); assert(!im.gw_hash_valid); partial = 0;
    race = 1; upload(&im, &t, 1); assert(!im.gw_hash_valid); race = 0; dirty = 0;
    uint8_t overlay[1024] = {0}; tex_t tc = t; tc.mem = overlay;
    upload(&im, &tc, 1); assert(!im.gw_hash_valid); // pending-write overlays are not the raw storage
    upload(&im, &t, 1); assert(im.gw_hash_valid);
    // Dedupe unions declared prefixes and preserves pending tbuf classification; an ordinary write wins.
    g_ngw = 0; atomic_store(&g_gw_tb, 0);
    vka_tex_gw_ssbo(a, 4, 4096, 1); vka_tex_gw_ssbo(a, 512, 4096, 0);
    assert(g_ngw == 1 && g_gw[0].wide_lo == a + 512 && g_gw[0].value == 1 && g_gw_tb == 1);
    gw_add(GW_OPAQUE, a, 4096, 0, 0, NULL, 0);
    assert(g_ngw == 1 && !g_gw[0].wide_lo && g_gw[0].value == 1);
    vka_tex_gw_ssbo(a, 4, 4096, 1); assert(!g_gw[0].wide_lo);
    g_ngw = 0;
    vka_tex_gw_ssbo(a, 0, 4096, 0); assert(!g_gw[0].wide_lo); // pre-existing unsized behavior
    vka_tex_gw_ssbo(a + 4096, 256, 256, 1); assert(!g_gw[1].wide_lo); // bounded mode
    // Full-image completion includes every mip, array layer and block; incomplete uploads cannot pass it.
    im.f.bw = im.f.bh = 4; im.f.bpb = 16; im.levels = 3; im.layers = 2;
    assert(gw_upload_bytes(&im, &t) == (256 + 64 + 16) * 2);
    free(g_gw);
    puts("SSBO full-range hazards and conservative invalidation checks: passed");
    return 0;
}
'''


class StorageWriteTracking(unittest.TestCase):
    def test_native_image_layout_assertion(self):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            self.skipTest('C compiler unavailable')
        header = (VKA / 'vka.h').read_text()
        declarations = [re.search(pattern, header, re.S).group() for pattern in (
            r'typedef struct \{\n    VkFormat vk;.*?\} vka_fmt;',
            r'typedef struct \{ VkDeviceMemory dm;.*?\} vka_imem;',
            r'typedef struct vka_img \{.*?\} vka_img;',
            r'_Static_assert\([^;]+"vka_imem / vka_img layout"\);',
        )]
        code = '\n'.join((
            '#include <stddef.h>', '#include <stdint.h>',
            '#include <vulkan/vulkan_core.h>', '#include "nvn_tex.h"',
            '#include "vka_fmtlist.h"', *declarations,
        ))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'layout.c'
            source.write_text(code)
            result = subprocess.run([
                cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsyntax-only',
                '-I', str(REPO / 'dm/third_party/vulkan-headers/include'),
                '-I', str(REPO / 'dm/gfx/nvn'), '-I', str(VKA), str(source),
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_completed_and_pending_storage_writes(self):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            self.skipTest('C compiler unavailable')
        source = (VKA / 'vka_tex.c').read_text()
        declarations = source[source.index('enum { GW_COPY,'):source.index('static _Atomic uint64_t g_gwseq_atom')]
        heads = ('static void gw_add(', 'void vka_tex_gw_ssbo(', 'static gw_hash_t gw_fingerprint(', 'static int gw_hash_ready(',
                 'static int gw_tail_clean(', 'static uint64_t gw_upload_bytes(', 'static void upload(')
        code = PRELUDE + declarations + ''.join(function(source, h) for h in heads) + MAIN
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / 'test.c', Path(tmp) / 'test'
            c.write_text(code)
            subprocess.run([cc, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-Wno-missing-field-initializers', '-Wno-unused-variable',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(VKA),
                            str(c), '-o', str(exe), '-pthread'], check=True)
            result = subprocess.run([str(exe)], check=True, text=True, capture_output=True)
            self.assertIn('checks: passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
