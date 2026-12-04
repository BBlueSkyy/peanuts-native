"""Synthetic modern UE3 summaries and declared package chunks; no game data."""
import struct

TAG = bytes.fromhex('c1832a9e')


def summary(version=882, licensee=200, header=160, flags=0, compression=0, chunks=0,
            names=0, name_at=0, exports=0, export_at=0, depends=0):
    return (TAG + struct.pack('<HHIi', version, licensee, header, 5) + b'None\0'
            + struct.pack('<I11i', flags, names, name_at, exports, export_at, 0, 0,
                          depends, 0, 0, 0, 0) + bytes(16)
            + struct.pack('<i3i4I', 1, exports, names, 0, 1, 1, compression, chunks))


def chunk(body, block=0x20000, compress=None):
    blocks = [body[i:i + block] for i in range(0, len(body), block)]
    packed = [compress(b) if compress else b for b in blocks]
    return (TAG + struct.pack('<III', block, sum(map(len, packed)), len(body))
            + b''.join(struct.pack('<II', len(c), len(r)) for c, r in zip(packed, blocks))
            + b''.join(packed))


def package(parts, block=0x20000, compress=None, version=882, licensee=200, wide=True):
    packed = [chunk(p, block, compress) for p in parts]
    fmt = '<QIQI' if wide else '<IIII'
    prefix_size = 160 + len(parts) * struct.calcsize(fmt)
    logical, physical = 160, prefix_size
    rows = []
    for raw, stored in zip(parts, packed):
        rows.append(struct.pack(fmt, logical, len(raw), physical, len(stored)))
        logical += len(raw); physical += len(stored)
    head = summary(version, licensee, flags=0x02000000, compression=8, chunks=len(parts))
    head += b''.join(rows)
    head += bytes(prefix_size - len(head))
    return head + b''.join(packed), head


def bulk_package():
    """Two raw exports, each with one compressed BulkData item and a 442-byte gap."""
    import lz4.block
    header = 384
    first = chunk(b'a' * 1000, compress=lambda b: lz4.block.compress(b, store_size=False))
    second = chunk(b'b' * 2000, compress=lambda b: lz4.block.compress(b, store_size=False))
    def export_body(at, raw, packed, prefix=0, suffix=0):
        start = at + prefix + 24
        return b'm' * prefix + struct.pack('<IIQQ', 0x100, raw, len(packed), start) + packed + b't' * suffix
    a = export_body(header, 1000, first, suffix=32)
    b = export_body(header + len(a), 2000, second, prefix=386)
    data = bytearray(summary(header=header, names=1, name_at=160, exports=2, export_at=192, depends=328))
    data += bytes(header - len(data))
    data[160:177] = struct.pack('<i', 5) + b'None\0' + bytes(8)
    for i, (start, body) in enumerate(((header, a), (header + len(a), b))):
        row = 192 + 68 * i
        struct.pack_into('<iQ', data, row + 32, len(body), start)
    return bytes(data) + a + b
