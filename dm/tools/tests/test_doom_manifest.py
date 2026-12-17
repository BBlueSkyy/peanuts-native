"""The imported DOOM update manifest must reach the launcher's existing parser."""
from pathlib import Path
import unittest

from peanuts.tests.test_profile_manifest import decode

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / 'dm/games/0100416004C00000/pso_manifest.tsv'


class DoomManifest(unittest.TestCase):
    def test_update_manifest_produces_usable_programs(self):
        # Measured against all 863 stages of the owner's v327680 extraction.
        programs = decode(MANIFEST)
        self.assertEqual(len(programs), 120 * 64)
        self.assertNotIn(bytes.fromhex('767b18d94c90349a'), programs)
        self.assertNotIn(bytes.fromhex('228e228908c36873'), programs)


if __name__ == '__main__': unittest.main()
