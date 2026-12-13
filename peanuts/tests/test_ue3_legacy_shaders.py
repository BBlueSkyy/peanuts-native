#!/usr/bin/env python3
"""Synthetic tests for UE3 compressed packages; no game data."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
import lz4.block

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '01003DD00D658000')
import shader_split
from ue3_package_fixtures import package   # PEANUTS: real summary/chunk-table structure
P = vars(shader_split)
UE3_TAG = shader_split.UE3_TAG
CTL_MAGIC, GFX_MAGIC, CS_MAGIC = shader_split.CTL_MAGIC, shader_split.GFX_MAGIC, shader_split.CS_MAGIC

def chunk(raw, kind):
    blocks = [raw[i:i + 0x20000] for i in range(0, len(raw), 0x20000)]
    encode = {'raw': lambda x: x, 'lz4': lambda x: lz4.block.compress(x, store_size=False), 'zlib': zlib.compress}[kind]
    packed = [encode(x) for x in blocks]
    return (UE3_TAG + struct.pack('<III', 0x20000, sum(map(len, packed)), len(raw))
            + b''.join(struct.pack('<II', len(c), len(u)) for c, u in zip(packed, blocks))
            + b''.join(packed))

class UE3Test(unittest.TestCase):
    def test_whole(self):
        raw = UE3_TAG + struct.pack('<HH', 888, 41) + b'x' * 190000
        for kind in ('raw', 'lz4', 'zlib'):
            with self.subTest(kind=kind):
                data = chunk(raw, kind) + bytes(31)
                self.assertTrue(P['ue3_package'](data[:16]))
                self.assertEqual(P['ue3_body'](data, 'test'), raw)

    def test_partial(self):
        # PEANUTS: partial packages must declare their chunk locations.
        a, b = b'a' * 150000, b'b' * 2000
        data, pre = package([a, b], compress=lambda x: lz4.block.compress(x, store_size=False), version=888, licensee=41, wide=False)
        self.assertEqual(P['ue3_body'](data + bytes(7), 'test'), pre + a + b)

    def test_bad(self):
        good = chunk(b'a' * 200000, 'lz4')
        for data in (good[:-1], good + b'bad', good[:20] + bytes(4) + good[24:], good[:8] + b'\xff' * 4 + good[12:]):
            with self.assertRaises(SystemExit):
                P['ue3_body'](data, 'test')

    def test_record(self):
        code = bytearray(256)
        code[:4] = GFX_MAGIC
        struct.pack_into('<I', code, 0x30, 0x461)
        ctl = bytearray(0x980)
        ctl[:4] = CTL_MAGIC
        struct.pack_into('<I', ctl, 0x20, len(ctl))
        struct.pack_into('<I', ctl, 0x704, len(code))
        rec = b'LSLGSV' + bytes(24) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl
        data = struct.pack('<I', len(rec)) + rec
        rows = P['ue3_shaders'](data, 'test')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], 'vs')
        with self.assertRaises(SystemExit):
            P['ue3_lslg_shaders'](data[:-1], 'test')
        with self.assertRaises(SystemExit):
            P['ue3_shaders'](data.replace(b'LSLGSV', b'LSLGSP'), 'test')
        legacy = struct.pack('<III', len(code) + len(ctl) + 8, len(code), len(ctl)) + code + ctl
        self.assertEqual(len(P['ue3_shaders'](legacy, 'test')), 1)

    def test_invalid_blocks_do_not_start_oodle(self):
        old = shader_split.oodle
        def unexpected(*args):
            self.fail('an unrecognized block started the game decoder')
        shader_split.oodle = unexpected
        try:
            for data in (b'bad', b'\x78\x9c' + b'garbage', lz4.block.compress(b'abcd', store_size=False) + b'junk'):
                with self.assertRaises(SystemExit):
                    shader_split.ue3_block(data, 1000, 'test')
        finally:
            shader_split.oodle = old

    def test_file_spool_matches_memory_and_deduplicates(self):
        code = bytearray(256); code[:4] = GFX_MAGIC
        struct.pack_into('<I', code, 0x30, 5 << 10)
        ctl = bytearray(0x980); ctl[:4] = CTL_MAGIC
        struct.pack_into('<I', ctl, 0x20, len(ctl))
        struct.pack_into('<I', ctl, 0x704, len(code))
        rec = b'LSLGSP' + bytes(24) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl
        # The record crosses the 128 KiB decode block boundary.
        body = UE3_TAG + struct.pack('<HH', 888, 41) + bytes(0x20000 - 44)
        body += struct.pack('<I', len(rec)) + rec
        body += struct.pack('<I', len(rec)) + rec
        packed = chunk(body, 'lz4') + bytes(7)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.xxx'; path.write_bytes(packed)
            found = shader_split.Shaders()
            shader_split.ue3_file_shaders(str(path), '/test', found)
            self.assertEqual(len(found.uniq), 1)
            self.assertEqual(len(shader_split.ue3_shaders(shader_split.ue3_body(packed, '/test'), '/test')), 2)
            before = set(found.uniq)
            shader_split.ue3_file_shaders(str(path), '/test', found)
            self.assertEqual(set(found.uniq), before)

if __name__ == '__main__':
    unittest.main()
