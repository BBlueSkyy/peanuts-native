"""Diagnostic selection through production graphics lookup and compute policy.

Uses the real lookup with stand-ins for Vulkan/cache/worker operations; no GPU
rendering claim. The bounded resource tracker also runs with UBSan.
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VKA = REPO / 'dm/gfx/vk_android'


def function(source, signature):
    start = source.rindex(signature)
    opening = source.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class PsoTrace(unittest.TestCase):
    def run_c(self, code, args=()):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'trace.c'
            source.write_text(code)
            binary = Path(tmp) / 'trace'
            result = subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                            '-I', str(VKA), str(source), '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(binary), *args], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_tracker(self):
        code = (REPO / 'dm/host/tests/t_android_psotrace.c').read_text().replace('../../gfx/vk_android/vka_psotrace.h', 'vka_psotrace.h')
        self.run_c(code)

    def test_cold_history_path_preserves_existing_files(self):
        source = (VKA / 'vka_pso.c').read_text()
        path = function(source, 'static void pw_path(')
        self.run_c(r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define VLOG(...) ((void)0)
''' + path + r'''
int main(void) {
    char out[128] = {0};
    unsetenv("DM_VK_PREWARM_HISTORY"); unsetenv("DM_VK_PREWARM_FILE");
    setenv("DM_VK_PCACHE", "0", 1); setenv("DM_TEMP", "/cache", 1);
    pw_path(out, sizeof out); assert(!strcmp(out, "/cache/vk_pipelines.keys"));
    setenv("DM_VK_PREWARM_FILE", "/cache/custom.keys", 1);
    pw_path(out, sizeof out); assert(!strcmp(out, "/cache/custom.keys"));
    setenv("DM_VK_PREWARM_HISTORY", "0", 1);
    pw_path(out, sizeof out); assert(!out[0]); // no reads/notes/saves when g_pw_path is empty
    pw_path(NULL, 0); // no output buffer access in disabled mode
    setenv("DM_VK_PREWARM_HISTORY", "1", 1);
    pw_path(out, sizeof out); assert(!strcmp(out, "/cache/custom.keys"));
    return 0;
}
''')
        # These are existing production guards. The new switch only empties the
        # path before pc_open_once starts threads; no delete or rename is added.
        for signature in ('static void pw_load(void)', 'static int pw_save(void)', 'static void pw_note('):
            self.assertRegex(function(source, signature), r'if \(!g_pw_path\[0\]\) return(?: 0)?;')

    def test_texture_snapshot_never_creates_or_uploads(self):
        snapshot = function((VKA / 'vka_tex.c').read_text(), 'int vka_tex_id_trace_ref(')
        self.run_c(r'''
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef struct vka_img { uint64_t serial; const void *mem; struct { uint64_t size; } L; struct vka_img *par; } vka_img;
typedef struct { struct { uint64_t serial; void *mem; struct { uint64_t size; } L; } t; } treg_ent;
typedef struct { vka_img *im; } smap_ent;
static pthread_mutex_t g_tmu = PTHREAD_MUTEX_INITIALIZER;
static treg_ent entry;
static smap_ent map;
static int maps;
static const treg_ent *treg_lookup(int id) { (void)id; return &entry; }
static smap_ent *map_get(uint64_t serial) { assert(serial == entry.t.serial); maps++; return map.im ? &map : NULL; }
''' + snapshot + r'''
int main(void) {
    uint64_t image = 9, addr = 9, bytes = 9;
    assert(!vka_tex_id_trace_ref(0, &image, &addr, &bytes) && !image && !addr && !bytes && !maps);
    assert(!vka_tex_id_trace_ref(1, &image, &addr, &bytes) && !maps);
    entry.t.serial = 10; entry.t.mem = (void *)0x1000; entry.t.L.size = 128;
    assert(vka_tex_id_trace_ref(1, &image, &addr, &bytes) && !image && addr == 0x1000 && bytes == 128 && maps == 1);
    vka_img root = {11, (void *)0x2000, {256}, NULL}, child = {12, (void *)0x2040, {64}, &root};
    map.im = &child;
    assert(vka_tex_id_trace_ref(1, &image, &addr, &bytes) && image == 11 && addr == 0x2000 && bytes == 256);
    assert(root.serial == 11 && child.serial == 12 && child.par == &root && entry.t.serial == 10);
    return 0;
}
''')

    def test_selected_lookup_preserves_unselected_and_failed(self):
        source = (VKA / 'vka_pso.c').read_text()
        lookup = function(source, 'VkPipeline vka_gfx_pipeline(')
        selected = function(source, 'static int pso_selected(')
        match = re.search(r'    int async = (.*?);', function(source, 'static VkPipeline cs_obtain('), re.S)
        assert match is not None, 'compute lookup must declare its async policy'
        compute = match.group(1)
        code = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "vka_psotrace.h"
#include "vka_psosync.h"
#include "vka_gkey.h"
#define VKA_NSTAGE 8
#define VK_NULL_HANDLE 0
#define VKA_ENV(k, d) (d)
typedef uintptr_t VkPipeline;
typedef struct { uint64_t key; } vka_shader;
typedef struct { uintptr_t layout; } vka_layout;
typedef struct { vka_shader *sh[VKA_NSTAGE]; uintptr_t layout; vka_gkey k; } gkey_full;
typedef struct { VkPipeline p; int busy; } gval;
static gval value, *last_g;
static int g_last_pending, obtains, waits, cs_on;
static uint64_t fnv(const void *p, size_t n, uint64_t h) { (void)p; (void)n; return h; }
static gval *gfx_obtain(const gkey_full *f, uint64_t h, size_t n, vka_shader *const *sh, const vka_layout *l, const vka_gkey *k, int prewarm, int *made) {
    (void)f; (void)h; (void)n; (void)sh; (void)l; (void)k; assert(!prewarm); *made = 1; obtains++; return &value;
}
static VkPipeline gval_use(gval *g) { g_last_pending = !g->p && g->busy; return g->p; }
static VkPipeline vka_gfx_pipeline_now(vka_shader *const *sh, int why, long long count, uint32_t w, uint32_t h) {
    (void)sh; assert(why == VKPS_SELECTED && count == -1 && !w && !h); waits++; value.p = 77; value.busy = 0; return value.p;
}
static int cs_async_on(void) { return cs_on; }
'''
        code += selected + '\n' + lookup
        code += '\nstatic int cs_policy(vka_shader *cs, int frame, int prewarm, uint64_t umask, uint64_t smask, uint64_t fmask) { return ' + compute + '; }\n'
        code += r'''
int main(int argc, char **argv) {
    assert(argc == 2); if (*argv[1]) setenv("DM_VK_PSO_SYNC_KEYS", argv[1], 1); else unsetenv("DM_VK_PSO_SYNC_KEYS");
    int selected = vkpt_key_selected(argv[1], 0xabc);
    vka_shader a = {0x123}, b = {0xabc}; vka_shader *sh[VKA_NSTAGE] = {&a}; vka_layout lay = {1}; vka_gkey k = {0};
    value = (gval){0, 1};
    assert(!vka_gfx_pipeline(sh, &lay, &k) && g_last_pending && !waits && obtains == 1);
    assert(!vka_gfx_pipeline(sh, &lay, &k) && g_last_pending && !waits && obtains == 1); // cached entry is checked too
    sh[1] = &b;
    VkPipeline p = vka_gfx_pipeline(sh, &lay, &k);
    assert(p == (selected ? 77u : 0u) && waits == selected && obtains == 2);
    value = (gval){0, 0}; // genuine failed creation is not an async miss
    assert(!vka_gfx_pipeline(sh, &lay, &k) && !g_last_pending && waits == selected);
    value = (gval){88, 0}; assert(vka_gfx_pipeline(sh, &lay, &k) == 88 && waits == selected);
    value = (gval){0, 1}; assert(vka_gfx_pipeline(sh, &lay, &k) == (selected ? 77u : 0u) && obtains == 2 && waits == 2 * selected);
    cs_on = 1;
    assert(cs_policy(&a, 1, 0, 0, 0, 0));
    assert(cs_policy(&b, 1, 0, 0, 0, 0) == !selected);
    assert(cs_policy(&b, 1, 0, 1, 2, 4) == !selected); // retyped variants obey the same selection
    assert(!cs_policy(&a, 0, 0, 0, 0, 0) && !cs_policy(&a, 1, 1, 0, 0, 0));
    cs_on = 0; assert(!cs_policy(&a, 1, 0, 0, 0, 0));
    return 0;
}
'''
        for keys in ('', 'abc', 'ffffffffffffffff,abc', 'abc,broken'):
            self.run_c(code, [keys])


if __name__ == '__main__':
    unittest.main()
