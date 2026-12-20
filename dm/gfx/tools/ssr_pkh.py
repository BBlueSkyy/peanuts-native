"""Selective PKH/KPKy shader reader. Opted into by the audited game profile.

Unknown KPKy may be non-shader resources (including possible mesh data); marker
absence never proves that. Refuse incomplete coverage and use Android diagnostics.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import struct
import zlib

MAGICS = ()
JOB = 'PKH'
TAG = '#PKH@'
SINGLE_STAGE = (TAG,)
TITLE = '01001C700873E000'
ROOT = 'resource/target/nx/pack/mount/retail'
ARCHIVES = ('archive_patch10', 'archive00', 'archive01')
MAX_INDEX = MAX_ENTRY = 8 << 20
MAX_STREAM = 128 << 20
STREAM_BLOCK = 64 << 10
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


def entry_chunks(f, row):
    """Read every byte, including oversized meshes, with bounded inflate output.

    No archive/member copy or whole oversized allocation. Sizes and the zlib end
    are checked even after the last shader has been found.
    """
    _, _, off, size, packed = row
    if not 0 < size <= MAX_STREAM or not 0 < packed <= MAX_STREAM:
        raise ValueError('PKH member exceeds the streaming limit')
    decoder = zlib.decompressobj() if size != packed else None
    total = 0
    for at in range(0, packed, STREAM_BLOCK):
        raw = read_exact(f, off + at, min(STREAM_BLOCK, packed-at))
        if decoder is None:
            total += len(raw)
            yield raw
            continue
        try:
            while raw:
                if decoder.eof: raise ValueError('zlib has trailing bytes')
                data = decoder.decompress(raw, min(STREAM_BLOCK, size-total+1))
                raw = decoder.unconsumed_tail
                total += len(data)
                if total > size: raise ValueError('zlib exceeds declared member size')
                if decoder.unused_data: raise ValueError('zlib has trailing bytes')
                if data: yield data
        except zlib.error:
            raise ValueError('invalid PKH zlib member') from None
    if total != size or decoder is not None and not decoder.eof:
        raise ValueError('PKH member is truncated or has the wrong size')


def extra_extent(data, magic, remaining):
    """Size of a structurally plausible BAHS/GLSLC, never a four-byte match.

    The established parser still has to find validated control/code records
    before the streaming reader can consume the candidate as a shader resource.
    """
    if magic == b'BAHS':
        region_size, region = struct.unpack_from('<II', data, 0x18)
        size = region + region_size
        return size if region >= 0x20 and region % 4 == 0 and region_size >= 0x30 and size <= min(MAX_ENTRY, remaining) else 0
    if struct.unpack_from('<I', data, 0x30)[0] == 0xc9 and not struct.unpack_from('<I', data, 0x44)[0]:
        size, count = struct.unpack_from('<I', data, 0x5c)[0], struct.unpack_from('<I', data, 0x64)[0]
        first, stride = 0xa8, 0x98
    else:
        size, count = struct.unpack_from('<I', data, 0x44)[0], struct.unpack_from('<I', data, 0x4c)[0]
        first = stride = 0x90
    return size if 0 < count <= 16 and first + stride * count <= size <= min(MAX_ENTRY, remaining) else 0


def streamed_bnsh(chunks, logical_size, audit, parse_extra=None):
    """Inspect the entire member, never infer shader absence from MESH/REM.

    Shader bodies are retained one at a time. A BAHS/GLSLC marker alone is
    ordinary resource data; header, spans and parsed control/code must agree.
    """
    buffer = bytearray()
    base = 0
    whole = hashlib.sha256()
    header = bytearray()
    markers = (BNSH, b'BAHS', bytes.fromhex('91688619'), CONTROL)

    def consume(final=False):
        nonlocal buffer, base
        while buffer:
            positions = [(p, magic) for magic in markers if (p := buffer.find(magic)) >= 0]
            if not positions:
                n = len(buffer) if final else max(0, len(buffer)-7)
                del buffer[:n]; base += n
                break
            p, magic = min(positions)
            if p:
                del buffer[:p]; base += p
            if magic == CONTROL:
                if len(buffer) < 0x718 and not final: break
                if len(buffer) >= 0x718:
                    ctl_size = struct.unpack_from('<I', buffer, 0x20)[0]
                    stage = struct.unpack_from('<I', buffer, 0x714)[0]
                    if 0x718 <= ctl_size <= 0x20000 and stage < len(STAGES):
                        raise ValueError(f'raw NVN control outside BNSH at {base:#x}; coverage not established')
                del buffer[:1]; base += 1
                continue
            if magic != BNSH:
                needed = 0x20 if magic == b'BAHS' else 0x68
                if len(buffer) < needed and not final: break
                size = extra_extent(buffer, magic, logical_size-base) if len(buffer) >= needed else 0
                if size and len(buffer) < size and not final: break
                if size and len(buffer) >= size:
                    if parse_extra is None:
                        raise ValueError(f'plausible shader resource {magic.hex()} at {base:#x} requires control/code validation')
                    body = bytes(buffer[:size])
                    if parse_extra(magic, body, base):
                        audit['extra_shader_containers'] = audit.get('extra_shader_containers', 0) + 1
                        yield base, body
                        del buffer[:size]; base += size
                        continue
                audit['non_shader_marker_hits'] = audit.get('non_shader_marker_hits', 0) + 1
                # Advance one byte, rather than skipping the declared extent:
                # a false BAHS/GLSLC header must not hide a later real shader.
                del buffer[:1]; base += 1
                continue
            if len(buffer) < 0x80:
                if not final: break
                raise ValueError('truncated BNSH header')
            if buffer[0x60:0x64] != b'grsc':
                del buffer[:1]; base += 1
                continue
            size = struct.unpack_from('<I', buffer, 0x1c)[0]
            if not 0x900 <= size <= min(MAX_ENTRY, logical_size-base):
                raise ValueError(f'BNSH extent outside member/limit at {base:#x}')
            if len(buffer) < size:
                if not final: break
                raise ValueError('truncated BNSH body')
            body = bytes(buffer[:size])
            if len(bnsh_records(body)) != 1:
                raise ValueError(f'BNSH control/stage invalid at {base:#x}')
            yield base, body
            del buffer[:size]; base += size

    for chunk in chunks:
        whole.update(chunk)
        audit['decoded_bytes'] = audit.get('decoded_bytes', 0) + len(chunk)
        if len(header) < 80: header.extend(chunk[:80-len(header)])
        buffer.extend(chunk)
        yield from consume()
    yield from consume(True)
    if len(header) < 64 or header[:4] != b'KPKy': raise ValueError('member changed after KPKy prefix read')
    sections(header, logical_size)  # optional-section extents checked against full logical length
    audit['sha256'] = whole.hexdigest()
    audit['resource'] = resource_kind(header, logical_size)
    audit['complete'] = True


def independent_stages(found):
    """Reuse the splitter's separable-stage input cover, not guessed PSO pairs."""
    counts = Counter(w for w, _, _, _ in found)
    return [(w.replace('#var', TAG + 'var') if counts[w] == 1 and '#BNSH@' in w else w, s, c, k)
            for w, s, c, k in found]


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
    # Index and all candidate contents are verified over the existing BKTR view.
    with ss.open(args[2][1], 'rb') as index:
        raw_index = index.read(MAX_INDEX+1)
    rows = decode_pkh(raw_index, ss.os.stat(path).st_size)
    ref_file = Path(__file__).resolve().parents[2] / 'games' / TITLE / 'shader_reference.json'
    ref = json.loads(ref_file.read_text())['archives'].get(Path(rel).stem)
    previous = {e['entry']: e for e in ref['entries']} if ref and digest(raw_index) == ref['pkh_sha256'] else None
    if previous is not None and any(i >= len(rows) or f'{rows[i][0]:08x}' != e['hash'] for i, e in previous.items()):
        raise ValueError('PKH candidate reference does not match its index')
    audit = {'format': 1, 'archive': Path(rel).stem, 'pkh_sha256': digest(raw_index),
             'reference_reused': previous is not None, 'index_rows': len(rows),
             'complete': False, 'entries': [], 'bnsh_slots': 0, 'mesh_full': 0,
             'mesh_with_shaders': 0, 'oversize_streamed': 0, 'decoded_bytes': 0}
    try:
        with ss.open(path, 'rb') as f:
            for i, row in enumerate(rows):
                if not row[3] or previous is not None and i not in previous: continue
                head = prefix(f, row, 64, 256)
                if len(head) < min(4, row[3]): head = prefix(f, row)
                if len(head) < min(4, row[3]): raise ValueError('PKH prefix unreadable')
                if head[:4] != b'KPKy':
                    if previous is not None: raise ValueError('audited KPKy entry no longer has its magic')
                    continue
                item = {'entry': i, 'hash': f'{row[0]:08x}', 'size': row[3], 'complete': False}
                audit['entries'].append(item)
                records = []
                extra_stages = {}
                def parse_extra(magic, body, off, entry_id=i, entry_hash=row[0], destination=extra_stages):
                    label = f'/{rel}{TAG}{entry_id}:{entry_hash:08x}#slot@{off:x}'
                    stages = ss.bahs_shaders(body, label) if magic == b'BAHS' else ss.glslc_shaders(body, label, need=False)
                    if not stages: return False
                    destination[off] = stages
                    return True
                stage_count = 0
                for off, body in streamed_bnsh(entry_chunks(f, row), row[3], item, parse_extra):
                    if body[:8] == BNSH:
                        records.extend(bnsh_records(body))
                        label = f'/{rel}{TAG}{i}:{row[0]:08x}#slot@{off:x}'
                        stages = ss.bnsh_shaders(body, 0, label)
                    else:
                        stages = extra_stages.pop(off)
                    stage_count += len(stages)
                    found.extend(independent_stages(stages))
                before = previous.get(i, {}).get('slots') if previous is not None else None
                if before and [(x['stage'], x['bnsh_sha256']) for x in before] != [(x['stage'], x['sha256']) for x in records]:
                    raise ValueError('shader bytes differ from audited manifest')
                if item['resource'] == 'mesh_prefix':
                    audit['mesh_full'] += 1
                    if stage_count: audit['mesh_with_shaders'] += 1
                elif not stage_count:
                    raise ValueError('KPKy is neither a validated mesh nor a supported shader resource')
                item['bnsh_slots'] = len(records)
                item['shader_stages'] = stage_count
                audit['bnsh_slots'] += len(records)
                audit['decoded_bytes'] += item['decoded_bytes']
                if row[3] > MAX_ENTRY or row[4] > MAX_ENTRY: audit['oversize_streamed'] += 1
                if len(audit['entries']) % 64 == 0:
                    print(f'PKH {audit["archive"]}: fully inspected {len(audit["entries"])} KPKy members', flush=True)
        if previous is not None and len(audit['entries']) != ref['indexed_kpky_entries']:
            raise ValueError('KPKy candidate coverage differs from reference')
        audit['complete'] = True
    except (Exception, SystemExit) as error:
        audit['error'] = str(error).removeprefix('[RED] ')
        raise
    finally:
        destination = ss.os.environ.get('DM_PKH_AUDIT_DIR')
        if destination:
            out = Path(destination); out.mkdir(parents=True, exist_ok=True)
            target = out / (audit['archive'] + '.json')
            target.write_text(json.dumps(audit, separators=(',', ':')) + '\n')
        print(f'PKH {audit["archive"]}: complete={audit["complete"]}, members={len(audit["entries"])}, '
              f'mesh_full={audit["mesh_full"]}, bnsh_slots={audit["bnsh_slots"]}, '
              f'oversize_streamed={audit["oversize_streamed"]}, decoded_bytes={audit["decoded_bytes"]}', flush=True)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
