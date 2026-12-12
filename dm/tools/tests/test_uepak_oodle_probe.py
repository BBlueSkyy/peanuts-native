"""Reject accidental Oodle headers without suppressing real candidate tables."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import uepak


def table(stream, raw=128):
    return struct.pack('<I', 1) + bytes(20) + struct.pack('<II', 1, len(stream)) + stream + struct.pack('<IB', raw, 3)


def stream(codec=6, payload=b'x'):
    return bytes((0x8c, codec)) + (len(payload) - 1).to_bytes(3, 'big') + payload


class OodleProbe(unittest.TestCase):
    def test_false_candidate_never_calls_decoder_and_does_not_hide_next_table(self):
        # A serialized export can mimic both counts and an Oodle signature.
        false = table(b'\x8c\x06' + bytes(6))
        valid = table(stream(payload=b'abcd'))
        proved = Mock(return_value=True)
        rows = uepak.shader_map_entries(false + valid, proved)
        self.assertEqual(rows, [(len(false) + 32, 9, 128, 3)])
        proved.assert_called_once_with(rows[0])

    def test_known_codecs_require_single_quantum_length(self):
        for codec in (6, 10, 12):
            for payload in (b'x', b'abc', bytes(100)):
                with self.subTest(codec=codec, length=len(payload)):
                    good = stream(codec, payload)
                    self.assertEqual(len(uepak.shader_map_entries(table(good))), 1)
                    self.assertEqual(uepak.shader_map_entries(table(good + b'x')), [])
                    self.assertEqual(uepak.shader_map_entries(table(good[:-1])), [])

    def test_special_quanta_and_selkie_are_left_to_decoder(self):
        for candidate in (b'\x8c\x06\x07\xff\xffX', b'\x8c\x0babc'):
            with self.subTest(candidate=candidate):
                proved = Mock(return_value=True)
                self.assertEqual(len(uepak.shader_map_entries(table(candidate), proved)), 1)
                proved.assert_called_once()
                self.assertEqual(uepak.shader_map_entries(table(candidate), lambda _: False), [])

    def test_multiblock_framing_and_minimum_sizes(self):
        first = stream(payload=b'abc')
        for raw, candidate, valid in ((0x40001, first, False), (0x40001, first + stream(), True),
                                      (0x80001, first + stream(), False), (0x80001, first + stream() * 2, True)):
            with self.subTest(raw=raw, length=len(candidate)):
                self.assertEqual(bool(uepak.shader_map_entries(table(candidate, raw))), valid)
        for n in range(6):
            self.assertEqual(uepak.shader_map_entries(table(stream()[:n])), [] )

    def test_decoder_still_has_the_last_word(self):
        proved = Mock(return_value=False)
        self.assertEqual(uepak.shader_map_entries(table(stream()), proved), [])
        proved.assert_called_once()


if __name__ == '__main__':
    unittest.main()
