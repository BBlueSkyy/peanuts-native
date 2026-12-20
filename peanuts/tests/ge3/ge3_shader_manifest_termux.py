#!/usr/bin/env python3
"""GOD EATER 3: full KPKy/BNSH manifest from original PK archives via on-device BKTR.

Reuses GOD_EATER_3_Shader_Probe.zip (all three PKH indices) and the previous
Termux importer. Random-reads individual entries; never copies the full PK,
ExeFS or NSP. Reports *byte* hashes, not actual NVN runtime shader keys.
The first probe had a global 96-MiB budget; this stage has no cumulative limit.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import zipfile
import zlib

TITLE = '01001C700873E000'
ROOT = 'resource/target/nx/pack/mount/retail/'
ARCHIVES = ('archive_patch10', 'archive00', 'archive01')
CONTROL_MAGIC = bytes.fromhex('34127698')
STAGES = ('vertex', 'pixel', 'tess_control', 'tess_eval', 'geometry', 'compute')
MAX_KPKY_BYTES = 8 * 1024 * 1024


def decode_pkh(b: bytes, length: int):
    """Big-endian header, 24 bytes/row; empty tombstones may point inside PK."""
    if not 8 <= len(b) <= 8 * 1024 * 1024:
        raise ValueError('PKH invalid size')
    count = struct.unpack_from('>I', b, 4)[0]
    if not 0 < count < 300000 or len(b) != 8 + count * 24:
        raise ValueError('PKH header/count mismatch')
    out = []
    for i in range(count):
        h, reserved, off, size, compressed = struct.unpack_from('>IIQII', b, 8 + 24 * i)
        raw_size = compressed or size
        if size == 0 and compressed != 0:
            raise ValueError(f'PKH[{i}]: zero logical size, nonzero data')
        if off > length or raw_size > length - off:
            raise ValueError(f'PKH[{i}]: offset/size outside archive')
        out.append((h, reserved, off, size, raw_size))
    return out


def peek_magic(reader, pk_path, item):
    """Only read a short zlib prefix to classify an index entry."""
    _, _, off, size, raw_size = item
    if not size or not raw_size:
        return b''
    head = reader.read_file(pk_path, off, min(256, raw_size))
    if size == raw_size:
        return head[:64]
    try:
        return zlib.decompressobj().decompress(head, 64)
    except zlib.error:
        return b''


def read_packed(reader, pk_path, item, maximum=MAX_KPKY_BYTES):
    """Read/decompress just one entry, bounded to <=8 MiB."""
    _, _, off, size, raw_size = item
    if not 0 < size <= maximum or not 0 < raw_size <= maximum:
        return None
    buf = reader.read_file(pk_path, off, raw_size)
    if size == raw_size:
        return buf
    try:
        dec = zlib.decompressobj()
        data = dec.decompress(buf, size + 1)
        if len(data) != size or not dec.eof:
            return None
        return data
    except zlib.error:
        return None


def inspect_kpky(blob):
    """Count bounded BNSH slots, verify stage from NVN control, hash bytes."""
    if len(blob) < 64 or blob[:4] != b'KPKy':
        raise ValueError('not KPKy')
    count = struct.unpack_from('<I', blob, 4)[0]
    if not 1 <= count <= 16 or 12 + count * 4 > len(blob):
        raise ValueError('KPKy BNSH count out of range')
    positions = struct.unpack_from('<' + 'I' * count, blob, 12)
    if positions[0] < 12 + 4 * count or positions[-1] >= len(blob) or any(a >= b for a,b in zip(positions, positions[1:])):
        raise ValueError('KPKy offsets not bounded/increasing')
    records = []
    for i, off in enumerate(positions):
        end = positions[i+1] if i+1 < count else len(blob)
        seg = blob[off:end]
        if len(seg) < 0x900 or seg[:8] != b'BNSH\0\0\0\0' or seg[0x60:0x64] != b'grsc':
            raise ValueError(f'KPKy stage {i} missing BNSH/grsc')
        declared = struct.unpack_from('<I', seg, 0x1c)[0]
        if not 0x900 <= declared <= len(seg):
            raise ValueError(f'KPKy stage {i} BNSH declared length invalid')
        ctrl = seg.find(CONTROL_MAGIC, 0x80, min(len(seg), 0x1200))
        if ctrl < 0 or ctrl + 0x718 > len(seg):
            raise ValueError(f'KPKy stage {i} control missing')
        stage = struct.unpack_from('<I', seg, ctrl + 0x714)[0]
        if not 0 <= stage < len(STAGES):
            raise ValueError(f'KPKy stage {i} invalid stage {stage}')
        records.append({'slot': i, 'stage': STAGES[stage],
                        'bnsh_sha256': hashlib.sha256(seg[:declared]).hexdigest(),
                        'bnsh_size': declared})
    return records


def manifest(reader, indices: dict, old_report: dict, samples_per_archive=2):
    """Enumerate *every* index entry, without a total byte budget."""
    summaries, samples = {}, []
    for archive in ARCHIVES:
        pk = ROOT + archive + '.pk'
        pkh = ROOT + archive + '.pkh'
        if pk not in reader.files:
            raise ValueError(f'PK not in merged RomFS: {pk}')
        raw_idx = indices[archive]
        old_sha = old_report['archives'][archive]['pkh_sha256']
        if hashlib.sha256(raw_idx).hexdigest() != old_sha:
            raise ValueError(f'{archive}: index digest differs from previous probe')
        if reader.files.get(pkh, (None, None))[1] != len(raw_idx):
            raise ValueError(f'{archive}: current PKH size differs from probe')
        rows = decode_pkh(raw_idx, reader.files[pk][1])
        if len(rows) != old_report['archives'][archive]['indexed_entries']:
            raise ValueError(f'{archive}: index count differs from probe')
        stats = Counter()
        stages = Counter()
        unique = set()
        sample_count = 0
        candidates = []
        read_bytes = 0
        print(f'{archive}: reviewing {len(rows)} index entries', flush=True)
        for i, row in enumerate(rows):
            if i and i % 5000 == 0:
                print(f'  {i}/{len(rows)}: {stats["kpky"]} KPKy, {stats["bnsh_records"]} BNSH slots', flush=True)
            if not row[3]:
                stats['empty'] += 1
                continue
            header = peek_magic(reader, pk, row)
            if header[:4] != b'KPKy':
                stats['non_kpky'] += 1
                continue
            stats['kpky'] += 1
            size = row[3]
            if size > MAX_KPKY_BYTES or row[4] > MAX_KPKY_BYTES:
                stats['oversize_kpky'] += 1
                continue
            blob = read_packed(reader, pk, row)
            if blob is None:
                stats['decode_failed'] += 1
                candidates.append({'entry': i, 'hash': f'{row[0]:08x}', 'error': 'decompression failed'})
                continue
            read_bytes += len(blob)
            try:
                slots = inspect_kpky(blob)
            except ValueError as exc:
                stats['invalid_layout'] += 1
                candidates.append({'entry': i, 'hash': f'{row[0]:08x}', 'error': str(exc)})
                continue
            stats['valid_kpky'] += 1
            stats['bnsh_records'] += len(slots)
            stages.update(x['stage'] for x in slots)
            unique.update(x['bnsh_sha256'] for x in slots)
            candidates.append({'entry': i, 'hash': f'{row[0]:08x}', 'size': size,
                               'packed_size': row[4], 'offset': row[2], 'slots': slots})
            if sample_count < samples_per_archive:
                samples.append((f'samples/{archive}_{row[0]:08x}_{i}.bin', blob))
                sample_count += 1
        summaries[archive] = {
            'indexed_entries': len(rows), 'indexed_kpky_entries': stats['kpky'],
            'valid_kpky_entries': stats['valid_kpky'],
            'bnsh_records': stats['bnsh_records'],
            'distinct_bnsh_byte_digest_count': len(unique),
            'stage_counts': dict(stages),
            'empty_entries': stats['empty'],
            'non_kpky_entries': stats['non_kpky'],
            'oversize_kpky_entries': stats['oversize_kpky'],
            'decompression_failed_entries': stats['decode_failed'],
            'invalid_layout_entries': stats['invalid_layout'],
            'decoded_bytes': read_bytes, 'entries': candidates,
        }
    return summaries, samples


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', default='/sdcard/Download/extrair_god_eater_3_termux.py')
    ap.add_argument('--probe-zip', default='/sdcard/Download/GOD_EATER_3_Shader_Probe.zip')
    ap.add_argument('--out', default='/sdcard/Download/GOD_EATER_3_Shader_Manifest.zip')
    ap.add_argument('--base', help='Original base NSP path (only if auto-detection fails)')
    ap.add_argument('--update', help='Original update NSP path (only if auto-detection fails)')
    ap.add_argument('--samples-per-archive', type=int, default=2)
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        ap.error('Output already exists; refusing to overwrite')
    if not 0 <= args.samples_per_archive <= 5:
        ap.error('samples-per-archive must be 0..5')
    if not Path(args.source).is_file():
        ap.error('Missing original Termux extractor')
    with zipfile.ZipFile(args.probe_zip) as z:
        original_report = json.loads(z.read('RELATORIO.json'))
        if original_report['title_id'] != TITLE or original_report['version'] != 720896:
            ap.error('Existing probe report is not God Eater 3 v720896')
        indices = {name: z.read(f'indices/{name}.pkh') for name in ARCHIVES}
    src = runpy.run_path(args.source)
    selected = src['list_inputs'](args.base, args.update)
    if not selected or not selected[1]:
        ap.error('Requires original base and update 2.5.1 NSPs')
    base, update = selected
    nx = src['Nx'](src['compiled_lib'](), src['keys_file']())
    version, _, _ = src['cnmt_versions'](nx, base, update)
    if version != 720896:
        ap.error(f'Unexpected update v{version}')
    spec = 'nsp:' + str(base) + '|' + str(update)
    with src['RomReader'](nx, spec) as reader:
        list(reader.walk())
        summaries, samples = manifest(reader, indices, original_report, args.samples_per_archive)
    result = {'title_id': TITLE, 'update_version': version, 'archives': summaries,
              'note': 'BNSH byte SHA256 is evidence only; not the NVN runtime shader key; translation not attempted'}
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_suffix(out.suffix + '.partial')
    if partial.exists():
        ap.error('Partial output exists, refusing to overwrite')
    try:
        with zipfile.ZipFile(partial, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr('MANIFEST.json', json.dumps(result, indent=2) + '\n')
            for name, blob in samples:
                z.writestr(name, blob)
        with zipfile.ZipFile(partial) as z:
            if (bad := z.testzip()):
                raise ValueError(f'ZIP failed verification: {bad}')
        partial.replace(out)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    for name, entry in summaries.items():
        print(f'{name}: {entry["valid_kpky_entries"]}/{entry["indexed_kpky_entries"]} valid KPKy, {entry["bnsh_records"]} BNSH slots, stages {entry["stage_counts"]}')
    print(f'Complete manifest: {out} (no PK or NSP archive copied)')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError, zipfile.BadZipFile, KeyError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(2)
