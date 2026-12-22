"""Kao 1.5 policy and official optional-key subsets; no game files or shader translation."""
from collections import Counter
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'dm/games')); sys.path.insert(0, str(ROOT / 'dm/gfx/tools')); sys.path.insert(0, str(ROOT / 'dm/tools'))
import game  # noqa: E402
import recommend  # noqa: E402
from dm.tools.tests.test_split_path_list import ss  # noqa: E402
import ue_ondevice  # noqa: E402

ID = '0100956016464000'
PROFILE = ROOT / 'dm/games' / ID


class KaoProfile(unittest.TestCase):
    def test_version_pipeline_policy_and_frame_modes(self):
        p = game.load(ID)
        self.assertEqual(set(p.builds()), {'v327680'})
        self.assertEqual(p.get('package'), 'v327680')
        self.assertEqual(p.get('require_base_update'), 'v327680')
        self.assertEqual(p.get('fps_target'), '30')
        self.assertEqual(p.get('fps_modes'), '30,60')
        self.assertEqual(p.get('address_space'), '39')
        self.assertEqual(p.get('sys_resource'), '0x5000000')
        self.assertEqual(p.values('recommend'), [['any', 'pso_async=off']])
        self.assertEqual([g.id for g in game.all_games() if g.get('ue_dlc_shaders', 'off') == 'on'], [ID])
        header = game.header(p)
        self.assertIn('#define DM_GAME_FPS_TARGET 30', header)
        self.assertIn('#define DM_GAME_BASELINE 3u', header)
        recommend.check_row(p, p.values('recommend')[0])

    def test_all_official_dlc_subsets_and_missing_required_key(self):
        tables = {name: (PROFILE / name).read_text() for name in ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')}
        rows = [line.split('\t') for line in tables['shader_map.tsv'].splitlines() if line.split('\t')[0].endswith('.bin')]
        keys = {r[3] for r in rows}
        labels = dict(line.split('\t', 1) for line in (PROFILE / 'shader_optional.tsv').read_text().splitlines() if line and not line.startswith('#'))
        self.assertEqual(len(rows), 19433); self.assertEqual(len(keys), 19433)
        self.assertEqual(Counter(labels.values()), {'VIP only': 22, 'Yooka X Kao only': 22})
        self.assertTrue(set(labels) <= keys); self.assertEqual(len(keys - labels.keys()), 19389)
        with patch.object(ss, 'GAME', game.load(ID)):
            for installed in (set(), {'VIP only'}, {'Yooka X Kao only'}, set(labels.values())):
                absent = {k for k, name in labels.items() if name not in installed}
                def output(missing):
                    text = {name: ss.absent_tables(name, value, missing) for name, value in tables.items()}
                    return dict(rows=[r for r in rows if r[3] not in missing], map=text['shader_map.tsv'], facts=text['shader_facts.tsv'], pairs=text['shader_pairs.tsv'], pso=text['pso_pairs.tsv'])
                with self.subTest(installed=installed):
                    self.assertIsNone(ss.profile_differs(output(absent), True, True))
                missing = absent | {min(keys - labels.keys())}
                self.assertIsNotNone(ss.profile_differs(output(missing), True, True))

    def test_source_identity_is_selective_and_catches_same_size_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'one', Path(tmp) / 'two'
            a.mkdir(); b.mkdir()
            for d in (a, b): (d / 'a.pak').write_bytes(b'1234')
            self.assertEqual(ue_ondevice.stamp(str(a)), ue_ondevice.stamp(str(b)))
            self.assertNotEqual(ue_ondevice.stamp(str(a), source_identity=True), ue_ondevice.stamp(str(b), source_identity=True))
            old = ue_ondevice.stamp(str(a), source_identity=True); legacy = ue_ondevice.stamp(str(a))
            f = a / 'a.pak'; t = f.stat().st_mtime_ns; f.write_bytes(b'5678'); os.utime(f, ns=(t + 1000000, t + 1000000))
            self.assertEqual(ue_ondevice.stamp(str(a)), legacy)
            self.assertNotEqual(ue_ondevice.stamp(str(a), source_identity=True), old)
            (a / 'a.ucas').write_bytes(b'data')
            self.assertIn('a.ucas', ue_ondevice.stamp(str(a), source_identity=True))
            self.assertNotIn('a.ucas', ue_ondevice.stamp(str(a)))

    def test_optional_empty_archives_do_not_weaken_main_failures(self):
        import ooz_split
        with tempfile.TemporaryDirectory() as tmp:
            romfs = Path(tmp) / 'romfs'; romfs.mkdir()
            out = str(Path(tmp) / 'decoded')
            with patch.object(ooz_split, 'argv', return_value=None), patch.object(ue_ondevice.uepak, 'io_shader_tocs', return_value=[]), patch.object(ue_ondevice.uepak, 'job', return_value=([], 0)):
                with self.assertRaisesRegex(ValueError, 'none under'):
                    ue_ondevice.decode(str(romfs), 'synthetic-main', out)
                self.assertIsNone(ue_ondevice.decode(str(romfs), 'synthetic-main', out, allow_empty=True, source_identity=True))
            with patch.object(ooz_split, 'argv', return_value=None), patch.object(ue_ondevice.uepak, 'io_shader_tocs', return_value=[]), patch.object(ue_ondevice.uepak, 'job', side_effect=ValueError('decode failed')):
                with self.assertRaisesRegex(ValueError, 'decode failed'):
                    ue_ondevice.decode(str(romfs), 'synthetic-main', out, allow_empty=True, source_identity=True)


if __name__ == '__main__': unittest.main()
