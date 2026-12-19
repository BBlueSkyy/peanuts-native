#!/usr/bin/env python3
"""Reject an Experimental APK with a missing or stale selected profile or splitter."""
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

REPO = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition: raise SystemExit(message)


def check(apk, title):
    require(len(title) == 16 and all(c in '0123456789ABCDEF' for c in title), 'Invalid title ID')
    rows = [line.split('\t') for line in (REPO / f'dm/games/{title}/game.tsv').read_text().splitlines() if line and not line.startswith('#')]
    name = next(row[1] for row in rows if row[0] == 'name')
    version = next(row[1] for row in rows if row[0] == 'package')
    build = next(field[5:] for row in rows if row[:2] == ['build', version] for field in row[3:] if field.startswith('main='))
    with zipfile.ZipFile(apk) as z:
        profile = z.read(f'assets/profiles/{title}.profile.bin')
        with tempfile.TemporaryDirectory() as tmp:
            expected = Path(tmp) / 'profile.bin'
            subprocess.run([sys.executable, str(REPO / 'dm/peanuts/profile/gen_runtime_profile.py'),
                            'profile', title, str(expected)], cwd=REPO, check=True)
            require(profile == expected.read_bytes(), 'APK runtime profile differs from the source profile')
        dex = [z.read(n) for n in z.namelist() if n.startswith('classes') and n.endswith('.dex')]
        require(any((title + sep + name).encode() in d and build.encode() in d
                    for d in dex for sep in ('\t', '\\t')), 'Selected catalog identity/build missing from APK DEX')
        with zipfile.ZipFile(io.BytesIO(z.read('assets/pack/tools.zip'))) as tools:
            paths = [f'dm/games/{title}/{name}' for name in
                     ('game.tsv', 'shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv', 'shader_files.tsv')]
            paths += ['dm/gfx/tools/shader_split.py', 'dm/gfx/tools/ue_ondevice.py', 'dm/peanuts/reuse/split_stream.py']
            for path in paths:
                require(tools.read(path) == (REPO / path).read_bytes(), f'APK has stale or missing {path}')
    print(f'{title} APK verified: catalog, {version} build, runtime profile, complete shader tables and current split tools')


if __name__ == '__main__':
    if len(sys.argv) != 3: raise SystemExit('usage: check-experimental-apk.py <apk> <title ID>')
    check(sys.argv[1], sys.argv[2])
