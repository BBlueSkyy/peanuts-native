"""PEANUTS: production comparison samplers, depth views and pass visibility on Vulkan.

Synthetic rasterized maps only; no game shader or asset is required.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_vka_cube_views import PRELUDE, REPO, VK, function


@unittest.skipUnless(shutil.which('cc') and shutil.which('spirv-as') and shutil.which('spirv-val') and sys.platform == 'linux', 'Linux Vulkan, C and SPIRV-Tools required')
class ShadowMaps(unittest.TestCase):
    def test_raster_depth_comparison_and_aliases(self):
        source = (VK / 'vka_tex.c').read_text()
        draw = (VK / 'vka_draw.c').read_text()
        fixtures = REPO / 'peanuts/tests/fixtures/vulkan'
        production = '\n'.join(function(source, s) for s in (
            'static VkImageViewType view_type(', 'static int dim_view_type(', 'static int fb_view_levels(', 'static VkImageView view_of('))
        helpers = (fixtures / 'cube_render.c').read_text().split('static VkClearColorValue color(', 1)[0]
        helpers = helpers.replace('PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier;', 'PFN_vkCreateSampler vkCreateSampler; PFN_vkCmdPipelineBarrier vkCmdPipelineBarrier;')
        helpers = helpers.replace('PRODUCTION_BARRIER', function(source, 'int vka_bar_scoped(void)') + '\n' + function(source, 'void vka_barrier_stages_at('))
        helpers = helpers.replace('PRODUCTION_PASS_END', function(draw, 'void vka_rp_end(void)'))
        samplers = r'''
typedef struct { samp_par p; VkSampler s; } samp_ent;
static samp_ent *g_samp; static int g_nsamp;
static struct { VkPhysicalDeviceProperties props; VkDevice dev; int minmax; } V;
#define VRED_ONCE(...) ((void)0)
''' + function(source, 'static VkSamplerAddressMode wrap(') + '\n' + function(source, 'static VkSampler sampler_of(')
        code = PRELUDE + production + helpers + samplers + '\n' + (fixtures / 'shadow_render.c').read_text()
        # Use the production depth attachment policy, rather than an independent LOAD/STORE copy.
        attachment = draw.split('da = (VkRenderingAttachmentInfo)', 1)[1].split(';', 1)[0]
        code = code.replace('PRODUCTION_DEPTH_ATTACHMENT', '(VkRenderingAttachmentInfo)' + attachment)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); modules = []
            for name in ('shadow_vertex', 'shadow_sample'):
                target = root / (name + '.spv'); modules.append(target)
                subprocess.run(['spirv-as', '--target-env', 'vulkan1.1', str(fixtures / (name + '.spvasm')), '-o', str(target)], check=True, capture_output=True, text=True)
                subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', str(target)], check=True, capture_output=True, text=True)
            c = root / 'shadow.c'; c.write_text(code); exe = root / 'shadow'
            build = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-function', '-Wno-misleading-indentation',
                                    '-I' + str(VK), '-I' + str(REPO / 'dm/third_party/vulkan-headers/include'), '-I' + str(REPO / 'dm/gfx/nvn'), '-I' + str(REPO / 'dm/gfx/nvn/include'), str(c), '-Wl,-l:libvulkan.so.1', '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe), *map(str, modules)], capture_output=True, text=True, timeout=60)
            if run.returncode == 77 and os.environ.get('PN_REQUIRE_VULKAN') != '1':
                self.skipTest('Vulkan 1.3 driver required')
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class DepthDump(unittest.TestCase):
    def test_scheduled_capture_uses_existing_present_path(self):
        source = (VK / 'vka_ctl.c').read_text()
        capture = function(source, 'void vka_ctl_shot_record(')
        self.assertIn('vkdd_due(vka_frame(), VKA_ENV("DM_VK_IMG_DUMP_FRAME", 0), im && im->inited, &dump_fired)', capture)
        self.assertIn('dm_gfx_shot_at(1, NULL)', capture)
        self.assertIn('vka_tex_dump_record(cb, sp)', capture)
        self.assertIn('vka_tex_dump_done(fence, g_ctl_dir)', function(source, 'void vka_ctl_shot_done('))

    def test_production_copy_and_fenced_statistics(self):
        source = (VK / 'vka_tex.c').read_text()
        state = source.split('static struct { int n; struct { uint64_t serial; uint32_t w, h; int vkf;', 1)[1].split('void vka_tex_dump_record(', 1)[0]
        state = 'static struct { int n; struct { uint64_t serial; uint32_t w, h; int vkf;' + state
        production = state + function(source, 'void vka_tex_dump_record(') + '\n' + function(source, 'void vka_tex_dump_done(')
        prelude = PRELUDE.replace('int vtrack, inited, gpu_owned, mode;', 'VkImage img; VkImageUsageFlags usage; int holds; int vtrack, inited, gpu_owned, mode;')
        fixture = (REPO / 'peanuts/tests/fixtures/vulkan/depth_dump.c').read_text().replace('PRODUCTION_DUMP', production)
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'dump.c'; c.write_text(prelude + fixture); exe = Path(tmp) / 'dump'
            build = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-Wall', '-Werror', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-misleading-indentation',
                                    '-I' + str(VK), '-I' + str(REPO / 'dm/third_party/vulkan-headers/include'), '-I' + str(REPO / 'dm/gfx/nvn'), '-I' + str(REPO / 'dm/gfx/nvn/include'), str(c), '-pthread', '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe), tmp], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
