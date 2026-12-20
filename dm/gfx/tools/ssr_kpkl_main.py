"""Embedded little-endian KPK resource packs (Darksiders: postprocess, UI, video).

main's pack at 0x18f72b0 has 77 named BNSH files, independently aPLib-packed
in 4096-byte blocks, and a trailing hash/offset directory. All 20 missing keys
in the Moto G100 f974baec log are in these files, including finalpass and binkvideo.
The directory, not a raw control-magic search, provides the record boundaries.
"""
import struct

TAG = '#KPKL@'
KIND = 'KPKl embedded BNSH shaders'
SINGLE_STAGE = (TAG,)
MAX_FILE = 16 * 1024 * 1024


def depack(data, expected):
    """One raw aPLib block, with strict input, match, gamma and output bounds."""
    if not data or not 0 < expected <= 4096: raise ValueError('invalid aPLib block size')
    pos = bits = tag = 0
    out = bytearray()

    def byte():
        nonlocal pos
        if pos >= len(data): raise ValueError('truncated aPLib block')
        value = data[pos]; pos += 1
        return value

    def bit():
        nonlocal bits, tag
        if not bits: tag, bits = byte(), 8
        bits -= 1
        return tag >> bits & 1

    def gamma():
        value = 1
        for _ in range(32):
            value = value * 2 + bit()
            if not bit(): return value
        raise ValueError('aPLib gamma overflow')

    def copy(distance, count):
        if distance <= 0 or distance > len(out): raise ValueError('invalid aPLib match')
        if count > expected - len(out): raise ValueError('aPLib output exceeds block size')
        for _ in range(count): out.append(out[-distance])

    previous, matched = 0, False
    out.append(byte())
    while True:
        if not bit():
            if len(out) >= expected: raise ValueError('aPLib output exceeds block size')
            out.append(byte()); matched = False
        elif not bit():
            distance = gamma()
            if not matched and distance == 2:
                copy(previous, gamma())
            else:
                distance = ((distance - (2 if matched else 3)) << 8) + byte()
                count = gamma() + (distance >= 32000) + (distance >= 1280) + 2 * (distance < 128)
                copy(distance, count); previous = distance
            matched = True
        elif not bit():
            code = byte()
            if code >> 1 == 0: break
            previous = code >> 1; copy(previous, 2 + (code & 1)); matched = True
        else:
            distance = 0
            for _ in range(4): distance = distance * 2 + bit()
            if distance: copy(distance, 1)
            else:
                if len(out) >= expected: raise ValueError('aPLib output exceeds block size')
                out.append(0)
            matched = False
    if len(out) != expected or pos != len(data): raise ValueError('aPLib size or trailing bytes mismatch')
    return bytes(out)


def members(img, base):
    """Yield (name, pack-relative offset, decoded bytes) from a validated pack."""
    def read(fmt, at, limit=len(img)):
        if at < base or at + struct.calcsize(fmt) > limit: raise ValueError('KPKl field outside pack')
        return struct.unpack_from(fmt, img, at)

    version, alignment, block, index, reserved = read('<IIIQQ', base + 4)
    if (version, alignment, block, reserved) != (0, 16, 4096, 0): raise ValueError('unsupported KPKl header')
    if index < 32 or index > len(img) - base - 4: raise ValueError('KPKl index outside image')
    count, = read('<I', base + index)
    if count < 2 or count > 65536: raise ValueError('invalid KPKl directory count')
    end = base + index + 4 + count * 8
    if end > len(img): raise ValueError('truncated KPKl directory')
    directory = dict(read('<II', base + index + 4 + i * 8, end) for i in range(count))
    offsets = sorted(v * alignment for v in directory.values())
    if len(directory) != count or len(set(offsets)) != count or offsets[0] != 32 or offsets[-1] >= index:
        raise ValueError('invalid KPKl member offsets')
    names_at = base + offsets[-1]
    names_size, = read('<Q', names_at, base + index)
    if names_at + names_size != base + index: raise ValueError('KPKl names do not end at directory')
    pos, names = names_at + 8, {}
    while pos < base + index:
        key, length = read('<II', pos, base + index); pos += 8
        if not 0 < length <= 4096 or length > base + index - pos: raise ValueError('invalid KPKl name length')
        name = bytes(img[pos:pos + length]).decode('utf-8'); pos += length
        if key not in directory or key in names or '\0' in name: raise ValueError('invalid KPKl name')
        names[key] = name
    if len(names) + 1 != count or offsets[-1] // alignment in [directory[k] for k in names]:
        raise ValueError('KPKl names/directory mismatch')
    next_offset = dict(zip(offsets, offsets[1:]))
    total = 0
    for key, name in names.items():
        off = directory[key] * alignment
        limit = base + next_offset[off]
        size, blocks = read('<II', base + off, limit)
        if not 0 < size <= MAX_FILE or blocks != (size + block - 1) // block: raise ValueError('invalid KPKl block count')
        total += size
        if total > 64 * 1024 * 1024: raise ValueError('KPKl output exceeds pack limit')
        lengths = read('<' + 'I' * blocks, base + off + 8, limit)
        pos = base + off + 8 + blocks * 4
        if any(not n for n in lengths) or sum(lengths) > limit - pos or base + ((pos - base + sum(lengths) + 15) & ~15) != limit:
            raise ValueError('KPKl blocks outside member')
        if not name.endswith(('.vso', '.fso')): continue
        raw = bytearray()
        for length in lengths:
            raw += depack(img[pos:pos + length], min(block, size - len(raw))); pos += length
        yield name, off, bytes(raw)


def scan_main(ss, img, label):
    if b'KPKl' not in img: return []
    out, pos = [], 0
    while (base := img.find(b'KPKl', pos)) >= 0:
        pos = base + 4
        # The literal name in executable data is not a pack header.
        if base + 32 > len(img) or struct.unpack_from('<III', img, base + 4) != (0, 16, 4096): continue
        try:
            for name, off, raw in members(img, base):
                where = f'{label}{TAG}{base:x}/{off:x}/{name}'
                if len(raw) < 0x100 or raw[:8] != b'BNSH\0\0\0\0' or struct.unpack_from('<I', raw, 0x1c)[0] != len(raw):
                    raise ValueError('KPKl shader is not a complete BNSH')
                rows = ss.bnsh_shaders(raw, 0, where)
                if len(rows) != 1 or rows[0][1] != ('vs' if name.endswith('.vso') else 'ps'):
                    raise ValueError('KPKl shader stage does not match member')
                _, stage, control, code = rows[0]
                out.append((where, stage, control, code))
        except (ValueError, struct.error, UnicodeError) as error:
            ss.red(f'{label}{TAG}{base:x}: {error}')
    return out
