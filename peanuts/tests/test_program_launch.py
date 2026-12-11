"""Compile the actual OE translation unit and exercise both program-launch bridges on Linux."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(sys.platform == 'linux', 'Linux POSIX host fixture')
class ProgramLaunch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, str(ROOT / 'dm/games/game.py'), 'header',
                        '010015100B514000', str(cls.work / 'game_profile.h')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_production_translation_unit(self):
        # Do not replace HLE macros here: duplicate functions/registrations must fail before APK compilation.
        result = subprocess.run(['cc', '-std=gnu11', '-fsyntax-only', '-DDM_TEST_MEMORY_POSIX',
                                 '-I', str(self.work), str(ROOT / 'dm/host/hle_oe.c')],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def run_native(self, source, expected):
        binary = self.work / source.removesuffix('.c')
        build = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-function',
                                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                                '-fsanitize=address,undefined', '-DDM_TEST_MEMORY_POSIX',
                                '-I', str(self.work), str(ROOT / 'dm/host/tests' / source),
                                '-pthread', '-o', str(binary)], capture_output=True, text=True)
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1')
        for key in ('DM_LAUNCH_PARAM', 'DM_LAUNCH_PARAM_HEX', 'DM_PREV_PROGRAM', 'DM_GRAPHICS_SCALE'):
            env.pop(key, None)
        result = subprocess.run([str(binary)], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(expected, result.stdout)

    def test_oe_integration(self):
        self.run_native('t_oe.c', '0 failed ==')

    def test_binary_launch_state(self):
        self.run_native('t_program_launch.c', 'Program launch ABI passed')


if __name__ == '__main__':
    unittest.main()
