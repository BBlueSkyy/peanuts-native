"""Exercise the Termux collector through real synthetic folder and NUP inputs."""
import contextlib
import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from dm.tools.tests.test_split_idtech_res import fz, index, idtech_res
from dm.tools import doom_res_extract as extract


class DoomCollection(unittest.TestCase):
    def test_folder_and_nup_keep_versions_separate_and_extract_only_update_shaders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); dump = root / 'dump'
            for v, sub in ((0, 'base'), (327680, 'updates/327680')):
                package = dump / sub
                (package / 'exefs').mkdir(parents=True)
                (package / 'romfs/base').mkdir(parents=True)
                bid = bytes.fromhex('c638a0730217792b1ceaecf0d635f410') if v else bytes(16)
                (package / 'exefs/main').write_bytes(b'NSO0' + bytes(0x3c) + bid + bytes(0x100 - 0x50))
                npdm = bytearray(b'META' + bytes(0xfc)); npdm[0x80:0x84] = b'ACI0'
                struct.pack_into('<Q', npdm, 0x90, extract.TITLE)
                (package / 'exefs/main.npdm').write_bytes(npdm)
                shader = fz.glslc([fz.VS, fz.PS]); member = struct.pack('>II', 42, len(shader)) + shader
                (package / 'romfs/base/gameresources.resources').write_bytes(idtech_res.MAGIC + member)
                (package / 'romfs/base/gameresources.index').write_bytes(index((0, b'generated/nx/test.sb', len(member), len(member))))
            nup = root / 'doom.nup'
            made = subprocess.run([sys.executable, extract.REPO / 'dm/tools/nup_pack.py', dump, nup, '--raw'], capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            for i, source in enumerate((dump, nup)):
                with self.subTest(source=source):
                    out = root / f'out{i}'
                    with contextlib.redirect_stdout(io.StringIO()): extract.collect(source, out)
                    self.assertEqual((out / 'v0/exefs/main').read_bytes(), (dump / 'base/exefs/main').read_bytes())
                    self.assertTrue((out / 'v327680/indexes/base/gameresources.index').is_file())
                    self.assertTrue((out / 'v327680/shader_files.tsv').is_file())
                    self.assertFalse((out / 'v0/shaders').exists())
                    self.assertFalse(list(out.rglob('*.resources')))
                    self.assertNotIn('[RED]', (out / 'v327680/split.log').read_text())
                    self.assertIn('vertex', (out / 'v327680/shader_map.tsv').read_text())
                    with self.assertRaises(FileExistsError): extract.collect(source, out)

    def test_incomplete_source_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); out = root / 'out'
            with self.assertRaisesRegex(ValueError, 'need base and update v327680'):
                extract.collect(root, out)
            self.assertFalse(out.exists())
