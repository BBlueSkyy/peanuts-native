"""An experimental survey must not constrain a complete local shader library."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/peanuts/reuse'), str(REPO / 'dm/games')]
import full_scan  # pyright: ignore[reportMissingImports] # loaded from the explicit reuse path; included in the APK
import game


class FullScan(unittest.TestCase):
    def test_extra_shaders_and_pairs_are_all_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source' / '010044700DEB0000'; source.mkdir(parents=True)
            (source / 'game.tsv').write_text('title_id\t010044700DEB0000\nshader_scan\tfull\n')
            (source / 'shader_seen.tsv').write_text('old-subset\n')
            (source / 'vk_delta.tsv').write_text('old-manifest\n')
            scan = root / 'scan'; (scan / 'pkg').mkdir(parents=True)
            for table in full_scan.TABLES:
                (scan / table).write_text('package\tindex\tstage\tdm_ctl_sha16\tsource\nnew\t0\tvertex\t0123456789abcdef\t/complete.forge\n')
            local = full_scan.make_profile(game.load(str(source)), scan / 'pkg', root / 'local')
            for table in full_scan.TABLES: self.assertEqual((local / table).read_bytes(), (scan / table).read_bytes())
            self.assertFalse((local / 'shader_seen.tsv').exists())
            self.assertFalse((local / 'vk_delta.tsv').exists())
            self.assertNotIn('shader_scan', (local / 'game.tsv').read_text())
            previous = os.environ.get('DM_GAME')
            with full_scan.environment(local): self.assertEqual(game.load().dir, local)
            self.assertEqual(os.environ.get('DM_GAME'), previous)
            # Changing the split changes the actual profile inputs on the next resume.
            (scan / 'shader_pairs.tsv').write_text('0123456789abcdef\tfedcba9876543210\n')
            full_scan.make_profile(game.load(str(source)), scan / 'pkg', root / 'local')
            self.assertEqual((local / 'shader_pairs.tsv').read_text(), '0123456789abcdef\tfedcba9876543210\n')

    def test_missing_or_empty_tables_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'source'; source.mkdir()
            (source / 'game.tsv').write_text('shader_scan\tfull\n')
            with self.assertRaises(ValueError): full_scan.make_profile(game.load(str(source)), root / 'pkg', root / 'local')
            for name in full_scan.TABLES: (root / name).write_text('# empty\n')
            with self.assertRaises(ValueError): full_scan.make_profile(game.load(str(source)), root / 'pkg', root / 'local')


if __name__ == '__main__': unittest.main()
