"""PEANUTS: production memory dispatcher on POSIX, including the module budget regression.

Only the platform boundary is substituted on Linux. The dispatcher and module-budget fixture run unchanged with real mmap/mprotect.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
HOST = REPO / 'dm/host'


@unittest.skipUnless(sys.platform == 'linux', 'Linux POSIX services required')
class ModuleBudget(unittest.TestCase):
    def test_real_dispatcher_with_sanitizers(self):
        # Use the same compiler as dm/host/tests/Makefile. The Linux runner's
        # cc can select GCC instead of the Clang used by the native fixtures.
        compiler = shutil.which('clang')
        if compiler is None:
            self.fail('Clang is required for the native memory regression test')

        def compile_fixture(host, binary, flags):
            result = subprocess.run([compiler, '-D_GNU_SOURCE', '-DMINCORE_INCORE=1',
                                     '-O1', '-g', '-Wno-format', '-Wno-pointer-sign',
                                     '-fsanitize=undefined', *flags, '-I' + str(host),
                                     str(host / 'tests/t_svc_memory.c'), '-pthread',
                                     '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0,
                             f"Compiler command: {result.args}\n{result.stdout}\n{result.stderr}")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); host = root / 'host'; (host / 'tests').mkdir(parents=True); (host / 'plat').mkdir()
            for name in ('dm.h', 'hle.h', 'hle_svc.c', 'guest_layout.h', 'map_limit.h', 'hle_guestthread.c', 'hle_hooks.c'):
                shutil.copyfile(HOST / name, host / name)
            shutil.copyfile(HOST / 'plat/plat.h', host / 'plat/plat.h')
            shutil.copyfile(HOST / 'tests/memory_posix.h', host / 'tests/memory_posix.h')
            shutil.copyfile(HOST / 'plat/plat_guestmap.h', host / 'plat/plat_guestmap.h')
            shutil.copyfile(HOST / 'tests/t_svc_memory.c', host / 'tests/t_svc_memory.c')
            shutil.copyfile(HOST / 'tests/memory_profile/game_profile.h', host / 'game_profile.h')
            for flags in ([], ['-DDM_GAME_MEM_MAP_LIMIT=0'], ['-DTEST_PAGE_16K']):
                binary = root / 'memory'
                compile_fixture(host, binary, ['-Wall', '-Werror', '-Wno-unused-function', *flags])
                run = subprocess.run([str(binary), '--module-budget'], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotIn('runtime error:', run.stderr)
                self.assertIn('module budget passed', run.stdout)
                print(run.stdout.strip())
                for audit in ('alignment', 'retained', 'pressure', 'partial'):
                    run = subprocess.run([str(binary), '--heap-audit', audit], capture_output=True, text=True)
                    self.assertEqual(run.returncode, 0, audit + ': ' + run.stderr)
                    self.assertNotIn('runtime error:', run.stderr)
            # Exact sizes from the device log; only profile constants differ.
            profile = (host / 'game_profile.h').read_text()
            for old, new in [('0x14400000', '0x100000000'), ('0x02000000', '0x10000000'),
                             ('0x01400000', '0x10000000'), ('0x01000000', '0xcd500000'), ('0x00200000', '0x04000000')]:
                profile = profile.replace(old, new)
            (host / 'game_profile.h').write_text(profile)
            compile_fixture(host, binary, [])
            run = subprocess.run([str(binary), '--large-module-budget'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())
            result = subprocess.run([sys.executable, str(REPO / 'dm/games/game.py'), 'header', '010078D000F88000', str(host / 'game_profile.h')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            compile_fixture(host, binary, [])
            run = subprocess.run([str(binary), '--xenoverse-module-budget'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn('runtime error:', run.stderr)
            print(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
