#!/usr/bin/env python3
"""Synthetic tests for UE3 compressed packages; no game data."""
import ast
import re
import struct
import types
import unittest
import zlib
from pathlib import Path
import lz4.block

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / 'dm/gfx/tools'
NAMES = {'ue3_full_package', 'ue3_package', 'ue3_block', 'ue3_body',
         'ue3_lslg_shaders', 'ue3_shaders', 'field', 'red', 'check',
         'ctl_len', 'nvn2_ctl', 'sph_stage'}
UE3_TAG = bytes.fromhex('c1832a9e')
CTL_MAGIC, GFX_MAGIC, CS_MAGIC = map(bytes.fromhex, ('34127698', '78563412', '79563412'))

def oodle(block, size):
    raise AssertionError('unexpected Oodle decode')

def definitions(path, names, ns):
    tree = ast.parse(path.read_text())
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(body) == len(names)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), 'exec'), ns)

def load():
    from typing import NoReturn
    pak = {'struct': struct}
    definitions(TOOLS / 'uepak.py', {'lslg'}, pak)
    ns = dict(globals(), NoReturn=NoReturn, NVN2_KEY_CTL=0x48,
              SPH_STAGE={1: 'vs', 2: 'hs', 3: 'ds', 4: 'gs', 5: 'ps'},
              UE_TAG={'SV': 'vs', 'SH': 'hs', 'SD': 'ds', 'SG': 'gs', 'SP': 'ps', 'SC': 'cs'},
              uepak=types.SimpleNamespace(lslg=pak['lslg'], OODLE_BLOCK=re.compile(b'\x8c[\x06\x0a\x0b\x0c]')))
    definitions(TOOLS / 'shader_split.py', NAMES, ns)
    return ns

P = load()

def chunk(raw, kind):
    blocks = [raw[i:i + 0x20000] for i in range(0, len(raw), 0x20000)]
    encode = {'raw': lambda x: x, 'lz4': lambda x: lz4.block.compress(x, store_size=False), 'zlib': zlib.compress}[kind]
    packed = [encode(x) for x in blocks]
    return (UE3_TAG + struct.pack('<III', 0x20000, sum(map(len, packed)), len(raw))
            + b''.join(struct.pack('<II', len(c), len(u)) for c, u in zip(packed, blocks))
            + b''.join(packed))

class UE3Test(unittest.TestCase):
    def test_whole(self):
        raw = UE3_TAG + struct.pack('<HH', 888, 41) + b'x' * 190000
        for kind in ('raw', 'lz4', 'zlib'):
            with self.subTest(kind=kind):
                data = chunk(raw, kind) + bytes(31)
                self.assertTrue(P['ue3_package'](data[:16]))
                self.assertEqual(P['ue3_body'](data, 'test'), raw)

    def test_partial(self):
        pre = UE3_TAG + struct.pack('<HH', 888, 41) + b'header'
        a, b = b'a' * 150000, b'b' * 2000
        self.assertEqual(P['ue3_body'](pre + chunk(a, 'lz4') + chunk(b, 'zlib') + bytes(7), 'test'), pre + a + b)

    def test_bad(self):
        good = chunk(b'a' * 200000, 'lz4')
        for data in (good[:-1], good + b'bad', good[:20] + bytes(4) + good[24:], good[:8] + b'\xff' * 4 + good[12:]):
            with self.assertRaises(SystemExit):
                P['ue3_body'](data, 'test')

    def test_record(self):
        code = bytearray(256)
        code[:4] = GFX_MAGIC
        struct.pack_into('<I', code, 0x30, 0x461)
        ctl = bytearray(0x980)
        ctl[:4] = CTL_MAGIC
        struct.pack_into('<I', ctl, 0x20, len(ctl))
        struct.pack_into('<I', ctl, 0x704, len(code))
        rec = b'LSLGSV' + bytes(24) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl
        data = struct.pack('<I', len(rec)) + rec
        rows = P['ue3_shaders'](data, 'test')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], 'vs')
        self.assertEqual(P['ue3_lslg_shaders'](data[:-1], 'test'), [])
        with self.assertRaises(SystemExit):
            P['ue3_shaders'](data.replace(b'LSLGSV', b'LSLGSP'), 'test')
        legacy = struct.pack('<III', len(code) + len(ctl) + 8, len(code), len(ctl)) + code + ctl
        self.assertEqual(len(P['ue3_shaders'](legacy, 'test')), 1)

if __name__ == '__main__':
    unittest.main()
