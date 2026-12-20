"""Embedded KPKl discovery, independent aPLib blocks and malformed-file bounds."""
from pathlib import Path
import struct
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fixture
import ssr_kpkl_main as reader


def literal_block(raw):
    out = bytearray(raw[:1])
    tag, used = -1, 8

    def bit(value):
        nonlocal tag, used
        if used == 8: tag, used = len(out), 0; out.append(0)
        out[tag] |= value << (7 - used); used += 1

    for value in raw[1:]: bit(0); out.append(value)
    bit(1); bit(1); bit(0); out.append(0)
    return bytes(out)


def pack(files):
    out = bytearray(32)
    out[:4] = b'KPKl'
    struct.pack_into('<III', out, 4, 0, 16, 4096)
    directory, names = [], bytearray(8)
    for key, (name, raw) in enumerate(files, 1):
        directory.append((key, len(out) // 16))
        blocks = [literal_block(raw[i:i + 4096]) for i in range(0, len(raw), 4096)]
        out += struct.pack('<II', len(raw), len(blocks))
        out += struct.pack('<' + 'I' * len(blocks), *(len(b) for b in blocks))
        out += b''.join(blocks)
        out += bytes(-len(out) % 16)
        encoded = name.encode()
        names += struct.pack('<II', key, len(encoded)) + encoded
    directory.append((0xdeadbeef, len(out) // 16))
    struct.pack_into('<Q', names, 0, len(names))
    out += names
    struct.pack_into('<Q', out, 16, len(out))
    out += struct.pack('<I', len(directory))
    out += b''.join(struct.pack('<II', *row) for row in directory)
    return bytes(out)


def single(pixel=False):
    raw = bytearray(fixture.bnsh())
    struct.pack_into('<Q', raw, 0x148 + (0 if pixel else 4) * 8, 0)
    return bytes(raw)


class KpklMain(unittest.TestCase):
    def test_main_reader_finds_named_stages_across_blocks(self):
        image = b'prefix' + pack([('finalpass.vso', single()), ('finalpass_0.fso', single(True))])
        rows = fixture.ss.shader_readers.scan_main(fixture.ss, image, 'main')
        self.assertEqual([r[1] for r in rows], ['vs', 'ps'])
        self.assertIn('/finalpass_0.fso', rows[1][0])
        self.assertNotIn('#var', rows[0][0])
        self.assertEqual(len(fixture.ss.uniq_keys(rows)), 2)

    def test_nonpack_literal_and_unrelated_main_are_unchanged(self):
        self.assertEqual(reader.scan_main(fixture.ss, b'code without shader resources', 'main'), [])
        self.assertEqual(reader.scan_main(fixture.ss, b'KPKl' + bytes(64), 'main'), [])

    def test_literal_decoder_checks_size_input_and_trailing_data(self):
        raw = bytes(range(256)) * 16
        compressed = literal_block(raw)
        self.assertEqual(reader.depack(compressed, len(raw)), raw)
        for data, size in [(compressed, 4095), (compressed[:-1], 4096),
                           (compressed + b'\0', 4096), (b'', 1), (compressed, 4097)]:
            with self.subTest(size=size, length=len(data)), self.assertRaises(ValueError):
                reader.depack(data, size)

    def test_invalid_match_and_run_bound(self):
        # First literal A, then a short match at distance 127, outside the output.
        with self.assertRaisesRegex(ValueError, 'match'):
            reader.depack(b'A\xc0\xfe', 4)
        # A, then three short distance-1 runs; the first already exceeds size 2.
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            reader.depack(b'A\xc0\x03', 2)

    def test_directory_truncation_and_member_length_are_rejected(self):
        data = pack([('copy.vso', single())])
        for bad in [data[:-1], data[:32] + b'\xff' * 8 + data[40:]]:
            with self.assertRaises((ValueError, struct.error)):
                list(reader.members(bad, 0))

    def test_stage_extension_mismatch_is_rejected(self):
        with self.assertRaises(SystemExit):
            reader.scan_main(fixture.ss, pack([('copy.fso', single())]), 'main')


if __name__ == '__main__':
    unittest.main()
