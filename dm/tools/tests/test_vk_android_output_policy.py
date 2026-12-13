"""Production producer decisions and lookup races, with Vulkan/worker stand-ins."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'


def block(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class OutputPolicy(unittest.TestCase):
    def c(self, code, args=()):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'check.c'
            src.write_text(code)
            exe = Path(tmp) / 'check'
            r = subprocess.run(['cc', '-std=gnu11', '-D_GNU_SOURCE', '-O1', '-Wall', '-Wextra', '-Werror',
                                '-fsanitize=undefined', '-I', str(VKA), str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe), *args], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_history_and_output_classes(self):
        src = (ROOT / 'dm/host/tests/t_android_psoproducer.c').read_text()
        self.c(src.replace('../../gfx/vk_android/vka_psoproducer.h', 'vka_psoproducer.h'))

    def test_production_decision_and_pending_only_wait(self):
        src = (VKA / 'vka_draw.c').read_text()
        decision = block(src, 'static int producer_why(')
        mode = block(src, 'static int producer_on(')
        lookup = block(src[src.index('    int output_why ='):], 'if (!p && !mesh) {')
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "vka_psoproducer.h"
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
typedef struct { uint64_t serial; } vka_img;
typedef struct { struct { unsigned char mask; } att[8]; } vka_gkey;
typedef struct { int rast_discard, depth, memory; } vka_dstate;
typedef int vka_shader;
typedef uintptr_t VkPipeline;
static struct { unsigned cf[8], full_w,full_h,layers; float rsf; vka_img *output_att[9]; uint32_t output_lv[9],output_l0[9],output_nl[9]; } R;
static vkpg_state *g_producer;
static int allocs, fail_alloc;
static void *tracked_calloc(size_t n,size_t s) { allocs++; return fail_alloc ? NULL : calloc(n,s); }
#define calloc tracked_calloc
static uint64_t frame;
static uint64_t vka_frame(void) { return frame; }
static int depth_writes(const vka_dstate *d) { return d->depth; }
static int draw_writes(vka_shader *const *sh, const vka_dstate *d) { (void)sh; return d->memory; }
static int waits, reason;
static VkPipeline vka_gfx_pipeline_now(vka_shader *const *sh, int why, long long count, uint32_t w, uint32_t h) {
    (void)sh; (void)count; (void)w; (void)h; waits++; reason=why; return 77;
}
''' + mode + '\n' + decision + r'''
static vka_dstate state;
static vka_gkey state_key;
static VkPipeline lookup(int pending, int failed, int mesh) {
    const vka_dstate *d=&state; vka_gkey k=state_key; vka_shader *sh[8]={0};
    struct { int count; } rec={3}, *dw=&rec, *di=&rec;
    int ind=0,mdi=0;
    int output_why = !mesh && !d->rast_discard && producer_on() ? producer_why(d, &k, 0) : 0;
    VkPipeline p = pending || failed ? 0 : 99; int warm=pending;
''' + lookup + r'''
    return p;
}
int main(int argc,char **argv) {
    assert(argc==2);
    fail_alloc=!strcmp(argv[1],"fail");
    if (*argv[1]) setenv("DM_VK_PSO_PROTECT_OUTPUTS",fail_alloc?"1":argv[1],1); else unsetenv("DM_VK_PSO_PROTECT_OUTPUTS");
    int on=*argv[1] ? !strcmp(argv[1],"1") || fail_alloc : DM_GAME_PSO_PROTECT_OUTPUTS;
    vka_img color={1},depth={2};
    R.cf[0]=44; R.cf[1]=50; R.output_att[0]=&color; R.output_att[1]=&color; R.output_att[8]=&depth;
    R.output_nl[0]=R.output_nl[1]=R.output_nl[8]=1; R.full_w=896; R.full_h=504; R.layers=1; R.rsf=1;
    state_key.att[0].mask=state_key.att[1].mask=15;
    assert(lookup(1,0,0)==(on?77u:0u));
    assert(waits==on && (!on || reason==VKPS_MRT) && allocs==on);
    int old=waits;
    assert(!lookup(0,1,0) && waits==old); // refused pipelines are not compilation-pending work
    assert(lookup(0,0,0)==99 && waits==old); // ready pipeline: no additional wait
    assert(!lookup(1,0,1) && waits==old); // mesh already uses its existing synchronous route
    state_key.att[1].mask=0;
    if(on) {
        state.depth=1; assert(lookup(1,0,0)==77 && reason==VKPS_DEPTH);
        state.depth=0; frame=5; assert(lookup(1,0,0)==77 && reason==VKPS_FRESH);
        frame=6; assert(lookup(1,0,0)==77 && reason==VKPS_FRESH); // a prior lookup is not a recorded draw
        producer_why(&state,&state_key,1);
        assert(lookup(1,0,0)==77 && reason==VKPS_FRESH); // rest of that frame protected too
        frame=7; old=waits;
        assert(lookup(1,0,0)==(fail_alloc?77u:0u));
        assert(waits==old+fail_alloc); // initialized single-color work can still be skipped
        R.output_lv[0]=1; assert(lookup(1,0,0)==77 && reason==VKPS_FRESH);
    }
    // Existing small-target and shader-memory guards retain precedence in every mode.
    R.full_w=R.full_h=32; assert(lookup(1,0,0)==77 && reason==VKPS_SMALL);
    R.full_w=R.full_h=512; state.memory=1;
    assert(lookup(1,0,0)==77 && reason==VKPS_WRITES);
    free(g_producer);
    return 0;
}
'''
        for default in (0, 1):
            for setting in ('', '0', '1', 'true', 'fail'):
                self.c(f'#define DM_GAME_PSO_PROTECT_OUTPUTS {default}\n' + code, [setting])
        # Commit history only after the actual draw recording path, not at lookup.
        self.assertIn('producer_why(d, &k, 1);', src)

    def test_profile_default_is_explicit_and_does_not_change_pack_inputs(self):
        import sys
        sys.path.insert(0, str(ROOT / 'dm/games'))
        import game
        ark = game.load('0100D4A00B284000')
        self.assertIn('#define DM_GAME_PSO_PROTECT_OUTPUTS 1', game.header(ark))
        self.assertEqual(ark.get('require_base_update'), 'v1114112')
        self.assertFalse(ark.values('recommend'))
        # The same real profile without its opt-in stays off; invalid rows fail closed.
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'game.tsv'
            text = (ark.dir / 'game.tsv').read_text()
            base = text.replace('pso_protect_outputs\ton\n', '')
            for row, enabled in (('', 0), ('pso_protect_outputs\toff\n', 0), ('pso_protect_outputs\ton\n', 1)):
                p.write_text(base + row)
                self.assertIn(f'#define DM_GAME_PSO_PROTECT_OUTPUTS {enabled}', game.header(game.Game(tmp)))
            for row in ('pso_protect_outputs\ttrue\n', 'pso_protect_outputs\ton\textra\n', 'pso_protect_outputs\ton\npso_protect_outputs\toff\n'):
                p.write_text(base + row)
                with self.assertRaises(SystemExit):
                    game.header(game.Game(tmp))

    def test_generic_host_encodes_every_profile_macro(self):
        import importlib.util
        path = ROOT / 'dm/peanuts/profile/gen_runtime_profile.py'
        spec = importlib.util.spec_from_file_location('output_runtime_profile', path)
        assert spec is not None and spec.loader is not None
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        enabled = []
        for g in gen.gamepy.all_games():
            data = gen.build_profile_bytes(g)
            self.assertEqual(len(data), gen.layout_size(), g.id)
            if gen.as_int(gen.parse_defines(gen.gamepy.header(g))['PSO_PROTECT_OUTPUTS']):
                enabled.append(g.id)
        self.assertEqual(enabled, ['0100416004C00000', '0100D4A00B284000'])

    def test_worker_completion_race_does_not_count_a_rescued_draw_as_skipped(self):
        src = block((VKA / 'vka_pso.c').read_text(), 'VkPipeline vka_gfx_pipeline_now(')
        prefix = src[:src.index('    pthread_mutex_lock(&g_mu);')]
        self.c(r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#define VKA_NSTAGE 8
#define VK_NULL_HANDLE 0
typedef int vka_shader;
typedef uintptr_t VkPipeline;
typedef struct { int busy; VkPipeline p; } gval;
static gval *last_g;
static int g_last_pending;
static _Atomic uint64_t g_as_skips;
''' + prefix + r'''
    (void)sh; (void)why; (void)count; (void)w; (void)h;
    return 123;
}
int main(void) {
    vka_shader *sh[8]={0}; gval g={0,77}; last_g=&g; g_last_pending=1; g_as_skips=1;
    assert(vka_gfx_pipeline_now(sh,4,0,0,0)==77 && !g_last_pending && !g_as_skips);
    assert(vka_gfx_pipeline_now(sh,4,0,0,0)==77 && !g_as_skips); // no double decrement
    g.p=0; assert(!vka_gfx_pipeline_now(sh,4,0,0,0) && !g_as_skips); // refused, never counted
    g.busy=1; g_last_pending=1; g_as_skips=1;
    assert(vka_gfx_pipeline_now(sh,4,0,0,0)==123 && !g_last_pending && !g_as_skips);
    return 0;
}
''')


if __name__ == '__main__':
    unittest.main()
