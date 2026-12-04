"""Real DLC-only NUP scanning plus selective shader-build and failure boundaries."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
import test_nup

spec = importlib.util.spec_from_file_location('dlc_prepare', ROOT / 'dm/peanuts/dlc/dlc_prepare.py')
dlc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dlc)
ID = '0100A250097F0000'


class DlcProcessing(unittest.TestCase):
    def make(self, root, title=ID, data=b'license', filename='license.dat', mixed=False):
        path = root / f'source/dlc/{int(title, 16) + 4097:016X}/0/romfs'
        path.mkdir(parents=True)
        (path / filename).write_bytes(data)
        if mixed:
            (root / 'source/base/romfs').mkdir(parents=True)
            (root / 'source/base/romfs/base.dat').write_bytes(b'base')
        return test_nup.write_nup(root / 'source', root / 'content.nup', '--raw', '--only', 'addon,base' if mixed else 'addon')

    def run_tool(self, root, container):
        return subprocess.run([sys.executable, str(ROOT / 'dm/peanuts/dlc/dlc_prepare.py'), str(container), '-', str(root / 'out')],
                              env={**os.environ, 'DM_GAME': ID, 'J': '1'}, capture_output=True, text=True, timeout=30)

    def test_real_license_container_needs_no_translation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.run_tool(root, self.make(root))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('0 need translation', result.stdout)
            self.assertTrue((root / 'out' / ('v-' + dlc.shaders.chain_version()) / 'none').is_file())

    def test_foreign_title_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.run_tool(root, self.make(root, title='0100000000000000'))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('belongs to another game', result.stdout)

    def test_mixed_application_container_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.run_tool(root, self.make(root, mixed=True))
            self.assertNotEqual(result.returncode, 0)

    def test_runtime_code_requires_rewrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.run_tool(root, self.make(root, data=bytes(16) + b'NRO0', filename='module.nro'))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('code is rewritten', result.stdout)
            self.assertFalse(list((root / 'out').rglob('none')))

    def test_truncated_container_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.make(root)
            path.write_bytes(path.read_bytes()[:100])
            result = self.run_tool(root, path)
            self.assertNotEqual(result.returncode, 0)

    def test_only_missing_keys_are_requested_and_pair_failure_stops(self):
        for fail_pair in (False, True):
            with self.subTest(fail_pair=fail_pair), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = self.make(root)
                env = {'DM_GAME': ID}
                with mock.patch.dict(os.environ, env), mock.patch.object(dlc, 'scan', return_value=1), \
                     mock.patch.object(dlc.shaders, 'map_keys', return_value={'0000000000000001': 'vs', '0000000000000002': 'ps'}), \
                     mock.patch.object(dlc.shaders, 'library_keys', return_value={'0000000000000001'}), \
                     mock.patch.object(dlc.shaders, 'profile_copy', return_value=root / 'local-profile'), \
                     mock.patch.object(dlc.shaders, 'pairs_of', return_value=set()), \
                     mock.patch.object(dlc, 'pair_problems', return_value=[('vs', 'ps', [3])] if fail_pair else []):
                    output = root / 'out'

                    def build(argv, environment, destination=output):
                        self.assertEqual(argv[-1], '0000000000000002')
                        self.assertNotIn('0000000000000001', argv)
                        self.assertEqual(environment['DMSH_VK_REQUIRE_ALL'], '1')
                        (destination / ('v-' + dlc.shaders.chain_version()) / 'dmsh_vk.lib').write_bytes(b'test build boundary')
                        return 0

                    with mock.patch.object(dlc.shaders, 'run_build', side_effect=build):
                        if fail_pair:
                            with self.assertRaisesRegex(ValueError, 'updating existing vertex'):
                                dlc.main([str(path), '-', str(output)])
                        else:
                            self.assertEqual(dlc.main([str(path), '-', str(output)]), 0)

    def test_pairs_across_multiple_dlc_libraries_use_first_provider(self):
        import vk_android_spv as spirv
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            earlier, later = root / 'one.lib', root / 'two.lib'
            earlier.touch(); later.touch()

            def variables(path, keys, storage):
                if str(path) == str(earlier):
                    return {'vertex': {0}} if storage == spirv.SC_OUTPUT else {}
                return {'vertex': {0, 3}} if storage == spirv.SC_OUTPUT else {'pixel': {3}}

            with mock.patch.object(dlc.shaders, 'modules_io', side_effect=variables):
                self.assertEqual(dlc.pair_problems([str(earlier), str(later)], {('vertex', 'pixel')}), [('vertex', 'pixel', [3])])
                self.assertEqual(dlc.pair_problems([str(later), str(earlier)], {('vertex', 'pixel')}), [])


if __name__ == '__main__':
    unittest.main()
