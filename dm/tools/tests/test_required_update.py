"""Mandatory update checks use production Java readers and synthetic folder/NUP files."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import struct

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class RequiredUpdate(unittest.TestCase):
    def test_folders_nups_consent_and_play(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def bid(seed): return bytes((seed * 31 + i) & 255 for i in range(16)).hex()
            row = ['0100000000AB0000', 'Fixture', '0', 'unknown', f'65536 @1.0.1 main={bid(2)} sdk={bid(3)}'] + [''] * 55 + ['v65536']
            table = '\\t'.join(row)
            (root / 'BuildConfig.java').write_text('package dev.nxnative.android; public final class BuildConfig {'
                f'public static final String NX_PROFILES="{table}", NX_DMSH_VK_CHAIN="c0ffee000001", NX_DMSH_VK_ABI="abc123abc123", NX_DMSH_VK_ABI_COMPAT="";}}')
            names = ('BuildCheck', 'DumpLayout', 'RomfsCheck', 'GameList', 'Frontend', 'Nup', 'Nsp', 'Zstd', 'Pack', 'Profile', 'ShaderLibs')
            sources = [SRC / f'{name}.java' for name in names] + [TESTS / f'{name}.java' for name in ('GameListJvmTest', 'RequiredUpdateJvmTest')]
            build = subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(root), *map(str, sources), str(root / 'BuildConfig.java')], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run(['java', '-cp', str(root), 'dev.nxnative.android.RequiredUpdateJvmTest', str(REPO), str(root / 'cases'), sys.executable], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('cases passed', run.stdout)


class DesktopRequiredUpdate(unittest.TestCase):
    def test_invalid_packages_stop_before_rewriting_even_without_shaders(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for case in ('base-only', 'update-only', 'wrong-version', 'wrong-code', 'direct-missing-base', 'direct-missing-update'):
                dump = root / case
                for version in (() if case == 'update-only' or case.startswith('direct') else ('base',)) + (() if case == 'base-only' else ('updates/' + ('1179648' if case == 'wrong-version' else '1114112'),)):
                    exe = dump / version / 'exefs'; exe.mkdir(parents=True)
                    npdm = bytearray(0x100); npdm[:4] = b'META'; npdm[0x80:0x84] = b'ACI0'
                    struct.pack_into('<II', npdm, 0x70, 0x80, 0x40)
                    struct.pack_into('<Q', npdm, 0x90, int('0100D4A00B284000', 16))
                    (exe / 'main.npdm').write_bytes(npdm)
                    for module in ('main', 'sdk', 'subsdk0', 'rtld'):
                        (exe / module).write_bytes(b'NSO0' + bytes(0xfc))
                    romfs = dump / version / 'romfs'; romfs.mkdir()
                    (romfs / 'dummy').write_bytes(b'synthetic')
                if case.startswith('direct'):
                    base, update = root / (case + '-base.nsp'), root / (case + '-update.nsp')
                    if case != 'direct-missing-base': base.write_bytes(b'synthetic base source')
                    if case != 'direct-missing-update': update.write_bytes(b'synthetic update source')
                    (dump / 'nsp-direct.tsv').write_text(f'format\t1\ntitle_id\t0100D4A00B284000\nversion\t1114112\nbase\t{base}\nupdate\t{update}\n')
                run = subprocess.run([sys.executable, str(REPO / 'scripts/pack_android.py'), str(dump), '--no-shaders', '--code-only'], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 0, case)
                self.assertIn('required update' if case == 'wrong-code' else 'requires the base game', run.stdout + run.stderr, case + run.stdout + run.stderr)


if __name__ == '__main__': unittest.main()
