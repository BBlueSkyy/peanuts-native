"""Bounded Android/Prepare PKH reader and diagnostic report regression tests.

All bytes here are synthetic. Owner-provided samples are verified separately,
outside the repository; no game resources form part of this test corpus.
"""
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zlib

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'dm/gfx/tools'), str(REPO / 'dm/tools')]
import ssr_pkh as g


def bnsh(stage=0):
    data = bytearray(0xb00)
    data[:8] = g.BNSH
    data[0x60:0x64] = b'grsc'
    struct.pack_into('<I', data, 0x1c, len(data))
    data[0x2b8:0x2bc] = g.CONTROL
    struct.pack_into('<I', data, 0x2b8 + 0x714, stage)
    return bytes(data)


def kpky(n=6, unknown=False):
    data = bytearray(64)
    data[:4] = b'KPKy'
    struct.pack_into('<I', data, 4, n)
    for i in range(n):
        struct.pack_into('<I', data, 12+4*i, 0xffffffff if unknown else len(data))
        data += bnsh(i % 2)
    return bytes(data)



class SelectiveReader(unittest.TestCase):
    def test_index_bounds_empty_and_64_bit_offsets(self):
        raw = struct.pack('>II', 0, 1) + struct.pack('>IIQII', 0x11223344, 0, 2**33, 0, 0)
        self.assertEqual(g.decode_pkh(raw, 2**33)[0][2], 2**33)
        for bad in (b'', raw[:-1], raw + b'x'):
            with self.assertRaises(ValueError): g.decode_pkh(bad, 2**33)
        with self.assertRaises(ValueError): g.decode_pkh(raw, 2**33-1)

    def test_streaming_prefix_and_bomb_limit(self):
        data = b'KPKy' + b'x' * (g.MAX_ENTRY+1)
        packed = zlib.compress(data)
        class Bounded(io.BytesIO):
            def read(self, n=-1):
                self.assert_read(n)
                return super().read(n)
        stream = Bounded(packed)
        stream.assert_read = lambda n: self.assertTrue(0 <= n <= g.PREFIX_INPUT)
        row = (1, 0, 0, len(data), len(packed))
        self.assertEqual(g.prefix(stream, row), data[:4096])
        with self.assertRaisesRegex(ValueError, 'limit'): g.entry(stream, row)

    def test_zlib_truncation_trailing_and_wrong_length(self):
        raw = kpky()
        packed = zlib.compress(raw)
        self.assertEqual(g.entry(io.BytesIO(packed), (1, 0, 0, len(raw), len(packed))), raw)
        for bad, size in ((packed[:-1], len(raw)), (packed+b'x', len(raw)), (packed, len(raw)-1)):
            with self.assertRaises(ValueError): g.entry(io.BytesIO(bad), (1, 0, 0, size, len(bad)))

    def test_variable_tables_and_unknown_layout_are_distinct(self):
        for n in (1, 3, 6, 8):
            data = kpky(n)
            records = g.bnsh_records(data)
            self.assertEqual(len(records), n)
            self.assertEqual(g.layout(data, records), 'bnsh_offset_table')
        data = kpky(3, unknown=True)
        self.assertEqual(len(g.bnsh_records(data)), 3)
        self.assertEqual(g.layout(data, g.bnsh_records(data)), 'unrecognized_with_bnsh')
        self.assertEqual(g.bnsh_records(b'KPKy' + g.BNSH + bytes(64)), [])

    def test_optional_sections_and_mesh_signature(self):
        data = bytearray(4096)
        data[:4] = b'KPKy'
        struct.pack_into('<I', data, 4, 6)
        struct.pack_into('<I', data, 12, 64)
        struct.pack_into('<I', data, 36, 200)
        data[64:68] = b'MESH'; struct.pack_into('<I', data, 68, 192)
        data[72:76] = b'REM\0'
        self.assertEqual(g.sections(data, len(data)), [(64, 200)])
        self.assertEqual(g.resource_kind(data, len(data)), 'mesh_prefix')
        struct.pack_into('<I', data, 36, len(data))
        with self.assertRaises(ValueError): g.sections(data, len(data))
        self.assertEqual(g.resource_kind(data, len(data)), 'unknown')

    def test_reader_is_opt_in_and_claims_only_pk_sources(self):
        from types import SimpleNamespace
        off = SimpleNamespace(GAME=SimpleNamespace(get=lambda *args: ''))
        self.assertEqual(g.jobs(off, [('huge.pk','anything.pk')]), ([], set()))
        on = SimpleNamespace(GAME=SimpleNamespace(get=lambda *args: 'pkh'))
        rel = g.ROOT + '/archive00.pk'
        rel1 = g.ROOT + '/archive01.pk'
        files = [(rel, rel), (rel+'h', rel+'h'), (rel1, rel1), (rel1+'h', rel1+'h')]
        todo, claimed = g.jobs(on, files)
        self.assertEqual(len(todo), 2)
        self.assertEqual(len(claimed), 4)
        self.assertEqual(todo[0][2][0], 'PKH')

    def test_bundled_reference_covers_prior_manifest_and_recovered_oversize(self):
        r = json.loads((REPO / 'dm/games/01001C700873E000/shader_reference.json').read_text())
        entries = [e for a in r['archives'].values() for e in a['entries']]
        slots = [s for e in entries for s in e.get('slots', [])]
        self.assertEqual(sum(a['indexed_entries'] for a in r['archives'].values()), 88855)
        self.assertEqual(len(entries), 2746)
        self.assertEqual(len(slots), 3018)
        self.assertEqual(len({s['bnsh_sha256'] for s in slots}), 2326)
        self.assertTrue(any(e['entry'] == 7488 and e['hash'] == '52bfd0fb' for e in r['archives']['archive01']['entries']))


if __name__ == '__main__': unittest.main()
