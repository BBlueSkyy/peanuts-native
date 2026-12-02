"""PEANUTS: Compile the shipped LZO extension and compare its strict contract with Python."""
import importlib.util
from pathlib import Path
import random
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[2] / 'gfx/tools'
sys.path.insert(0, str(TOOLS))
import forge_v27 as forge


class NativeLzo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc: raise unittest.SkipTest('a C compiler is required')
        cls.tmp = tempfile.TemporaryDirectory()
        source = TOOLS.parents[1] / 'peanuts/pack_worker/nxlzo.c'
        target = Path(cls.tmp.name) / ('_nxlzo' + sysconfig.get_config_var('EXT_SUFFIX'))
        flags = ['-undefined', 'dynamic_lookup'] if sys.platform == 'darwin' else []
        subprocess.run([cc, '-O2', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror',
                        '-I' + sysconfig.get_path('include'), str(source), '-o', str(target), *flags], check=True)
        spec = importlib.util.spec_from_file_location('_nxlzo', target)
        assert spec is not None and spec.loader is not None
        cls.native = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.native)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def same(self, data, size):
        try: expected = forge.lzo1x_python(data, size)
        except ValueError:
            with self.assertRaises(ValueError): self.native.decode(data, size)
        else: self.assertEqual(self.native.decode(data, size), expected)

    def test_exact_sizes_literals_overlap_and_end_markers(self):
        for data in (b'\x11\0\0', b'\x15abcd\x11\0\0', b'\x12A\x40\0\x11\0\0',
                     b'\x15abcd\x20\0\x04\0\x11\0\0'):
            for size in range(300): self.same(data, size)
            for at in range(len(data)): self.same(data[:at], 300)
        for size in (-1, (128 << 20) + 1):
            with self.assertRaises(ValueError): self.native.decode(b'', size)

    def test_mutations_and_random_streams(self):
        rng = random.Random(271)
        for _ in range(20000):
            self.same(rng.randbytes(rng.randrange(32)), rng.randrange(256))
        seed = b'\x15abcd\x11\0\0'
        for i in range(len(seed)):
            for value in range(256): self.same(seed[:i] + bytes([value]) + seed[i+1:], 4)

    def test_buffer_release_after_success_and_error(self):
        import mmap
        with tempfile.TemporaryFile() as stream:
            stream.write(b'\x15abcd\x11\0\0'); stream.flush()
            with mmap.mmap(stream.fileno(), 0) as data:
                self.assertEqual(self.native.decode(memoryview(data), 4), b'abcd')
                with self.assertRaises(ValueError): self.native.decode(data, 3)
            self.assertTrue(data.closed)

    def test_apk_stages_the_module_from_source(self):
        source = TOOLS.parents[1] / 'peanuts/pack_worker/build.sh'
        text = source.read_text()
        self.assertIn('_nxlzo.cpython-314-aarch64-linux-android.so', text)
        self.assertIn('"$HERE/nxlzo.c"', text)
        self.assertIn('-Wl,-z,max-page-size=16384', text)


if __name__ == '__main__': unittest.main()
