#!/usr/bin/env python3
"""Generate a larger, entirely synthetic UE3/LZ4 workload outside the repository.

Each package has the same shaders; the workload grows by package count while
unique payload size stays fixed. This tests retention, not shader translation.
"""
import argparse
import os
from pathlib import Path
import struct
import lz4.block


def create(root, packages, shaders, code_bytes):
    root = Path(root)
    romfs = root / 'romfs'; romfs.mkdir(parents=True, exist_ok=True)
    raw = bytearray(struct.pack('<IHH', 0x9e2a83c1, 888, 41))
    for i in range(shaders):
        vertex = i % 10 == 0
        code = bytearray(code_bytes)
        struct.pack_into('<I', code, 0, 0x12345678)
        struct.pack_into('<I', code, 0x30, 0x461 if vertex else 0x1462)
        struct.pack_into('<Q', code, 0x80, i + 1)
        ctl = bytearray(0x980)
        struct.pack_into('<I', ctl, 0, 0x98761234)
        struct.pack_into('<I', ctl, 0x20, len(ctl))
        struct.pack_into('<I', ctl, 0x704, len(code))
        record = b'LSLG' + (b'SV' if vertex else b'SP') + bytes(24) + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl
        raw += struct.pack('<I', len(record)) + record
    blocks = [bytes(raw[i:i + 0x20000]) for i in range(0, len(raw), 0x20000)]
    packed = [lz4.block.compress(b, store_size=False) for b in blocks]
    first = romfs / 'package0000.xxx'
    first.write_bytes(struct.pack('<4I', 0x9e2a83c1, 0x20000, sum(map(len, packed)), len(raw))
                      + b''.join(struct.pack('<II', len(c), len(u)) for c, u in zip(packed, blocks))
                      + b''.join(packed) + bytes(31))
    for i in range(1, packages):
        path = romfs / f'package{i:04}.xxx'
        if not path.exists(): os.link(first, path)
    (root / 'main').write_bytes(b'NSO0' + bytes(0xfc))
    print(f'{packages} packages, {packages * shaders} records, {shaders} unique shaders; {len(raw)} bytes decoded per package')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--packages', type=int, default=128)
    p.add_argument('--shaders', type=int, default=2000)
    p.add_argument('--code-bytes', type=int, default=8192)
    a = p.parse_args()
    if a.packages < 1 or a.shaders < 1 or a.code_bytes < 0x88: p.error('positive counts and code size >= 136 required')
    create(a.output, a.packages, a.shaders, a.code_bytes)
