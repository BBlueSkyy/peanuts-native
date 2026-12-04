"""LSLG code/control bounds and headerless compute records, without game data."""
import contextlib
import io
import os
import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import uepak
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100A250097F0000'
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def record(tag=b'SC', headerless=True):
    code = bytearray(0x100)
    code[:8] = struct.pack('<Q', 0x001f8000fc0007e0) if headerless else ss.CS_MAGIC + bytes(4)
    ctl = bytearray(0x980)
    ctl[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl))
    struct.pack_into('<I', ctl, 0x704, len(code))
    struct.pack_into('<3I', ctl, 0x748, 8, 8, 1)
    head = b'LSLG' + tag + bytes(24) + struct.pack('<I', len(code))
    return head + code + struct.pack('<I', len(ctl)) + ctl, bytes(ctl), bytes(code)


class Lslg(unittest.TestCase):
    def test_headerless_compute_keeps_exact_code_and_control(self):
        for headerless in (False, True):
            with self.subTest(headerless=headerless):
                data, ctl, code = record(headerless=headerless)
                self.assertEqual(uepak.lslg(data), ('SC', ctl, code))

    def test_zlib_compute_does_not_discard_later_global_shaders(self):
        data, ctl, code = record()
        comp = zlib.compress(data)
        cache = bytes(0x312) + struct.pack('<I', len(comp)) + comp
        later, _, _ = record(headerless=False)
        packed = zlib.compress(later)
        cache += struct.pack('<I', len(packed)) + packed
        out = []
        with contextlib.redirect_stdout(io.StringIO()):
            extra = ss.ue_packages([('/Engine/GlobalShaderCache.bin', lambda: cache)], out)
        self.assertIsNone(extra)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], ('/Engine/GlobalShaderCache.bin#UE316', 'cs', ctl, code))

    def test_headerless_graphics_is_rejected(self):
        for tag in (b'SV', b'SP', b'SG', b'SH', b'SD'):
            with self.subTest(tag=tag):
                self.assertIsNone(uepak.lslg(record(tag)[0]))

    def test_inconsistent_and_truncated_records_still_fail(self):
        data, _, _ = record()
        k = data.index(ss.CTL_MAGIC)
        bad = []
        for offset, value in ((k - 4, 0x707), (k - 4, len(data)),
                              (k + 0x704, 0), (k + 0x704, 0x101),
                              (k + 0x20, 0x981), (k - 0x108, 0x101)):
            changed = bytearray(data); struct.pack_into('<I', changed, offset, value); bad.append(changed)
        for broken in (data[:-1], data[:k + 0x707], *bad):
            with self.subTest(length=len(broken)):
                self.assertIsNone(uepak.lslg(broken))


if __name__ == '__main__':
    unittest.main()
