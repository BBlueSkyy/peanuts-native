"""Wide chunks and named section directories; synthetic bytes only."""
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '010015100B514000')
import shader_split as split


def wide_chunk(raw):
    comp = zlib.compress(raw)
    return split.UE3_TAG + bytes(4) + struct.pack('<5Q', 0x20000, len(comp), len(raw), len(comp), len(raw)) + comp


def section_package():
    raw = [b'header' * 20, b'package' * 20, b'shaders' * 200]
    chunks = [wide_chunk(b) for b in raw]
    start = 0x200
    prefix = bytearray(start)
    prefix[:8] = split.UE3_TAG + struct.pack('<HH', 768, 157)
    struct.pack_into('<I', prefix, 0x68, 3)
    at, uoff, coff = 0x6c, 0xc0, start
    for name, body, comp in zip((b'HeaderData\0', b'Package\0', b'ShaderCache\0'), raw, chunks):
        struct.pack_into('<I', prefix, at, len(name)); at += 4
        prefix[at:at + len(name)] = name; at += len(name)
        entry = uoff, len(body), coff, len(comp)
        struct.pack_into('<QQQQI', prefix, at, *entry, 1); at += 36
        struct.pack_into('<QQQQ', prefix, at, *entry); at += 32
        uoff += len(body); coff += len(comp)
    return bytes(prefix) + b''.join(chunks), bytes(prefix) + b''.join(raw)


class UE3Sections(unittest.TestCase):
    def test_wide_directory_spools_all_sections(self):
        data, decoded = section_package()
        self.assertEqual(split.ue3_body(data, 'sections'), decoded)
        self.assertEqual(split.ue3_body(data + bytes(32), 'sections'), decoded)
        # A revision number is not an instruction to guess another layout.
        revised = bytearray(data); struct.pack_into('<H', revised, 6, 158)
        expected = bytearray(decoded); struct.pack_into('<H', expected, 6, 158)
        self.assertEqual(split.ue3_body(revised, 'revised'), expected)

    def test_bad_declared_range_cannot_seek_a_later_magic(self):
        data, _ = section_package()
        # HeaderData's aggregate and its first chunk must agree.
        base = 0x6c + 4 + len(b'HeaderData\0')
        for at, value in ((base + 8, 1), (base + 16, 0x201),
                          (base + 36 + 16, len(data) + 1),
                          (base + 36 + 24, 1)):
            bad = bytearray(data); struct.pack_into('<Q', bad, at, value)
            with self.subTest(at=at), self.assertRaises(SystemExit):
                split.ue3_body(bad, 'bad-directory')
        for bad in (data[:-1], data + b'junk'):
            with self.assertRaises(SystemExit): split.ue3_body(bad, 'bad-directory')

    def test_wide_block_totals_are_checked(self):
        data, _ = section_package()
        for at in (0x200 + 16, 0x200 + 24, 0x200 + 32, 0x200 + 40):
            bad = bytearray(data); struct.pack_into('<Q', bad, at, (1 << 63) - 1)
            with self.subTest(at=at), self.assertRaises(SystemExit):
                split.ue3_body(bad, 'bad-wide-block')

    def test_small_zlib_window(self):
        raw = b'small-window' * 500
        codec = zlib.compressobj(wbits=10)
        comp = codec.compress(raw) + codec.flush()
        self.assertEqual(comp[0], 0x28)
        with patch.object(split, 'oodle', side_effect=AssertionError('zlib went to Oodle')):
            self.assertEqual(split.ue3_block(comp, len(raw), 'zlib'), raw)

    def test_legacy_and_stored_oodle_reach_original_decoder(self):
        for header in (b'\x8c\x02', b'\xcc\x06'):
            with patch.object(split, 'oodle', return_value=b'X' * 100) as decoder:
                self.assertEqual(split.ue3_block(header + b'encoded', 100, 'oodle'), b'X' * 100)
                decoder.assert_called_once()

    def test_control_first_records_validate_lengths_and_stage(self):
        for stage, tag in ((1, 'vs'), (2, 'hs'), (3, 'ds'), (4, 'gs'), (5, 'ps')):
            ctl = bytearray(0x980); ctl[:4] = split.CTL_MAGIC
            struct.pack_into('<I', ctl, 0x20, 0x880)
            struct.pack_into('<I', ctl, 0x704, 0x100)
            code = bytearray(0x100); code[:4] = split.GFX_MAGIC
            struct.pack_into('<I', code, 0x30, stage << 10)
            data = struct.pack('<4I', len(ctl), len(code), 0, len(ctl)) + ctl + code
            self.assertEqual(split.ue3_shaders(data, 'shader'), [('shader#UE3@10', tag, ctl, code)])
            with self.assertRaises(SystemExit): split.ue3_shaders(data[:-1], 'truncated')
            bad = bytearray(data); struct.pack_into('<I', bad, 4, 32)
            with self.assertRaises(SystemExit): split.ue3_shaders(bad, 'bad-length')
            for offset in (8, 12):
                bad = bytearray(data); struct.pack_into('<I', bad, offset, 1)
                with self.assertRaises(SystemExit): split.ue3_shaders(bad, 'unknown-record')


if __name__ == '__main__':
    unittest.main()
