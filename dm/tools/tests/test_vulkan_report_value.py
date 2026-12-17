"""Execute NVN ReportValue encoding, Vulkan completion and conditional readers.

Synthetic query results exercise the production functions without a GPU.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from dm.tools.tests.test_vulkan_counter_reports import function

ROOT = Path(__file__).resolve().parents[3]
EXEC = ROOT / 'dm/gfx/vk_android/vka_exec.c'


@unittest.skipUnless(shutil.which('cc'), 'C compiler unavailable')
class ReportValue(unittest.TestCase):
    def run_c(self, code, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'check.c'; binary = Path(tmp) / 'check'
            source.write_text(code)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all',
                            '-I' + str(ROOT / 'dm/gfx/nvn'),
                            '-I' + str(ROOT / 'dm/gfx/nvn/include'),
                            '-I' + str(ROOT / 'dm/third_party/vulkan-headers/include'),
                            str(source), *map(str, extra), '-lm', '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_nvn_record_and_capture_cover_sixteen_bytes(self):
        source = (ROOT / 'dm/gfx/nvn/hle_nvn.c').read_text()
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "nvn_obj.h"
#include "nvn_capture.h"
static struct { op_hdr h; p_report_value rv; } record;
static uint64_t bound; static size_t bound_size;
#define SHK_REPORT 1
static void shp_bind(int kind, uint64_t addr, size_t size) { assert(kind==1); bound=addr; bound_size=size; }
#define NVN(name, ret, ...) ret name(__VA_ARGS__)
#define REC(c, op, type) ((void)(c), record.h=(op_hdr){op, 8+sizeof(type)}, &record.rv)
'''
        code += function(source, 'NVN(nvnCommandBufferReportValue,')
        code += r'''
static int nfields;
static int addr(void *ctx,uint64_t *p,uint64_t size,int write) {
    (void)ctx;assert(*p==0x1000 && size==16 && write==1);nfields++;*p=0x2000;return 1;
}
int main(void) {
    nvnCommandBufferReportValue(NULL,0xffffffff,0x1000);
    assert(bound==0x1000 && bound_size==16);
    assert(record.h.op==OP_REPORT_VALUE && record.h.size==24);
    assert(record.rv.addr==bound && record.rv.value==0xffffffff && !record.rv.pad);
    cap_ops ops={.addr=addr};
    assert(cap_rec_fields(OP_REPORT_VALUE,(uint8_t*)&record.rv,sizeof(record.rv),&ops,NULL));
    assert(nfields==1 && record.rv.addr==0x2000 && record.rv.value==0xffffffff);
    assert(!cap_rec_fields(OP_REPORT_VALUE,(uint8_t*)&record.rv,4,&ops,NULL));
    return 0;
}
'''
        self.run_c(code, [ROOT / 'dm/gfx/nvn/nvn_capture.c'])

    def test_gpu_query_completion_and_conditional_payload(self):
        source = EXEC.read_text()
        code = r'''
#define VK_NO_PROTOTYPES 1
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <stdio.h>
#include "nvn_obj.h"
#include "nvn_timestamp.h"
#define VLOG(...) ((void)printf(__VA_ARGS__))
#define vka_qtrace(...) ((void)0)
#define VRED(...) ((void)0)
#define VRED_ONCE(...) ((void)0)
#define VKA_ENV(a,b) 0
static uint64_t g_frame,g_stat_draws,g_sub_draws0;
static int g_nx;
static double ms_now(void) { return 0; }
static int render_cond=1;
#define DM_GAME_RENDER_COND render_cond
'''
        code += next(line for line in source.splitlines() if line.startswith('typedef struct') and '} pop;' in line) + '\n'
        code += next(line for line in source.splitlines() if line.startswith('enum { RCK_TS')) + '\n'
        code += next(line for line in source.splitlines() if line.startswith('typedef struct') and '} rc_ent;' in line) + '\n'
        code += r'''
enum { SEGQ=128, RCM_MAX=1u<<20 };
static rc_ent *g_rcm;static uint32_t g_rcm_cap,g_rcm_n;static uint64_t g_n_sub=1;
static int completed;
static int rc_sub_done(uint64_t sub) { (void)sub;return completed; }
static int vka_addr(uint64_t a,size_t n,void *b,void *c,VkDeviceAddress *d) { (void)n;(void)b;(void)c;if(d)*d=a;return a!=0; }
enum { VKA_RCS_UNKNOWN, VKA_RCS_KNOWN, VKA_RCS_MEM };
typedef struct { int kind;uint64_t v; } vka_rcs;
static pop queued[16];static int npost;
static void post(pop p) { assert(npost<16);queued[npost++]=p; }
static VkCommandBuffer g_cb=(VkCommandBuffer)1;
static int g_sqp=1,g_sq_n,g_sq_base,g_slot_nq[8];
static _Atomic uint32_t g_slot_use[8]={1};
static _Atomic int g_synclog;
static _Atomic uint64_t g_rc_done,g_fstart_f[64],g_fstart[64];
static double g_sq_ns=1;
static PFN_vkGetQueryPoolResults g_sq_get;
static uint64_t query_time[128],gpu_now=1000;
static VkPipelineStageFlagBits stages[128];
static void write_query(VkCommandBuffer cb,VkPipelineStageFlagBits st,int pool,uint32_t q) {
    assert(cb==g_cb && pool==1);query_time[q]=gpu_now;stages[q]=st;
}
static struct { void (*write)(VkCommandBuffer,VkPipelineStageFlagBits,int,uint32_t); } qf={write_query};
static int vka_enc_call(void (*fn)(const void*),const void *a,size_t n) { (void)n;fn(a);return 1; }
static void vka_rp_note_ts(void) {}
static int oq_report(uint64_t a,uint32_t t) { (void)a;(void)t;return 0; }
static uint64_t sh_get(uint32_t q,uint32_t use,PFN_vkGetQueryPoolResults get) { (void)get;assert(use==1);return query_time[q]; }
static uint64_t guest_ns(void) { return 1000000000; }
static uint64_t now_ns(void) { return guest_ns(); }
static void vka_floor_done(uint32_t v) { (void)v; }
static void vka_floor_span(uint64_t f,uint64_t n) { (void)f;(void)n; }
static void oq_done(const pop *p,uint64_t ticks) { (void)p;(void)ticks;abort(); }
'''
        for name in ('static rc_ent *rcm_find(', 'static void rc_note(',
                     'static void counter_publish(', 'static void post_run(',
                     'static int rc_known(', 'static vka_rcs rc_side(',
                     'static void seg_write(', 'static void report_counter('):
            code += function(source, name) + '\n'
        code += r'''
static void finish(void) {
    pop *p=malloc((size_t)npost*sizeof(*p));memcpy(p,queued,(size_t)npost*sizeof(*p));
    post_run(p,npost);npost=0;
}
int main(void) {
    uint64_t data[4]={99,99,99,99},a=(uint64_t)(uintptr_t)data;
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,1,0xffffffff);
    assert(data[0]==99 && data[1]==99); // no CPU-visible publication before completion
    assert(npost==1 && stages[0]==VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);
    uint64_t value,bda;
    assert(rc_known(a,&value) && value==0xffffffff); // payload, never timestamp-counter zero
    vka_rcs side=rc_side(a,&bda);assert(side.kind==VKA_RCS_KNOWN && side.v==value);
    gpu_now+=160000000; // actual queries before/after 160 ms of modeled GPU work
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a+16,1,7);
    finish();completed=1;
    assert(data[0]==0xffffffff && data[2]==7); // upper value word zero-extended
    uint64_t elapsed=nvn_timestamp_to_ns(data[3])-nvn_timestamp_to_ns(data[1]);
    assert(elapsed>=159999998 && elapsed<=160000002);
    assert(rc_known(a+16,&value) && value==7);
    // Empty bracket: identical real query times, with distinct explicit payloads.
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,1,0);
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a+16,1,1);
    finish();assert(data[0]==0 && data[2]==1 && data[1]==data[3]);
    // Existing counter timestamp modes retain their render-condition behavior.
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP_TOP,a,0,0);
    assert(stages[g_sq_n-1]==VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT);
    finish();assert(data[0]==0 && data[1]);
    render_cond=0;report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,0,0);
    finish();assert(data[0]==data[1]);
    // Query-pool exhaustion / missing queries retain payload and 16-byte publication.
    render_cond=1;g_sq_n=SEGQ;report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,1,0x80000000);
    finish();assert(data[0]==0x80000000 && data[1]);
    g_sq_n=0;report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,1,42);query_time[0]=0;
    finish();assert(data[0]==42 && data[1]);
    g_sqp=0;report_counter(NVN_COUNTER_TYPE_TIMESTAMP,a,1,43);
    finish();assert(data[0]==43 && data[1]);
    // Unaligned report destinations preserve surrounding bytes.
    unsigned char raw[24];memset(raw,0xaa,sizeof(raw));
    report_counter(NVN_COUNTER_TYPE_TIMESTAMP,(uint64_t)(uintptr_t)(raw+1),1,44);finish();
    memcpy(&value,raw+1,8);assert(value==44 && raw[0]==0xaa && raw[17]==0xaa);
    // SignalEvent remains a four-byte write and does not acquire a counter timestamp.
    data[0]=0x12345678ffffffff;data[1]=55;
    post((pop){.kind=1,.mode=NVN_EVENT_SIGNAL_MODE_WRITE,.v=3,.addr=a});finish();
    assert(data[0]==0x1234567800000003 && data[1]==55);
    free(g_rcm);return 0;
}
'''
        self.run_c(code)


if __name__ == '__main__': unittest.main()
