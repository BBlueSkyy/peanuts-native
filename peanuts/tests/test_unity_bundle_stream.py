"""UnityFS selective reads: real block layout, synthetic contents only."""
from pathlib import Path
import lzma
import struct
import sys
import tracemalloc
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
import lz4.block
import unityfs


def serialized(version=22):
    data = bytearray(512)
    struct.pack_into('>IIII', data, 0, 64, len(data), version, 128)
    if version == 22: struct.pack_into('>Iqqq', data, 20, 64, len(data), 128, 0)
    return bytes(data)


def bundle(nodes, fmt=7, kind=3, tail=False, padding=False, bad_range=False):
    data = b''.join(b for _, b in nodes)
    def compress(b):
        if kind == 0: return b
        if kind in (2, 3): return lz4.block.compress(b, store_size=False)
        return bytes([93]) + struct.pack('<I', 1 << 20) + lzma.compress(b, format=lzma.FORMAT_RAW,
            filters=[dict(id=lzma.FILTER_LZMA1, dict_size=1 << 20, lc=3, lp=0, pb=2)])
    blocks = [data[i:i + 65536] for i in range(0, len(data), 65536)]
    packed = [compress(b) for b in blocks]
    info = bytes(16) + struct.pack('>i', len(blocks))
    info += b''.join(struct.pack('>IIH', len(b), len(c), kind) for b, c in zip(blocks, packed))
    info += struct.pack('>i', len(nodes)); off = 0
    for name, b in nodes:
        info += struct.pack('>qqI', off, len(data) + 1 if bad_range else len(b), 0) + name.encode() + b'\0'
        off += len(b)
    ci = compress(info)
    head = b'UnityFS\0' + struct.pack('>I', fmt) + b'5.x.x\0' + b'2020.3.33f1\0'
    sizepos = len(head)
    head += struct.pack('>qIII', 0, len(ci), len(info), 0x40 | kind | (0x80 if tail else 0) | (0x200 if padding else 0))
    if fmt >= 7: head += bytes(-len(head) % 16)
    if not tail: head += ci
    if padding: head += bytes(-len(head) % 16)
    result = head + b''.join(packed) + (ci if tail else b'')
    return result[:sizepos] + struct.pack('>q', len(result)) + result[sizepos + 8:]


class UnityBundleStream(unittest.TestCase):
    def test_headers_not_names_and_cross_block_reads(self):
        nodes = [('prefix', b'x' * 65520), ('anything.resource', serialized()),
                 ('looks.assets', b'not serialized' * 10000), ('second', serialized(17)), ('empty', b'')]
        expected = [nodes[1], nodes[3]]
        for fmt in (6, 7):
            for kind in (0, 1, 2, 3):
                for tail, padding in ((False, False), (True, False), (False, True), (True, True)):
                    with self.subTest(fmt=fmt, kind=kind, tail=tail, padding=padding):
                        d = bundle(nodes, fmt, kind, tail, padding)
                        self.assertEqual(unityfs.bundle_files(d), nodes)
                        self.assertEqual(list(unityfs.serialized_bundle_files(d)), expected)

    def test_resource_blocks_are_not_inflated_or_retained(self):
        nodes = [('one', serialized()), ('stream', bytes(8 << 20)), ('two', serialized())]
        d = bundle(nodes)
        original = unityfs._decomp
        with mock.patch.object(unityfs, '_decomp', wraps=original) as decode:
            tracemalloc.start()
            try:
                self.assertEqual(list(unityfs.serialized_bundle_files(d)), [nodes[0], nodes[2]])
                _, peak = tracemalloc.get_traced_memory()
            finally: tracemalloc.stop()
            self.assertLess(decode.call_count, 10)
            self.assertLess(peak, 1 << 20)

    def test_invalid_ranges_and_truncation_fail(self):
        good = bundle([('one', serialized())])
        for d in (good[:-1], bundle([('one', serialized())], bad_range=True)):
            with self.assertRaises(ValueError): list(unityfs.serialized_bundle_files(d))
        with mock.patch.object(unityfs, '_decomp', return_value=b''):
            with self.assertRaises(ValueError): list(unityfs.serialized_bundle_files(good))


if __name__ == '__main__': unittest.main()
