"""Run production keyboard HLE and existing ShowKeyboard tests on a POSIX host.

Only the platform registration and ARM64 big-stack trampoline are substituted;
keyboard functions, callback payloads and state transitions remain production C.
No game code, device UI, GPU or save persistence is emulated by this fixture.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
HOST = REPO / 'dm/host'


class InlineKeyboard(unittest.TestCase):
    def test_production_keyboard_callbacks(self):
        compiler = shutil.which('clang') or shutil.which('cc')
        if compiler is None:
            self.skipTest('C compiler unavailable')
        # Registered HLE lookup crosses the erased guest/native ABI. Clang's
        # function-type checker cannot model the fixture's callback casts;
        # keep all other UBSan checks, including payload memory accesses.
        abi_flags = ['-fno-sanitize=function'] if 'clang' in Path(compiler).name else []
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp)
            (host / 'plat').mkdir()
            (host / 'tests').mkdir()
            for name in ('hle.h', 'dm.h', 'front.h', 'tests/t_swkbd.c', 'tests/t_swkbd_inline.c'):
                shutil.copyfile(HOST / name, host / name)
            (host / 'game_profile.h').write_text('')
            (host / 'plat/plat.h').write_text(
                '#define PLAT_TABLE(name) __attribute__((used, aligned(sizeof(void *)), section(#name)))\n')
            # The only BIG entry is ShowKeyboard; calling it directly replaces
            # its ARM64 trampoline, whose stack switching has separate tests.
            source = (HOST / 'hle_swkbd.c').read_text().replace('HLE_FORCE_BIG(', 'HLE_FORCE(')
            (host / 'hle_swkbd.c').write_text(source)
            for name, flags in (('t_swkbd', []), ('t_swkbd', ['-DDM_GAME_IKB_WORD_GUARD=1']), ('t_swkbd_inline', [])):
                with self.subTest(native=name, flags=flags):
                    binary = host / name
                    build = subprocess.run([compiler, '-D_GNU_SOURCE', '-DDM_TEST_HOOKS', '-O1', '-g',
                                            '-fsanitize=undefined', '-fno-sanitize-recover=all', *abi_flags,
                                            '-Wno-unused-function', *flags, '-I' + str(host),
                                            str(host / 'tests' / (name + '.c')),
                                            str(host / 'hle_swkbd.c'), '-pthread', '-o', str(binary)],
                                           capture_output=True, text=True)
                    self.assertEqual(build.returncode, 0, build.stderr)
                    run = subprocess.run([str(binary)], capture_output=True, text=True,
                                         env={**os.environ, 'UBSAN_OPTIONS': 'halt_on_error=1'})
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                    print(run.stdout, end='')


if __name__ == '__main__':
    unittest.main()
