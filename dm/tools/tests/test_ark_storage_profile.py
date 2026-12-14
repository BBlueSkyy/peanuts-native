"""ARK and Team Sonic Racing opt into declared SSBO ranges; remaining profiles retain the official default."""
from pathlib import Path
import re
import shutil
import sys
import unittest

from dm.tools.tests import test_vk_android_output_policy as policy

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/games'))
import game  # noqa: E402

ARK = '0100D4A00B284000'
SONIC = '010092B0091D0000'


def flag(profile):
    match = re.search(r'^#define DM_GAME_SB_UNBOUNDED_OFF (\d+)$', game.header(profile), re.M)
    assert match is not None
    return int(match[1])


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class ArkStorageProfile(unittest.TestCase):
    c = policy.OutputPolicy.c

    def test_only_ark_and_sonic_use_declared_ranges_and_ark_keeps_output_protection(self):
        for profile in game.all_games():
            self.assertEqual(flag(profile), int(profile.id in (ARK, SONIC)), profile.id)
        profile = game.load(ARK)
        self.assertEqual(profile.get('require_base_update'), 'v1114112')
        self.assertEqual(profile.get('pso_protect_outputs'), 'on')
        self.assertFalse(profile.values('recommend'))

    def test_real_descriptor_ranges_overrides_and_virtual_memory(self):
        desc = policy.block((policy.VKA / 'vka_draw.c').read_text(), 'static int ssbo_desc(')
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uintptr_t VkBuffer;
typedef uint64_t VkDeviceSize;
typedef struct { VkBuffer buffer; VkDeviceSize offset,range; } VkDescriptorBufferInfo;
static struct { uint64_t sb_range; } V={1u<<27};
static uint64_t run=8192,sparse; static int unplaced,windows;
#define VKA_ENV(k,d) (getenv(k)?atoi(getenv(k)):(d))
#define UNPLACED(k,a) (unplaced++)
#define VRED_ONCE(...) ((void)0)
static uint64_t vka_gpu_addr_run(uint64_t addr,uint64_t n,VkBuffer *b,VkDeviceSize *o) {
    (void)addr;*b=1;*o=0;return run<n?run:n;
}
static uint64_t nvn_sparse_run(uint64_t addr,uint64_t n,uint64_t *ph) {
    (void)addr;(void)n;*ph=0;return sparse;
}
static uint64_t vka_vwin_run(uint64_t addr,uint64_t n,VkBuffer *b,VkDeviceSize *o) {
    (void)addr;windows++;*b=2;*o=0;return n;
}
''' + desc + r'''
int main(int argc,char **argv) {
    assert(argc==2);
    if(*argv[1]) setenv("DM_VK_SB_UNBOUNDED",argv[1],1); else unsetenv("DM_VK_SB_UNBOUNDED");
    int on=*argv[1]?atoi(argv[1]):!DM_GAME_SB_UNBOUNDED_OFF;
    VkDescriptorBufferInfo bi;
    assert(ssbo_desc(0x90000000,4,&bi) && bi.range==(on?8192u:4u));
    assert(ssbo_desc(0x90000000,0,&bi) && bi.range==8192); // no declared size: retain whole range
    V.sb_range=4096;
    assert(ssbo_desc(0x90000000,16384,&bi) && bi.range==4096); // device limit in either mode
    run=16;sparse=1;
    assert(ssbo_desc(0x80000000,64,&bi) && bi.range==64 && bi.buffer==2 && windows==1);
    run=0;sparse=0;assert(!ssbo_desc(0x90000000,64,&bi) && unplaced==1);
    return 0;
}
'''
        for profile in (ARK, SONIC, '0100B36008F90000'):
            prelude = f'#define DM_GAME_SB_UNBOUNDED_OFF {flag(game.load(profile))}\n'
            for override in ('', '0', '1'):
                self.c(prelude + code, [override])

    def test_rejects_invalid_setting(self):
        for setting in ('automatic', '', 'off\textra'):
            profile = game.load(ARK)
            profile.rows = [(k, v) for k, v in profile.rows if k != 'sb_unbounded']
            profile.rows.append(('sb_unbounded', [setting]))
            with self.assertRaisesRegex(SystemExit, 'sb_unbounded must be on or off'):
                game.header(profile)
