#!/usr/bin/env python3
"""Partial maps are required minima; a complete scan supplies its private tables."""
import importlib.util
import os
from pathlib import Path
import tempfile
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('partial_profile', ROOT / 'dm/peanuts/reuse/partial_profile.py')
assert spec is not None and spec.loader is not None
partial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(partial)


def table(*keys):
    return '# map\npackage\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'ps_test.bin\t{i}\tpixel\t{k}\t/file#UE3@{i:x}\n' for i, k in enumerate(keys))


class PartialProfileTests(unittest.TestCase):
    def test_superset_and_actual_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile, split = root / 'profiles/01003DD00D658000', root / 'job/split'
            profile.mkdir(parents=True); split.mkdir(parents=True)
            (profile / 'game.tsv').write_text('shader_coverage\tpartial\n')
            (profile / 'shader_map.tsv').write_text(table('a' * 16))
            for name in ('shader_seen.tsv', 'vk_delta.tsv'):
                (profile / name).write_text('stale selection or stamp')
            for name in partial.TABLES:
                (split / name).write_text(table('a' * 16, 'b' * 16) if name == 'shader_map.tsv' else '# new tables\n')
            result = partial.derive(profile, split) / profile.name
            self.assertEqual(partial.keys(result / 'shader_map.tsv'), {'a' * 16: 'pixel', 'b' * 16: 'pixel'})
            for name in partial.TABLES:
                self.assertEqual((result / name).read_bytes(), (split / name).read_bytes())
            self.assertFalse((result / 'shader_seen.tsv').exists())
            self.assertFalse((result / 'vk_delta.tsv').exists())
            # A retry replaces the derived metadata, including changed pairs.
            (split / 'shader_pairs.tsv').write_text('# changed\n')
            partial.derive(profile, split)
            self.assertEqual((result / 'shader_pairs.tsv').read_text(), '# changed\n')
            for bad in (table('b' * 16), table(), table('a' * 16).replace('pixel', 'vertex')):
                (split / 'shader_map.tsv').write_text(bad)
                with self.assertRaises(ValueError):
                    partial.derive(profile, split)

    def test_bad_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'map.tsv'
            for bad in ('broken', table('z' * 16), table('a' * 16, 'a' * 16)):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    partial.keys(path)

    def test_environment_restored_after_failure(self):
        before = os.environ.get('DM_GAMES_DIR')
        with self.assertRaises(RuntimeError):
            with partial.environment(DM_GAMES_DIR='temporary', PN_TEST_PARTIAL='1'):
                self.assertEqual(os.environ['DM_GAMES_DIR'], 'temporary')
                raise RuntimeError('stop')
        self.assertEqual(os.environ.get('DM_GAMES_DIR'), before)
        self.assertNotIn('PN_TEST_PARTIAL', os.environ)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class PartialProfileJavaTests(unittest.TestCase):
    def test_prepare_gate_requires_sample_keys_and_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = [ROOT / 'android/app/src' / part / 'java/dev/peanuts/build' / name for part, name in (
                ('main', 'PartialShaders.java'), ('jvmtest', 'PartialShadersJvmTest.java'))]
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, *map(str, files)], check=True)
            subprocess.run(['java', '-cp', tmp, 'dev.peanuts.build.PartialShadersJvmTest'], check=True)


if __name__ == '__main__':
    unittest.main()
