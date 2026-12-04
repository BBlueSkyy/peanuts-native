"""Targeted UE scans use the active build's members, including moved shared keys."""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_uepak_lslg import record, ss

REPO = Path(__file__).resolve().parents[3]
GAME = '0100F00DF00C0000'
VERSIONS = ('v0', 'v1703936')
TABLES = ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')


def cache(seed):
    rec, _, _ = record()
    data = bytearray(rec); data[34 + 0xf8:34 + 0x100] = struct.pack('<Q', seed)
    packed = zlib.compress(data)
    return struct.pack('<I', len(packed)) + packed


def pak(path, members):
    def fstr(s):
        text = s.encode() + b'\0'
        return struct.pack('<i', len(text)) + text
    data, index = b'', fstr('../../../') + struct.pack('<i', len(members))
    for name, raw in members.items():
        comp = zlib.compress(raw); at = len(data)
        entry = struct.pack('<qqqi', at, len(comp), len(raw), 1) + hashlib.sha1(comp).digest()
        entry += struct.pack('<iqqBI', 1, at + 73, at + 73 + len(comp), 0, 0x10000)
        data += entry + comp
        index += fstr(name) + entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data + index + struct.pack('<BIIQQ', 0, ss.uepak.PAK_MAGIC, 4, len(data), len(index)) + hashlib.sha1(index).digest())


class UeVersions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = self.root / 'profiles' / GAME; self.profile.mkdir(parents=True)
        config = f'title_id\t{GAME}\nname\tSynthetic UE\nshader_note\tSynthetic UE shaders\nshader_versions\t{" ".join(VERSIONS)}\nshader_groups\t/Game/=game\n'
        for n, v in enumerate(VERSIONS):
            build = bytes([n + 1]) * 16
            config += f'build\t{v}\t1.{n}\tmain={build.hex()}\n'
            main = self.root / v / 'exefs/main'; main.parent.mkdir(parents=True)
            main.write_bytes(b'NSO0' + bytes(0x3c) + build + bytes(0xb0))
        (self.profile / 'game.tsv').write_text(config)
        self.rel = 'Game/Content/Paks/'
        pak(self.root / VERSIONS[0] / 'romfs' / self.rel / 'pakchunk0-Switch.pak',
            {'Engine/GlobalShaderCache.bin': cache(1), 'Game/Shared.uexp': cache(2)})
        pak(self.root / VERSIONS[1] / 'romfs' / self.rel / 'pakchunk0-Switch.pak',
            {'Engine/GlobalShaderCache.bin': cache(1), 'Game/New.uexp': cache(3)})
        pak(self.root / VERSIONS[1] / 'romfs' / self.rel / 'pakchunk1-Switch.pak',
            {'Game/Shared.uexp': cache(2)})
        union, _ = self.split('union', VERSIONS)
        for table in TABLES: shutil.copyfile(union / table, self.profile / table)
        for version in VERSIONS:
            full, _ = self.split(version, [version])
            snapshot = self.profile / 'versions' / version; snapshot.mkdir(parents=True)
            for table in TABLES: shutil.copyfile(full / table, snapshot / table)

    def split(self, name, versions, targeted=False):
        out = self.root / 'out' / name
        env = {k: v for k, v in os.environ.items() if not k.startswith('DM_SPLIT_')}
        env.update(DM_GAME=GAME, DM_GAMES_DIR=str(self.root / 'profiles'), J='1')
        if targeted: env['DM_SPLIT_TARGETED'] = '1'
        r = subprocess.run([sys.executable, REPO / 'dm/gfx/tools/shader_split.py',
                            ','.join(str(self.root / v / 'romfs') for v in versions),
                            ','.join(str(self.root / v / 'exefs/main') for v in versions),
                            out / 'pkg', *[out / t for t in TABLES]], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return out, r.stdout

    def test_each_build_matches_its_full_scan_without_fallback(self):
        for version in VERSIONS:
            with self.subTest(version=version):
                out, said = self.split(version + '-targeted', [version], True)
                self.assertNotIn('not taken', said)
                self.assertNotIn('[RED]', said)
                self.assertIn('its tables match the profile for ' + version, said)
                full = self.root / 'out' / version
                for table in TABLES: self.assertEqual((out / table).read_bytes(), (full / table).read_bytes())
                for file in (full / 'pkg').iterdir(): self.assertEqual((out / 'pkg' / file.name).read_bytes(), file.read_bytes())

    def test_changed_version_locations_invalidate_old_scan_results(self):
        with patch.dict(os.environ, {'DM_GAMES_DIR': str(self.root / 'profiles')}):
            profile = ss._game.load(GAME)
        with patch.object(ss, 'GAME', profile):
            directory = str(self.root / 'resume')
            digest = ss.scan_digest([], [])
            before = ss.ScanCache(directory, digest)
            before.add(0, [('member', {}, set(), {})]); before.flush()
            self.assertIsNotNone(ss.ScanCache(directory, digest).cached(0, 1))
            snapshot = self.profile / 'versions' / VERSIONS[1] / 'shader_map.tsv'
            snapshot.write_text(snapshot.read_text().replace('Shared.uexp', 'Moved.uexp'))
            changed = ss.scan_digest([], [])
            self.assertNotEqual(digest, changed)
            self.assertIsNone(ss.ScanCache(directory, changed).cached(0, 1))


if __name__ == '__main__':
    unittest.main()
