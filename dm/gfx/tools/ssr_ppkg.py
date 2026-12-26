"""KT Engine PPKG v2 archives: read only indexed PFX shader members.

WRC 9 1.2.0 uses stored/LZ4-frame members and NVN code before its control
section. Some compute programs have no code header; use the control's workgroup
through the existing stage/validation helpers, as for other Maxwell programs.
"""
import re
import struct

MAGICS = ((0, b'PPKG'),)
JOB = None
SINGLE_STAGE = ('#PFX@',)
MAX_INDEX = 32 << 20
MAX_EFFECT = 64 << 20


def span(data, offset, size):
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError('PPKG/PFX range lies outside its container')
    return data[offset:offset + size]


def effects(ss, data, label):
    if not data.startswith(b'UNDEFINDENDI'):
        raise ValueError('missing PFX header')
    out = []
    for match in re.finditer(re.escape(ss.CTL_MAGIC), data):
        end = match.start()
        control = span(data, end, 0x880)
        length, = struct.unpack_from('<I', control, 0x704)
        code = span(data, end - length, length)
        where = f'{label}#PFX@{end:#x}'
        stage = ss.glslc_stage(control, code)
        if not stage:
            raise ValueError(f'{where}: unrecognized NVN stage')
        if why := ss.check(where, stage, control, code):
            raise ValueError(f'{where}: {why}')
        out.append((where, stage, control, code))
    return out


def read(ss, path, label):
    import lz4.frame

    out = []
    with ss.open(path, 'rb') as archive:
        size = archive.seek(0, 2)
        archive.seek(0)
        header = archive.read(0x30)
        if len(header) != 0x30 or header[:8] != b'PPKG\x02\0\0\0':
            raise ValueError('unsupported PPKG header (expected version 2)')
        count, index_size = struct.unpack_from('<II', header, 8)
        index_end = 0x30 + index_size
        if index_size > MAX_INDEX or index_end > size or count > index_size // 84:
            raise ValueError('invalid PPKG index bounds')
        index = archive.read(index_size)
        if len(index) != index_size:
            raise ValueError('truncated PPKG index')
        pos = 0
        for _ in range(count):
            name_size, = struct.unpack('<I', span(index, pos, 4))
            name = span(index, pos + 4, name_size)
            pos += 4 + name_size
            entry = span(index, pos, 80)
            pos += 80
            if not name.upper().endswith(b'.PFX'):
                continue
            member = name.decode('utf-8', errors='replace').replace('\\', '/')
            where = f'{label}/{member}'
            offset, stored, raw, codec = struct.unpack_from('<Q8xQQI', entry, 4)
            if offset < index_end or offset + 4 + stored > size:
                raise ValueError(f'{where}: PPKG member exceeds archive bounds')
            if stored > MAX_EFFECT or raw > MAX_EFFECT:
                raise ValueError(f'{where}: PFX exceeds bounded decode limit')
            archive.seek(offset)
            if archive.read(4) != b'PKGB':
                raise ValueError(f'{where}: missing PPKG member marker')
            data = archive.read(stored)
            if len(data) != stored:
                raise ValueError(f'{where}: truncated PPKG member')
            if codec == 2:
                decoder = lz4.frame.LZ4FrameDecompressor()
                try:
                    data = decoder.decompress(data, max_length=raw + 1)
                except (RuntimeError, OverflowError) as error:
                    raise ValueError(f'{where}: invalid PPKG LZ4 frame: {error}') from None
                if not decoder.eof or decoder.unused_data:
                    raise ValueError(f'{where}: expected exactly one complete LZ4 frame')
            elif codec != 0:
                raise ValueError(f'{where}: unsupported PPKG codec {codec}')
            if len(data) != raw:
                raise ValueError(f'{where}: decoded size differs from PPKG index')
            out.extend(effects(ss, data, where))
        if pos != len(index):
            raise ValueError('PPKG entry count differs from index length')
    return out


def scan(ss, path, rel, head, args, found, trees):
    try:
        found += read(ss, path, '/' + rel)
    except ValueError as error:
        ss.red(f'{rel}: {error}')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
