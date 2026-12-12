"""Synthetic PAK v8 variants: four names/u8 method and five names/u32 method."""
import hashlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import uepak


def fstr(s):
    b = s.encode() + b'\0'
    return struct.pack('<i', len(b)) + b


def pak_bytes(v8a, compressed):
    body, index_entries, expected = bytearray(128), [], {}
    for name, raw in [('plain.bin', b'plain-entry'), ('shader.bin', b'LSLG' * 81)]:
        meth = int(compressed and name == 'shader.bin')
        chunks = [zlib.compress(raw[i:i + 64]) for i in range(0, len(raw), 64)] if meth else [raw]
        head = (50 if v8a else 53) + (4 + 16 * len(chunks) if meth else 0)
        off = len(body)
        entry = struct.pack('<qqq', off, sum(map(len, chunks)), len(raw))
        entry += struct.pack('<B' if v8a else '<i', meth) + hashlib.sha1(raw).digest()
        if meth:
            entry += struct.pack('<i', len(chunks))
            cursor = head
            for b in chunks:
                entry += struct.pack('<qq', cursor, cursor + len(b)); cursor += len(b)
        entry += struct.pack('<BI', 0, 64)
        body += entry + b''.join(chunks)
        index_entries.append(fstr(name) + entry); expected[name] = raw
    index = fstr('../../../') + struct.pack('<i', len(expected)) + b''.join(index_entries)
    footer = bytes(16) + struct.pack('<BIIQQ', 0, uepak.PAK_MAGIC, 8, len(body), len(index))
    footer += hashlib.sha1(index).digest() + b'Zlib'.ljust(32, b'\0') + bytes(32 * (3 if v8a else 4))
    return body + index + footer, expected


class PakV8(unittest.TestCase):
    def test_both_variants_read_plain_and_multiple_zlib_blocks(self):
        for v8a in (False, True):
            for compressed in (False, True):
                with self.subTest(v8a=v8a, compressed=compressed), tempfile.TemporaryDirectory() as tmp:
                    data, expected = pak_bytes(v8a, compressed)
                    path = Path(tmp) / 'test.pak'; path.write_bytes(data)
                    pak = uepak.Pak(path)
                    try:
                        self.assertEqual(pak.v8a, v8a)
                        self.assertEqual(pak.version, 8)
                        self.assertEqual(len(pak.methods), 4 if v8a else 5)
                        self.assertEqual(pak.mount, '../../../')
                        self.assertEqual(pak.count, 2)
                        for name, raw in expected.items():
                            self.assertEqual(pak.read(name), raw)
                    finally:
                        pak.f.close()

    def test_four_name_footer_is_only_version_8(self):
        data, _ = pak_bytes(True, False)
        for version in (4, 7, 9, 11, 12):
            with self.subTest(version=version):
                bad = bytearray(data); struct.pack_into('<I', bad, len(bad) - 0xac + 4, version)
                with self.assertRaisesRegex(ValueError, 'no pak footer'):
                    uepak.footer(io.BytesIO(bad))

    def test_invalid_index_extent_is_rejected(self):
        for v8a in (False, True):
            with self.subTest(v8a=v8a):
                data, _ = pak_bytes(v8a, False); data = bytearray(data)
                back = 0xac if v8a else 0xcc
                struct.pack_into('<Q', data, len(data) - back + 8, len(data))
                with self.assertRaisesRegex(ValueError, 'runs past the end'):
                    uepak.footer(io.BytesIO(data))


if __name__ == '__main__':
    unittest.main()
