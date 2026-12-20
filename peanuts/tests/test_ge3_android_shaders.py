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
        if n == 6: struct.pack_into('<I', data, 36+4*i, 0xb00)
        data += bnsh(i % 2)
    return bytes(data)


def mesh_resource(size, hidden=None):
    data = bytearray(size)
    data[:4] = b'KPKy'
    struct.pack_into('<I', data, 4, 6)
    struct.pack_into('<2I', data, 12, 64, 264)
    struct.pack_into('<2I', data, 36, 200, size-264)
    data[64:68] = b'MESH'; struct.pack_into('<I', data, 68, 192)
    data[72:76] = b'REM\0'
    if hidden:
        off, body = hidden
        data[off:off+len(body)] = body
    return bytes(data)



class SelectiveReader(unittest.TestCase):
    def test_streams_oversized_mesh_and_finds_late_shader_across_blocks(self):
        body = bnsh()
        offset = g.MAX_ENTRY + g.STREAM_BLOCK - 4
        data = mesh_resource(offset + len(body) + 80, (offset, body))
        packed = zlib.compress(data)
        class Bounded(io.BytesIO):
            def read(inner, n=-1):
                self.assertTrue(0 <= n <= g.STREAM_BLOCK)
                return super().read(n)
        audit = {}
        row = (1, 0, 0, len(data), len(packed))
        records = list(g.streamed_bnsh(g.entry_chunks(Bounded(packed), row), len(data), audit))
        self.assertEqual(records, [(offset, body)])
        self.assertEqual(audit['decoded_bytes'], len(data))
        self.assertEqual(audit['sha256'], g.digest(data))
        self.assertTrue(audit['complete'])
        self.assertEqual(audit['resource'], 'mesh_prefix')

    def test_prefix_does_not_suppress_shaders_or_other_formats(self):
        for hidden in (g.STREAM_BLOCK-3, 2*g.STREAM_BLOCK-1):
            data = mesh_resource(3*g.STREAM_BLOCK, (hidden, bnsh(1)))
            audit = {}
            records = list(g.streamed_bnsh((data[i:i+127] for i in range(0, len(data), 127)), len(data), audit))
            self.assertEqual([off for off, _ in records], [hidden])
        data = mesh_resource(3*g.STREAM_BLOCK, (2*g.STREAM_BLOCK, b'BAHS'))
        audit = {}
        self.assertEqual(list(g.streamed_bnsh((data,), len(data), audit)), [])
        self.assertTrue(audit['complete'])
        self.assertEqual(audit['non_shader_marker_hits'], 1)

    def test_reported_unaligned_bahs_match_does_not_hide_a_late_shader(self):
        # Owner log: archive00 PKH[21443], 4,011,252 bytes; a four-byte
        # BAHS match at 0x2792df had stopped inspection before any header check.
        # Synthetic payload reproduces that offset, never proprietary bytes.
        late = 0x300000
        body = bnsh()
        data = bytearray(mesh_resource(4011252, (late, body)))
        data[0x2792df:0x2792df+4] = b'BAHS'
        audit = {}
        records = list(g.streamed_bnsh((data[i:i+32771] for i in range(0, len(data), 32771)), len(data), audit))
        self.assertEqual(records, [(late, body)])
        self.assertEqual(audit['decoded_bytes'], len(data))
        self.assertEqual(audit['non_shader_marker_hits'], 1)
        self.assertTrue(audit['complete'])

    def test_plausible_false_header_is_not_consumed_over_a_real_shader(self):
        data = bytearray(mesh_resource(16384, (8000, bnsh())))
        data[4093:4097] = b'BAHS'
        struct.pack_into('<II', data, 4093+0x18, 8000, 64)
        seen = []
        def reject(magic, body, off):
            seen.append((magic, off))
            return False
        audit = {}
        records = list(g.streamed_bnsh((data[i:i+101] for i in range(0, len(data), 101)), len(data), audit, reject))
        self.assertEqual(seen, [(b'BAHS', 4093)])
        self.assertEqual(records, [(8000, bnsh())])
        self.assertTrue(audit['complete'])

    def test_genuine_bahs_and_glslc_use_existing_validating_parsers(self):
        sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
        import fuzz_shader_split as fixture
        for packed, parser in ((fixture.bahs(), fixture.ss.bahs_shaders),
                               (fixture.glslc([fixture.VS, fixture.PS]), fixture.ss.glslc_shaders)):
            offset = 65533
            data = mesh_resource(offset + len(packed) + 80, (offset, packed))
            stages = []
            def parse(magic, body, at, parser=parser, stages=stages):
                result = parser(body, 'synthetic-pkh')
                stages.extend(result)
                return bool(result)
            audit = {}
            resources = list(g.streamed_bnsh((data[i:i+79] for i in range(0, len(data), 79)), len(data), audit, parse))
            self.assertEqual(resources, [(offset, packed)])
            self.assertEqual({x[1] for x in stages}, {'vs', 'ps'})
            self.assertEqual(audit['extra_shader_containers'], 1)
            self.assertTrue(audit['complete'])
            with self.assertRaisesRegex(ValueError, 'requires control/code validation'):
                list(g.streamed_bnsh((data,), len(data), {}))

    def test_stream_validates_end_after_last_shader_and_all_section_bounds(self):
        data = kpky()
        packed = zlib.compress(data)
        for raw, length in ((packed[:-1], len(data)), (packed+b'x', len(data)), (packed, len(data)-1)):
            with self.assertRaises(ValueError):
                list(g.streamed_bnsh(g.entry_chunks(io.BytesIO(raw), (1, 0, 0, length, len(raw))), length, {}))
        bad = bytearray(data); struct.pack_into('<I', bad, 36, len(data))
        with self.assertRaisesRegex(ValueError, 'overlapping|outside'):
            list(g.streamed_bnsh((bad,), len(bad), {}))

    def test_separable_cover_tag_applies_only_to_single_stage_programs(self):
        rows = [('main#BNSH@0x40#var0', 'vs', b'a', b'b'),
                ('/resource.pk#PKH@5#BNSH@0x0#var0', 'ps', b'c', b'd'),
                ('main#BNSH@0x100#var0', 'vs', b'a', b'b'),
                ('main#BNSH@0x100#var0', 'ps', b'c', b'd')]
        normalized = g.independent_stages(rows)
        self.assertNotIn('#var', normalized[0][0])
        self.assertIn(g.TAG, normalized[0][0])
        self.assertNotIn('#var', normalized[1][0])
        self.assertEqual(normalized[2:], rows[2:])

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
