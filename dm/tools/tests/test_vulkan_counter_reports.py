"""Exercise Vulkan counter bookkeeping with synthetic completed query slots."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]


def function(source, signature):
    start = source.index(signature)
    pos = source.index("{", start)
    end = pos + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


class VulkanCounterReports(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "C compiler unavailable")
    def test_report_without_reset_and_timestamp_publication(self):
        source = (ROOT / "dm/gfx/vk_android/vka_exec.c").read_text()
        c = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <stdatomic.h>
#include <pthread.h>
#include <stddef.h>
typedef struct { int kind; uint32_t mode, v, type; uint64_t addr, q0, q1; } pop;
static pop queued[8]; static unsigned npost;
static void post(pop p) { assert(npost < 8); queued[npost++] = p; }
static int gpu_enabled=1, g_cb=1;
static int oq_on(void) { return gpu_enabled; }
static int g_oq_count, g_oq_fresh, g_oq_open;
static uint32_t g_oq_lost;
static uint64_t g_oq_head, g_oq_seg0, g_oq_acc;
static uint64_t g_oqs_reset, g_oqs_rep, g_oqs_const;
static _Atomic uint64_t g_oq_ready, g_oqs_zero, g_oqs_unav;
static pthread_mutex_t g_oq_mu=PTHREAD_MUTEX_INITIALIZER;
static void oq_close(void) { g_oq_open=0; }
static void vka_draw_run_break(void) {}
static int vka_rp_depth(void *a,void *b) { (void)a;(void)b;return 0; }
static void vka_rp_end(void) {}
#define VLOG(...) ((void)0)
#define VKA_ENV(a,b) 0
#define VK_QUERY_RESULT_64_BIT 1
#define VK_QUERY_RESULT_WITH_AVAILABILITY_BIT 2
typedef int VkResult;
enum { OQ_N=8, OQ_RB=4 };
static uint64_t samples[OQ_N], available[OQ_N];
static VkResult query_status;
static struct { int dev; } V;
static VkResult get(int dev,int pool,uint32_t first,uint32_t count,size_t size,void *out,size_t stride,int flags) {
    (void)dev;(void)pool;(void)flags;
    assert(size==count*16 && stride==16 && first+count<=OQ_N);
    uint64_t *v=out;
    for(uint32_t i=0;i<count;i++){v[2*i]=samples[first+i];v[2*i+1]=available[first+i];}
    return query_status;
}
static void reset(int dev,int pool,uint32_t first,uint32_t count) {
    (void)dev;(void)pool;
    assert(first+count<=OQ_N);
    for(uint32_t i=0;i<count;i++) samples[first+i]=0;
}
static struct {
    int pool;
    VkResult (*get)(int,int,uint32_t,uint32_t,size_t,void*,size_t,int);
    void (*hreset)(int,int,uint32_t,uint32_t);
} OQ={0,get,reset};
'''
        c += "\n".join(function(source, name) for name in (
            "static void oq_reset(void)", "static int oq_report(uint64_t",
            "static void counter_publish(uint64_t", "static void oq_done(const pop"))
        c += r'''
int main(void) {
    for(unsigned i=0;i<OQ_N;i++) available[i]=1;
    uint64_t record[2]={99,0};
    uint64_t address=(uint64_t)(uintptr_t)record;
    // The first report defines a baseline even without ResetCounter.
    gpu_enabled=0;
    assert(!oq_report(address,1) && !g_oq_count && !npost);
    gpu_enabled=1; g_cb=0;
    assert(!oq_report(address,1) && !g_oq_count && !npost);
    g_cb=1;
    assert(oq_report(address,1) && g_oq_count);
    assert(npost==1 && queued[0].mode==1 && queued[0].q0==queued[0].q1);
    oq_done(&queued[0],100);
    assert(record[0]==0 && record[1]==100);
    // Two reports with no resets return cumulative rather than constant counts.
    samples[0]=12;g_oq_head=1;
    assert(oq_report(address,1));
    assert(queued[1].mode==0 && queued[1].q0==0 && queued[1].q1==1);
    oq_done(&queued[1],101);
    assert(record[0]==12 && record[1]==101);
    assert(atomic_load(&g_oq_ready)==OQ_N+1);
    samples[1]=7;g_oq_head=2;
    assert(oq_report(address,1));
    oq_done(&queued[2],102);
    assert(record[0]==19 && record[1]==102);
    // A reset discards unreported slots and starts a new count.
    samples[2]=100;g_oq_head=3;oq_reset();
    assert(queued[3].kind==6);
    oq_done(&queued[3],103);
    samples[3]=4;g_oq_head=4;
    assert(oq_report(address,1) && queued[4].mode==1);
    oq_done(&queued[4],104);
    assert(record[0]==4 && record[1]==104);
    // A segment can wrap around the pool and must return every slot once.
    // Six query slots after slot 3 span [4,8) and [0,2), across submissions.
    for(unsigned i=0;i<OQ_N;i++) samples[i]=2;
    g_oq_head=10; g_oq_lost=3;
    assert(oq_report(address,1) && queued[5].q0==4 && queued[5].q1==10);
    oq_done(&queued[5],105);
    assert(record[0]==19 && record[1]==105);
    assert(atomic_load(&g_oq_ready)==OQ_N+10);
    // Unavailable results and driver errors stay conservatively visible.
    samples[2]=999; available[2]=0; g_oq_head=11;
    assert(oq_report(address,1)); oq_done(&queued[6],106);
    assert(record[0]==20 && atomic_load(&g_oqs_unav)==1);
    query_status=-1; g_oq_head=12;
    assert(oq_report(address,1)); oq_done(&queued[7],107);
    assert(record[0]==21 && atomic_load(&g_oqs_unav)==2);
    assert(atomic_load(&g_oq_ready)==OQ_N+12);
    // Check field layout, aligned release publication and unaligned fallback.
    uint64_t raw[3]={0};
    unsigned char *bytes=(unsigned char*)raw;
    counter_publish((uint64_t)(uintptr_t)(bytes+1),42,123);
    uint64_t a,b;memcpy(&a,bytes+1,8);memcpy(&b,bytes+9,8);
    assert(a==42 && b==123 && bytes[0]==0 && bytes[17]==0);
    counter_publish(address,84,124);
    assert(__atomic_load_n(&record[1],__ATOMIC_ACQUIRE)==124 && record[0]==84);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "counter.c"
            exe = pathlib.Path(tmp) / "counter"
            p.write_text(c)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pthread", str(p), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
