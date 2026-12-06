"""Synthetic regression coverage for the BioShock Remastered v13 shader cache."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '010015100B514000')
import shader_split as s


def record(n=0x8000 - 32):
    code = bytearray(n)
    code[:4] = s.GFX_MAGIC
    struct.pack_into('<I', code, 0x30, 0x461)
    ctl = bytearray(0x880)
    ctl[:4] = s.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl))
    struct.pack_into('<I', ctl, 0x704, len(code))
    return struct.pack('<4I', len(ctl), len(code), 0, 0) + code + ctl


def cache(raw):
    blocks = [zlib.compress(raw[i:i + 0x8000]) for i in range(0, len(raw), 0x8000)]
    return struct.pack('<II', 13, len(blocks)) + b''.join(
        struct.pack('<I', len(b)) + b for b in blocks)


class BioShockShaderCache(unittest.TestCase):
    def test_cross_block(self):
        data = record()
        rows = list(s.shadercache_nx(cache(data), '/shadercache.nx'))
        self.assertEqual(len(rows), 1)
        where, stage, ctl, code = rows[0]
        self.assertEqual(where, '/shadercache.nx#NXBLK@0x7ff0')
        self.assertEqual(stage, 'vs')
        self.assertEqual(len(ctl), 0x880)
        self.assertEqual(len(code), 0x8000 - 32)

    def test_file_dispatch_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'shadercache.nx'
            f.write_bytes(cache(record() * 2))
            rel, keys, _, extra = s.scan_file((str(f), f.name))
            self.assertEqual(rel, f.name)
            self.assertEqual(len(keys), 1)
            self.assertEqual(extra, {})

    def test_malformed_cache(self):
        good = cache(record())
        oversized = zlib.compress(bytes(0x8001))
        cases = [
            good[:-1], good + b'x', struct.pack('<II', 28, 1) + good[8:],
            struct.pack('<II', 13, 16385), cache(b'not a shader'),
            struct.pack('<III', 13, 1, len(oversized)) + oversized,
            good[:12] + bytes(len(good) - 12),
        ]
        for data in cases:
            with self.subTest(length=len(data)), self.assertRaises(SystemExit):
                list(s.shadercache_nx(data, '/shadercache.nx'))


if __name__ == '__main__':
    unittest.main()
