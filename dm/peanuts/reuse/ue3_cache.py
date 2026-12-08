"""Checked legacy UE3 package and shader envelopes, shared by desktop and phone."""
import struct
import re


def full_package(head, tag):
    """Whole-file UE3 compression; a normal package has a positive u16 version."""
    return (len(head) >= 16 and head[:4] == tag
            and struct.unpack_from('<I', head, 4)[0] in (0x20000, 0x80000))


def package_summary(data, label, api):
    """Modern UE3 summary through CompressedChunks, bounded before any decode."""
    if data[:4] != api.UE3_TAG:
        api.red(f'{label}: invalid UE3 package tag')
    version, licensee = api.field(data, '<HH', 4, label)
    if not 584 <= version < 0x8000:
        api.red(f'{label}: unsupported UE3 summary version {version}')
    header, length = api.field(data, '<Ii', 8, label)
    size = length if length >= 0 else -2 * length
    if not size or size > len(data) - 16:
        api.red(f'{label}: invalid UE3 folder name length')
    if data[16 + size - (1 if length > 0 else 2):16 + size] != (b'\0' if length > 0 else b'\0\0'):
        api.red(f'{label}: unterminated UE3 folder name')
    at = 16 + size
    fields = api.field(data, '<I11i', at, label)
    (flags, names, name_at, exports, export_at, imports, import_at,
     depends, guids_at, import_guids, export_guids, thumbnails) = fields
    if min(names, exports, imports, import_guids, export_guids) < 0:
        api.red(f'{label}: negative UE3 table count')
    # GUID, generation count, three words per generation, engine/cooker versions.
    at += 48 + 16
    generations = api.field(data, '<i', at, label)[0]
    at += 4
    if generations < 0 or generations > (len(data) - at) // 12:
        api.red(f'{label}: invalid UE3 generation count')
    at += generations * 12 + 8
    compression, count = api.field(data, '<Ii', at, label)
    at += 8
    if count < 0 or count > (len(data) - at) // 16:
        api.red(f'{label}: invalid UE3 compressed chunk count')
    if bool(count) != bool(compression) or (not count and flags & 0x02000000):
        api.red(f'{label}: inconsistent UE3 package compression metadata')
    return dict(version=version, licensee=licensee, header=header, flags=flags,
                names=names, name_at=name_at, exports=exports, export_at=export_at,
                imports=imports, import_at=import_at, depends=depends,
                guids_at=guids_at, thumbnails=thumbnails, table=at, chunks=count)


def chunk_header(data, at, limit, label, api):
    """One explicitly located compression container, including its block table."""
    if data[at:at + 4] != api.UE3_TAG:
        api.red(f'{label}: no compressed chunk at {at:#x}')
    if at + 16 > limit:
        api.red(f'{label}: truncated UE3 chunk header at {at:#x}')
    word = 8 if data[at:at + 8] == api.UE3_TAG + bytes(4) else 4
    fmt = '<QQ' if word == 8 else '<II'
    bs, cs, us = api.field(data, '<QQQ' if word == 8 else '<III', at + word, label)
    if not 0 < bs <= 0x1000000 or not cs or not us:
        api.red(f'{label}: invalid chunk sizes at {at:#x}')
    count = (us + bs - 1) // bs
    table = at + 4 * word
    start = table + 2 * word * count
    if start > limit or cs > limit - start:
        api.red(f'{label}: chunk at {at:#x} exceeds its declared range')
    end, cursor, total = start + cs, start, 0
    for k in range(count):
        stored, raw = api.field(data, fmt, table + 2 * word * k, label)
        if not stored or raw != min(bs, us - total) or stored > end - cursor:
            api.red(f'{label}: invalid block {k} at {at:#x}')
        cursor += stored
        total += raw
    if cursor != end or total != us:
        api.red(f'{label}: chunk totals do not match at {at:#x}')
    return start, end, us, count


def decoded_chunk(data, at, head, label, api):
    cursor = head[0]
    word = 8 if data[at:at + 8] == api.UE3_TAG + bytes(4) else 4
    for k in range(head[3]):
        stored, raw = struct.unpack_from('<QQ' if word == 8 else '<II', data, at + 4 * word + 2 * word * k)
        yield api.ue3_block(data[cursor:cursor + stored], raw, label)
        cursor += stored


def raw_slices(data, start, end):
    # Keep raw exports and inter-export metadata byte-identical without copying
    # a whole large package into RAM. BulkData is the game's serialized payload.
    for at in range(start, end, 0x80000):
        yield data[at:min(at + 0x80000, end)]


def check_tables(summary, size, label, api):
    header = summary['header']
    if not summary['table'] <= header <= size:
        api.red(f'{label}: invalid UE3 header size')
    for count, at, minimum in ((summary['names'], summary['name_at'], 5),
                               (summary['imports'], summary['import_at'], 28),
                               (summary['exports'], summary['export_at'], 40)):
        if count and (at < summary['table'] or at > header or count > (header - at) // minimum):
            api.red(f'{label}: UE3 table exceeds the package header')
    for key in ('depends', 'guids_at', 'thumbnails'):
        if not 0 <= summary[key] <= header:
            api.red(f'{label}: invalid UE3 {key} offset')


def raw_exports(data, summary, label, api):
    """Validate serialized object ranges; no compression search inside exports.

    882/licensee 200 uses 64-bit serial offsets and no PackageFlags trailer;
    standard UE3 uses 32-bit offsets and the trailing PackageFlags word.
    NetObjectCount adds that many 32-bit entries before the GUID.
    """
    count, at = summary['exports'], summary['export_at']
    if not count:
        return []
    limit = min([summary['header']] + [summary[k] for k in
                ('name_at', 'import_at', 'depends', 'guids_at', 'thumbnails') if summary[k] > at])
    wide = (summary['version'], summary['licensee']) == (882, 200)
    ranges = []
    for _ in range(count):
        if at + 68 > limit:
            api.red(f'{label}: truncated UE3 export table at {at:#x}')
        name = struct.unpack_from('<i', data, at + 12)[0]
        size = struct.unpack_from('<i', data, at + 32)[0]
        offset = struct.unpack_from('<q' if wide else '<i', data, at + 36)[0]
        net = struct.unpack_from('<i', data, at + (48 if wide else 44))[0]
        if not 0 <= name < summary['names'] or net < 0 or net > (limit - at - 68) // 4:
            api.red(f'{label}: invalid UE3 export metadata at {at:#x}')
        if size < 0 or not 0 <= offset <= len(data) or size and (offset < summary['header'] or size > len(data) - offset):
            api.red(f'{label}: UE3 export exceeds the file at {at:#x}')
        if size:
            ranges.append((offset, offset + size))
        at += 68 + 4 * net
    if at != limit:
        api.red(f'{label}: UE3 export table does not end at its declared boundary')
    ranges.sort()
    if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        api.red(f'{label}: overlapping UE3 export ranges')
    return ranges


def section_chunks(data, label, api):
    """A named section directory, followed by 64-bit chunks (UE3 768/157).

    Read declared locations, including every section's aggregate and block
    extents. Never search an export's BulkData for compression magic.
    """
    at = 0x68
    count = api.field(data, '<I', at, label)[0]
    at += 4
    if not 0 < count <= 64:
        api.red(f'{label}: invalid UE3 section count')
    plan = []
    for _ in range(count):
        length = api.field(data, '<i', at, label)[0]
        at += 4
        if not 0 < length <= 256 or at + length > len(data) or data[at + length - 1] != 0:
            api.red(f'{label}: invalid UE3 section name')
        at += length
        uoff, usize, coff, csize, blocks = api.field(data, '<QQQQI', at, label)
        at += 36
        if not blocks or blocks > (len(data) - at) // 32:
            api.red(f'{label}: invalid UE3 section chunk count')
        begin = len(plan)
        for _ in range(blocks):
            entry = api.field(data, '<QQQQ', at, label)
            at += 32
            u, us, c, cs = entry
            if not us or not cs or c > len(data) or cs > len(data) - c:
                api.red(f'{label}: UE3 section chunk exceeds file')
            if plan and (u != plan[-1][0] + plan[-1][1] or c != plan[-1][2] + plan[-1][3]):
                api.red(f'{label}: noncontiguous UE3 section chunks')
            head = chunk_header(data, c, c + cs, label, api)
            if head[1] != c + cs or head[2] != us:
                api.red(f'{label}: UE3 section chunk differs from directory')
            plan.append(entry)
        if (plan[begin][0], sum(e[1] for e in plan[begin:]), plan[begin][2], sum(e[3] for e in plan[begin:])) != (uoff, usize, coff, csize):
            api.red(f'{label}: UE3 section totals differ from directory')
    if at > plan[0][2]:
        api.red(f'{label}: UE3 section directory overlaps compressed data')
    return plan


def package_blocks(data, label, api):
    # The serialized directory identifies the layout, independently of a
    # game's licensee revision. Every entry and extent is validated below.
    if data[:4] == api.UE3_TAG and data[0x6c:0x7b] == struct.pack('<I', 11) + b'HeaderData\0':
        plan = section_chunks(data, label, api)
        yield from raw_slices(data, 0, plan[0][2])
        for _, _, at, size in plan:
            yield from decoded_chunk(data, at, chunk_header(data, at, at + size, label, api), label, api)
        end = plan[-1][2] + plan[-1][3]
        if any(memoryview(data)[end:]):
            api.red(f'{label}: nonzero data after UE3 section chunks')
        return
    if full_package(data, api.UE3_TAG):
        at = 0
        while at < len(data) and any(memoryview(data)[at:]):
            head = chunk_header(data, at, len(data), label, api)
            yield from decoded_chunk(data, at, head, label, api)
            at = head[1]
        return
    summary = package_summary(data, label, api)
    if not summary['chunks']:
        check_tables(summary, len(data), label, api)
        exports = raw_exports(data, summary, label, api)
        cursor = 0
        for start, end in exports:
            yield from raw_slices(data, cursor, start)
            yield from raw_slices(data, start, end)
            cursor = end
        yield from raw_slices(data, cursor, len(data))
        return
    # Two serialized FCompressedChunk layouts: standard u32 offsets and the
    # Switch 882/200 u64 offsets. Every candidate must match ALL chunk headers.
    layouts = ('<QIQI',) if (summary['version'], summary['licensee']) == (882, 200) else ('<IIII', '<QIQI')
    plans = []
    for fmt in layouts:
        stride = struct.calcsize(fmt)
        table_end = summary['table'] + stride * summary['chunks']
        if table_end > len(data):
            continue
        plan, previous = [], None
        for k in range(summary['chunks']):
            uoff, usize, coff, csize = struct.unpack_from(fmt, data, summary['table'] + stride * k)
            if not usize or not csize or coff < table_end or coff > len(data) or csize > len(data) - coff:
                break
            if previous and (uoff != previous[0] + previous[1] or coff != previous[2] + previous[3]):
                break
            if not previous and (uoff < summary['table'] or coff < uoff):
                break
            # Validate at the table's location only. Never find another magic.
            if data[coff:coff + 4] != api.UE3_TAG or csize < 16:
                break
            bs, cs, us = struct.unpack_from('<III', data, coff + 4)
            if not 0 < bs <= 0x1000000 or us != usize or 16 + 8 * ((us + bs - 1) // bs) + cs != csize:
                break
            previous = uoff, usize, coff, csize
            plan.append(previous)
        if len(plan) == summary['chunks']:
            plans.append(plan)
    if len(plans) != 1:
        api.red(f'{label}: invalid or ambiguous UE3 package chunk table')
    plan = plans[0]
    check_tables(summary, plan[-1][0] + plan[-1][1], label, api)
    # Keep the physical summary prefix used by existing shader source labels.
    yield from raw_slices(data, 0, plan[0][2])
    for _, usize, at, size in plan:
        head = chunk_header(data, at, at + size, label, api)
        if head[1] != at + size or head[2] != usize:
            api.red(f'{label}: UE3 chunk differs from its summary entry')
        yield from decoded_chunk(data, at, head, label, api)
    end = plan[-1][2] + plan[-1][3]
    if any(memoryview(data)[end:]):
        api.red(f'{label}: nonzero data after the UE3 package chunk table ranges')


def shaders(data, label, out, api):
    """SP_SWITCH target, byte-array length, four u16s, u16 table, raw LZ4.

    The header holds code length, control length, auxiliary data, and table
    count. Only the first two contribute to the decoded size. The original
    UE3 NVN shader constructor skips 8 + 2 * count bytes before decoding.
    A target byte alone is not a signature: require decoded NVN lengths,
    control magic, and a matching SPH before accepting a candidate.
    """
    import lz4.block

    stages = {0: 'vs', 1: 'hs', 2: 'ds', 3: 'ps', 4: 'gs', 5: 'cs', 6: 'vs'}
    entries = global_entries(data, label, api)
    accepted = [] if entries is not None else None
    for match in re.finditer(b'\x0c[\x00-\x06]', data):
        at = match.start() + 2
        if at + 12 > len(data):
            continue
        size, nc, nt, _aux, count = struct.unpack_from('<IHHHH', data, at)
        prefix = 8 + 2 * count
        if not nc or not 0x760 <= nt <= 0x1000 or size <= prefix:
            continue
        # This is part of recognition: unrelated bytes can name a large
        # array/table and happen to land on a later shader's literal magic.
        raw_size = nc + nt
        if size - prefix > raw_size + raw_size // 255 + 16:
            continue
        begin, end = at + 4 + prefix, at + 4 + size
        if begin + 5 > len(data):
            continue
        # LZ4's first literal run can identify a graphics envelope before
        # decode. Headerless compute needs the decoded control for proof.
        strong = data[begin] >> 4 >= 4 and data[begin + 1:begin + 5] in (api.GFX_MAGIC, api.CS_MAGIC)
        if end > len(data):
            if strong:
                api.red(f'{label}: truncated UE3 LZ4 shader at {at:#x}')
            continue
        try:
            raw = lz4.block.decompress(data[begin:end], uncompressed_size=raw_size)
        except lz4.block.LZ4BlockError:
            if strong:
                api.red(f'{label}: invalid UE3 LZ4 shader at {at:#x}')
            continue
        if len(raw) != raw_size or raw[nc:nc + 4] != api.CTL_MAGIC:
            if strong:
                api.red(f'{label}: invalid decoded UE3 LZ4 shader at {at:#x}')
            continue
        code, ctl = raw[:nc], raw[nc:]
        st = stages[data[match.start() + 1]]
        why = api.check(label, st, ctl, code)
        if struct.unpack_from('<I', ctl, 0x20)[0] != nt:
            why = 'serialized control length differs from its own length'
        if st != 'cs' and api.sph_stage(code) != st:
            why = 'serialized stage differs from SPH'
        if why:
            api.red(f'{label}: UE3 LZ4 shader at {at:#x}: {why}')
        out.append((f'{label}#UE3@{at:x}', st, ctl, code))
        if accepted is not None:
            accepted.append((at, end))
    if entries is not None:
        # In this serialized BMSG layout every entry owns one bytecode array.
        # Catch even corrupted headerless compute, whose LZ4 has no GPU magic.
        index = 0
        for begin, end in entries:
            if index >= len(accepted) or not begin <= accepted[index][0] < end:
                api.red(f'{label}: no valid UE3 LZ4 shader in global entry at {begin:#x}')
            if accepted[index][1] > end:
                api.red(f'{label}: UE3 LZ4 shader exceeds global entry at {begin:#x}')
            index += 1
            if index < len(accepted) and accepted[index][0] < end:
                api.red(f'{label}: multiple UE3 LZ4 shaders in global entry at {begin:#x}')
        if index != len(accepted):
            api.red(f'{label}: UE3 LZ4 shader outside the global entry table')


def global_entries(data, label, api):
    """Known BMSG 882/licensee 200 layout with an empty source-hash map.

    Other BMSG layouts keep using the existing readers. Entry skip offsets
    are absolute, following FString, GUID (16 bytes), and SHA-1 (20 bytes).
    """
    if (len(data) < 21 or data[:4] != b'BMSG'
            or struct.unpack_from('<II', data, 4) != (882, 200)
            or data[12] != 12 or struct.unpack_from('<I', data, 13)[0]):
        return None
    count = struct.unpack_from('<I', data, 17)[0]
    if count > (len(data) - 21) // 45:
        api.red(f'{label}: invalid UE3 global shader count')
    at, entries = 21, []
    for _ in range(count):
        if at + 4 > len(data):
            api.red(f'{label}: truncated UE3 global shader entry at {at:#x}')
        length = struct.unpack_from('<i', data, at)[0]
        if length <= 0 or length > len(data) - at - 44 or data[at + 4 + length - 1] != 0:
            api.red(f'{label}: invalid UE3 global shader name at {at:#x}')
        skip_at = at + 4 + length + 36
        end = struct.unpack_from('<I', data, skip_at)[0]
        if not skip_at + 4 <= end <= len(data):
            api.red(f'{label}: invalid UE3 global shader skip offset at {at:#x}')
        entries.append((skip_at + 4, end))
        at = end
    return entries
