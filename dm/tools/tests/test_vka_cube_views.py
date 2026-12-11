"""PEANUTS: execute NVN/Vulkan view and render-pass paths from production sources.

No game shaders or assets are included. Recorded Vulkan calls check exact
subresources; real offscreen rendering checks content and pass dependencies.
Both native fixtures run with UBSan enabled.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'


def function(source, signature):
    begin = source.index(signature)
    start = source.index('{', begin)
    # rt_range has a forward declaration earlier in the file.
    if ';' in source[begin:start]:
        return function(source[start:], signature)
    pos, depth = start + 1, 1
    while depth:
        depth += (source[pos] == '{') - (source[pos] == '}'); pos += 1
    return source[begin:pos]


PRELUDE = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <stdatomic.h>
#include <vulkan/vulkan_core.h>
#include "nvn_obj.h"
#include "dmsh_abi_vk.h"
#define VLOG(...) ((void)0)
#define VKA_ENV(name, def) (def)
typedef struct { VkFormat vk, view; int kind, srgb, bpb, bw, bh; } vka_fmt;
typedef struct image {
 nvn_texdesc d; uint32_t base, levels, lvk, vmin, depth, layers, w, h, samples;
 VkImageCreateFlags cflags; int vtrack, inited, gpu_owned, mode; uint64_t serial; VkImageAspectFlags aspect; vka_fmt f;
} vka_img;
typedef struct { tex_t t; view_t v; int has_v, img; } treg_ent;
static int g_nfb, t_view_sid; static uint32_t t_fb_loop, g_fb_lv[9]; static vka_img *g_fb_im[9];
static int fb_pin_of(int sid) { (void)sid; return -1; }
static void vksoft_view(uint32_t base, uint32_t *level, uint32_t *count) { if (*level >= base) *level -= base; else { *count -= base - *level; *level=0; } }
static int vka_fmt_of(int format, vka_fmt *out) {
 *out=(vka_fmt){VK_FORMAT_B8G8R8A8_UNORM,VK_FORMAT_B8G8R8A8_UNORM,0,0,4,1,1};
 if (format==0x9c) out->view=VK_FORMAT_B8G8R8A8_SRGB;
 return format==0x9a || format==0x9c;
}
static VkComponentSwizzle swz1(int sw) { return sw<2 ? sw==0?VK_COMPONENT_SWIZZLE_ZERO:VK_COMPONENT_SWIZZLE_ONE : (VkComponentSwizzle)(VK_COMPONENT_SWIZZLE_R+sw-2); }
static VkImageViewCreateInfo made;
static VkImageView (*view_sink)(const VkImageViewCreateInfo *);
static VkImageView image_view(vka_img *im, VkFormat fmt, VkImageViewType type, VkImageAspectFlags asp,
 uint32_t level, uint32_t levels, uint32_t layer, uint32_t layers, const VkComponentMapping *swz, int strict, VkFormat *actual) {
 (void)strict; assert(levels && level<im->levels && levels<=im->levels-level);
 uint32_t all=im->d.target==NVN_TEXTURE_TARGET_3D?im->depth:im->layers;
 assert(layers && layer<all && layers<=all-layer);
 if (type==VK_IMAGE_VIEW_TYPE_CUBE) assert(layers==6);
 if (type==VK_IMAGE_VIEW_TYPE_CUBE_ARRAY) assert(!(layers%6));
 made=(VkImageViewCreateInfo){.viewType=type,.format=fmt,.subresourceRange={asp,level,levels,layer,layers}};
 if(swz) made.components=*swz; if(actual) *actual=fmt; return view_sink ? view_sink(&made) : (VkImageView)(uintptr_t)1;
}
static int vka_img_lv(const vka_img *im,uint32_t *lv) { if(*lv<im->base) return 0; *lv-=im->base; return *lv<im->levels; }
static uint32_t vka_img_slices(const vka_img *im,uint32_t lv) { return im->d.target==NVN_TEXTURE_TARGET_3D ? (im->depth>>lv?im->depth>>lv:1):im->layers; }
static treg_ent entry(int target,int first,int count) {
 treg_ent e={0};e.t.d.target=NVN_TEXTURE_TARGET_2D_ARRAY;e.t.d.format=0x9a;
 e.has_v=1;e.v.set_target=1;e.v.target=(uint8_t)target;e.v.set_layers=1;e.v.min_layer=(uint16_t)first;e.v.nlayers=(uint16_t)count;return e;
}
static vka_img image(uint32_t layers) {
 vka_img im={0};im.d.target=NVN_TEXTURE_TARGET_2D_ARRAY;im.d.format=0x9a;im.layers=layers;im.w=im.h=64;im.depth=1;im.levels=7;im.samples=1;im.aspect=VK_IMAGE_ASPECT_COLOR_BIT;
 vka_fmt_of(0x9a,&im.f);im.cflags=VK_IMAGE_CREATE_CUBE_COMPATIBLE_BIT;im.gpu_owned=im.inited=1;return im;
}
'''
MAIN = r'''
int main(void) {
 vka_img im=image(6);treg_ent e=entry(NVN_TEXTURE_TARGET_CUBEMAP,0,1);
 assert(view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 assert(made.viewType==VK_IMAGE_VIEW_TYPE_CUBE && made.subresourceRange.layerCount==6 && made.subresourceRange.levelCount==7);
 assert(view_of(&e,&im,-1,0,0,0,NULL) && made.viewType==VK_IMAGE_VIEW_TYPE_CUBE);
 e.v.target=NVN_TEXTURE_TARGET_CUBEMAP_ARRAY;
 assert(view_of(&e,&im,-1,0,0,0,NULL) && made.viewType==VK_IMAGE_VIEW_TYPE_CUBE_ARRAY);
 assert(view_of(&e,&im,dim_view_type(3|DMSH_VK_DIM_ARRAY),0,0,0,NULL));
 im=image(18);e=entry(NVN_TEXTURE_TARGET_CUBEMAP_ARRAY,1,2);
 assert(view_of(&e,&im,-1,0,0,0,NULL));assert(made.subresourceRange.baseArrayLayer==6 && made.subresourceRange.layerCount==12);
 e=entry(NVN_TEXTURE_TARGET_CUBEMAP_ARRAY,6,12);assert(view_of(&e,&im,-1,0,0,0,NULL));assert(made.subresourceRange.baseArrayLayer==6 && made.subresourceRange.layerCount==12);
 e=entry(NVN_TEXTURE_TARGET_CUBEMAP_ARRAY,2,2);assert(!view_of(&e,&im,-1,0,0,0,NULL));
 e=entry(NVN_TEXTURE_TARGET_CUBEMAP_ARRAY,12,12);assert(!view_of(&e,&im,-1,0,0,0,NULL));
 e=entry(NVN_TEXTURE_TARGET_CUBEMAP_ARRAY,0,0);assert(view_of(&e,&im,-1,0,0,0,NULL));assert(made.subresourceRange.layerCount==18);
 // A 2D face registration is never expanded just because a shader asks for a cube.
 im=image(6);
 for(int face=0;face<6;face++) {
  e=entry(NVN_TEXTURE_TARGET_2D,face,1);assert(view_of(&e,&im,dim_view_type(1),0,0,0,NULL));
  assert(made.subresourceRange.baseArrayLayer==(uint32_t)face && made.subresourceRange.layerCount==1);
  assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
  uint32_t lv,first,n;rt_range(&im,&e.v,1,&lv,&first,&n);assert(!lv && first==(uint32_t)face && n==1);
 }
 e=entry(NVN_TEXTURE_TARGET_CUBEMAP,0,1);
 e.v.set_levels=1;e.v.base_level=2;e.v.nlevels=3;VkFormat fmt=0;
 assert(view_of(&e,&im,dim_view_type(3),0,0,0,&fmt));assert(fmt==VK_FORMAT_B8G8R8A8_UNORM && made.subresourceRange.baseMipLevel==2 && made.subresourceRange.levelCount==3);
 e.v.base_level=6;e.v.nlevels=7;assert(view_of(&e,&im,dim_view_type(3),0,0,0,NULL));assert(made.subresourceRange.levelCount==1);
 e.v.base_level=7;assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 e.v.base_level=0;e.v.nlevels=7;e.v.set_swizzle=1;e.v.swz[0]=4;e.v.swz[1]=3;e.v.swz[2]=2;e.v.swz[3]=1;
 assert(view_of(&e,&im,dim_view_type(3),0,0,0,NULL));assert(made.components.r==VK_COMPONENT_SWIZZLE_B && made.components.a==VK_COMPONENT_SWIZZLE_ONE);
 e.v.set_dsmode=1;e.v.dsmode=1;im.aspect=VK_IMAGE_ASPECT_DEPTH_BIT|VK_IMAGE_ASPECT_STENCIL_BIT;
 assert(view_of(&e,&im,dim_view_type(3),0,0,0,NULL));assert(made.subresourceRange.aspectMask==VK_IMAGE_ASPECT_STENCIL_BIT);
 im=image(6);im.w=32;assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 im=image(5);assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 im=image(6);im.samples=4;assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 im=image(6);im.d.target=NVN_TEXTURE_TARGET_3D;im.layers=1;im.depth=6;assert(!view_of(&e,&im,dim_view_type(3),0,0,0,NULL));
 // Complete face ranges and storage descriptors preserve existing behavior.
 im=image(12);e=entry(NVN_TEXTURE_TARGET_2D_ARRAY,6,6);assert(view_of(&e,&im,dim_view_type(3),0,0,0,NULL));assert(made.subresourceRange.baseArrayLayer==6);
 assert(view_of(&e,&im,dim_view_type(1|DMSH_VK_DIM_ARRAY),1,0,0,NULL));assert(made.subresourceRange.layerCount==6 && made.subresourceRange.levelCount==1);
 // All ordinary array/face ranges remain within their original subresources.
 for(unsigned layers=1;layers<=24;layers++) for(unsigned first=0;first<layers;first++) for(unsigned count=1;count<=layers-first;count++) {
  im=image(layers);e=entry(NVN_TEXTURE_TARGET_2D_ARRAY,first,count);assert(view_of(&e,&im,dim_view_type(1|DMSH_VK_DIM_ARRAY),0,0,0,NULL));
  assert(made.subresourceRange.baseArrayLayer==first && made.subresourceRange.layerCount==count);
 }
 puts("cube/cube-array/face views, mips, swizzles, aspects, storage descriptors and bounded array ranges passed");
 return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class CubeViews(unittest.TestCase):
    def test_production_views(self):
        source = (VK / 'vka_tex.c').read_text()
        if os.environ.get('PN_VIEW_BASELINE'):
            source = subprocess.check_output(['git', 'show', '7fa6ddbf4ac60422320c04c3a48672d3fb11f92c:dm/gfx/vk_android/vka_tex.c'], cwd=REPO, text=True)
        draw = (VK / 'vka_draw.c').read_text()
        program = PRELUDE + '\n'.join(function(source, s) for s in (
            'static VkImageViewType view_type(', 'static int dim_view_type(', 'static int fb_view_levels(', 'static VkImageView view_of('))
        # Skip the forward declaration by selecting the function's definition.
        program += function(draw, 'static void rt_range(const vka_img *im, const view_t *v, int has_v, uint32_t *lv, uint32_t *l0, uint32_t *nl) {') + MAIN
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'views.c'; c.write_text(program); binary = Path(tmp) / 'views'
            result = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-misleading-indentation',
                                     '-I' + str(REPO / 'dm/third_party/vulkan-headers/include'), '-I' + str(REPO / 'dm/gfx/nvn'), '-I' + str(REPO / 'dm/gfx/nvn/include'), str(c), '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())

    @unittest.skipUnless(sys.platform == 'linux' and shutil.which('spirv-as') and shutil.which('spirv-val'), 'Linux Vulkan and SPIRV-Tools required')
    def test_offscreen_render_and_sample(self):
        source = (VK / 'vka_tex.c').read_text()
        draw = (VK / 'vka_draw.c').read_text()
        execute = (VK / 'vka_exec.c').read_text()
        fixture = REPO / 'peanuts/tests/fixtures/vulkan'
        production = '\n'.join(function(source, s) for s in (
            'static VkImageViewType view_type(', 'static int dim_view_type(', 'static int fb_view_levels(', 'static VkImageView view_of('))
        attachment = draw.split('ca[i] = (VkRenderingAttachmentInfo)', 1)[1].split(';', 1)[0]
        gpu = (fixture / 'cube_render.c').read_text()
        gpu = gpu.replace('PRODUCTION_BARRIER', function(source, 'int vka_bar_scoped(void)') + '\n' + function(source, 'void vka_barrier_stages_at('))
        gpu = gpu.replace('PRODUCTION_PASS_END', function(execute, 'void vka_rcg_close(void)') + '\n' + function(draw, 'void vka_rp_end(void)'))
        gpu = gpu.replace('PRODUCTION_ATTACHMENT', '(VkRenderingAttachmentInfo)' + attachment)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = []
            template = (fixture / 'cube_sample.spvasm').read_text()
            for array in (0, 1):
                assembly = template.replace('CAP_ARRAY', 'OpCapability SampledCubeArray' if array else '')
                assembly = assembly.replace('ARRAY_FLAG', str(array)).replace('COORDINATE',
                    '%coord = OpCompositeInsert %v4 %w %d 3' if array else '%coord = OpVectorShuffle %v3 %d %d 0 1 2')
                src = root / f'cube{array}.spvasm'; src.write_text(assembly); module = root / f'cube{array}.spv'; modules.append(module)
                subprocess.run(['spirv-as', '--target-env', 'vulkan1.1', str(src), '-o', str(module)], check=True, capture_output=True, text=True)
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', str(module)], check=True, capture_output=True, text=True)
            c = root / 'gpu.c'; c.write_text(PRELUDE + production + gpu); binary = root / 'gpu'
            build = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-function', '-Wno-misleading-indentation',
                                    '-I' + str(REPO / 'dm/third_party/vulkan-headers/include'), '-I' + str(REPO / 'dm/gfx/nvn'), '-I' + str(REPO / 'dm/gfx/nvn/include'),
                                    str(c), '-Wl,-l:libvulkan.so.1', '-lm', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(binary), *map(str, modules)], capture_output=True, text=True, timeout=60)
            if run.returncode == 77 and os.environ.get('PN_REQUIRE_VULKAN') != '1':
                self.skipTest('no Vulkan 1.3 driver with cube arrays and dynamic rendering: ' + run.stderr)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
