"""Legal texel views for WRC's PBR counters; retain legacy policy elsewhere."""
from pathlib import Path
import subprocess
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/games'))
import game

CASES = r'''
#include <assert.h>
#include "vka_tbuf_align.h"
#include "vka_tbuf.h"
int main(void) {
    // Recorded WRC offsets: both R32, three texels (12 bytes); neither is 64 aligned.
    const uint64_t offsets[] = {0xd195ec, 0x923484};
    for (unsigned i = 0; i < 2; ++i) {
        uint64_t old = vktb_alignment(0, 64, 64, 1, 64, 1, 4);
        uint64_t cur = vktb_alignment(1, 64, 64, 1, 64, 1, 4);
        assert(old == 64 && offsets[i] % old != 0);
        assert(cur == 4 && offsets[i] % cur == 0);
        assert(vka_tbuf_path(1, 12, 1, !(offsets[i] % old), 1, 0, 0) == VKTB_NONE);
        assert(vka_tbuf_path(1, 12, 1, !(offsets[i] % cur), 1, 0, 0) == VKTB_PLACE);
    }
    // Every placed VkBuffer has BOTH usage bits: honor the stricter requirement.
    assert(vktb_alignment(1,64,16,0,16,1,4) == 16);
    assert(vktb_alignment(1,64,16,1,32,0,4) == 32);
    assert(vktb_alignment(1,64,16,0,32,0,4) == 32);
    assert(vktb_alignment(1,64,16,1,32,1,8) == 8);
    assert(vktb_alignment(1,64,16,1,32,1,16) == 16);
    assert(vktb_alignment(1,64,16,1,32,1,32) == 32);
    // RGB formats align to one component, not a non-power-of-two texel size.
    assert(vktb_alignment(1,64,16,1,32,1,3) == 1);
    assert(vktb_alignment(1,64,16,1,32,1,6) == 2);
    assert(vktb_alignment(1,64,16,1,32,1,12) == 4);
    assert(vktb_alignment(1,64,16,1,32,1,24) == 8);
    // Missing properties / unknown texel size fail closed to the legacy limit.
    assert(vktb_alignment(1,64,0,1,16,1,4) == 64);
    assert(vktb_alignment(1,64,16,1,0,1,4) == 64);
    assert(vktb_alignment(1,64,16,1,16,1,0) == 64);
    assert(vktb_alignment(0,256,16,1,16,1,4) == 256);
    assert(vktb_alignment(0,0,0,0,0,0,0) == 1);
    // Still reject genuinely invalid offsets and never copy writable data.
    assert(0xd195ee % vktb_alignment(1,64,16,1,16,1,4));
    assert(vka_tbuf_path(1,12,1,0,1,0,0) == VKTB_NONE);
    return 0;
}
'''


class NativeAlignment(unittest.TestCase):
    def test_production_device_wrapper(self):
        source = (ROOT / 'dm/gfx/vk_android/vka_tbuf.c').read_text()
        fn = re.search(r'VkDeviceSize vka_tbuf_alignment\(uint32_t texel\) \{.*?\n\}', source, re.S)
        self.assertIsNotNone(fn)
        fields = re.search(r'    VkPhysicalDeviceProperties props;.*?    VkBool32 tbuf_uniform_single, tbuf_storage_single;',
                           (ROOT / 'dm/gfx/vk_android/vka.h').read_text(), re.S)
        self.assertIsNotNone(fields)
        code = '''#include <vulkan/vulkan_core.h>
#include <stdatomic.h>
#include <stdio.h>
#include <assert.h>
#include "vka_tbuf_align.h"
static int profile_enabled;
#define DM_GAME_TBUF_NATIVE_ALIGN profile_enabled
#define VLOG(...) fprintf(stderr, __VA_ARGS__)
struct {''' + fields.group(0) + '} V;\n' + fn.group(0) + '''
int main(void) {
    V.props.limits.minTexelBufferOffsetAlignment = 64;
    V.tbuf_uniform_align = V.tbuf_storage_align = 16;
    V.tbuf_uniform_single = V.tbuf_storage_single = 1;
    profile_enabled = 0; assert(vka_tbuf_alignment(4) == 64);
    profile_enabled = 1; assert(vka_tbuf_alignment(4) == 4);
    V.tbuf_uniform_single = 0; assert(vka_tbuf_alignment(4) == 16);
    V.tbuf_storage_align = 0; assert(vka_tbuf_alignment(4) == 64);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'wrapper.c', Path(tmp) / 'wrapper'
            src.write_text(code)
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Wformat=2', '-Werror',
                            '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'),
                            '-I', str(ROOT / 'dm/gfx/vk_android'), str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], capture_output=True, check=True)

    def test_limits_and_recorded_writable_buffers(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'check.c', Path(tmp) / 'check'
            src.write_text(CASES)
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-I', str(ROOT / 'dm/gfx/vk_android'),
                            str(src), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_only_wrc9_opts_in(self):
        enabled = [g.id for g in game.all_games() if g.get('tbuf_native_align', 'off') == 'on']
        self.assertEqual(enabled, ['01001A0011798000'])

    def test_bad_profile_value_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            title = '01001A0011798000'
            p = Path(tmp) / title
            p.mkdir()
            original = (ROOT / 'dm/games' / title / 'game.tsv').read_text()
            (p / 'game.tsv').write_text(original.replace('tbuf_native_align\ton', 'tbuf_native_align\tunsafe'))
            with self.assertRaisesRegex(SystemExit, 'tbuf_native_align'):
                game.header(game.Game(p))


if __name__ == '__main__':
    unittest.main()
