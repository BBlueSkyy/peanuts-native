"""Run production storage-promotion and BC alias recording paths with mocked GPU operations."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SOURCE = REPO / 'dm/gfx/vk_android/vka_tex.c'


class DisplayStorage(unittest.TestCase):
    def test_usage_and_promotion(self):
        cc = shutil.which('cc')
        if not cc: self.skipTest('needs a C compiler')
        src = SOURCE.read_text()
        usage = src[src.index('    VkFormatFeatureFlags ff = feats(f->vk);'):src.index('    // Views in another format:', src.index('    VkFormatFeatureFlags ff = feats(f->vk);'))]
        upgrade = src[src.index('static int img_storage_upgrade('):src.index('// A shader-image binding\'s view format need,')]
        # Production selection for extended usage, not a duplicate condition.
        ext = src[src.index('    if (!(u & VK_IMAGE_USAGE_STORAGE_BIT) && storage_intent'):src.index('    if (!res && !is3d', src.index('    if (!(u & VK_IMAGE_USAGE_STORAGE_BIT) && storage_intent'))]
        header = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "vka_fmtlist.h"
typedef uint32_t VkFormatFeatureFlags, VkImageUsageFlags, VkFormat, VkCommandBuffer, VkImage;
typedef uint32_t vka_imem;
#define VK_FORMAT_UNDEFINED 0
#define VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT 2
#define VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT 1
#define VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT 128
#define VK_FORMAT_FEATURE_DEPTH_STENCIL_ATTACHMENT_BIT 512
#define VK_IMAGE_USAGE_TRANSFER_SRC_BIT 1
#define VK_IMAGE_USAGE_TRANSFER_DST_BIT 2
#define VK_IMAGE_USAGE_SAMPLED_BIT 4
#define VK_IMAGE_USAGE_STORAGE_BIT 8
#define VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT 16
#define VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT 32
#define VK_IMAGE_CREATE_EXTENDED_USAGE_BIT 256
#define VK_IMAGE_ASPECT_COLOR_BIT 1
#define VK_IMAGE_LAYOUT_UNDEFINED 0
#define VK_IMAGE_LAYOUT_GENERAL 1
#define VK_PIPELINE_STAGE_ALL_COMMANDS_BIT 1
#define VK_PIPELINE_STAGE_TRANSFER_BIT 2
#define VK_ACCESS_MEMORY_WRITE_BIT 1
#define VK_ACCESS_TRANSFER_READ_BIT 2
#define VK_ACCESS_TRANSFER_WRITE_BIT 4
#define NVN_TEXTURE_FLAGS_IMAGE 4
#define NVN_TEXTURE_FLAGS_DISPLAY 1
#define RS_WHY_STORAGE 1
#define VRED_ONCE(...) ((void)0)
#define VRED(...) ((void)0)
#define VLOG(...) ((void)0)
typedef struct { uint32_t flags, format; } desc;
typedef struct { uint32_t vk, kind; } fmt;
typedef struct { uint32_t aspect, mip, first, count; } VkImageSubresourceLayers;
typedef struct { int x,y,z; } offset;
typedef struct { unsigned x,y,z; } extent;
typedef struct { VkImageSubresourceLayers src; offset so; VkImageSubresourceLayers dst; offset to; extent size; } VkImageCopy;
typedef struct { uint64_t serial; void *mem; desc d; unsigned L; } tex_t;
typedef struct image { uint64_t serial,bytes; void *mem,*views; desc d; unsigned L,aspect,rsc,holds,rb_holds,no_storage,rs,nkids,levels,layers,w,h,depth,base,usage,cflags,nvf,vf[6],img,m; vkfl fl; struct image *par,*zold; } vka_img;
static unsigned format_features[5], g_img_bytes, made, copied, barrier, retired, redirty, transition;
static _Atomic int g_tgen;
static struct { int skip; } vka_rs_st;
static int VKA_ENV(const char *s,int d) { (void)s; return d; }
static unsigned feats(unsigned f) { return format_features[f]; }
static int compressed(const fmt *f) { return f->kind > 2; }
static unsigned selected;
static unsigned usage_of(unsigned flags,unsigned format,int learned) {
 desc ds={flags,format};const desc *d=&ds;fmt fs={format,0};const fmt *f=&fs;
'''
        middle = r'''
 int ubwc=1;unsigned fl=0;vka_img im0={0},*im=&im0;im->fl.nx=learned;im->fl.x[0]=2;
'''
        tail = r'''
 selected=fl;return u;
}
static int img_lists(vka_img *im,unsigned f) { (void)im; return f==1; }
static int storage_able(vka_img *im,unsigned f) { (void)f; return !im->no_storage && !!(feats(im->d.format)&2); }
static unsigned vka_rp_cb(void) { return 1; }
static int vka_rp_is_open(void) { return 0; }
static int rs_set_locked(vka_img *im,unsigned cb,int a,int b,int c) { (void)im;(void)cb;(void)a;(void)b;(void)c;return 0; }
static vka_img *img_create(tex_t *t,const fmt *f,unsigned base) { (void)f;(void)base;made++;vka_img *n=calloc(1,sizeof *n);n->img=2;n->bytes=64;n->usage=usage_of(t->d.flags,t->d.format,0);g_img_bytes+=64;return n; }
static void img_destroy(void *im) { free(im);retired++; }
static uint64_t vka_fence_last(void) { return 4; }
static void vka_after(uint64_t fence,void (*fn)(void *),void *im) { assert(fence==5);fn(im); }
static int redirty_ids(vka_img *im) { (void)im;return ++redirty; }
static void vka_img_barrier(unsigned cb,unsigned im,unsigned aspect,unsigned from,unsigned to) { (void)cb;(void)im;(void)aspect;(void)from;(void)to;transition++; }
static void vka_barrier_stages(unsigned cb,unsigned s,unsigned sa,unsigned d,unsigned da) { (void)cb;assert(s==1&&sa==1&&d==2&&da==6);barrier=1; }
static void copy(unsigned cb,unsigned src,unsigned sl,unsigned dst,unsigned dl,unsigned n,const VkImageCopy *c) {
 (void)cb;(void)sl;(void)dl;assert(barrier&&transition);assert(src==1&&dst==2&&n==2);assert(c[0].size.x==64&&c[1].size.x==32&&c[0].src.count==3);copied++;
}
static struct { void (*vkCmdCopyImage)(unsigned,unsigned,unsigned,unsigned,unsigned,unsigned,const VkImageCopy *); } vk={copy};
static void vka_barrier(unsigned cb) { (void)cb;assert(copied);barrier=2; }
'''
        main = r'''
int main(void) {
 format_features[1]=1|2|128;format_features[2]=1|2|128;format_features[3]=1|128;
 assert(usage_of(0,1,0)==0x17);assert(usage_of(NVN_TEXTURE_FLAGS_DISPLAY,1,0)==0x1f);assert(usage_of(NVN_TEXTURE_FLAGS_IMAGE,1,0)==0x1f);
 assert(usage_of(NVN_TEXTURE_FLAGS_DISPLAY,3,0)==0x17);assert(!selected);
 assert(usage_of(NVN_TEXTURE_FLAGS_DISPLAY,3,1)==0x1f);assert(selected==VK_IMAGE_CREATE_EXTENDED_USAGE_BIT);
 assert(vkfl_view_usage(0x1f,format_features[3])==0x17);assert(vkfl_view_usage(0x1f,format_features[2])==0x1f);
 vka_img im={.serial=1,.bytes=64,.d={NVN_TEXTURE_FLAGS_DISPLAY,1},.img=1,.holds=2,.usage=0x17,.levels=2,.layers=3,.w=64,.h=32,.depth=1};
 // The pre-fix window cannot be promoted while the present ring holds it.
 assert(!img_storage_upgrade(&im,1,0));assert(!made&&!copied);
 im.usage=usage_of(im.d.flags,im.d.format,0);
 // New windows have the required use from creation; no handle/content swap under the present's holds.
 assert(img_storage_upgrade(&im,1,0));assert(!made&&!copied&&im.img==1);
 // Non-display images still promote, with source visibility before the copy, and retain old handles until every hold ends.
 im.usage=0x17;im.holds=1;im.d.flags=0;g_img_bytes=64;
 assert(img_storage_upgrade(&im,1,0));assert(made==1&&copied==1&&barrier==2&&redirty==1&&g_tgen==1);assert(im.img==2&&im.usage==0x1f&&im.zold&&im.zold->img==1&&!retired);
 img_destroy(im.zold);return 0;
}
'''
        # The production function's fmt field is only needed for this fixture.
        header = header.replace('desc d; unsigned L,aspect', 'desc d; fmt f; unsigned L,aspect')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'test.c').write_text(header + usage + middle + ext + tail + upgrade + main)
            r = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(SOURCE.parent), str(path / 'test.c'), '-o', str(path / 'test')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(path / 'test')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


class BcCommit(unittest.TestCase):
    def test_bc_commit_order(self):
        src = (SOURCE.parent / 'vka_exec.c').read_text()
        body = src[src.index('static uint64_t sub_commit(uint64_t reserved, int has_sig, uint64_t signal) {'):]
        marks = ['vka_rp_end();', 'vka_ub_flush();', 'vka_disp_settle(g_cb);',
                 'vka_tex_bc_sync_commit(g_cb);', 'vka_tex_writeback(g_cb);',
                 'vka_enc_stop();', 'vk.vkEndCommandBuffer(g_cb)']
        positions = [body.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))

    def test_bc_commit_queue_and_copy(self):
        cc = shutil.which('cc')
        if not cc:
            self.skipTest('needs a C compiler')
        src = SOURCE.read_text()
        start = src.index('typedef struct { uint32_t lv, l0, nl, x, y, w, h; } bc_rect;')
        end = src.index('void vka_tex_bc_sync_queue_rect(', start)
        production = src[start:end]
        header = r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stddef.h>
#include <string.h>
typedef unsigned VkCommandBuffer;
#define VK_IMAGE_LAYOUT_GENERAL 1
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
typedef struct { unsigned bpb,bw,bh,vk; } fmt;
typedef struct image {
    fmt f; const uint8_t *mem; unsigned levels,layers,w,h,refs,inited,aspect,img,gpu_owned,dead;
    uint64_t serial; struct image *par;
} vka_img;
typedef struct { struct { uint64_t serial; const uint8_t *mem; } t; } treg_ent;
typedef struct { vka_img *im; } smap_ent;
typedef struct { unsigned aspect,mip,first,count; } subresource;
typedef struct { int32_t x,y,z; } offset;
typedef struct { uint32_t w,h,d; } extent;
typedef struct { subresource src; offset so; subresource dst; offset to; extent size; } VkImageCopy;
static uint8_t backing;
static vka_img s,d;
static treg_ent reg,empty;
static smap_ent mapped;
static int enabled,g_tmu,pool_locked,copies,barriers;
static unsigned payload,dest_payload;
static VkImageCopy last;
static int VKA_ENV(const char *key,int def) { assert(!strcmp(key,"DM_VK_BC_SYNC_COMMIT") && !def); return enabled; }
static void nvn_pool_use(int on) { assert(!g_tmu && pool_locked != on); pool_locked=on; }
static void pthread_mutex_lock(int *m) { assert(pool_locked && !*m); *m=1; }
static void pthread_mutex_unlock(int *m) { assert(pool_locked && *m); *m=0; }
static int compressed(const fmt *f) { return f->bw>1; }
static int img_pool_dead(vka_img *im) { return im->dead; }
static const treg_ent *treg_lookup(int id) { return id==9 ? &reg : &empty; }
static int treg_dead(int id,const treg_ent *e) { (void)id;(void)e;return 0; }
static smap_ent *map_get(uint64_t serial) { return serial==d.serial ? &mapped : NULL; }
static vka_img *live_first(const uint8_t *mem,int *k) { *k=0;return mem==s.mem ? &s : NULL; }
static vka_img *live_next(const vka_img *im,const uint8_t *mem,int *k) { (void)im;return ++*k==1 && d.mem==mem ? &d : NULL; }
static void unref_locked(vka_img *im) { assert(g_tmu && pool_locked && im->refs>0); im->refs--; }
static void vka_barrier(VkCommandBuffer cb) { assert(cb==1 && g_tmu && pool_locked); barriers++; }
static void copy(VkCommandBuffer cb,unsigned src,unsigned sl,unsigned dst,unsigned dl,unsigned n,const VkImageCopy *r) {
    assert(cb==1 && src==s.img && dst==d.img && sl==1 && dl==1 && n==1);
    assert(g_tmu && pool_locked && barriers==2*copies+1);
    last=*r;copies++;dest_payload=payload;
}
static struct { void (*vkCmdCopyImage)(VkCommandBuffer,unsigned,unsigned,unsigned,unsigned,unsigned,const VkImageCopy *); } vk={copy};
'''
        main = r'''
static void reset(void) {
    assert(!g_tmu && !pool_locked);
    memset(g_bc_sync,0,sizeof(g_bc_sync));g_nbc_sync=0;
    s=(vka_img){.f={16,1,1,107},.mem=&backing,.levels=1,.layers=1,.w=320,.h=270,.refs=1,.inited=1,.aspect=1,.img=1,.serial=11};
    d=(vka_img){.f={16,4,4,137},.mem=&backing,.levels=1,.layers=1,.w=1280,.h=1080,.refs=1,.inited=1,.aspect=1,.img=2,.serial=12};
    reg=(treg_ent){.t={12,&backing}};mapped.im=&d;
    enabled=1;copies=barriers=dest_payload=0;payload=0x1234;
}
int main(void) {
    reset();enabled=0;bc_sync_queue_locked(&s);assert(g_nbc_sync==1 && s.refs==2);
    vka_tex_bc_sync_commit(1);assert(!copies && g_nbc_sync==1 && s.refs==2);
    // The old path can lose the pending update when its source pool is finalized.
    bc_cancel_locked(&s);s.refs=0;enabled=1;vka_tex_bc_sync_commit(1);
    assert(!copies && !g_nbc_sync && !dest_payload);

    reset();bc_sync_queue_locked(&s);vka_tex_bc_sync_commit(0);assert(g_nbc_sync==1);
    vka_tex_bc_sync_commit(1);assert(copies==1 && barriers==2 && !g_nbc_sync && s.refs==1 && d.gpu_owned);
    assert(last.size.w==320 && last.size.h==270 && last.to.x==0 && last.to.y==0);
    bc_cancel_locked(&s);s.refs=0;vka_tex_bc_sync_commit(1);
    assert(copies==1 && dest_payload==payload && !g_nbc_sync);

    reset();bc_rect r={0,0,1,10,20,12,9};bc_sync_queue_rect_locked(&s,&r);bc_sync_queue_rect_locked(&s,&r);
    vka_tex_bc_sync_commit(1);assert(copies==1 && s.refs==1 && !g_nbc_sync);
    assert(last.so.x==10 && last.so.y==20 && last.to.x==40 && last.to.y==80 && last.size.w==12 && last.size.h==9);

    reset();bc_sync_queue_locked(&s);s.dead=1;vka_tex_bc_sync_commit(1);
    assert(!copies && !g_nbc_sync && s.refs==1 && !d.gpu_owned);
    reset();bc_sync_queue_locked(&s);d.dead=1;vka_tex_bc_sync_commit(1);
    assert(!copies && !g_nbc_sync && s.refs==1 && !d.gpu_owned);

    // Direct sampled reads keep their existing selective path; commit must not recopy them.
    reset();bc_sync_queue_locked(&s);int id=9;vka_img *keep[]={&s};
    assert(!vka_tex_bc_sync_reads_pending(&id,1,keep,1));
    assert(vka_tex_bc_sync_reads_pending(&id,1,NULL,0));
    vka_tex_bc_sync_flush_reads(1,&id,1,NULL,0,"draw");assert(copies==1);
    vka_tex_bc_sync_commit(1);assert(copies==1 && !g_nbc_sync && s.refs==1);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'test.c').write_text(header + production + main)
            r = subprocess.run([cc, '-std=c11', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                str(path / 'test.c'), '-o', str(path / 'test')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(path / 'test')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__': unittest.main()
