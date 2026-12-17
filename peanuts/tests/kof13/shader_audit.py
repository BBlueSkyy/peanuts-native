#!/usr/bin/env python3
"""Metadata-only BNSH audit for the user's KOF XIII Global Match dumps.

Usage:
  python3 dm/games/0100DC701A388000/shader_audit.py \
    --exefs-zip KOF_XIII_Global_Match_Yanu_Extracao.zip \
    --shader-zip KOF_XIII_Global_Match_shader_v1.0.3_Yanu.zip \
    --expect-yanu-103 --output kof13-shaders.json

Reads original NSP extracts, not game assets into the repository. Output only
contains shader keys and source names, never proprietary shader bytes.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm' / 'tools'))
import nso

BNSH = b'BNSH\0\0\0\0'
CTL, GFX, CS = (bytes.fromhex(s) for s in ('34127698', '78563412', '79563412'))
STAGES = ('vs', 'hs', 'ds', 'gs', 'ps', 'cs')
REF = {'files': 71, 'romfs_records': 71, 'main_records': 19,
       'unique_shaders': 84, 'vertex_unique': 15, 'pixel_unique': 69}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def getq(d, offset, limit, where):
    check(0 <= offset <= limit - 8, f'{where}: pointer outside BNSH')
    return struct.unpack_from('<Q', d, offset)[0]


def shaders(d, where):
    rows, count = [], 0
    for m in re.finditer(re.escape(BNSH), d):
        count += 1
        off = m.start()
        check(off + 0x88 <= len(d), f'{where}: BNSH header truncated')
        size = struct.unpack_from('<I', d, off + 0x1c)[0]
        end = off + size
        check(0x100 <= size and end <= len(d), f'{where}: BNSH size invalid')
        check(d[off + 0x60:off + 0x64] == b'grsc', f'{where}: no grsc section')
        count_var, var_ptr = struct.unpack_from('<IQ', d, off + 0x7c)
        check(count_var <= 100000 and var_ptr + 0x40 * count_var <= size,
              f'{where}: variation table outside BNSH')
        for v in range(count_var):
            prog = getq(d, off + var_ptr + 0x40 * v + 0x10, end, where)
            if not prog:
                continue
            check(prog + 0x38 <= size, f'{where}: program outside BNSH')
            for i, st in enumerate(STAGES):
                desc = getq(d, off + prog + 8 + i * 8, end, where)
                if not desc:
                    continue
                check(desc + 0x20 <= size, f'{where}: descriptor outside BNSH')
                oc, ok, nk, nc = struct.unpack_from('<QQII', d, off + desc + 8)
                check(oc + nc <= size and ok + nk <= size,
                      f'{where}: {st} data outside BNSH')
                ctl = d[off + oc:off + oc + nc]
                code = d[off + ok:off + ok + nk]
                check(len(ctl) >= 0x708 and ctl[:4] == CTL,
                      f'{where}: {st} control section invalid')
                own = struct.unpack_from('<I', ctl, 0x20)[0]
                check(0x760 <= own <= len(ctl), f'{where}: invalid control length')
                check(code[:4] == (CS if st == 'cs' else GFX),
                      f'{where}: {st} invalid code header')
                check(struct.unpack_from('<I', ctl, 0x704)[0] == len(code),
                      f'{where}: code length mismatch')
                if st != 'cs':
                    check(len(code) >= 0x34, f'{where}: short graphics header')
                    word = struct.unpack_from('<I', code, 0x30)[0]
                    number = (word >> 10) & 15
                    found = 'vs' if number == 0 and word & 31 == 1 else {
                        1: 'vs', 2: 'hs', 3: 'ds', 4: 'gs', 5: 'ps'}.get(number)
                    check(found == st, f'{where}: {st} SPH says {found}')
                key = hashlib.sha256(ctl[:own if own < 0x880 else 0x880] + code).hexdigest()[:16]
                digest = hashlib.sha256(ctl + code).hexdigest()
                rows.append((key, st, where, digest))
    return rows, count


def audit(exefs_zip, shader_zip):
    with zipfile.ZipFile(exefs_zip) as z:
        check('ExeFS/main' in z.namelist(), 'ExeFS/main missing')
        # The repository's loader validates each original NSO segment.
        main = nso.load(z.read('ExeFS/main'), 'ExeFS/main')
    with zipfile.ZipFile(shader_zip) as z:
        names = [n for n in z.namelist() if not n.endswith('/')]
        check(len(names) == len(set(names)), 'duplicate shader filename')
        check(all(n.startswith('shader/') and n.lower().endswith(('.pso', '.vso'))
                  for n in names), 'unexpected file in shader ZIP')
        rows = []
        for name in sorted(names):
            r, count = shaders(z.read(name), '/' + name)
            check(count == 1 and len(r) == 1, f'{name}: not a single-stage BNSH')
            rows.extend(r)
    romfs_records = len(rows)
    embedded, archive_count = shaders(main.image, 'main')
    rows.extend(embedded)
    unique = {}
    for key, stage, source, digest in rows:
        if key in unique:
            check((stage, digest) == (unique[key][0], unique[key][2]),
                  f'{key}: conflicting shaders have the same runtime key')
        else:
            unique[key] = (stage, source, digest)
    stages = Counter(v[0] for v in unique.values())
    summary = {'files': len(names), 'romfs_records': romfs_records,
               'main_bnsh_containers': archive_count, 'main_records': len(embedded),
               'unique_shaders': len(unique), 'vertex_unique': stages['vs'],
               'pixel_unique': stages['ps'],
               'other_unique': {k: v for k, v in stages.items() if k not in ('vs', 'ps')}}
    return {'summary': summary,
            'keys': [{'key': k, 'stage': v[0], 'source': v[1]}
                     for k, v in sorted(unique.items())]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exefs-zip', type=Path, required=True)
    p.add_argument('--shader-zip', type=Path, required=True)
    p.add_argument('--expect-yanu-103', action='store_true')
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    result = audit(a.exefs_zip, a.shader_zip)
    if a.expect_yanu_103:
        bad = {k: (expected, result['summary'].get(k))
               for k, expected in REF.items() if result['summary'].get(k) != expected}
        check(not bad, f'Yanu 1.0.3 reference mismatch: {bad}')
    print(json.dumps(result['summary'], indent=2))
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(f'Wrote metadata-only report: {a.output}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, nso.Error) as e:
        sys.exit(f'[RED] {e}')
