"""Selective PKH/KPKy shader reader. Opted into by the audited game profile.

Unknown KPKy may be non-shader resources (including possible mesh data); marker
absence never proves that. Refuse incomplete coverage and use Android diagnostics.
"""
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

MAGICS = ()
JOB = 'PKH'
TITLE = '01001C700873E000'
ROOT = 'resource/target/nx/pack/mount/retail'
ARCHIVES = ('archive_patch10', 'archive00', 'archive01')
MAX_INDEX = MAX_ENTRY = 8 << 20
PREFIX = 4096
PREFIX_INPUT = 16384
BNSH = b'BNSH\0\0\0\0'
CONTROL = bytes.fromhex('34127698')
STAGES = ('vertex', 'pixel', 'tess_control', 'tess_eval', 'geometry', 'compute')

def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_pkh(data, length):
    if not 8 <= len(data) <= MAX_INDEX:
        raise ValueError('PKH size outside limit')
    n, = struct.unpack_from('>I', data, 4)
    if not 0 < n < 300000 or len(data) != 8 + 24 * n:
        raise ValueError('PKH count/length mismatch')
    rows = []
    for i in range(n):
        h, reserved, off, size, packed = struct.unpack_from('>IIQII', data, 8 + 24 * i)
        raw = packed or size
        if (not size and packed) or off > length or raw > length - off:
            raise ValueError(f'PKH row {i} outside archive or inconsistent empty entry')
        rows.append((h, reserved, off, size, raw))
    return rows


def read_exact(f, offset, size):
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError('short PK range read')
    return data


def prefix(f, row, limit=PREFIX, input_limit=PREFIX_INPUT):
    _, _, off, size, packed = row
    if not size:
        return b''
    raw = read_exact(f, off, min(packed, input_limit))
    if size == packed:
        return raw[:limit]
    try:
        return zlib.decompressobj().decompress(raw, min(size, limit))
    except zlib.error:
        raise ValueError('invalid zlib prefix') from None


def entry(f, row):
    _, _, off, size, packed = row
    if not 0 < size <= MAX_ENTRY or not 0 < packed <= MAX_ENTRY:
        raise ValueError('entry exceeds 8 MiB limit')
    raw = read_exact(f, off, packed)
    if size == packed:
        return raw
    try:
        dec = zlib.decompressobj()
        data = dec.decompress(raw, size + 1)
        if len(data) != size or not dec.eof or dec.unused_data or dec.unconsumed_tail:
            raise ValueError('zlib size/end mismatch')
        return data
    except zlib.error:
        raise ValueError('invalid zlib entry') from None


def bnsh_records(data):
    """Validated independent BNSH spans; no invented cross-slot NVN pairings."""
    records = []
    occupied = 0
    for m in re.finditer(re.escape(BNSH), data):
        off = m.start()
        if off < occupied or off + 0x80 > len(data) or data[off+0x60:off+0x64] != b'grsc':
            continue
        size, = struct.unpack_from('<I', data, off + 0x1c)
        if not 0x900 <= size <= len(data) - off:
            continue
        segment = data[off:off+size]
        ctrl = segment.find(CONTROL, 0x80, min(size, 0x1200))
        if ctrl < 0 or ctrl + 0x718 > size:
            continue
        stage, = struct.unpack_from('<I', segment, ctrl + 0x714)
        if stage >= len(STAGES):
            continue
        records.append({'offset': off, 'size': size, 'stage': STAGES[stage], 'sha256': digest(segment)})
        occupied = off + size
    return records


def sections(data, logical_size):
    """Six optional sections: offset table at +12, length table at +36."""
    if len(data) < 64 or data[:4] != b'KPKy' or struct.unpack_from('<II', data, 4) != (6, 0):
        raise ValueError('unrecognized KPKy section header')
    offsets = struct.unpack_from('<6I', data, 12)
    sizes = struct.unpack_from('<6I', data, 36)
    out, end = [], 64
    for off, size in zip(offsets, sizes):
        if off == size == 0: continue
        if off < end or not size or off > logical_size or size > logical_size-off:
            raise ValueError('KPKy section outside entry or overlapping')
        out.append((off, size))
        end = off + size
    return out


def resource_kind(data, logical_size):
    try: spans = sections(data, logical_size)
    except ValueError: return 'unknown'
    if (spans and spans[0][0] == 64 and len(data) >= 80 and data[64:68] == b'MESH'
            and data[72:76] == b'REM\0' and struct.unpack_from('<I', data, 68)[0] + 8 == spans[0][1]):
        return 'mesh_prefix'
    return 'unknown'


def layout(data, records):
    """Recognize the verified offset table, independent of the slot count.

    For unknown variants, return evidence-only spans, never assert completeness.
    """
    if len(data) < 12 or data[:4] != b'KPKy':
        return 'not_kpky'
    try:
        spans = sections(data, len(data))
        if spans and [r['offset'] for r in records] == [off for off, size in spans] and all(r['size'] <= size for r, (off, size) in zip(records, spans)):
            return 'bnsh_offset_table'
    except ValueError:
        pass
    count, = struct.unpack_from('<I', data, 4)
    if 1 <= count <= 32 and 12 + 4 * count <= len(data):
        offsets = list(struct.unpack_from('<' + 'I' * count, data, 12))
        if (len(records) == count and offsets == [r['offset'] for r in records]
                and offsets[0] >= 12 + 4 * count
                and all(r['offset'] + r['size'] <= (offsets[i+1] if i+1 < count else len(data))
                        for i, r in enumerate(records))):
            return 'bnsh_offset_table'
    return 'unrecognized_with_bnsh' if records else 'unrecognized_without_bnsh'


def jobs(ss, files):
    if ss.GAME.get('shader_archive', '') != 'pkh':
        return [], set()
    paths = {rel.lstrip('/'): path for path, rel in files}
    todo, claimed = [], set()
    for name in ARCHIVES:
        rel = f'{ROOT}/{name}.pk'
        if rel not in paths:
            if name == 'archive_patch10': continue
            raise ValueError('required PK archive is missing')
        if rel + 'h' not in paths: raise ValueError('PKH index is missing')
        todo.append((paths[rel], rel, (JOB, paths[rel+'h'])))
        claimed.update((paths[rel], paths[rel+'h']))
    return todo, claimed


def scan(ss, path, rel, head, args, found, trees):
    # ss.open is the existing RomFS/BKTR wrapper, never a whole-file copy.
    with ss.open(args[2][1], 'rb') as index:
        raw_index = index.read(MAX_INDEX+1)
    rows = decode_pkh(raw_index, ss.os.stat(path).st_size)
    ref_file = Path(__file__).resolve().parents[2] / 'games' / TITLE / 'shader_reference.json'
    ref = json.loads(ref_file.read_text())['archives'].get(Path(rel).stem)
    previous = {e['entry']: e for e in ref['entries']} if ref and digest(raw_index) == ref['pkh_sha256'] else None
    unresolved = 0
    with ss.open(path, 'rb') as f:
        for i, row in enumerate(rows):
            if not row[3]: continue
            if previous is not None and i not in previous: continue
            head = prefix(f, row, 64, 256)
            if len(head) < min(4, row[3]): head = prefix(f, row)
            if len(head) < min(4, row[3]): raise ValueError('PKH prefix unreadable')
            if head[:4] != b'KPKy': continue
            if row[3] > MAX_ENTRY or row[4] > MAX_ENTRY:
                unresolved += 1
                continue
            blob = entry(f, row)
            records = bnsh_records(blob)
            if not records and resource_kind(blob, len(blob)) == 'mesh_prefix':
                continue  # full bounded entry inspected, not an extrapolation from a prefix
            if layout(blob, records) != 'bnsh_offset_table':
                unresolved += 1
                continue
            before = previous.get(i, {}).get('slots') if previous is not None else None
            if before and [(x['stage'], x['bnsh_sha256']) for x in before] != [(x['stage'], x['sha256']) for x in records]:
                raise ValueError('shader bytes differ from audited manifest')
            for r in records:
                # Each BNSH is parsed at its own declared boundary. Do not
                # manufacture VS/PS pairs from neighboring KPKy slots.
                body = blob[r['offset']:r['offset']+r['size']]
                label = f'/{rel}#PKH@{i}:{row[0]:08x}#slot@{r["offset"]:x}'
                found.extend(ss.bnsh_shaders(body, 0, label))
    if unresolved:
        ss.red(f'{rel}: {unresolved} KPKy resources remain unclassified; use the integrated Shader diagnostics report before claiming shader coverage')
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
