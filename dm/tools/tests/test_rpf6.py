"""rpf6.py: Rockstar RPF6 archives (Red Dead Redemption). No game files: a synthetic archive (header, entry table, name table) encrypted with a made-up key, and a synthetic
key setup function for key_from_setup, both laid out as the module's comment describes."""
import subprocess
import os
import struct
import sys
import tempfile
import unittest
import zlib
import io
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import rpf6

KEY = bytes(range(0x40, 0x60))   # made up: 32 distinct bytes


def aes_crypt(key, data, decrypt=False):
    # Portable synthetic-fixture test backend; the phone uses its bundled _nxaes.
    args = ['openssl', 'enc', '-aes-256-ecb', '-K', key.hex(), '-nopad', '-nosalt']
    if decrypt: args.append('-d')
    return subprocess.run(args, input=data, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

def aes_encrypt(key, data): return aes_crypt(key, data)
rpf6.aes_decrypt = lambda key, data: aes_crypt(key, data, True)

def encrypt(key, data):
    """RPF6's table encryption run backwards: 16 rounds of AES-256 ECB"""
    for _ in range(rpf6.ROUNDS): data = aes_encrypt(key, data)
    return data


def archive(path, key=KEY, encrypted=True):
    """root/ {a.txt (plain), dir/ {b.bin (zlib, compressed bit), r.wtx (an RSC5 resource)}}: entries 0 root, 1 a.txt, 2 dir, 3 b.bin, 4 r.wtx"""
    plain, packed = b'plain text', zlib.compress(b'x' * 300)
    res_flags = 0x80000000 | 0x40000000 | 0x123
    rsc = rpf6.RSC5 + struct.pack('<II', 0x1e, res_flags) + zlib.compress(b'resource data')
    data_at = 0x800
    a_off, b_off, r_off = data_at, data_at + 0x40, data_at + 0x800   # multiples of 8; a resource's of 0x800, as its offset word's low byte is its type
    entries = [
        (0, 0, 0x80000001, 2, 0),                                                        # root: children 1-2
        (rpf6.joaat('a.txt'), len(plain), a_off // 8, len(plain), 0),                    # a plain file
        (rpf6.joaat('dir'), 0, 0x80000003, 2, 0),                                        # a directory: children 3-4
        (rpf6.joaat('b.bin'), len(packed), b_off // 8, 0x40000000 | 300, 0),             # compressed, 300 bytes decoded
        (rpf6.joaat('r.wtx'), len(rsc), (r_off // 8) | 0x1e, res_flags, 0),              # a resource: type in the offset's low byte
    ]
    table = b''.join(struct.pack('>5I', *e) for e in entries)
    table += bytes(-len(table) % 16)
    names = b'\0\0\0\0a.txt\0dir\0b.bin\0r.wtx\0'
    names += bytes(-len(names) % 16)
    names_at = 0x10 + len(table)
    if encrypted: table, names = encrypt(key, table), encrypt(key, names)
    d = bytearray(data_at + 0x1000)
    d[:16] = rpf6.MAGIC + struct.pack('>3I', len(entries), names_at // 8, rpf6.ENCRYPTED if encrypted else 0)
    d[0x10:0x10 + len(table)] = table
    d[names_at:names_at + len(names)] = names
    d[a_off:a_off + len(plain)] = plain
    d[b_off:b_off + len(packed)] = packed
    d[r_off:r_off + len(rsc)] = rsc
    Path(path).write_bytes(bytes(d))


class Zlib:
    """Stands in for the zstd module: the synthetic archive has zlib streams only"""
    @staticmethod
    def decompress(d): raise AssertionError('no zstd frame in the synthetic archive')


class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, 'test.rpf')

    def tearDown(self):
        self.tmp.cleanup()

    def test_joaat(self):
        self.assertEqual(rpf6.joaat(''), 0)
        self.assertEqual(rpf6.joaat('a'), 0xca2e9442)   # Jenkins one-at-a-time of "a"
        self.assertEqual(rpf6.joaat('Shaders.RPF'), rpf6.joaat('shaders.rpf'))   # lower-cased first

    def test_header(self):
        archive(self.path)
        self.assertEqual(rpf6.header(self.path), (5, 0x10 + 0x70, True))
        Path(self.path).write_bytes(b'RPF7' + bytes(12))
        self.assertIsNone(rpf6.header(self.path))
        Path(self.path).write_bytes(b'RPF6')
        self.assertIsNone(rpf6.header(self.path))   # shorter than a header

    def test_decrypt_round_trip(self):
        blk = struct.pack('>4I', 0, 0, 0x80000001, 2)
        self.assertTrue(rpf6.is_root(rpf6.decrypt(KEY, encrypt(KEY, blk))))
        self.assertFalse(rpf6.is_root(rpf6.decrypt(bytes(range(32)), encrypt(KEY, blk))))
        self.assertEqual(len(rpf6.decrypt(KEY, bytes(40))), 32)   # whole blocks only

    def test_entry_table_and_names(self):
        for encrypted in (True, False):
            with self.subTest(encrypted=encrypted):
                archive(self.path, encrypted=encrypted)
                r = rpf6.Rpf(self.path, KEY)
                files = {e[0]: e for e in r.files}
                self.assertEqual(sorted(files), ['a.txt', 'dir/b.bin', 'dir/r.wtx'])
                self.assertEqual(files['a.txt'][1:5], (0x800, 10, 10, False))
                self.assertEqual(files['dir/b.bin'][3:5], (300, True))
                self.assertEqual(files['dir/r.wtx'][1], 0x1000)   # the resource type byte is not part of the offset
                self.assertIsNone(files['dir/r.wtx'][3])
                with open(self.path, 'rb') as f:
                    self.assertEqual(r.read(f, files['a.txt'], Zlib), b'plain text')
                    self.assertEqual(r.read(f, files['dir/b.bin'], Zlib), b'x' * 300)
                    self.assertEqual(r.read(f, files['dir/r.wtx'], Zlib), b'resource data')

    def test_wrong_key_is_an_error(self):
        archive(self.path)
        with self.assertRaisesRegex(ValueError, 'no root directory'):
            rpf6.Rpf(self.path, bytes(range(32)))

    def test_directory_past_the_table_is_an_error(self):
        archive(self.path, encrypted=False)
        d = bytearray(Path(self.path).read_bytes())
        struct.pack_into('>I', d, 0x10 + 2 * 20 + 12, 9)   # dir claims 9 children
        Path(self.path).write_bytes(bytes(d))
        with self.assertRaisesRegex(ValueError, 'runs past the table'):
            rpf6.Rpf(self.path, KEY)

    def test_empty_entry_does_not_truncate_the_name_table(self):
        archive(self.path, encrypted=False)
        d = bytearray(Path(self.path).read_bytes())
        # An empty file can use the name table's offset without owning bytes.
        header = rpf6.header(self.path)
        assert header is not None
        names_at = header[1]
        struct.pack_into('>3I', d, 0x10 + 20 + 4, 0, names_at // 8, 0)
        Path(self.path).write_bytes(d)
        r = rpf6.Rpf(self.path, None)
        self.assertEqual([entry[0] for entry in r.files], ['a.txt', 'dir/b.bin', 'dir/r.wtx'])


def adrp(a, rd, target):
    imm = ((target & ~0xfff) - (a & ~0xfff)) >> 12
    return 0x90000000 | (imm & 3) << 29 | ((imm >> 2) & 0x7ffff) << 5 | rd


def ldr_q(rt, rn, off): return 0x3dc00000 | (off // 16) << 10 | rn << 5 | rt
def stp_q(rt, rt2, rn, off): return 0xad000000 | ((off // 16) & 0x7f) << 15 | rt2 << 10 | rn << 5 | rt
def add_x(rd, rn, imm): return 0x91000000 | imm << 10 | rn << 5 | rd


def setup_image(words, setups=1):
    """A code segment with the key setup's first instructions, its b.ne, then: adrp x9; ldr q0-q3 from four 16-byte constants; add x8, x0, #8; stp q0, q1, [x8]; stp q2, q3, [x8, #32]; b.
    The constants hold the eight words, each zero-extended to 64 bits (little-endian in memory)"""
    img = bytearray(0x2000)
    consts = 0x1000
    img[consts:consts + 64] = struct.pack('<8Q', *words)
    for n in range(setups):
        at = 0x100 + n * 0x100
        img[at:at + len(rpf6.SETUP)] = rpf6.SETUP
        a = at + len(rpf6.SETUP)
        code = [0x54000001]   # b.ne
        code.append(adrp(a + 4, 9, consts))
        code += [ldr_q(i, 9, i * 16) for i in range(4)]
        code += [add_x(8, 0, 8), stp_q(0, 1, 8, 0), stp_q(2, 3, 8, 32), 0x14000000]
        for i, w in enumerate(code): struct.pack_into('<I', img, a + 4 * i, w)
    return bytes(img), (0, 0x1000)


class KeyFromSetup(unittest.TestCase):
    def test_eight_big_endian_words(self):
        words = [0x11223344 + i * 0x01010101 for i in range(8)]
        img, text = setup_image(words)
        self.assertEqual(list(rpf6.key_from_setup(img, text)), [struct.pack('>8I', *words)])

    def test_every_setup_gives_a_candidate(self):
        img, text = setup_image(list(range(1, 9)), setups=2)
        self.assertEqual(len(list(rpf6.key_from_setup(img, text))), 2)

    def test_words_wider_than_32_bits_give_none(self):
        img, text = setup_image([1 << 32] + list(range(7)))
        self.assertEqual(list(rpf6.key_from_setup(img, text)), [])

    def test_no_setup_outside_the_code_segment(self):
        img, _ = setup_image(list(range(8)))
        self.assertEqual(list(rpf6.key_from_setup(img, (0x400, 0x400))), [])   # the setup at 0x100 is outside

    def test_setup_that_stores_too_little_gives_none(self):
        img, text = setup_image(list(range(8)))
        img = bytearray(img)
        at = 0x100 + len(rpf6.SETUP) + 4 * 8   # the second stp
        struct.pack_into('<I', img, at, 0x14000000)
        self.assertEqual(list(rpf6.key_from_setup(bytes(img), text)), [])


class MemberDecoding(unittest.TestCase):
    def read(self, data, size=None, flags=None, key=None, compressed=True):
        reader = rpf6.Rpf.__new__(rpf6.Rpf)
        reader.path, reader.key = 'synthetic.rpf', key
        entry = ('member', 0, len(data), size, compressed, flags)
        return reader.read(io.BytesIO(data), entry, self.zstd)

    @classmethod
    def setUpClass(cls):
        try:
            from compression import zstd
        except ImportError:
            try:
                from backports import zstd
            except ImportError:
                zstd = None
        cls.zstd = zstd

    def test_zlib_rejects_truncation_and_trailing_data_at_the_same_decoded_size(self):
        raw = b'synthetic shader bytes' * 50
        packed = zlib.compress(raw)
        self.assertEqual(self.read(packed, len(raw)), raw)
        for bad in (packed[:-1], packed + b'junk', packed + packed):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(bad, len(raw))

    def test_raw_deflate_requires_exact_end_and_size(self):
        raw = b'synthetic raw Deflate' * 50
        encoder = zlib.compressobj(wbits=-15)
        packed = encoder.compress(raw) + encoder.flush()
        self.assertEqual(self.read(packed, len(raw)), raw)
        for bad in (packed[:-1], packed + b'junk', packed + packed):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(bad, len(raw))
        for size in (len(raw) - 1, len(raw) + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.read(packed, size)

    def test_known_and_unknown_decoded_sizes_are_bounded(self):
        packed = zlib.compress(bytes(1 << 20))
        # A false declared size cannot trigger the entire 1 MiB allocation.
        with self.assertRaisesRegex(ValueError, 'decoded byte budget'):
            self.read(packed, 32)
        flags = 0xc0000123
        resource = rpf6.RSC5 + struct.pack('<II', 0x1e, flags) + packed
        with patch.object(rpf6, 'MAX_MEMBER', 2048):
            with self.assertRaisesRegex(ValueError, 'decoded byte budget'):
                self.read(resource, flags=flags)

    def test_malformed_resource_cannot_fall_back_to_raw_bytes(self):
        flags = 0x80000123   # No compressed flag; recognized frames must still validate.
        packed = zlib.compress(b'resource')
        prefix = rpf6.RSC5 + struct.pack('<II', 0x1e, flags)
        self.assertEqual(self.read(prefix + packed, flags=flags, compressed=False), b'resource')
        with self.assertRaisesRegex(ValueError, 'truncated frame'):
            self.read(prefix + packed[:-1], flags=flags, compressed=False)
        self.assertEqual(self.read(prefix + b'raw resource', flags=flags, compressed=False), b'raw resource')

    def test_encrypted_resource_preserves_a_clear_tail(self):
        flags = 0xc0000123
        raw = b'synthetic encrypted script' * 20
        packed = zlib.compress(raw)
        whole = len(packed) // 16 * 16
        data = encrypt(KEY, packed[:whole]) + packed[whole:]
        resource = rpf6.RSC85 + struct.pack('<III', 2, flags, 0) + data
        self.assertEqual(self.read(resource, flags=flags, key=KEY), raw)

    def test_truncated_resource_headers_and_stored_sizes(self):
        for magic, full in ((rpf6.RSC5, 12), (rpf6.RSC85, 16)):
            for size in range(4, full):
                with self.subTest(magic=magic, size=size), self.assertRaisesRegex(ValueError, 'truncated RSC header'):
                    self.read(magic + bytes(size - 4), flags=0x80000000)
        self.assertEqual(self.read(b'raw', 3, compressed=False), b'raw')
        with self.assertRaisesRegex(ValueError, 'stored size differs'):
            self.read(b'raw', 4, compressed=False)

    def test_member_and_metadata_budgets_precede_large_reads(self):
        reader = rpf6.Rpf.__new__(rpf6.Rpf)
        reader.path, reader.key = 'synthetic.rpf', None
        f = io.BytesIO(b'small')
        with self.assertRaisesRegex(ValueError, 'member byte budget'):
            reader.read(f, ('oversized', 0, rpf6.MAX_MEMBER + 1, None, True, None), self.zstd)
        self.assertEqual(f.tell(), 0)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'synthetic.rpf'
            archive(path, encrypted=False)
            with patch.object(rpf6, 'MAX_METADATA', 64):
                with self.assertRaisesRegex(ValueError, 'entry table.*budget'):
                    rpf6.Rpf(path, None)
            with patch.object(rpf6, 'MAX_METADATA', 200):
                with self.assertRaisesRegex(ValueError, 'name table.*budget'):
                    rpf6.Rpf(path, None)

    def test_zstandard_single_frame_bounds_and_exact_consumption(self):
        if self.zstd is None: self.skipTest('Python compression.zstd or backports.zstd is required')
        raw = b'synthetic Zstandard shader bytes' * 50
        packed = self.zstd.compress(raw)
        self.assertEqual(self.read(packed, len(raw)), raw)
        for bad in (packed[:-1], packed + b'junk', packed + packed):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(bad, len(raw))
        with self.assertRaisesRegex(ValueError, 'decoded byte budget'):
            self.read(packed, len(raw) - 1)
        flags = 0xc0000123
        resource = rpf6.RSC5 + struct.pack('<II', 0x1e, flags) + packed
        self.assertEqual(self.read(resource, flags=flags), raw)
        with patch.object(rpf6, 'MAX_MEMBER', len(raw) - 1):
            # Keep the stored input under the budget while bounding decoded data.
            with self.assertRaisesRegex(ValueError, 'decoded byte budget'):
                self.read(resource, flags=flags)


if __name__ == '__main__':
    unittest.main()
