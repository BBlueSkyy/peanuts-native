"""Run the production movie diagnostic gate and record inspector without a Vulkan device."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'


def function(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


PRELUDE = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include <pthread.h>
static char output[262144]; static unsigned pos;
static _Atomic unsigned logs;
static void capture(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void capture(const char *fmt, ...) {
    atomic_fetch_add(&logs, 1);
    va_list ap; va_start(ap, fmt);
    if (pos < sizeof output - 1024) pos += (unsigned)vsnprintf(output + pos, sizeof output - pos, fmt, ap);
    va_end(ap);
}
'''


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class MovieTrace(unittest.TestCase):
    def run_c(self, code, *args):
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'trace.c'
            exe = c.with_suffix('')
            c.write_text(code)
            result = subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                                     '-pthread', '-I', str(ROOT / 'dm/gfx/nvn'), '-I', str(ROOT / 'dm/gfx/nvn/include'),
                                     str(c), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for arg in args or ('',):
                result = subprocess.run([str(exe), arg], capture_output=True, text=True,
                                        env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0:halt_on_error=1', 'UBSAN_OPTIONS': 'halt_on_error=1'})
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_production_gate_disabled_idle_windows_and_line_cap(self):
        source = (VKA / 'vka_exec.c').read_text()
        gate = source.split('// Movie replay trace:', 1)[1].split('// End movie replay trace gate.', 1)[0]
        code = PRELUDE + r'''
#define VLOG(...) capture(__VA_ARGS__)
static int playing, clock_reads;
static uint64_t clock_ns = 1000000000;
static uint64_t now_ns(void) { clock_reads++; return clock_ns; }
int dm_movie_playing(void) { return playing; }
// Movie replay trace:'''+gate+r'''
int main(int argc, char **argv) {
    assert(argc == 2);
    unsetenv("DM_MOVIE_TRACE");
    if (*argv[1]) setenv("DM_MOVIE_TRACE", argv[1], 1);
    vka_movie_log("idle"); assert(!logs && !clock_reads);
    playing = 1;
    if (!*argv[1]) { vka_movie_log("disabled"); assert(!logs && !clock_reads); return 0; }
    vka_movie_log("first"); assert(logs == 1 && strstr(output, "first"));
    clock_ns += 50000000;
    vka_movie_log("outside window"); assert(logs == 1);
    clock_ns += 450000000;
    vka_movie_log("next window"); assert(logs == 2);
    for (unsigned i = 0; i < 10000; i++) vka_movie_log("bounded");
    assert(logs == 2049 && strstr(output, "trace limit reached"));
    assert(!vka_movie_trace_on());
    return 0;
}
'''
        self.run_c(code, '', '1', '0')  # existing DM_MOVIE_TRACE contract is presence-based

    def test_production_record_shapes_null_short_and_uncached_program(self):
        code = PRELUDE + r'''
#include "nvn_obj.h"
static int keys_ready, key_reads;
int prog_key_ready(const prog_t *p, unsigned i) { (void)p; (void)i; return keys_ready; }
int prog_key(const prog_t *p, unsigned i, uint8_t key[8]) { (void)p; (void)i; key_reads++; memset(key, 0xab, 8); return 1; }
static int vka_movie_trace_on(void) { return 1; }
#define vka_movie_log capture
static uint64_t g_frame=81, g_n_sub=7;
static uintptr_t g_cb=1;
static struct {
    uint64_t serial; p_set_rt rt; int has_rt; p_scissor sc; int has_sc; int64_t copy_stride, copy_img_stride;
    int rc_skip; struct { int on; } rcg;
    struct { const prog_t *bst[8], *cprog; int rast_discard; poly_st poly; ds_st ds; float vp[16][4]; } d;
} S;
''' + (VKA / 'vka_movie_trace.inc').read_text() + r'''
int main(int argc, char **argv) {
    (void)argc; (void)argv;
    tex_t t={0}; t.serial=44; t.d.width=1920; t.d.height=1080; t.d.depth=1; t.d.format=1;
    p_copy_b2t copy={0}; copy.tex=&t; copy.src=0x100000; copy.r.width=1920; copy.r.height=1080;
    S.copy_stride=1920; S.serial=9;
    p_copy_b2t before=copy;
    movie_record(OP_COPY_B2T, &copy, 8+sizeof copy, 2);
    assert(strstr(output, "B2T destination: serial 44") && strstr(output, "buffer 0x100000") && strstr(output, "row-stride 1920"));
    assert(!memcmp(&before, &copy, sizeof copy));
    movie_record(OP_COPY_B2T, (void *)1, 8, 0); assert(strstr(output, "short diagnostic record"));
    movie_tex("missing", NULL, NULL); assert(strstr(output, "missing: no texture"));
    prog_t p={0}; p.serial=33; p.nstage=1;
    movie_program(&p, 1); assert(!key_reads && strstr(output, "key not cached"));
    keys_ready=1; movie_program(&p, 1); assert(key_reads==1 && strstr(output, "abababababababab"));
    p_set_rt rt={0}; rt.n=1; rt.color[0]=&t;
    movie_record(OP_SET_RT, &rt, 8+sizeof rt, 0); assert(strstr(output, "set colour 0: serial 44"));
    S.rt=rt; S.has_rt=1; S.d.bst[1]=&p;
    movie_record(OP_DRAW, NULL, 8, 0); assert(strstr(output, "raster-discard 0"));
    p_render_cond cond={.mode=3,.addr=0x200000};
    movie_record(OP_RENDER_COND, &cond, 8+sizeof cond, 0); assert(strstr(output, "condition mode 3"));
    return 0;
}
'''
        self.run_c(code)

    def test_production_uniform_probe_off_and_bounded_read_only(self):
        source = (VKA / 'vka_draw.c').read_text()
        code = PRELUDE + r'''
typedef struct { uint64_t addr, size; } vka_range;
typedef struct { struct { vka_range ubo[8][16]; } b; } vka_dstate;
static int enabled, reads;
static int vka_movie_trace_on(void) { return enabled; }
#define vka_movie_log capture
static int vka_cpu_read(uint64_t addr, void *bytes, size_t n) {
    assert(addr && n <= 64); memset(bytes, addr == 1 ? 0 : 3, n); reads++; return 1;
}
''' + function(source, 'static void movie_uniforms(') + r'''
int main(int argc, char **argv) {
    (void)argc; (void)argv;
    movie_uniforms(NULL); assert(!reads && !logs);
    vka_dstate d={0}; d.b.ubo[0][0]=(vka_range){1,4096}; d.b.ubo[1][15]=(vka_range){2,16};
    vka_dstate before=d;
    enabled=1; movie_uniforms(&d); assert(reads==2);
    assert(strstr(output,"nonzero 0/64") && strstr(output,"nonzero 16/16"));
    assert(!memcmp(&before,&d,sizeof d));
    return 0;
}
'''
        self.run_c(code)

    def test_skip_macro_preserves_argument_evaluation_when_trace_is_off(self):
        source = (VKA / 'vka_draw.c').read_text()
        macro = next(line for line in source.splitlines() if line.startswith('#define SKIP('))
        code = PRELUDE + r'''
static int enabled, evaluated, g_skipped;
static int vka_movie_trace_on(void) { return enabled; }
#define vka_movie_log capture
#define VRED capture
''' + macro + r'''
static int value(void) { evaluated++; return 99; }
static void skip(void) { SKIP("reason %d", value()); }
int main(int argc, char **argv) {
    (void)argc; (void)argv;
    for (int i=0;i<8;i++) skip();
    assert(g_skipped==8 && evaluated==4 && logs==4);
    enabled=1; skip(); assert(g_skipped==9 && evaluated==5 && logs==5);
    return 0;
}
'''
        self.run_c(code)


if __name__ == '__main__':
    unittest.main()
