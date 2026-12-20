"""God Eater 3: evidence and PKH random-access parser regression tests."""
from pathlib import Path
import importlib.util
import json
import struct
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "dm/games/01001C700873E000"
SCRIPT = ROOT / "peanuts/tests/ge3/ge3_shader_probe_termux.py"


def module():
    spec = importlib.util.spec_from_file_location("ge3_probe", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class IndexReader(unittest.TestCase):
    def test_two_entries_stored_and_compressed(self):
        mod = module()
        one = b"KPKy" + struct.pack("<I", 0x98761234) + 100*b"x"
        two = b"BNTX" + 28*b"y"
        packed = zlib.compress(one)
        pk = packed + two
        items = [(0xAABBCCDD, 0, 0, len(one), len(packed)),
                 (0x12345678, 0, len(packed), len(two), len(two))]
        pkh = struct.pack(">II", 0, len(items))
        for record in items:
            pkh += struct.pack(">IIQII", *record)
        self.assertEqual(mod.decode_pkh(pkh, len(pk)), items)
        self.assertTrue(mod.inspect_header(pk[:64], True).startswith(b"KPKy"))
        self.assertTrue(mod.inspect_header(two, False).startswith(b"BNTX"))

        class Reader:
            def read_file(self, name, offset, size):
                return pk[offset:offset+size]
        self.assertEqual(mod.read_entry(Reader(), "test.pk", items[0]), one)
        self.assertEqual(mod.read_entry(Reader(), "test.pk", items[1]), two)

    def test_zero_byte_tombstone_at_real_reported_index(self):
        mod = module()
        # User's base+v720896 PKH reported row 9272 as offset=39101792,
        # size=0, csize=0, with PK length 2499231605.
        count = 9273
        idx = 9272
        pk_len = 2499231605
        good_row = struct.pack(">IIQII", 0x11223344, 0, 0, 12, 0)
        pkh = bytearray(struct.pack(">II", 0, count) + good_row * count)
        struct.pack_into(">IIQII", pkh, 8 + idx * 24,
                         0xA0B0C0D0, 0, 39101792, 0, 0)
        rows = mod.decode_pkh(pkh, pk_len)
        self.assertEqual(len(rows), count)
        self.assertEqual(rows[idx], (0xA0B0C0D0, 0, 39101792, 0, 0))

    def test_empty_out_of_bounds_and_nonempty_out_of_bounds_rejected(self):
        mod = module()
        for offset, size, compressed, length in (
                (13, 0, 0, 12),
                (11, 2, 0, 12),
                (4, 0, 3, 12)):
            pkh = struct.pack(">II", 0, 1) + struct.pack(">IIQII", 1, 0, offset, size, compressed)
            with self.assertRaises(ValueError):
                mod.decode_pkh(pkh, length)

    def test_reject_short_or_out_of_bounds_indices(self):
        mod = module()
        for content in (b"", b"1234567", struct.pack(">II", 0, 1),
                        struct.pack(">II", 0, 1) + struct.pack(">IIQII", 1, 0, 10, 20, 0)):
            with self.assertRaises(ValueError):
                mod.decode_pkh(content, 12)



class ShaderManifest(unittest.TestCase):
    def test_synthetic_kpky_bounded_six_bnsh_stages(self):
        script = ROOT / "peanuts/tests/ge3/ge3_shader_manifest_termux.py"
        spec = importlib.util.spec_from_file_location("ge3_manifest", script)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        header = bytearray(64)
        header[:4] = b"KPKy"
        struct.pack_into("<I", header, 4, 6)
        blob = header
        for i in range(6):
            struct.pack_into("<I", blob, 12 + 4*i, len(blob))
            stage = bytearray(0xB00)
            stage[:8] = b"BNSH\0\0\0\0"
            stage[0x60:0x64] = b"grsc"
            struct.pack_into("<I", stage, 0x1c, 0xA00)
            stage[0x2b8:0x2bc] = m.CONTROL_MAGIC
            struct.pack_into("<I", stage, 0x2b8 + 0x714, i % 2)
            blob += stage
        records = m.inspect_kpky(blob)
        self.assertEqual([x["stage"] for x in records],
                         ["vertex", "pixel"] * 3)
        self.assertEqual(len(records), 6)
        compressed = zlib.compress(blob)
        class Reader:
            def read_file(self, path, offset, size):
                return compressed[offset:offset + size]
        row = (0xBEEF, 0, 0, len(blob), len(compressed))
        self.assertEqual(m.peek_magic(Reader(), "pk", row)[:4], b"KPKy")
        self.assertEqual(m.read_packed(Reader(), "pk", row), blob)

    def test_kpky_rejects_invalid_record_bounds(self):
        script = ROOT / "peanuts/tests/ge3/ge3_shader_manifest_termux.py"
        spec = importlib.util.spec_from_file_location("ge3_manifest", script)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        blob = bytearray(64)
        blob[:4] = b"KPKy"
        struct.pack_into("<I", blob, 4, 6)
        for i in range(6):
            struct.pack_into("<I", blob, 12 + i*4, 0x10000+i)
        with self.assertRaises(ValueError):
            m.inspect_kpky(blob)



class VariantDiagnostic(unittest.TestCase):
    def test_header_classification_without_six_slot_assumption(self):
        spec = importlib.util.spec_from_file_location(
            "ge3_variants", ROOT / "peanuts/tests/ge3/ge3_kpky_variant_probe_termux.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data = bytearray(4096)
        data[:4] = b"KPKy"
        struct.pack_into("<I", data, 4, 3)
        struct.pack_into("<I", data, 8, 0xAABBCCDD)
        struct.pack_into("<III", data, 12, 64, 400, 800)
        data[64:72] = b"BNSH\0\0\0\0"
        got = mod.classification(data)
        self.assertEqual(got["class"], "bnsh_in_prefix")
        self.assertEqual(got["word4"], 3)
        self.assertEqual(got["first_offsets"], [64, 400, 800])
        self.assertEqual(got["bnsh_prefix_offsets"], [64])
        self.assertEqual(mod.classification(b"KPKy" + b"\0" * 48)["class"],
                         "kpky_no_bnsh_in_prefix")

    def test_entry_index_and_bounds(self):
        spec = importlib.util.spec_from_file_location(
            "ge3_variants", ROOT / "peanuts/tests/ge3/ge3_kpky_variant_probe_termux.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        idx = struct.pack(">II", 0, 2)
        idx += struct.pack(">IIQII", 0x12345678, 0, 40, 100, 30)
        idx += struct.pack(">IIQII", 0xAABBCCDD, 0, 70, 0, 0)
        self.assertEqual(mod.row_at(idx, 0, 100), (0x12345678, 0, 40, 100, 30))
        self.assertEqual(mod.row_at(idx, 1, 100), (0xAABBCCDD, 0, 70, 0, 0))
        with self.assertRaises(ValueError):
            mod.row_at(idx, 0, 69)
        with self.assertRaises(ValueError):
            mod.row_at(idx, 2, 100)


class ProfileEvidence(unittest.TestCase):
    def test_both_builds_and_bringup_state(self):
        rows = [line.split("\t") for line in (PROFILE/"game.tsv").read_text().splitlines()
                if line and not line.startswith("#")]
        records = [r for r in rows if r[0] == "build"]
        self.assertEqual([(r[1], r[2]) for r in records],
                         [("v0", "1.0.0"), ("v720896", "2.5.1")])
        self.assertEqual(len([r for r in rows if r[0] == "address_space" and r[1] == "39"]), 1)
        self.assertIn("status\tbring-up", (PROFILE/"readiness.tsv").read_text())
        data = json.loads((PROFILE/"source_audit.json").read_text())
        self.assertEqual(data["versions"]["v720896"]["main"], "c0f144f5139f542ef1aedc8cdfe34251")
        self.assertEqual(data["bnsh_byte_digest_overlap"]["both"], 986)


if __name__ == "__main__":
    unittest.main()
