"""Kao 1.5 policy and official optional-key subsets; no game files or shader translation."""
from collections import Counter
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'dm/games')); sys.path.insert(0, str(ROOT / 'dm/gfx/tools')); sys.path.insert(0, str(ROOT / 'dm/tools'))
sys.path.insert(0, str(ROOT / 'scripts'))
import game  # noqa: E402
import recommend  # noqa: E402
from dm.tools.tests.test_split_path_list import ss  # noqa: E402
import ue_ondevice  # noqa: E402
import pack_android  # noqa: E402

ID = '0100956016464000'
PROFILE = ROOT / 'dm/games' / ID


class KaoProfile(unittest.TestCase):
    def test_version_pipeline_policy_and_frame_modes(self):
        p = game.load(ID)
        self.assertEqual(set(p.builds()), {'v196608', 'v327680'})
        self.assertEqual(p.get('package'), 'v327680')
        self.assertEqual(game.required_updates(p), ['v196608', 'v327680'])
        self.assertEqual(p.builds()['v196608']['main'], 'f5b7b4175e432e46f25ccd6c2b8bcb37')
        self.assertEqual(p.get('fps_target'), '30')
        self.assertEqual(p.get('fps_modes'), '30,60')
        self.assertEqual(p.get('address_space'), '39')
        self.assertEqual(p.get('sys_resource'), '0x5000000')
        self.assertEqual(p.values('recommend'), [['any', 'pso_async=off']])
        self.assertEqual([g.id for g in game.all_games() if g.get('ue_dlc_shaders', 'off') == 'on'], [ID])
        self.assertEqual([g.id for g in game.all_games() if g.get('ue_shader_duplicates', 'first') == 'last'], [ID])
        header = game.header(p)
        self.assertIn('#define DM_GAME_FPS_TARGET 30', header)
        self.assertIn('#define DM_GAME_BASELINE 3u', header)
        recommend.check_row(p, p.values('recommend')[0])

    def test_all_official_dlc_subsets_and_missing_required_key(self):
        tables = {name: (PROFILE / name).read_text() for name in ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')}
        rows = [line.split('\t') for line in tables['shader_map.tsv'].splitlines() if line.split('\t')[0].endswith('.bin')]
        keys = {r[3] for r in rows}
        labels = dict(line.split('\t', 1) for line in (PROFILE / 'shader_optional.tsv').read_text().splitlines() if line and not line.startswith('#'))
        self.assertEqual(len(rows), 19543); self.assertEqual(len(keys), 19543)
        self.assertEqual(Counter(labels.values()), {'VIP only': 22, 'Yooka X Kao only': 22})
        self.assertTrue(set(labels) <= keys); self.assertEqual(len(keys - labels.keys()), 19499)
        with patch.object(ss, 'GAME', game.load(ID)):
            for version, count in [('v196608', 19321), ('v327680', 19433)]:
                snapshot = PROFILE / 'versions' / version
                own = {name: (snapshot / name).read_text() for name in tables}
                own_rows = [line.split('\t') for line in own['shader_map.tsv'].splitlines() if line.split('\t')[0].endswith('.bin')]
                own_keys = {r[3] for r in own_rows}
                self.assertEqual(len(own_keys), count)
                self.assertTrue(own_keys <= keys)
                self.assertEqual(pack_android.may_lack(game.load(ID), int(version[1:])), (keys - own_keys) | set(labels))
                variants = (set(),) if version == 'v196608' else (set(), {'VIP only'}, {'Yooka X Kao only'}, set(labels.values()))
                for installed in variants:
                    absent = {k for k, name in labels.items() if name not in installed}
                    def output(missing):
                        text = {name: ss.absent_tables(name, value, missing) for name, value in own.items()}
                        return dict(rows=[r for r in own_rows if r[3] not in missing], map=text['shader_map.tsv'], facts=text['shader_facts.tsv'], pairs=text['shader_pairs.tsv'], pso=text['pso_pairs.tsv'])
                    with self.subTest(version=version, installed=installed):
                        self.assertIsNone(ss.profile_differs(output(absent), True, True, version=version))
                        missing = absent | {min(own_keys - labels.keys())}
                        self.assertIsNotNone(ss.profile_differs(output(missing), True, True, version=version))

    def test_exact_update_policy_for_folders_and_direct_inputs(self):
        from types import SimpleNamespace
        p = game.load(ID)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            versions = {v: root / f'updates/{v}' for v in (196608, 327680, 65536)}
            base = root / 'base/exefs/main.npdm'; base.parent.mkdir(parents=True); base.touch()
            for version in (196608, 327680, 65536):
                (root / f'updates/{version}/romfs').mkdir(parents=True)
            for version in (196608, 327680):
                pack_android.require_base_update(p, root, versions, version)
            for version in (0, 65536):
                with self.assertRaises(pack_android.Error):
                    pack_android.require_base_update(p, root, versions, version)
            base.unlink()
            with self.assertRaises(pack_android.Error):
                pack_android.require_base_update(p, root, versions, 196608)
            base.touch(); (root / 'updates/196608/romfs').rmdir()
            with self.assertRaises(pack_android.Error):
                pack_android.require_base_update(p, root, versions, 196608)
            a, b = root / 'base.nsp', root / 'update.nsp'; a.touch(); b.touch()
            direct = SimpleNamespace(base=str(a), update=str(b), version=196608)
            with patch.object(pack_android.pack_dump, 'is_direct', return_value=True), patch.object(pack_android.pack_dump, '_direct_manifest', return_value=direct):
                pack_android.require_base_update(p, root, versions, 196608)
                with self.assertRaises(pack_android.Error):
                    pack_android.require_base_update(p, root, versions, 327680)
                a.unlink()
                with self.assertRaises(pack_android.Error):
                    pack_android.require_base_update(p, root, versions, 196608)
        self.assertEqual(game.required_updates(game.load('0100D4A00B284000')), ['v1114112'])
        for profile in game.all_games():
            if profile.id != ID:
                self.assertEqual(game.required_updates(profile), profile.words('require_base_update', ''), profile.id)

    def test_required_update_list_rejects_invalid_or_unregistered_versions(self):
        p = game.load(ID)
        for value in ('v0 v327680', 'v196608 v196608 v327680', 'v327680', 'v196608 v327680 v65536', ''):
            with self.subTest(value=value), patch.object(p, 'rows', [(k, [value] if k == 'require_base_update' else v) for k, v in p.rows]):
                with self.assertRaises(SystemExit): game.header(p)

    def test_ue_archive_duplicate_policy_is_selective(self):
        from dm.tools.tests.test_split_path_list import stage
        ctl, code = stage(0x1462, 1)
        first = '/ue_shaders/ShaderArchive-Global-GLSL_SWITCH.ushaderbytecode#UE0'
        last = '/ue_shaders/ShaderArchive-Kao-GLSL_SWITCH.ushaderbytecode#UE0'
        found = [(first, 'ps', ctl, code), (last, 'ps', ctl, code)]
        key = ss.skey(ctl, code)
        with patch.object(ss, 'GAME', game.load(ID)):
            self.assertEqual(ss.main_entries(found)[key][0], last)
        with patch.object(ss, 'GAME', game.load('01007BB017812000')):
            self.assertEqual(ss.main_entries(found)[key][0], first)

    def test_original_15_tables_are_unchanged(self):
        import hashlib
        expected = {'shader_map.tsv': '4240902fa3a9d21590ae93f04ea4e6d71180338e158ed26c5a125485efcb60fa', 'shader_facts.tsv': '29d435becda78b47878cba85d290802c9fbb9ac3075d4b83286fc2b3cf117f80', 'shader_pairs.tsv': '448262b19c3c0203c2b9a126584715d6014993fe4ca1e3357e13b8132b5f850e', 'pso_pairs.tsv': 'f7ff7877621c87f2aad2cfbdd8d307f55c6b02161dd3e80adb19a3eb2f668d57', 'shader_files.tsv': '0bb89f750d7514f8dc354cefbe7c17bdbd23eab8f1d8113d648bad12bc05e800'}
        for name, digest in expected.items():
            self.assertEqual(hashlib.sha256((PROFILE / 'versions/v327680' / name).read_bytes()).hexdigest(), digest, name)

    def test_source_identity_is_selective_and_catches_same_size_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'one', Path(tmp) / 'two'
            a.mkdir(); b.mkdir()
            for d in (a, b): (d / 'a.pak').write_bytes(b'1234')
            self.assertEqual(ue_ondevice.stamp(str(a)), ue_ondevice.stamp(str(b)))
            self.assertNotEqual(ue_ondevice.stamp(str(a), source_identity=True), ue_ondevice.stamp(str(b), source_identity=True))
            old = ue_ondevice.stamp(str(a), source_identity=True); legacy = ue_ondevice.stamp(str(a))
            f = a / 'a.pak'; t = f.stat().st_mtime_ns; f.write_bytes(b'5678'); os.utime(f, ns=(t + 1000000, t + 1000000))
            self.assertEqual(ue_ondevice.stamp(str(a)), legacy)
            self.assertNotEqual(ue_ondevice.stamp(str(a), source_identity=True), old)
            (a / 'a.ucas').write_bytes(b'data')
            self.assertIn('a.ucas', ue_ondevice.stamp(str(a), source_identity=True))
            self.assertNotIn('a.ucas', ue_ondevice.stamp(str(a)))

    def test_optional_empty_archives_do_not_weaken_main_failures(self):
        import ooz_split
        with tempfile.TemporaryDirectory() as tmp:
            romfs = Path(tmp) / 'romfs'; romfs.mkdir()
            out = str(Path(tmp) / 'decoded')
            with patch.object(ooz_split, 'argv', return_value=None), patch.object(ue_ondevice.uepak, 'io_shader_tocs', return_value=[]), patch.object(ue_ondevice.uepak, 'job', return_value=([], 0)):
                with self.assertRaisesRegex(ValueError, 'none under'):
                    ue_ondevice.decode(str(romfs), 'synthetic-main', out)
                self.assertIsNone(ue_ondevice.decode(str(romfs), 'synthetic-main', out, allow_empty=True, source_identity=True))
            with patch.object(ooz_split, 'argv', return_value=None), patch.object(ue_ondevice.uepak, 'io_shader_tocs', return_value=[]), patch.object(ue_ondevice.uepak, 'job', side_effect=ValueError('decode failed')):
                with self.assertRaisesRegex(ValueError, 'decode failed'):
                    ue_ondevice.decode(str(romfs), 'synthetic-main', out, allow_empty=True, source_identity=True)


if __name__ == '__main__': unittest.main()
