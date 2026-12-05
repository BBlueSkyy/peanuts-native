"""MK11 preserves independently verified shader inputs for each registered build."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from collections import Counter

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'dm/games'), str(ROOT / 'dm/gfx/tools')]
os.environ.setdefault('DM_GAME', '0100F2200C984000')
import game
import shader_split as split


def rows(path):
    return [c for line in path.read_text().splitlines() if len(c := line.split('\t')) > 4 and c[0].endswith('.bin')]


class MK11Versions(unittest.TestCase):
    def setUp(self):
        self.g = game.load('0100F2200C984000')

    def test_counts_stages_union_and_shared_keys(self):
        a = rows(self.g.dir / 'versions/v0/shader_map.tsv')
        b = rows(self.g.dir / 'versions/v1703936/shader_map.tsv')
        am, bm = {r[3]: r for r in a}, {r[3]: r for r in b}
        self.assertEqual(len(a), len(am)); self.assertEqual(len(b), len(bm))
        self.assertEqual(Counter(r[2] for r in a), dict(vertex=6212, pixel=26082, compute=702, domain=106, hull=116))
        self.assertEqual(Counter(r[2] for r in b), dict(vertex=11875, pixel=63739, compute=972, domain=152, hull=127))
        self.assertEqual(len(am.keys() & bm.keys()), 2216)
        self.assertEqual({r[3] for r in rows(self.g.table('shader_map.tsv'))}, am.keys() | bm.keys())
        self.assertTrue(all(am[k][2] == bm[k][2] for k in am.keys() & bm.keys()))
        self.assertEqual(self.g.builds()['v0']['main'], 'b87694bcc4e7c77e317111e82edd8266')
        self.assertEqual(self.g.builds()['v1703936']['main'], '4f7ab1a3eefc7eb20413936e8e37c2e9')

    def test_historical_tables_stay_byte_identical(self):
        provenance = json.loads(self.g.table('historical-provenance.json').read_text())
        for name, digest in provenance['files'].items():
            if name == 'README.md': continue
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((self.g.dir / 'versions/v1703936' / name).read_bytes()).hexdigest(), digest)

    def test_exact_tables_reject_missing_shader_facts_pairs_and_locations(self):
        for version in ('v0', 'v1703936'):
            d = self.g.dir / 'versions' / version
            t = {key: (d / name).read_text() for key, name in
                 [('map', 'shader_map.tsv'), ('facts', 'shader_facts.tsv'), ('pairs', 'shader_pairs.tsv'), ('pso', 'pso_pairs.tsv')]}
            with self.subTest(version=version), patch.object(split, 'GAME', self.g):
                self.assertIsNone(split.profile_differs(t, True, True, version))
                for key in ('map', 'facts', 'pairs'):
                    bad = dict(t); bad[key] = '\n'.join(t[key].splitlines()[:-1]) + '\n'
                    self.assertIsNotNone(split.profile_differs(bad, True, True, version))
                bad = dict(t); bad['map'] = t['map'].replace('#UE3@', '#UE3@f', 1)
                self.assertIsNotNone(split.profile_differs(bad, True, True, version))
                self.assertIsNotNone(split.profile_differs(t, True, True, None))

    def test_missing_own_version_shaders_are_never_optional(self):
        spec = importlib.util.spec_from_file_location('mk11_packer', ROOT / 'scripts/pack_android.py')
        assert spec is not None and spec.loader is not None
        packer = importlib.util.module_from_spec(spec); spec.loader.exec_module(packer)
        union = {r[3] for r in rows(self.g.table('shader_map.tsv'))}
        for version in ('v0', 'v1703936'):
            own = {r[3] for r in rows(self.g.dir / 'versions' / version / 'shader_map.tsv')}
            with self.subTest(version=version):
                allowed = packer.may_lack(self.g, int(version[1:]))
                self.assertEqual(allowed, union - own)
                self.assertFalse(allowed & own)
        self.assertFalse(packer.may_lack(self.g, 65536))

    def test_targeted_sources_use_actual_build_and_version_locations(self):
        for version in ('v0', 'v1703936'):
            locations = rows(self.g.dir / 'versions' / version / 'shader_map.tsv')
            files = {r[4].split('#')[0].lstrip('/') for r in locations}
            files.update(line for line in (self.g.dir / 'versions' / version / 'shader_files.tsv').read_text().splitlines() if not line.startswith('#'))
            inputs = [(name, name) for name in files]
            with self.subTest(version=version), patch.object(split, 'GAME', self.g), patch.object(
                    split, 'build_id', return_value=self.g.builds()[version]['main']):
                self.assertEqual(split.single_shader_version(['main']), version)
                selected, error = split.profile_files(inputs, ['main'], version)
                self.assertIsNone(error); self.assertEqual(selected, files)
            with patch.object(split, 'GAME', self.g), patch.object(split, 'build_id', return_value='f' * 32):
                self.assertIsNotNone(split.profile_files(inputs, ['main'], version)[1])


if __name__ == '__main__':
    unittest.main()
