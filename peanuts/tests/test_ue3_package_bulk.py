"""Package compression is declared by the summary; raw exports own their BulkData."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import lz4.block

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
os.environ.setdefault('DM_GAME', '01003DD00D658000')
import shader_split as split
from ue3_package_fixtures import bulk_package, package


class PackageBulk(unittest.TestCase):
    def test_bulkdata_is_not_whole_package_compression(self):
        data = bulk_package()
        first_end = 384 + 24 + struct.unpack_from('<Q', data, 384 + 8)[0]
        second_start = struct.unpack_from('<Q', data, 260 + 36)[0] + 386 + 24
        self.assertEqual(second_start - first_end, 442)
        self.assertTrue(any(data[first_end:second_start]))
        with patch.object(split, 'ue3_block', side_effect=AssertionError('raw export must stay opaque')):
            self.assertEqual(split.ue3_body(data, 'bulk'), data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bulk.xxx'; path.write_bytes(data)
            found = split.Shaders(); split.ue3_file_shaders(str(path), 'bulk', found)
            self.assertFalse(found.uniq)

    def test_raw_export_ranges_must_be_in_file_and_not_overlap(self):
        original = bulk_package()
        for field, fmt, value in ((192 + 36, '<Q', len(original)),
                                  (192 + 32, '<i', -1),
                                  (192 + 48, '<i', 10000),
                                  (260 + 36, '<Q', 384),
                                  (192 + 12, '<i', 1)):
            data = bytearray(original); struct.pack_into(fmt, data, field, value)
            with self.subTest(field=field), self.assertRaises(SystemExit):
                split.ue3_body(data, 'bad-export')
        with self.assertRaises(SystemExit):
            split.ue3_body(original[:-1], 'truncated-export')

    def test_declared_partial_chunks_32_and_64_bit_offsets(self):
        for wide, version, licensee in ((False, 888, 41), (True, 882, 200)):
            raw = [b'a' * 700000, b'b' * 17000]
            data, prefix = package(raw, compress=lambda b: lz4.block.compress(b, store_size=False),
                                   wide=wide, version=version, licensee=licensee)
            self.assertEqual(split.ue3_body(data + bytes(31), 'declared'), prefix + b''.join(raw))

    def test_bad_chunk_table_cannot_fall_back_to_a_later_magic(self):
        data, _ = package([b'first' * 9000, b'second' * 1000])
        for at, fmt, value in ((117 + 12, '<Q', len(data) + 1),
                               (117 + 8, '<I', 1),
                               (117 + 20, '<I', 1),
                               (117 + 24, '<Q', 1)):
            bad = bytearray(data); struct.pack_into(fmt, bad, at, value)
            with self.subTest(field=at), self.assertRaises(SystemExit):
                split.ue3_body(bad, 'bad-table')

    def test_invalid_summary_cannot_be_treated_as_an_empty_cache(self):
        original = bulk_package()
        for at, fmt, value in ((8, '<I', len(original) + 1), (12, '<i', 0x7fffffff),
                               (25, '<i', -1), (85, '<i', 0x7fffffff),
                               (21, '<I', 0x02000000), (109, '<I', 8), (113, '<i', -1)):
            data = bytearray(original); struct.pack_into(fmt, data, at, value)
            with self.subTest(field=at), self.assertRaises(SystemExit):
                split.ue3_body(data, 'bad-summary')

    def test_serialized_chunk_does_not_escape_its_table_entry(self):
        data, _ = package([b'a' * 200000])
        bad = bytearray(data)
        stored_at = struct.unpack_from('<Q', data, 117 + 12)[0]
        struct.pack_into('<I', bad, stored_at + 16, 0x7fffffff)
        with self.assertRaises(SystemExit):
            split.ue3_body(bad, 'bad-block')

    def test_empty_export_still_cannot_point_outside_the_file(self):
        data = bytearray(bulk_package())
        struct.pack_into('<iQ', data, 192 + 32, 0, (1 << 63) - 1)
        with self.assertRaises(SystemExit):
            split.ue3_body(data, 'empty-export')


if __name__ == '__main__':
    unittest.main()
