"""Complete PAK planning and inline shader reads, with synthetic records only."""
import contextlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
import zlib

from test_uepak_deleted import pak, ss
from test_uepak_lslg import record

REPO = Path(__file__).resolve().parents[3]


class ArkPrepare(unittest.TestCase):
    def setUp(self):
        import game
        self.policy = mock.patch.object(ss, 'GAME', game.load(str(REPO / 'dm/games/0100D4A00B284000')))
        self.policy.start()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.policy.stop)
        def close_paks():
            for pak in ss._PAKS.values():
                if hasattr(pak, 'f'): pak.f.close()
            ss._PAKS.clear()
        self.addCleanup(close_paks)

    def test_v11_scans_materials_beyond_global_cache(self):
        import lz4.block
        blob, _, _ = record()
        z = zlib.compress(blob)
        lz = lz4.block.compress(blob, store_size=False)
        files = {
            'Engine/GlobalShaderCache-GLSL_SWITCH.bin': struct.pack('<I', len(z)) + z,
            'ShooterGame/Content/Materials/First.uexp': struct.pack('<I', len(blob)) + blob,
            'ShooterGame/Content/Maps/Island.uexp': struct.pack('<I', len(lz)) + lz + struct.pack('<IB', len(blob), 5),
        }
        p = self.root / 'ShooterGame-Switch.pak'
        pak(p, files, mount='../../../')
        jobs, taken = ss.ue_legacy_jobs([(str(p), p.name)])
        self.assertEqual(taken, {str(p)})
        self.assertEqual({n for _, _, (_, names, *_) in jobs for n in names}, set(files))
        out = []
        for path, rel, (_, names, *key) in jobs:
            self.assertIsNone(ss.ue_legacy_shaders(path, rel, names, out, *key))
        self.assertEqual(len(out), 3)
        self.assertTrue(any('Materials/First.uexp#UE' in row[0] for row in out))
        self.assertTrue(any('Maps/Island.uexp#UE' in row[0] for row in out))

    def test_unreadable_pak_classification_fails_closed(self):
        p = self.root / 'ShooterGame-Switch.pak'
        p.write_bytes(b'truncated')
        with self.assertRaisesRegex(SystemExit, 'cannot classify pak'):
            ss.ue_legacy_jobs([(str(p), p.name)])

    def test_global_cache_subset_cannot_be_prepared_as_complete_game(self):
        with self.assertRaisesRegex(SystemExit, 'cache subset is not the game inventory'):
            ss.require_scan_source([('global.bin', 'Engine/GlobalShaderCache-GLSL_SWITCH.bin')])
        ss.require_scan_source([('effective.pak', ss.GAME.get('romfs_marker'))])

    def test_unreadable_entry_index_fails_closed(self):
        p = self.root / 'ShooterGame-Switch.pak'
        pak(p, {'Engine/GlobalShaderCache.bin': b'stored', 'Materials/A.uexp': b'stored'})
        with mock.patch.object(ss.uepak.Pak, 'entry', side_effect=ValueError('bad entry offset')):
            with self.assertRaisesRegex(SystemExit, 'cannot enumerate pak'):
                ss.ue_legacy_jobs([(str(p), p.name)])

    def test_member_read_failure_prevents_partial_tables(self):
        def broken(): raise OSError('short read in material block')
        with contextlib.redirect_stdout(io.StringIO()):
            extra = ss.ue_packages([('/Materials/A.uexp', broken)], [])
        self.assertEqual(extra[0], 'unreadable')
        with self.assertRaisesRegex(SystemExit, 'full shader scan has 1 unreadable'):
            ss.write_outputs({'bad': [extra[1]]}, str(self.root / 'pkg'), None, None, None, None)
        self.assertFalse((self.root / 'pkg').exists())

    def test_profile_has_only_required_update_and_survey(self):
        g = ss.GAME
        self.assertEqual(set(g.builds()), {'v1114112'})
        self.assertEqual(g.get('require_base_update'), g.get('package'))
        self.assertEqual(g.words('modules'), ['main', 'subsdk0', 'sdk'])
        self.assertEqual(g.int('sys_resource'), 80 << 20)
        self.assertEqual(g.int('address_space'), 39)
        self.assertEqual(g.get('shader_scan'), 'full')
        self.assertFalse(g.values('shader_versions'))
        rows = [r.split('\t') for r in g.table('shader_map.tsv').read_text().splitlines() if r.startswith(('cs_', 'vs_', 'ps_', 'gs_'))]
        self.assertEqual(len({r[3] for r in rows}), 1533)
        self.assertTrue(all('/Engine/GlobalShaderCache-' in r[4] for r in rows))


if __name__ == '__main__': unittest.main()
