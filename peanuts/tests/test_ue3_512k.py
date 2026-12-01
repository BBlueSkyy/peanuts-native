"""UE3 512 KiB envelopes; synthetic inputs only, no Android build."""
import os
from pathlib import Path
import struct
import sys
import unittest

import lz4.block

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '01003DD00D658000')
import shader_split as split


def envelope(raw):
    size = 0x80000
    blocks = [raw[i:i + size] for i in range(0, len(raw), size)]
    packed = [lz4.block.compress(b, store_size=False) for b in blocks]
    return (split.UE3_TAG + struct.pack('<III', size, sum(map(len, packed)), len(raw))
            + b''.join(struct.pack('<II', len(c), len(b)) for c, b in zip(packed, blocks))
            + b''.join(packed))


class Whole512K(unittest.TestCase):
    def test_embedded_package_tag_is_not_a_chunk(self):
        raw = split.UE3_TAG + struct.pack('<HH', 882, 200) + bytes(0x80000 + 17)
        data = envelope(raw)
        self.assertTrue(split.ue3_package(data[:16]))
        self.assertEqual(split.ue3_body(data + bytes(4096), 'synthetic'), raw)

    def test_reject_truncated_table_block_and_trailing_data(self):
        data = envelope(bytes(0x80000 + 19))
        bad_total = bytearray(data)
        struct.pack_into('<I', bad_total, 16 + 4, 0x80000 - 1)
        for bad in (data[:20], data[:-1], data + b'x', bad_total):
            with self.subTest(length=len(bad)), self.assertRaises(SystemExit):
                split.ue3_body(bad, 'synthetic')

    def test_normal_version_is_not_whole_file_compression(self):
        head = split.UE3_TAG + struct.pack('<HHII', 882, 200, 512, 5)
        self.assertFalse(split.ue3_full_package(head))
        self.assertTrue(split.ue3_package(head))


if __name__ == '__main__':
    unittest.main()
