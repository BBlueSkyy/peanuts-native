"""Synthetic Scimitar v27 and dependency-free LZO1X reader checks."""
import pathlib
import struct
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'gfx/tools'))
import forge_v27 as forge


def block(raw, version=1, encoded=None):
    stored = raw if encoded is None else encoded
    fmt = '<HH' if version == 1 else '<II'
    return (forge.BLOCK + struct.pack('<HBHHH', version, 0, 0x8000, 0x8000, 1)
            + struct.pack(fmt, len(raw), len(stored)) + bytes(4) + stored)


def archive(payload):
    hdr, tab, idx, names = 0x20, 0x50, 0x80, 0xa0
    off = names + 192
    d = bytearray(off)
    d[:21] = forge.MAGIC + struct.pack('<IQ', 27, hdr)
    struct.pack_into('<I', d, hdr, 1)
    struct.pack_into('<q', d, hdr + 36, tab)
    struct.pack_into('<IIqqIIqq', d, tab, 1, 1, idx, -1, 0, 0, names, off)
    struct.pack_into('<QQI', d, idx, off, 1, len(payload))
    d[names+44:names+48] = b'Test'
    return bytes(d) + payload


class ForgeV27Tests(unittest.TestCase):
    def test_literal_and_overlap(self):
        self.assertEqual(forge.lzo1x(b'\x15abcd\x11\0\0', 4), b'abcd')
        self.assertEqual(forge.lzo1x(b'\x12A\x40\0\x11\0\0', 4), b'AAAA')

    def test_lzo_malformed(self):
        for data, size in [(b'', 0), (b'\x11\0\0x', 0),
                           (b'\x12A\x11\0\0', 2), (b'\x40\0\x11\0\0', 3)]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                forge.lzo1x(data, size)

    def test_index_and_both_chunk_widths(self):
        payload = b'prefix' + block(b'AAAA', encoded=b'\x12A\x40\0\x11\0\0') + block(b'abc', 2)
        # The LZO encoding above is larger than the output; it still represents a compressed chunk.
        d = archive(payload)
        (off, size, name), = forge.entries(d)
        self.assertEqual((size, name), (len(payload), 'Test'))
        self.assertEqual(list(forge.decoded_blocks(d, off, size)),
                         [(6, b'AAAA'), (6 + len(block(b'AAAA', encoded=b'\x12A\x40\0\x11\0\0')), b'abc')])

    def test_decoded_block_budget(self):
        payload = (forge.BLOCK + struct.pack('<HBHHH', 1, 0, 0x8000, 0x8000, 2)
                   + struct.pack('<HHHH', 3, 3, 3, 3)
                   + bytes(4) + b'abc' + bytes(4) + b'def')
        with mock.patch.object(forge, 'MAX_BLOCK', 6):
            self.assertEqual(list(forge.decoded_blocks(payload, 0, len(payload))), [(0, b'abcdef')])
        with mock.patch.object(forge, 'MAX_BLOCK', 5), self.assertRaises(ValueError):
            list(forge.decoded_blocks(payload, 0, len(payload)))

    def test_truncation_and_cycle(self):
        d = archive(block(b'abc'))
        with self.assertRaises(ValueError):
            forge.entries(d[:-1])
        broken = bytearray(d)
        struct.pack_into('<q', broken, 0x50 + 16, 0x50)
        with self.assertRaises(ValueError):
            forge.entries(broken)
        off, size, _ = forge.entries(d)[0]
        with self.assertRaises(ValueError):
            list(forge.decoded_blocks(d, off, size-1))


if __name__ == '__main__':
    unittest.main()
