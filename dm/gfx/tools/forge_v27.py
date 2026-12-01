"""Bounded Scimitar v27 Forge reader for LZO1X blocks (no native dependency)."""
import struct

MAGIC = b'scimitar\0'
BLOCK = bytes.fromhex('33aafb5799fa0410')
MAX_BLOCK = 128 << 20  # Intro's largest decoded block is 93,359,156 bytes.


def lzo1x(src, size):
    if not 0 <= size <= MAX_BLOCK:
        raise ValueError('invalid LZO output size')
    p = 0
    out = bytearray()

    def byte():
        nonlocal p
        if p >= len(src): raise ValueError('truncated LZO token')
        v = src[p]; p += 1
        return v

    def extended(base):
        n = byte()
        while n == 0:
            base += 255
            if base > size: raise ValueError('oversized LZO length')
            n = byte()
        return base + n

    def literals(n):
        nonlocal p
        if n > len(src) - p or n > size - len(out): raise ValueError('LZO literal overflow')
        out.extend(src[p:p+n]); p += n

    def match(distance, n):
        if not 0 < distance <= len(out) or n > size - len(out): raise ValueError('LZO match overflow')
        start = len(out) - distance
        if n <= distance: out.extend(out[start:start+n])
        else:
            pattern = out[start:]
            out.extend((pattern * ((n + distance - 1)//distance))[:n])

    state = 0
    t = byte()
    if t > 17:
        n = t - 17; literals(n); state = min(n, 4); t = byte()
    while True:
        if t < 16 and state == 0:
            n = t if t else extended(15)
            literals(n + 3); state = 4; t = byte(); continue
        if t >= 64:
            n = (t >> 5) + 1; distance = 1 + ((t >> 2) & 7) + (byte() << 3); tail = t & 3
        elif t >= 32:
            n = (t & 31) or extended(31)
            w = byte() | (byte() << 8); distance = 1 + (w >> 2); tail = w & 3; n += 2
        elif t >= 16:
            n = (t & 7) or extended(7)
            w = byte() | (byte() << 8); distance = ((t & 8) << 11) + (w >> 2); tail = w & 3
            if distance == 0:
                if t != 17 or w != 0 or p != len(src) or len(out) != size: raise ValueError('invalid LZO end marker or size')
                return bytes(out)
            distance += 0x4000; n += 2
        else:
            n = 3 if state == 4 else 2
            distance = (0x801 if state == 4 else 1) + (t >> 2) + (byte() << 2); tail = t & 3
        match(distance, n); literals(tail); state = tail; t = byte()


def entries(d):
    if len(d) < 21 or d[:9] != MAGIC or struct.unpack_from('<I', d, 9)[0] != 27:
        raise ValueError('not a Scimitar v27 Forge')
    hdr = struct.unpack_from('<Q', d, 13)[0]
    if not 21 <= hdr <= len(d) - 44: raise ValueError('Forge data header outside file')
    count = struct.unpack_from('<I', d, hdr)[0]
    tab = struct.unpack_from('<q', d, hdr + 36)[0]
    seen = set(); out = []
    while tab != -1:
        if tab in seen or not 0 <= tab <= len(d)-48: raise ValueError('invalid Forge table chain')
        seen.add(tab)
        n, _, idx, nxt, _, _, names, _ = struct.unpack_from('<IIqqIIqq', d, tab)
        if n > count-len(out) or not 0 <= idx <= len(d)-20*n or not 0 <= names <= len(d)-192*n:
            raise ValueError('Forge index outside file')
        for i in range(n):
            off, _, size = struct.unpack_from('<QQI', d, idx + 20*i)
            if off > len(d) or size > len(d)-off: raise ValueError('Forge entry outside file')
            name = bytes(d[names+192*i+44:names+192*(i+1)]).split(b'\0',1)[0].decode('latin1')
            out.append((off,size,name))
        tab = nxt
    if len(out) != count: raise ValueError('Forge entry count mismatch')
    return out


def decoded_blocks(d, off, size):
    if not 0 <= off <= len(d) or not 0 <= size <= len(d)-off: raise ValueError('Forge entry outside file')
    end = off + size; p = off
    while (p := d.find(BLOCK, p, end)) >= 0:
        if p + 17 > end: raise ValueError('truncated Forge block')
        ver, typ, _, _, n = struct.unpack_from('<HBHHH', d, p+8)
        if typ != 0 or ver not in (1,2): raise ValueError('unsupported Forge compression')
        fmt = '<HH' if ver == 1 else '<II'; stride = struct.calcsize(fmt)
        q = p + 17 + stride*n
        if q > end: raise ValueError('truncated Forge chunk table')
        out = bytearray()
        for i in range(n):
            raw, stored = struct.unpack_from(fmt, d, p+17+stride*i)
            if raw > MAX_BLOCK-len(out) or q+4+stored > end: raise ValueError('Forge chunk outside bounds')
            c = bytes(d[q+4:q+4+stored]); q += 4+stored
            out.extend(c if raw == stored else lzo1x(c, raw))
        yield p-off, bytes(out)
        p = q
