"""Both registered FighterZ builds use the existing multiversion integrity gates."""
import importlib.util
import hashlib
import os
import re
import struct
import sys
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
os.environ.setdefault('DM_GAME', '0100A250097F0000')
sys.path.insert(0, str(REPO / 'dm/games'))
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import game
import shader_split
import uepak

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

    def test_targeted_files_follow_each_builds_actual_paks(self):
        files = [(name, 'RED/Content/Paks/' + name) for name in ('pakchunk0-Switch.pak', 'pakchunk1-Switch.pak')]
        for version in ('v0', 'v1703936'):
            with self.subTest(version=version), patch.object(shader_split, 'GAME', self.g), patch.object(
                    shader_split, 'build_id', return_value=self.g.builds()[version]['main']):
                rows = [l.split('\t') for l in (self.g.dir / 'versions' / version / 'shader_map.tsv').read_text().splitlines()[3:]]
                wanted = {r[4].split('#')[0][1:] for r in rows}
                self.assertEqual(shader_split.profile_files(files, ['main'], version), (wanted, None))

    def test_targeted_members_include_relocated_shared_shaders(self):
        files = [(name, 'RED/Content/Paks/' + name) for name in ('pakchunk0-Switch.pak', 'pakchunk1-Switch.pak')]
        for version in ('v0', 'v1703936'):
            with self.subTest(version=version), patch.object(shader_split, 'GAME', self.g):
                rows = [l.split('\t') for l in (self.g.dir / 'versions' / version / 'shader_map.tsv').read_text().splitlines()[3:]]
                wanted = {}
                for row in rows:
                    pak, member, _ = row[4][1:].split('#')
                    wanted.setdefault(pak, set()).add(member)
                # Use only observed per-version locations; the union keeps the base's first appearance.
                self.assertEqual(shader_split.ue_map_entries(files, version=version), wanted)


@unittest.skipUnless(os.environ.get('DBFZ_SPLIT_DIR'), 'set DBFZ_SPLIT_DIR to the previously extracted real split')
class FighterZRealPayloads(unittest.TestCase):
    """Optional private corpus: verify bytes without committing any game payload.

    Only code/control pairs survived in split.zip. The LSLG serialization headers
    and zlib envelopes below are reconstructed; this does not test the original
    PAK or NSP decompression, which needs the original container bytes.
    """
    def test_all_real_records_keep_the_original_keys_and_tables(self):
        g = game.load('0100A250097F0000')
        source = Path(os.environ['DBFZ_SPLIT_DIR'])
        snapshot = g.dir / 'versions/v1703936'
        self.assertEqual((source / 'shader_map.tsv').read_bytes(), (snapshot / 'shader_map.tsv').read_bytes())
        rows = [l.split('\t') for l in (source / 'shader_map.tsv').read_text().splitlines()[3:]]
        by_location = {(r[0], int(r[1])): r for r in rows}
        tags = {'compute': ('cs', b'SC'), 'geometry': ('gs', b'SG'), 'pixel': ('ps', b'SP'), 'vertex': ('vs', b'SV')}
        found = shader_split.Shaders()
        for path in (source / 'pkg').glob('*.bin'):
            data = path.read_bytes()
            offsets = [m.start() for m in re.finditer(b'BTCDBTCD', data)] + [len(data)]
            for index, (start, end) in enumerate(zip(offsets, offsets[1:])):
                row = by_location[(path.name, index)]
                item = data[start:end]
                nc, nk = struct.unpack_from('<II', item, 0x28)
                code, ctl = item[0x38:0x38 + nk], item[0x38 + nk:0x38 + nk + nc]
                stage, tag = tags[row[2]]
                self.assertEqual(shader_split.skey(ctl, code), row[3], row[4])
                self.assertIsNone(shader_split.check(row[4], stage, ctl, code))
                record = b'LSLG' + tag + bytes(24) + struct.pack('<I', nk) + code + struct.pack('<I', nc) + ctl
                self.assertEqual(uepak.lslg(record), (tag.decode(), ctl, code), row[4])
                compressed = zlib.compress(record)
                out = []
                shader_split.ue_inline_shaders(struct.pack('<I', len(compressed)) + compressed, 'reconstructed', out)
                self.assertEqual([(s, c, k) for _, s, c, k in out], [(stage, ctl, code)], row[4])
                found.append((row[4], stage, ctl, code))
        self.assertEqual(len(found.uniq), 12545)
        self.assertIn('7b1787d81399d59b', found.uniq)  # recorded at GlobalShaderCache #UE316
        with patch.object(shader_split, 'GAME', g), patch.dict(os.environ, {'DM_SPLIT_STREAM': '0'}):
            output = shader_split.split_tables([('real-payloads', found.uniq, set(), {})], [], [], [], 1, None, {}, None)
            self.assertIsNone(shader_split.profile_differs(output, True, True, 'v1703936'))
        expected_map = (snapshot / 'shader_map.tsv').read_text().replace('_other.bin', '_red.bin')
        self.assertEqual(shader_split.tables_data(output['map']), shader_split.tables_data(expected_map))
        for field, name in (('facts', 'shader_facts.tsv'), ('pairs', 'shader_pairs.tsv'), ('pso', 'pso_pairs.tsv')):
            self.assertEqual(shader_split.tables_data(output[field]), shader_split.tables_data((snapshot / name).read_text()))


if __name__ == '__main__':
    unittest.main()
