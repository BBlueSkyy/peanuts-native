"""Both registered FighterZ builds use the existing multiversion integrity gates."""
import importlib.util
import hashlib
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
assert spec is not None and spec.loader is not None
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class FighterZVersions(unittest.TestCase):
    def setUp(self):
        self.g = game.load('0100A250097F0000')

    def test_original_version_snapshots_are_unchanged(self):
        # These are the byte-identical snapshots retained by the 0.1.10 merge.
        expected = {
            'v0/game.tsv': 'a27d76ceca1576c97963a8be085db7ed225b7bfb542c530d6eab3cc80f9ce75f',
            'v0/shader_facts.tsv': '2422b8ecc44f435a323bd218ade12f15a3d0fc3c245b1daa9d75bed9d5a3a36d',
            'v0/shader_map.tsv': 'e6d2d823ea825ddc1f8f040b5a64a09a8a8b0d5a4f79643deda06804b8052057',
            'v0/shader_pairs.tsv': 'e04336c146d70a84b2142dcf5d5d1f950baf44f7b6ecd40078f0afddfab4ff31',
            'v1703936/game.tsv': '9aac793e33fedbeae7034bcd6ecb561cadafe1b70024299b5a5403c3e8719a28',
            'v1703936/pso_pairs.tsv': 'f7ff7877621c87f2aad2cfbdd8d307f55c6b02161dd3e80adb19a3eb2f668d57',
            'v1703936/shader_facts.tsv': '2422b8ecc44f435a323bd218ade12f15a3d0fc3c245b1daa9d75bed9d5a3a36d',
            'v1703936/shader_map.tsv': 'f845edd16859b11533c2bef47083df96fd516a4390c55d2cec12d0510759dab8',
            'v1703936/shader_pairs.tsv': '781ebdfc4f0d7734a08d88d76c84e94af396df4b42f65c366744bd1b073dc7b3',
        }
        directory = self.g.dir / 'versions'
        for path, digest in expected.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((directory / path).read_bytes()).hexdigest(), digest)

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
