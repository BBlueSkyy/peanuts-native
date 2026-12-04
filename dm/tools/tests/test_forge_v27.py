"""Synthetic Scimitar v27 and dependency-free LZO1X reader checks."""
import pathlib
import mmap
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


def archive(payload, empty_entry=False):
    count = 2 if empty_entry else 1
    hdr, tab, idx, names = 0x20, 0x50, 0x80, (0xb0 if empty_entry else 0xa0)
    off = names + 192 * count
    d = bytearray(off)
    d[:21] = forge.MAGIC + struct.pack('<IQ', 27, hdr)
    struct.pack_into('<I', d, hdr, count)
    struct.pack_into('<q', d, hdr + 36, tab)
    struct.pack_into('<IIqqIIqq', d, tab, count, 1, idx, -1, 0, 0, names, off)
    struct.pack_into('<QQI', d, idx, off, 1, len(payload))
    d[names+44:names+48] = b'Test'
    if empty_entry:
        struct.pack_into('<QQI', d, idx + 20, off + len(payload), 2, 0)
        d[names+192+44:names+192+49] = bytes.fromhex('72c8277006')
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
        payload = struct.pack('<II', 4, 0) + block(b'AAAA', encoded=b'\x12A\x40\0\x11\0\0') + block(b'abc', 2)
        # The LZO encoding above is larger than the output; it still represents a compressed chunk.
        d = archive(payload)
        (off, size, name), = forge.entries(d)
        self.assertEqual((size, name), (len(payload), 'Test'))
        self.assertEqual(list(forge.decoded_blocks(d, off, size)),
                         [(8, b'AAAA'), (8 + len(block(b'AAAA', encoded=b'\x12A\x40\0\x11\0\0')), b'abc')])

    def test_empty_index_entry_preserves_other_blocks(self):
        payload = struct.pack('<II', 4, 0) + block(b'abc')
        data = archive(payload, empty_entry=True)
        real, empty = forge.entries(data)
        self.assertEqual(empty[:2], (len(data), 0))
        self.assertEqual(list(forge.decoded_blocks(data, *real[:2])), [(8, b'abc')])
        self.assertEqual(list(forge.block_layouts(data, *empty[:2])), [])
        self.assertEqual(list(forge.decoded_blocks(data, *empty[:2])), [])
        # A zero-length entry still has to point within the archive.
        with self.assertRaisesRegex(ValueError, 'outside file'):
            list(forge.block_layouts(data, len(data) + 1, 0))
        bad = bytearray(data)
        struct.pack_into('<Q', bad, 0x80 + 20, len(data) + 1)
        with self.assertRaisesRegex(ValueError, 'outside file'):
            forge.entries(bad)
        # Never treat a nonempty but truncated dependency header as empty.
        for size in range(1, 8):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, 'truncated Forge dependency header'):
                list(forge.block_layouts(data, real[0], size))

    def test_decoded_block_budget(self):
        payload = (struct.pack('<II', 4, 0) + forge.BLOCK + struct.pack('<HBHHH', 1, 0, 0x8000, 0x8000, 2)
                   + struct.pack('<HHHH', 3, 3, 3, 3)
                   + bytes(4) + b'abc' + bytes(4) + b'def')
        with mock.patch.object(forge, 'MAX_BLOCK', 6):
            self.assertEqual(list(forge.decoded_blocks(payload, 0, len(payload))), [(8, b'abcdef')])
        with mock.patch.object(forge, 'MAX_BLOCK', 5), self.assertRaises(ValueError):
            list(forge.decoded_blocks(payload, 0, len(payload)))

    def test_truncation_and_cycle(self):
        d = archive(struct.pack('<II', 4, 0) + block(b'abc'))
        with self.assertRaises(ValueError):
            forge.entries(d[:-1])
        broken = bytearray(d)
        struct.pack_into('<q', broken, 0x50 + 16, 0x50)
        with self.assertRaises(ValueError):
            forge.entries(broken)
        off, size, _ = forge.entries(d)[0]
        with self.assertRaises(ValueError):
            list(forge.decoded_blocks(d, off, size-1))

    def test_dependencies_and_no_resynchronization(self):
        good = struct.pack('<II', 4, 0) + block(b'abc')
        for bad in (struct.pack('<I', 0xffffffff) + good[4:],
                    struct.pack('<I', 0) + good[4:], good[:8] + b'garbage' + good[8:],
                    good + b'trailing corruption', good[:-1]):
            with self.subTest(bad=bad[:16]), self.assertRaises(ValueError):
                list(forge.block_layouts(bad, 0, len(bad)))

    def test_malformed_chunks(self):
        for raw, stored in ((0, 1), (1, 0), (forge.MAX_BLOCK + 1, 1), (257, 1)):
            payload = (struct.pack('<II', 4, 0) + forge.BLOCK
                       + struct.pack('<HBHHHII', 2, 0, 0x8000, 0x8000, 1, raw, stored) + bytes(5))
            with self.subTest(raw=raw, stored=stored), self.assertRaises(ValueError):
                list(forge.block_layouts(payload, 0, len(payload)))

    def test_incremental_block_exceeds_bytes_budget(self):
        payload = (struct.pack('<II', 4, 0) + forge.BLOCK
                   + struct.pack('<HBHHH', 1, 0, 0x8000, 0x8000, 2)
                   + struct.pack('<HHHH', 3, 3, 3, 3)
                   + bytes(4) + b'abc' + bytes(4) + b'def')
        with mock.patch.object(forge, 'MAX_BLOCK', 3), mock.patch.object(forge, 'SPOOL', 0):
            layouts = list(forge.block_layouts(payload, 0, len(payload)))
            with forge.decoded_view(payload, layouts[0][1]) as view:
                self.assertEqual(view[:], b'abcdef')
            assert isinstance(view, mmap.mmap)
            self.assertTrue(view.closed)
            with self.assertRaises(ValueError): list(forge.decoded_blocks(payload, 0, len(payload)))

    def test_temporary_view_closed_on_scanner_error(self):
        payload = struct.pack('<II', 4, 0) + block(b'abc')
        chunks = list(forge.block_layouts(payload, 0, len(payload)))[0][1]
        with self.assertRaises(RuntimeError), mock.patch.object(forge, 'SPOOL', 0):
            with forge.decoded_view(payload, chunks) as view:
                raise RuntimeError('scanner failed')
        assert isinstance(view, mmap.mmap)
        self.assertTrue(view.closed)

    def test_small_blocks_need_no_temporary_files(self):
        payload = struct.pack('<II', 4, 0) + block(b'abc')
        chunks = list(forge.block_layouts(payload, 0, len(payload)))[0][1]
        with mock.patch.object(forge.tempfile, 'NamedTemporaryFile', side_effect=FileNotFoundError):
            with forge.decoded_view(payload, chunks) as view:
                self.assertEqual(view, b'abc')

    def test_large_spool_does_not_require_path_statvfs(self):
        import tempfile
        payload = struct.pack('<II', 4, 0) + block(b'abc')
        chunks = list(forge.block_layouts(payload, 0, len(payload)))[0][1]
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(forge, 'SPOOL', 0):
            with mock.patch('shutil.disk_usage', side_effect=FileNotFoundError):
                with forge.decoded_view(payload, chunks, directory) as view:
                    self.assertEqual(view[:], b'abc')
            assert isinstance(view, mmap.mmap)
            self.assertTrue(view.closed)
            self.assertEqual(list(pathlib.Path(directory).iterdir()), [])

    def test_archive_over_one_gibibyte(self):
        import tempfile, mmap
        payload = struct.pack('<II', 4, 0) + block(b'abc', 2)
        header = bytearray(archive(payload))
        off = (1 << 30) + 4096
        struct.pack_into('<Q', header, 0x80, off)
        with tempfile.TemporaryFile() as stream:
            stream.write(header); stream.seek(off); stream.write(payload); stream.flush()
            with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                entry, = forge.entries(data)
                self.assertEqual(list(forge.decoded_blocks(data, *entry[:2])), [(8, b'abc')])

    def test_decoded_block_over_one_gibibyte(self):
        # PEANUTS: a real >1 GiB decoded block, with sparse stored chunks: allocation stays
        # bounded by a chunk, and the view includes its exact final byte.
        import mmap, tempfile
        count, width = 32769, 32768
        header = (struct.pack('<II', 4, 0) + forge.BLOCK
                  + struct.pack('<HBHHH', 2, 0, 0x8000, 0x8000, count)
                  + struct.pack('<II', width, width) * count)
        with tempfile.TemporaryFile() as stream:
            stream.write(header)
            for _ in range(count):
                stream.write(bytes(4)); stream.seek(width, 1)
            stream.truncate(); stream.flush()
            with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                chunks = next(forge.block_layouts(data, 0, len(data)))[1]
                with forge.decoded_view(data, chunks) as view:
                    assert isinstance(view, mmap.mmap)
                    self.assertEqual(len(view), count * width)
                    self.assertEqual(view[:4], bytes(4))
                    self.assertEqual(view[-4:], bytes(4))
                assert isinstance(view, mmap.mmap)
                self.assertTrue(view.closed)

    def test_v2_wide_sizes(self):
        raw = b'x' * 70000
        payload = struct.pack('<II', 4, 0) + block(raw, 2)
        self.assertEqual(list(forge.decoded_blocks(payload, 0, len(payload))), [(8, raw)])

    def test_real_scanner_cross_chunk_and_independent_stage_cover(self):
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        from test_split_targeted import bnsh, vs, ps, ss
        v, p = vs(7), ps(8)
        both = bnsh(v, p)
        # The fragment reads location 3; each independent vertex must cover it.
        code = bytearray(p[1]); struct.pack_into('<I', code, 0x48, 0x01000000)
        separate = bytearray(bnsh(v, (p[0], bytes(code))))
        struct.pack_into('<Q', separate, 0x148 + 8 * 4, 0)
        vertex = bytes(separate)
        fragment = bytearray(bnsh(v, (p[0], bytes(code))))
        struct.pack_into('<Q', fragment, 0x148, 0)
        raw = both + vertex + bytes(fragment)
        cut = len(both) + 3  # the second BNSH signature crosses a Forge chunk boundary
        payload = (struct.pack('<II', 4, 0) + forge.BLOCK
                   + struct.pack('<HBHHH', 1, 0, 0x8000, 0x8000, 2)
                   + struct.pack('<HHHH', cut, cut, len(raw)-cut, len(raw)-cut)
                   + bytes(4) + raw[:cut] + bytes(4) + raw[cut:])
        with __import__('tempfile').TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'cross.forge'; path.write_bytes(archive(payload, empty_entry=True))
            rel, keys, pairs, extra = ss.scan_file((str(path), 'cross.forge'))
            # Exercise the same virtual NUP path as Android, not only loose files.
            import test_nup
            root = pathlib.Path(directory) / 'dump'; test_nup.dump(root)
            (root / 'base/romfs/cross.forge').write_bytes(path.read_bytes())
            for name, opts in [('raw', ['--raw']), ('default', [])]:
                if name == 'default' and not test_nup.have_zstd(): continue
                packed = test_nup.write_nup(root, pathlib.Path(directory) / (name + '.nup'), *opts)
                virtual = str(packed) + ':base/romfs/cross.forge'
                with self.subTest(nup=name), mock.patch.object(forge, 'SPOOL', 0):
                    self.assertEqual(ss.scan_file((virtual, 'cross.forge')), (rel, keys, pairs, extra))
        self.assertEqual(extra, {})
        self.assertEqual(len(keys), 3)
        self.assertEqual(len(pairs), 1) # only the genuine two-stage variation
        cover_pairs, cover = ss.separable_pairs(keys)
        self.assertTrue(cover_pairs)
        self.assertTrue(any(3 in ss.ps_inputs(keys[key][3]) for key in cover))


if __name__ == '__main__':
    unittest.main()
