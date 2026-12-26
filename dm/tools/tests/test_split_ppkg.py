"""PPKG/PFX scan contract, bounded IO and malformed-input handling; no game data."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import lz4.frame

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
with patch.dict(os.environ, DM_GAME='01001A0011798000'):
    import shader_split as ss
import ssr_ppkg


def stage_record(stage, headerless=False):
    control, code = bytearray(0x880), bytearray(0x100)
    control[:4] = ss.CTL_MAGIC
    struct.pack_into('<I', control, 0x20, len(control))
    struct.pack_into('<I', control, 0x704, len(code))
    if stage == 'cs':
        struct.pack_into('<3I', control, 0x748, 8, 4, 1)
        struct.pack_into('<Q', code, 0, 1) if headerless else None
        if not headerless:
            code[:4] = ss.CS_MAGIC
    else:
        code[:4] = ss.GFX_MAGIC
        struct.pack_into('<I', code, 0x30, (ss.STAGES.index(stage) + 1) << 10 | 1)
        if stage == 'ps':
            code[0x48] = 2
    return bytes(control), bytes(code)


def archive(members):
    index_size = sum(84 + len(name) for name, _, _ in members)
    index, payload = bytearray(), bytearray()
    for name, data, codec in members:
        stored = lz4.frame.compress(data) if codec == 2 else data
        offset = 0x30 + index_size + len(payload)
        index += struct.pack('<I', len(name)) + name
        index += struct.pack('<IQQQQI40x', 0, offset, 0, len(stored), len(data), codec)
        payload += b'PKGB' + stored
    return b'PPKG\x02\0\0\0' + struct.pack('<II', len(members), index_size) + bytes(32) + index + payload


class PpkgTests(unittest.TestCase):
    def scan(self, data):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'chunk.pkg'
            path.write_bytes(data)
            return ss.scan_file_in((str(path), path.name))[1]

    def test_registry_extracts_stored_lz4_and_headerless_compute(self):
        records = [stage_record(s) for s in ('vs', 'ps', 'gs', 'hs', 'ds')]
        records += [stage_record('cs', headerless=True)]
        members = [(b'IGNORE.PTX', b'not a shader', 42)]
        for n, (control, code) in enumerate(records):
            members.append((f'ENGINE\\{n}.PFX'.encode(), b'UNDEFINDENDI' + code + control, n % 2 * 2))
        keys = self.scan(archive(members))
        self.assertEqual(set(keys), {ss.skey(*record) for record in records})
        self.assertEqual({v[1] for v in keys.values()}, {'vs', 'ps', 'gs', 'hs', 'ds', 'cs'})
        pairs, cover = ss.separable_pairs(keys)
        self.assertEqual(len(pairs), len(cover))
        self.assertTrue(all('#PFX@' in v[0] for v in keys.values()))

    def test_rejects_truncated_archive_and_code_before_container(self):
        control, code = stage_record('vs')
        data = archive([(b'A.PFX', b'UNDEFINDENDI' + code + control, 2)])
        with self.assertRaisesRegex(SystemExit, 'exceeds archive bounds'):
            self.scan(data[:-1])
        with self.assertRaisesRegex(SystemExit, 'outside'):
            self.scan(archive([(b'A.PFX', b'UNDEFINDENDI' + control, 0)]))

    def test_rejects_unsupported_version_codec_and_oversize(self):
        data = archive([(b'A.PFX', b'UNDEFINDENDI', 42)])
        with self.assertRaisesRegex(SystemExit, 'unsupported PPKG codec'):
            self.scan(data)
        with self.assertRaisesRegex(SystemExit, 'unsupported PPKG header'):
            self.scan(data[:4] + b'\x01' + data[5:])
        data = bytearray(archive([(b'A.PFX', b'UNDEFINDENDI', 0)]))
        struct.pack_into('<Q', data, 0x30 + 4 + len(b'A.PFX') + 28, ssr_ppkg.MAX_EFFECT + 1)
        with self.assertRaisesRegex(SystemExit, 'bounded decode limit'):
            self.scan(data)

    def test_non_pfx_payload_is_not_read(self):
        # A large sparse texture member must not be read or allocated by Prepare.
        data = bytearray(archive([(b'TEXTURE.PTX', b'', 42)]))
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'large.pkg'
            path.write_bytes(data)
            with path.open('r+b') as f:
                f.truncate(1 << 29)
            reads = []
            real_open = ss.open

            class Traced:
                def __enter__(self):
                    self.f = real_open(str(path), 'rb')
                    return self
                def __exit__(self, *args):
                    self.f.close()
                def seek(self, *args):
                    return self.f.seek(*args)
                def read(self, n):
                    reads.append(n)
                    return self.f.read(n)

            with patch.object(ss, 'open', lambda *args: Traced()):
                self.assertEqual(ssr_ppkg.read(ss, str(path), '/large.pkg'), [])
            self.assertLess(sum(reads), 256)


if __name__ == '__main__':
    unittest.main()
