"""Both registered FighterZ builds use the existing multiversion integrity gates."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
os.environ.setdefault('DM_GAME', '0100A250097F0000')
sys.path.insert(0, str(REPO / 'dm/games'))
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import game
import shader_split

spec = importlib.util.spec_from_file_location('dbfz_pack_android', REPO / 'scripts/pack_android.py')
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class FighterZVersions(unittest.TestCase):
    def setUp(self):
        self.g = game.load('0100A250097F0000')

    def test_build_ids_and_shader_membership(self):
        expected = {
            'v0': (10679, 'af996c8a822d1e8b902d91ed4019852d'),
            'v1703936': (12545, '39adb54619956c8e93d3a37777f32ece'),
        }
        want = {c[3] for l in self.g.table('shader_map.tsv').read_text().splitlines()
                if len(c := l.split('\t')) > 4 and c[0].endswith('.bin')}
        for version, (count, build_id) in expected.items():
            with self.subTest(version=version):
                snapshot = self.g.dir / 'versions' / version
                rows = [l.split('\t') for l in (snapshot / 'shader_map.tsv').read_text().splitlines()[3:]]
                keys = {c[3] for c in rows}
                self.assertEqual(len(keys), count)
                self.assertEqual(self.g.builds()[version]['main'], build_id)
                self.assertEqual(want - packer.other_version_keys(self.g, int(version[1:])), keys)
                self.assertEqual(packer.may_lack(self.g, int(version[1:])), want - keys)

    def test_targeted_scan_and_pairs_match_each_original_table(self):
        for version in ('v0', 'v1703936'):
            with self.subTest(version=version):
                d = self.g.dir / 'versions' / version
                text = (d / 'shader_map.tsv').read_text().replace('_other.bin', '_red.bin')
                t = {'rows': [l.split('\t') for l in text.splitlines()[3:]], 'map': text,
                     'facts': (d / 'shader_facts.tsv').read_text(),
                     'pairs': (d / 'shader_pairs.tsv').read_text(), 'pso': None}
                with patch.object(shader_split, 'GAME', self.g):
                    self.assertIsNone(shader_split.profile_differs(t, True, False, version))
                    # A missing shader of this same version must still be rejected.
                    victim = t['rows'].pop()
                    t['map'] = '\n'.join(l for l in text.splitlines() if victim[3] not in l) + '\n'
                    self.assertIsNotNone(shader_split.profile_differs(t, True, False, version))


if __name__ == '__main__':
    unittest.main()
