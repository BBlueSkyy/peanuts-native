"""Keep the supplied union intact while each installed version prepares independently."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/games'))
import game

PROFILE = REPO / 'dm/games/01006C600E46E000'


class SamuraiJack(unittest.TestCase):
    def test_official_tables_are_preserved_byte_for_byte(self):
        hashes = {
            'shader_map.tsv': '642d1e21e2301b77b7ff93f2eb29010ca79b8eb6f118901aa6b26e6bf4c06fbe',
            'shader_facts.tsv': '04db8537197202f9f1950a77932916816d83cce07865a0d50c6b63fc89f68e9f',
            'shader_pairs.tsv': 'adb0f8e5abee7c71fc85924d782f43995c5f48aa91d01ee55f70c659fb2cc087',
            'pso_pairs.tsv': 'f7ff7877621c87f2aad2cfbdd8d307f55c6b02161dd3e80adb19a3eb2f668d57',
            'shader_files.tsv': 'dba0b125c5bfc1d32b294f704ddf81a00dca284ba7fe82324a9686bdcb952a2c',
        }
        for name, sha in hashes.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((PROFILE / name).read_bytes()).hexdigest(), sha)

    def test_inventory_facts_and_pairs_cover_the_union(self):
        rows = [r.split('\t') for r in (PROFILE / 'shader_map.tsv').read_text().splitlines()
                if r.startswith(('ps_', 'vs_', 'cs_', 'gs_'))]
        stages = {r[3]: r[2] for r in rows}
        self.assertEqual(len(rows), len(stages))
        self.assertEqual(Counter(stages.values()), dict(pixel=40340, vertex=4142, compute=914, geometry=72))
        facts = dict(r.split('\t', 1) for r in (PROFILE / 'shader_facts.tsv').read_text().splitlines() if r and not r.startswith('#'))
        self.assertEqual(set(facts), {k for k, stage in stages.items() if stage == 'compute'})
        for value in facts.values():
            self.assertEqual(len(json.loads(value)['local']), 3)
        pairs = [r.split('\t') for r in (PROFILE / 'shader_pairs.tsv').read_text().splitlines() if r and not r.startswith('#')]
        self.assertEqual({v for v, _ in pairs}, {k for k, stage in stages.items() if stage == 'vertex'})
        self.assertTrue(all(stages[p] == 'pixel' for _, p in pairs))

    def test_both_builds_use_installed_version_full_scan_without_absence_filters(self):
        g = game.load(str(PROFILE))
        self.assertEqual(set(g.builds()), {'v0', 'v196608'})
        self.assertEqual(g.get('package'), 'v196608')
        self.assertEqual(g.get('shader_versions'), 'v0 v196608')
        self.assertEqual(g.get('shader_scan'), 'full')
        self.assertEqual(g.words('modules'), ['main', 'subsdk0', 'sdk'])
        self.assertEqual(g.int('sys_resource'), 64 << 20)
        self.assertEqual(g.int('address_space'), 39)
        for name in ('shader_optional.tsv', 'shader_seen.tsv', 'pso_pairs_optional.tsv', 'patches.tsv'):
            self.assertFalse((PROFILE / name).exists())


if __name__ == '__main__':
    unittest.main()
