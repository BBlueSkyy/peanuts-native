"""Reproduce the neutral account JPEG from baseline JPEG primitives, no image input."""
import io
import re
import struct
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def neutral_jpeg():
    """256x256 YCbCr 4:2:0, every DCT coefficient zero -> uniform RGB(128,128,128).

    A single quantization table (16 everywhere) and one-symbol Huffman tables
    encode DC category zero and AC end-of-block as a zero bit each. There are
    16x16 MCUs with six blocks each: 3072 zero bits (384 bytes). These parameters
    fully define the asset; there is no console-derived image or input bitmap.
    """
    def segment(marker, payload):
        return b'\xff' + bytes([marker]) + struct.pack('>H', len(payload) + 2) + payload
    return (
        b'\xff\xd8'
        + segment(0xe0, b'JFIF\0\x01\x01\x00\x00\x01\x00\x01\x00\x00')
        + segment(0xdb, b'\0' + bytes([16]) * 64)
        + segment(0xc0, struct.pack('>BHHB', 8, 256, 256, 3) + b'\x01\x22\0\x02\x11\0\x03\x11\0')
        + segment(0xc4, b'\0\x01' + bytes(15) + b'\0' + b'\x10\x01' + bytes(15) + b'\0')
        + segment(0xda, b'\x03\x01\0\x02\0\x03\0\0\x3f\0')
        + bytes(384) + b'\xff\xd9'
    )


class AccountImage(unittest.TestCase):
    def test_embedded_bytes_reproduce_exactly(self):
        s = (REPO / 'dm/host/hle_account.c').read_text()
        start = s.index('static const uint8_t default_user_image[]')
        end = s.index('};', start)
        actual = bytes(int(h, 16) for h in re.findall(r'0x([0-9a-fA-F]{2})', s[start:end]))
        self.assertEqual(len(actual), 548)
        self.assertEqual(actual, neutral_jpeg())

    def test_independent_decoder_pixels(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow unavailable')
        with Image.open(io.BytesIO(neutral_jpeg())) as image:
            image.load()
            self.assertEqual(image.size, (256, 256))
            self.assertEqual(image.mode, 'RGB')
            self.assertEqual(image.getextrema(), ((128, 128), (128, 128), (128, 128)))


if __name__ == '__main__':
    unittest.main()
