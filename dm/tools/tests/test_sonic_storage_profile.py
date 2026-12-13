"""The Sonic compatibility profile selects declared SSBO sizes; every other title keeps upstream defaults."""
from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/games'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import game
from test_vk_android_vwin import PRELUDE, DRAW_STUBS, VKA, c_function, run_c

SONIC = '010092B0091D0000'


class SonicStorageProfile(unittest.TestCase):
    def test_only_sonic_selects_declared_ranges(self):
        for profile in game.all_games():
            header = game.header(profile)
            value = int(re.search(r'^#define DM_GAME_SB_UNBOUNDED_OFF (\d+)$', header, re.M)[1])
            self.assertEqual(value, int(profile.id == SONIC), profile.id)

    def test_real_descriptor_with_profiles_and_explicit_overrides(self):
        desc = c_function(VKA / 'vka_draw.c', 'static int ssbo_desc(')
        for profile in (SONIC, '0100B36008F90000'):
            flag = int(re.search(r'^#define DM_GAME_SB_UNBOUNDED_OFF (\d+)$', game.header(game.load(profile)), re.M)[1])
            for override in (None, 0, 1):
                prelude = PRELUDE.replace('#define DM_GAME_SB_UNBOUNDED_OFF 0', f'#define DM_GAME_SB_UNBOUNDED_OFF {flag}')
                if override is not None:
                    prelude = prelude.replace('#define VKA_ENV(name, def) (def)', f'#define VKA_ENV(name, def) {override}')
                enabled = override if override is not None else not flag
                main = '''
int main(void) {
    VkDescriptorBufferInfo bi; g_run = 8192;
    if (!ssbo_desc(0x90000000, 4, &bi) || bi.range != EXPECTED) return 1;
    if (!ssbo_desc(0x90000000, 0, &bi) || bi.range != 8192) return 2;
    return 0;
}
'''.replace('EXPECTED', '8192' if enabled else '4')
                run_c(prelude + DRAW_STUBS + desc + main)

    def test_rejects_invalid_setting(self):
        profile = game.load(SONIC)
        profile.rows = [(key, values) for key, values in profile.rows if key != 'sb_unbounded']
        profile.rows.append(('sb_unbounded', ['automatic']))
        with self.assertRaisesRegex(SystemExit, 'sb_unbounded must be on or off'):
            game.header(profile)


if __name__ == '__main__':
    unittest.main()
