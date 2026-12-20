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
