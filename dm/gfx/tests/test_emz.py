"""EMZ wrappers in loose files and CPK entries, using only synthetic data."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
os.environ.setdefault('DM_GAME', '010078D000F88000')
import shader_split as split


def wrap(data):
    stream = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    return b'#EMZ' + bytes(4) + struct.pack('<II', len(data), 16) + stream.compress(data) + stream.flush()


class EmzTests(unittest.TestCase):
    def test_decode(self):
        data = b'synthetic shader container' * 100
        self.assertEqual(split.emz_decode(wrap(data), 'test', len(data)), data)

    def test_rejects_invalid_streams(self):
        data = wrap(b'hello' * 20)
        for broken in (data[:12], data[:-1], data + b'x',
                       data[:8] + struct.pack('<I', 1) + data[12:],
                       data[:12] + struct.pack('<I', 4) + data[16:]):
            with self.subTest(broken=broken), self.assertRaises(SystemExit):
                split.emz_decode(broken, 'test', 1024)
        with self.assertRaises(SystemExit):
            split.emz_decode(data, 'test', 99)

    def test_cpk_member_reaches_existing_bnsh_reader(self):
        blob = bytearray(0x80)
        blob[:8] = b'BNSH' + bytes(4)
        struct.pack_into('<I', blob, 0x1c, len(blob))
        blob[0x60:0x64] = b'grsc'
        with patch('cpk.read', return_value=wrap(blob)), patch.object(split, 'bnsh_shaders', return_value=[]) as reader:
            split.cpk_shaders('unused.cpk', 'data.cpk', [('member.emz',)], [])
            reader.assert_called_once()
            self.assertEqual(reader.call_args.args[0], bytes(blob))
            self.assertEqual(reader.call_args.args[2], '/data.cpk/member.emz')

    def test_loose_emz_is_not_filtered(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'member.emz'
            path.write_bytes(wrap(b'hello'))
            data, kind = split.plain_blob(str(path), path.name, path.read_bytes()[:16])
            self.assertEqual(kind, 'emz')
            self.assertEqual(split.emz_decode(data, path.name, 1024), b'hello')


if __name__ == '__main__':
    unittest.main()
