"""Inline UE3 LZ4 shaders, including table-bearing vertex and raw compute."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import lz4.block

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault('DM_GAME', '01003DD00D658000')
import shader_split as split
from test_ue3_512k import envelope


def record(target=0, table=(0, 1, 7), aux=0, own=None, sph=None):
    code = bytearray(256)
    if target != 5:
        code[:4] = split.GFX_MAGIC
        word = {0: 0x461, 1: 0x861, 2: 0xc61, 3: 0x1462, 4: 0x1061, 6: 0x461}[target]
        struct.pack_into('<I', code, 0x30, sph if sph is not None else word)
    else:
        code[:4] = b'\xf0\x07\xc0\xe2'   # synthetic headerless compute
    ctl = bytearray(0x848)
    ctl[:4] = split.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl) if own is None else own)
    struct.pack_into('<I', ctl, 0x704, len(code))
    struct.pack_into('<IIII', ctl, 0x748, 8, 8, 1, 0)
    header = struct.pack('<HHHH', len(code), len(ctl), aux, len(table))
    payload = header + struct.pack('<' + 'H' * len(table), *table)
    payload += lz4.block.compress(bytes(code + ctl), store_size=False)
    return bytes((12, target)) + struct.pack('<I', len(payload)) + payload, bytes(ctl), bytes(code)


def global_cache(records):
    out = bytearray(b'BMSG' + struct.pack('<IIBII', 882, 200, 12, 0, len(records)))
    for rec in records:
        name = b'Synthetic\0'
        entry = struct.pack('<I', len(name)) + name + bytes(36)
        end = len(out) + len(entry) + 4 + len(rec)
        out += entry + struct.pack('<I', end) + rec
    return bytes(out)


class InlineLZ4(unittest.TestCase):
    def test_all_stages_tables_auxiliary_and_vertex_variant(self):
        for target, stage in enumerate(('vs', 'hs', 'ds', 'ps', 'gs', 'cs', 'vs')):
            rec, ctl, code = record(target, (0, 1, 7, 12), aux=2048)
            rows = split.ue3_shaders(rec, 'synthetic')
            self.assertEqual([(r[1], r[2], r[3]) for r in rows], [(stage, ctl, code)])

    def test_global_entries_cover_compute_and_reject_missing_shader(self):
        vs, _, _ = record()
        cs, _, _ = record(5, ())
        data = global_cache([vs, cs])
        self.assertEqual([r[1] for r in split.ue3_shaders(data, 'synthetic')], ['vs', 'cs'])
        # No NVN code header exists in compute; entry bounds must still catch corruption.
        for bad in (global_cache([vs, cs[:-7]]), global_cache([vs, b'broken']), data[:-1]):
            with self.subTest(length=len(bad)), self.assertRaises(SystemExit):
                split.ue3_shaders(bad, 'synthetic')

        crossed = bytearray(global_cache([vs]))
        skip_at = 21 + 4 + len(b'Synthetic\0') + 36
        struct.pack_into('<I', crossed, skip_at, len(crossed) - 1)
        with self.assertRaisesRegex(SystemExit, 'exceeds global entry'):
            split.ue3_shaders(crossed, 'synthetic')

    def test_reject_recognized_truncation_and_mismatched_control_or_stage(self):
        rec, _, _ = record()
        for bad in (rec[:-1], record(own=0x850)[0], record(sph=0x1462)[0]):
            with self.subTest(length=len(bad)), self.assertRaises(SystemExit):
                split.ue3_shaders(bad, 'synthetic')

    def test_platform_bytes_without_decoded_nvn_are_ignored(self):
        candidate = bytes((12, 0)) + struct.pack('<IHHHH', 16, 256, 0x848, 0, 0) + b'random!!'
        self.assertEqual(split.ue3_shaders(candidate, 'synthetic'), [])

    def test_unrelated_large_array_does_not_claim_later_shader(self):
        rec, ctl, code = record()
        # False header with a table ending at the real record's LZ4 stream.
        data = bytearray(bytes((12, 0)) + struct.pack('<IHHHH', 1000000, 256, 0x848, 0, 10))
        data += bytes(20 - 2 - 12) + rec
        self.assertEqual([r[1:] for r in split.ue3_shaders(bytes(data), 'synthetic')], [('vs', ctl, code)])

    def test_spooled_package_cross_block_record_and_incremental_deduplication(self):
        rec, ctl, code = record()
        body = split.UE3_TAG + struct.pack('<HH', 882, 200)
        body += bytes(0x80000 - len(body) - 10) + rec + rec
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.xxx'
            path.write_bytes(envelope(body))
            sink = split.Shaders()
            split.ue3_file_shaders(str(path), 'synthetic', sink)
            self.assertEqual(set(sink.uniq), {split.skey(ctl, code)})

    def test_helper_participates_in_resume_digest(self):
        self.assertIn(str(ROOT / 'dm/gfx/tools/../../peanuts/reuse/ue3_cache.py'), split.digest_sources())


if __name__ == '__main__':
    unittest.main()
