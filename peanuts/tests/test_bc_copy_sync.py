"""Exercise production alias draining and copy-source lookup with a mock Vulkan queue."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/games'))
import game

HARNESS = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <vulkan/vulkan_core.h>
typedef struct { unsigned bw, bh, bpb; int vk; } fmt;
typedef struct vka_img {
    struct vka_img *par;
    const uint8_t *mem;
    fmt f;
    unsigned w, h, levels, layers, aspect;
    int inited, gpu_owned, refs, dead;
    uint64_t serial, wr_last, wr_run;
    struct { unsigned format; } d;
    VkImage img;
} vka_img;
typedef struct { int unused; } tex_t;
typedef struct { uint32_t lv, l0, nl, x, y, w, h; } bc_rect;
typedef struct { vka_img *im; uint8_t full, nrect; bc_rect r[8]; } bc_ent;
static bc_ent g_bc_sync[64];
static _Atomic int g_nbc_sync;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static int g_first_copy_src, enabled, lazy, barriers, copies, pool_lock;
#define DM_GAME_BC_COPY_SYNC enabled
#define VLOG(...) ((void)printf(__VA_ARGS__))
static vka_img images[5], *lookup;
static uint32_t blocks[5][4];
static uint8_t memory[2];
static int compressed(const fmt *f) { return f->bw > 1; }
static int img_pool_dead(const vka_img *im) { return im->dead; }
static vka_img *next_live(const uint8_t *mem, int *at) {
    for (; *at < 5; ++*at) if (images[*at].mem == mem) return &images[*at];
    return NULL;
}
static vka_img *live_first(const uint8_t *mem, int *at) { *at = 0; return next_live(mem, at); }
static vka_img *live_next(vka_img *im, const uint8_t *mem, int *at) { (void)im; ++*at; return next_live(mem, at); }
static int bc_sync_kept_locked(vka_img *im, vka_img *const *keep, int n) {
    for (int i = 0; i < n; ++i) if (keep[i] == im) return 1;
    return 0;
}
static int bc_sync_src_matches_reads_locked(vka_img *im, const int *ids, int n) {
    for (int i = 0; i < n; ++i) if ((uint64_t)ids[i] == im->serial) return 1;
    return 0;
}
static void vka_barrier(VkCommandBuffer cb) { assert(cb); ++barriers; }
static uint64_t vka_frame(void) { return 646; }
static void vktl_gpu_wrote(uint64_t *last, uint64_t *run, uint64_t frame) { *last = frame; ++*run; }
static void tf_gpu_wrote_locked(vka_img *im) { (void)im; }
static void unref_locked(vka_img *im) { --im->refs; }
static void nvn_pool_use(int on) { pool_lock += on ? 1 : -1; assert(pool_lock >= 0); }
static void VKAPI_CALL copy_image(VkCommandBuffer cb, VkImage src, VkImageLayout sl,
                                  VkImage dst, VkImageLayout dl, uint32_t n, const VkImageCopy *rg) {
    assert(cb && sl == VK_IMAGE_LAYOUT_GENERAL && dl == VK_IMAGE_LAYOUT_GENERAL && n);
    assert(rg[0].extent.width && rg[0].extent.height);
    memcpy(blocks[(uintptr_t)dst - 1], blocks[(uintptr_t)src - 1], sizeof blocks[0]);
    ++copies;
}
static struct { PFN_vkCmdCopyImage vkCmdCopyImage; } vk = {copy_image};
static vka_img *vka_tex_get(const tex_t *t, VkCommandBuffer cb) {
    (void)t; (void)cb;
    assert(g_first_copy_src);
    if (lazy) { g_bc_sync[g_nbc_sync++] = (bc_ent){.im = &images[0], .full = 1}; lazy = 0; }
    return lookup;
}
'''

CASES = r'''
static void reset(int on, unsigned bpb) {
    memset(images, 0, sizeof images); memset(blocks, 0, sizeof blocks);
    memset(g_bc_sync, 0, sizeof g_bc_sync);
    enabled = on; g_nbc_sync = 0; copies = barriers = lazy = pool_lock = 0;
    for (unsigned i = 0; i < 5; ++i) {
        images[i] = (vka_img){.mem = &memory[i < 2 ? 0 : 1], .f = {i % 2 ? 4 : 1, i % 2 ? 4 : 1, bpb, 0},
            .w = i % 2 ? 2048 : 512, .h = i % 2 ? 2048 : 512, .levels = 10, .layers = 1,
            .aspect = VK_IMAGE_ASPECT_COLOR_BIT, .inited = 1, .refs = 2, .serial = i + 1, .img = (VkImage)(uintptr_t)(i + 1)};
        blocks[0][i % 4] = 0x91ab0030u + i;
    }
    lookup = &images[1];
}
int main(void) {
    tex_t t = {0}; VkCommandBuffer cb = (VkCommandBuffer)(uintptr_t)1;
    for (unsigned bpb = 8; bpb <= 16; bpb += 8) {
        // Integer compression producer -> separate BC view -> material destination.
        // The alias is queued when source lookup creates it, after the producer.
        reset(0, bpb); lazy = 1;
        vka_img *im = vka_tex_get_src(&t, cb);
        memcpy(blocks[4], blocks[(uintptr_t)im->img - 1], sizeof blocks[0]);
        assert(!memcmp(blocks[4], (uint32_t[4]){0}, sizeof blocks[0]));
        assert(g_nbc_sync == 1 && copies == 0);
        reset(1, bpb); lazy = 1;
        im = vka_tex_get_src(&t, cb);
        memcpy(blocks[4], blocks[(uintptr_t)im->img - 1], sizeof blocks[0]);
        assert(!memcmp(blocks[4], blocks[0], sizeof blocks[0]));
        assert(g_nbc_sync == 0 && copies == 1 && barriers == 2 && !pool_lock);
        assert(g_first_copy_src == 0 && images[1].gpu_owned && images[0].refs == 1);
    }
    // Drain only the dependency read by this copy; retain an unrelated producer.
    reset(1, 16);
    g_bc_sync[0] = (bc_ent){.im = &images[2], .full = 1};
    g_bc_sync[1] = (bc_ent){.im = &images[0], .nrect = 1, .r = {{0,0,1,0,0,512,512}}};
    g_nbc_sync = 2;
    vka_tex_get_src(&t, cb);
    assert(copies == 1 && g_nbc_sync == 1 && g_bc_sync[0].im == &images[2]);
    assert(images[2].refs == 2 && !images[3].gpu_owned);
    // A mip child's copy source synchronizes its parent's queued producer.
    reset(1, 8); images[4].par = &images[1]; lookup = &images[4]; lazy = 1;
    assert(vka_tex_get_src(&t, cb) == &images[4] && copies == 1);
    // Null command buffers, absent images, uncompressed sources and dead pools.
    reset(1, 8); lazy = 1; vka_tex_get_src(&t, VK_NULL_HANDLE); assert(!copies && g_nbc_sync == 1);
    reset(1, 8); lookup = NULL; vka_tex_get_src(&t, cb); assert(!copies);
    reset(1, 8); lookup = &images[0]; lazy = 1; vka_tex_get_src(&t, cb); assert(!copies && g_nbc_sync == 1);
    reset(1, 8); images[0].dead = 1; lazy = 1; vka_tex_get_src(&t, cb); assert(!copies && !g_nbc_sync);
    // Existing shader-read filtering / kept attachments and full-submit draining.
    reset(1, 16); lazy = 1; enabled = 0; vka_tex_get_src(&t, cb);
    int ids[] = {1}; vka_img *keep[] = {&images[0]};
    bc_sync_flush_locked(cb, ids, 1, keep, 1, NULL, "shader read");
    assert(!copies && g_nbc_sync == 1);
    bc_sync_flush_locked(cb, NULL, 0, NULL, 0, NULL, "submit");
    assert(copies == 1 && !g_nbc_sync);
    return 0;
}
'''


class BcCopySync(unittest.TestCase):
    def test_production_copy_source_and_queue(self):
        source = (ROOT / 'dm/gfx/vk_android/vka_tex.c').read_text()
        functions = []
        for signature in ('static int bc_alias_match', 'int vka_tex_bc_sync_any_pending',
                          'static void bc_sync_flush_locked', 'vka_img *vka_tex_get_src'):
            match = re.search(re.escape(signature) + r'\([^\n]*\) \{.*?^\}', source, re.M | re.S)
            if signature == 'int vka_tex_bc_sync_any_pending':
                match = re.search(re.escape(signature) + r'\(void\) \{[^\n]*\}', source)
            self.assertIsNotNone(match, signature)
            functions.append(match.group())
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'copy.c', Path(tmp) / 'copy'
            src.write_text(HARNESS + '\n'.join(functions) + CASES)
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Wformat=2', '-Werror',
                            '-fsanitize=undefined', '-pthread', '-I',
                            str(ROOT / 'dm/third_party/vulkan-headers/include'),
                            str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, capture_output=True)

    def test_only_wrc9_opts_in(self):
        self.assertEqual([g.id for g in game.all_games() if g.get('bc_copy_sync', 'off') == 'on'],
                         ['01001A0011798000'])

    def test_bad_profile_value_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            title = '01001A0011798000'
            p = Path(tmp) / title
            p.mkdir()
            original = (ROOT / 'dm/games' / title / 'game.tsv').read_text()
            for value in ('unsafe', 'on\nbc_copy_sync\toff'):
                (p / 'game.tsv').write_text(original.replace('bc_copy_sync\ton', 'bc_copy_sync\t' + value))
                with self.assertRaisesRegex(SystemExit, 'bc_copy_sync'):
                    game.header(game.Game(p))


if __name__ == '__main__':
    unittest.main()
