"""Real look-ahead, queue ordering and takeover accounting without a Vulkan device."""
import shutil
import unittest
from dm.tools.tests import test_vk_android_output_policy as policy

VKA = policy.VKA
block = policy.block


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class PipelineAhead(unittest.TestCase):
    c = policy.OutputPolicy.c

    def test_linear_window_stops_and_never_changes_live_state(self):
        src = block((VKA / 'vka_exec.c').read_text(), 'static const uint8_t *pso_ahead(')
        self.c(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
enum { OP_END, OP_JUMP, OP_CALL, OP_REPORT_COUNTER, OP_RESET_COUNTER, OP_FENCE_SYNC,
       OP_BEGIN, OP_BIND_PROGRAM, OP_DRAW, OP_DRAW_IDX, OP_BARRIER, OP_WRITE };
typedef struct { uint32_t op,size; } op_hdr;
#define VKA_NSTAGE 8
typedef int prog_t;
static struct { struct { const prog_t *bst[8]; } d; } S;
static int hints[300],count,binds;
static int memu_allowed(unsigned op) { return op<OP_BARRIER; }
static int vka_draw_pso_ahead_bind(const prog_t **bst,const void *a) {
    int p; memcpy(&p,a,4); binds++; if(p<0) return 0; bst[0]=(const prog_t*)(uintptr_t)p; return 1;
}
static void vka_draw_pso_ahead(const prog_t *const *bst) { hints[count++]=(int)(uintptr_t)bst[0]; }
''' + src + r'''
int main(void) {
    struct rec { op_hdr h; int p,pad; } r[260];
    for(int i=0;i<260;i++) r[i]=(struct rec){{OP_DRAW,sizeof(struct rec)},0,0};
    S.d.bst[0]=(const prog_t*)7;
    r[0].h.op=OP_BIND_PROGRAM; r[0].p=11; r[2].h.op=OP_BARRIER;
    assert(pso_ahead((void*)r)==(const uint8_t*)&r[3]);
    assert(count==1 && hints[0]==11 && binds==1 && S.d.bst[0]==(const prog_t*)7);
    for(int op=OP_END;op<=OP_FENCE_SYNC;op++) {
        count=binds=0; r[0].h.op=op;
        assert(pso_ahead((void*)r)==(const uint8_t*)&r[1]); assert(!count && !binds);
    }
    count=0; r[0].h.op=OP_BIND_PROGRAM; r[0].p=-1;
    assert(pso_ahead((void*)r)==(const uint8_t*)&r[1] && !count);
    r[0].h.size=0; assert(pso_ahead((void*)r)==(const uint8_t*)r);
    for(int i=0;i<260;i++) r[i].h=(op_hdr){OP_DRAW,sizeof(struct rec)};
    count=0; assert(pso_ahead((void*)r)==(const uint8_t*)&r[256]); assert(count==1);
    return 0;
}
''')

    def test_ready_keys_do_not_read_unfinalized_code(self):
        src = block((VKA / 'vka_shader.c').read_text(), 'int vka_prog_shaders_ready(')
        self.c(r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef struct { uint64_t serial; unsigned nstage,ready; } prog_t;
typedef struct { void *sh[8]; unsigned bad; } vka_progsh;
static unsigned reads,resolves;
static int g_mu;
typedef struct { vka_progsh ps; } prent;
static prent *pr_find(uint64_t sr) { (void)sr;return NULL; }
#define pthread_mutex_lock(p) ((void)(p))
#define pthread_mutex_unlock(p) ((void)(p))
static int prog_key_ready(const prog_t *p,unsigned i) { return p->ready>>i&1; }
static int prog_key(const prog_t *p,unsigned i,uint8_t *md) { assert(prog_key_ready(p,i)); reads++; md[0]=i+1; return 1; }
static int vka_shaders_by_keys(const uint8_t md[6][8],unsigned n,void **sh) {
    assert(n==2 && md[0][0]==1 && md[1][0]==2); resolves++; sh[0]=(void*)1; return 1;
}
''' + src + r'''
int main(void) {
    vka_progsh out; prog_t p={1,2,1};
    assert(!vka_prog_shaders_ready(&p,&out) && !reads && !resolves);
    p.ready=3; assert(vka_prog_shaders_ready(&p,&out) && reads==2 && resolves==1 && out.sh[0]);
    p.nstage=7; assert(!vka_prog_shaders_ready(&p,&out) && reads==2);
    return 0;
}
''')

    def test_queue_priority_bounds_and_retry_under_pressure(self):
        source = (VKA / 'vka_pso.c').read_text()
        src = block(source, 'static int pf_push(') + '\n' + block(source, 'void vka_pso_ahead(')
        self.c(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <pthread.h>
typedef struct { uint8_t md[6][8],n,samples; } prec;
typedef struct { prec p; uint64_t tex_u[5], tex_s[5]; } lrec;
typedef struct pf_job { struct pf_job *next; lrec r; int ahead; } pf_job;
static pf_job *g_pf_head,**g_pf_tail=&g_pf_head,*g_pf_hint;
static int g_pf_ahead,enabled=1,threads=1;
static pthread_mutex_t g_pf_mu=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_pf_cv=PTHREAD_COND_INITIALIZER;
static _Atomic int g_pf_set;
#define VKA_ENV(k,d) enabled
static int as_threads(void) { return threads; }
static uint64_t lrec_hash(const lrec *r) { uint64_t h; memcpy(&h,r->p.md,8); return h; }
static void *pf_main(void *p) { return p; }
static int create(pthread_t *th,const void *a,void *(*f)(void*),void *p) { (void)a;(void)f;(void)p;*th=0;return 0; }
static int detach(pthread_t th) { (void)th;return 0; }
#define pthread_create create
#define pthread_detach detach
''' + src + r'''
static void clear(void) { while(g_pf_head) { pf_job *j=g_pf_head;g_pf_head=j->next;free(j); } while(g_pf_hint) { pf_job *j=g_pf_hint;g_pf_hint=j->next;free(j); } g_pf_tail=&g_pf_head;g_pf_ahead=0; }
int main(void) {
    lrec a={0},b={0},c={0}; a.p.md[0][0]=1;b.p.md[0][0]=2;c.p.md[0][0]=3;
    assert(pf_push(&a,1) && pf_push(&b,2) && pf_push(&c,2));
    assert(g_pf_hint->r.p.md[0][0]==2 && g_pf_hint->next->r.p.md[0][0]==3);
    assert(!g_pf_hint->next->next && g_pf_head->r.p.md[0][0]==1 && atomic_load(&g_pf_set)==1);
    clear();
    for(int i=0;i<64;i++) assert(pf_push(&a,2));
    assert(!pf_push(&b,2) && g_pf_ahead==64);
    uint8_t md[6][8]={{0}}; md[0][0]=10;
    vka_pso_ahead(md,2); assert(g_pf_ahead==64); // failed hint must be retryable
    clear(); vka_pso_ahead(md,2); assert(g_pf_ahead==1);
    vka_pso_ahead(md,2); assert(g_pf_ahead==1); // duplicate
    enabled=0; md[0][0]=20; vka_pso_ahead(md,2); assert(g_pf_ahead==1);
    enabled=1; threads=0; vka_pso_ahead(md,2); assert(g_pf_ahead==1);
    threads=1; vka_pso_ahead(md,2); assert(g_pf_ahead==2);
    assert(pf_push(&a,0)); assert(*g_pf_tail==NULL); clear(); return 0;
}
''')

    def test_takeover_keeps_work_pending_and_reports_output_waits(self):
        source = (VKA / 'vka_pso.c').read_text()
        now = block(source, 'VkPipeline vka_gfx_pipeline_now(')
        takeover = block(now, 'if (j) { gfx_build')
        waits = block(source, 'void vka_pso_frame_waits(')
        self.c(r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdlib.h>
static _Atomic int g_as_depth=1;
static _Atomic uint64_t g_sp_ns=7,g_po_ns=19,g_as_skips=3,g_pfill_ns=5;
typedef struct { int len,sh,lay,k,t0; } job;
static void gfx_build(int g,int len,int sh,int *lay,int *k,int a,int b,int t0) {
    (void)g;(void)len;(void)sh;(void)lay;(void)k;(void)a;(void)b;(void)t0;
    assert(atomic_load(&g_as_depth)==1); // optimizer must still see pending foreground work
}
''' + waits + r'''
int main(void) {
    job *j=calloc(1,sizeof *j); int g=0;
''' + takeover + r'''
    assert(atomic_load(&g_as_depth)==0);
    uint64_t kept,skips,fill; vka_pso_frame_waits(&kept,&skips,&fill);
    assert(kept==26 && skips==3 && fill==5); return 0;
}
''')
