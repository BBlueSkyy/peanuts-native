"""Checked legacy UE3 package and shader envelopes, shared by desktop and phone."""
import struct
import re


def full_package(head, tag):
    """Whole-file UE3 compression; a normal package has a positive u16 version."""
    return (len(head) >= 16 and head[:4] == tag
            and struct.unpack_from('<I', head, 4)[0] in (0x20000, 0x80000))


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
