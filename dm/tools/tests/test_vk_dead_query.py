"""Unread-counter proof and actual draw-side effect guard, with synthetic commands."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from dm.tools.tests.test_vulkan_counter_reports import function

ROOT = Path(__file__).resolve().parents[3]
VKA = ROOT / 'dm/gfx/vk_android'


@unittest.skipUnless(shutil.which('cc'), 'C compiler unavailable')
class DeadQuery(unittest.TestCase):
    def run_c(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'test.c'; exe = Path(tmp) / 'test'
            p.write_text(code)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-I'+str(VKA), '-I'+str(ROOT/'dm/gfx/nvn'),
                            '-I'+str(ROOT/'dm/gfx/nvn/include'), str(p), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_bounded_command_proof(self):
        self.run_c(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "vka_oq_dead.h"
static unsigned char data[4096];static size_t used;
static void put(uint32_t op,uint64_t arg) {
    op_hdr h={op,16};memcpy(data+used,&h,8);memcpy(data+used+8,&arg,8);used+=16;
}
static void reset(void) { used=0;memset(data,0,sizeof(data)); }
static void end(void) { put(OP_RESET_COUNTER,NVN_COUNTER_TYPE_SAMPLES_PASSED);put(OP_END,0); }
int main(void) {
    reset();put(OP_BIND_UBO,0);put(OP_DRAW,0);put(OP_REPORT_VALUE,0);end();
    assert(vka_oq_overwritten(data,used));
    // ReportCounter is a real consumption, independently of its subtype.
    for(int t=0;t<=16;t++){reset();put(OP_REPORT_COUNTER,t);end();assert(!vka_oq_overwritten(data,used));}
    // Calls, branches, wait/signal boundaries and writes are never crossed.
    uint32_t stop[]={OP_END,OP_JUMP,OP_CALL,OP_WAIT_EVENT,OP_WAIT_SYNC,OP_SIGNAL_EVENT,
      OP_FENCE_SYNC,OP_DISPATCH,OP_COPY_B2B,OP_UPDATE_UB,OP_COPY_B2T,OP_RENDER_COND,OP_COUNT_};
    for(unsigned i=0;i<sizeof(stop)/sizeof(stop[0]);i++){
        reset();put(stop[i],0);end();assert(!vka_oq_overwritten(data,used));
    }
    reset();put(OP_RESET_COUNTER,NVN_COUNTER_TYPE_TIMESTAMP);end();assert(!vka_oq_overwritten(data,used));
    reset();end();assert(vka_oq_overwritten(data,16));
    for(size_t n=0;n<16;n++)assert(!vka_oq_overwritten(data,n));
    for(uint32_t n=0;n<24;n++)if(n!=16){
        reset();put(OP_RESET_COUNTER,1);((op_hdr*)data)->size=n;
        assert(!vka_oq_overwritten(data,16));
    }
    reset();for(int i=0;i<127;i++)put(OP_SCISSOR,0);end();assert(vka_oq_overwritten(data,used));
    reset();for(int i=0;i<128;i++)put(OP_SCISSOR,0);end();assert(!vka_oq_overwritten(data,used));
    // No reset: unknown, even if this process has never issued a samples report.
    reset();put(OP_DRAW,0);put(OP_END,0);assert(!vka_oq_overwritten(data,used));
    return 0;
}
''')

    def test_actual_draw_predicate_preserves_observable_work(self):
        source = (VKA / 'vka_draw.c').read_text()
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "nvn_obj.h"
#define VKA_NSTAGE 8
#define DMSH_VK_BF_RW 1
#define DMSH_VK_BF_ATOMIC 2
#define VKA_R_GMEM_LOG 10
#define VKA_R_IMG 2
typedef struct { int gs_fx; } vka_shader;
typedef struct { uint32_t flags;int what; } vka_res;
typedef struct { int tf_on,rast_discard;ds_st ds;chmask_st chmask; } vka_dstate;
static struct { int n[8];vka_res *r[8]; } g_wk;
static struct { int on,has_rt;p_set_rt rt; } R;
static int epoch;
static int vka_oq_dead_epoch(void) { return epoch; }
'''
        code += function(source, 'static int draw_writes(') + '\n'
        code += function(source, 'static int dead_query_draw(') + '\n'
        code += r'''
int main(void) {
    tex_t depth={0},color={0};p_set_rt rt={.n=1,.depth=&depth};
    vka_shader vs={0},ps={0},gs={0},tess={0};vka_shader *sh[8]={&vs,&ps};
    vka_dstate d={0};R.on=R.has_rt=epoch=1;R.rt=rt;d.ds.dt=1;
    assert(dead_query_draw(&d,sh,&rt,1,0,0));
    epoch=0;assert(!dead_query_draw(&d,sh,&rt,1,0,0));epoch=1;
    assert(!dead_query_draw(&d,sh,&rt,1,4,0));assert(!dead_query_draw(&d,sh,&rt,1,0,1));
    d.tf_on=1;assert(!dead_query_draw(&d,sh,&rt,1,0,0));d.tf_on=0;
    for(int st=3;st<=4;st++){sh[st]=&tess;assert(!dead_query_draw(&d,sh,&rt,1,0,0));sh[st]=0;}
    d.ds.dw=1;assert(!dead_query_draw(&d,sh,&rt,1,0,0));d.ds.dw=0;
    d.ds.st=1;assert(!dead_query_draw(&d,sh,&rt,1,0,0));d.ds.st=0;
    assert(!dead_query_draw(&d,sh,&rt,0,0,0));
    R.on=0;assert(!dead_query_draw(&d,sh,&rt,1,0,0));R.on=1;
    R.rt.n=0;assert(!dead_query_draw(&d,sh,&rt,1,0,0));R.rt=rt;
    rt.n=8;
    for(int i=0;i<8;i++){
        rt.color[i]=&color;R.rt=rt;d.chmask.mask=1u<<(4*i);
        assert(!dead_query_draw(&d,sh,&rt,1,0,0));
        d.chmask.mask=0;assert(dead_query_draw(&d,sh,&rt,1,0,0));rt.color[i]=0;
    }
    rt.n=1;R.rt=rt;
    vka_res res={0};g_wk.n[0]=1;g_wk.r[0]=&res;
    res.flags=DMSH_VK_BF_RW;assert(!dead_query_draw(&d,sh,&rt,1,0,0));
    res.flags=DMSH_VK_BF_ATOMIC;assert(!dead_query_draw(&d,sh,&rt,1,0,0));
    res.flags=0;res.what=VKA_R_GMEM_LOG;assert(!dead_query_draw(&d,sh,&rt,1,0,0));
    res.what=VKA_R_IMG;assert(dead_query_draw(&d,sh,&rt,1,0,0)); // readonly image
    g_wk.n[0]=-1;assert(!dead_query_draw(&d,sh,&rt,1,0,0));g_wk.n[0]=0;
    sh[2]=&gs;gs.gs_fx=1;assert(!dead_query_draw(&d,sh,&rt,1,0,0));
    gs.gs_fx=0;assert(dead_query_draw(&d,sh,&rt,1,0,0));
    return 0;
}
'''
        self.run_c(code)


if __name__ == '__main__': unittest.main()
