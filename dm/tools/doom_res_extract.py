#!/usr/bin/env python3
"""Collect local DOOM bring-up inputs without copying multi-GB RES archives.

Usage: doom_res_extract.py <imported .nup | folder dump> <new output folder>
Outputs contain game-derived files: keep them outside the repository/private.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import nup
import pack_dump
import romfs

TITLE = 0x0100416004C00000
VERSION = 327680


def collect(source, out):
    if source.is_file():
        container = nup.open_nup(source)
        packages = [(p.version if p.kind == nup.UPDATE else 0, romfs.Path(f'{container.path}:{p.selector}'))
                    for p in container.packages if p.kind in (nup.BASE, nup.UPDATE) and p.title_id == TITLE]
    else:
        packages = [(0, pack_dump.package_root(romfs.Path(source) / 'base')),
                    (VERSION, pack_dump.package_root(romfs.Path(source) / 'updates' / str(VERSION)))]
    packages = [(v, p) for v, p in packages if v in (0, VERSION) and (p / 'exefs/main').is_file() and (p / 'exefs/main.npdm').is_file() and (p / 'romfs').is_dir()]
    if {v for v, _ in packages} != {0, VERSION} or len(packages) != 2:
        raise ValueError('need base and update v327680, each with ExeFS and its complete RomFS')
    if out.resolve().is_relative_to(REPO):
        raise ValueError('output must be outside the repository')
    out.mkdir(parents=True, exist_ok=False)
    for version, package in sorted(packages):
        dest = out / f'v{version}'
        (dest / 'exefs').mkdir(parents=True)
        for src in sorted((package / 'exefs').iterdir()):
            if src.is_file():
                with src.open('rb') as r, (dest / 'exefs' / src.name).open('wb') as w:
                    shutil.copyfileobj(r, w, 1 << 20)
        root = package / 'romfs'
        with (dest / 'romfs_inventory.tsv').open('w', encoding='utf-8') as inventory:
            inventory.write('# RomFS file\tbytes\n')
            for d, dirs, names in romfs.os.walk(root):
                dirs.sort()
                for name in sorted(names):
                    src = romfs.Path(d) / name
                    rel = src.relative_to(root)
                    inventory.write(f'{rel.as_posix()}\t{src.stat().st_size}\n')
                    if src.suffix not in ('.index', '.pindex'): continue
                    target = dest / 'indexes' / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with src.open('rb') as r, target.open('wb') as w:
                        shutil.copyfileobj(r, w, 1 << 20)
        if version != VERSION: continue
        env = dict(os.environ, DM_GAME=f'{TITLE:016X}', J='1',
                   DM_SPLIT_FILES=str(dest / 'shader_files.tsv'))
        args = [sys.executable, str(REPO / 'dm/gfx/tools/shader_split.py'), str(root), str(package / 'exefs/main'),
                str(dest / 'shaders'), str(dest / 'shader_map.tsv'), str(dest / 'shader_facts.tsv'),
                str(dest / 'shader_pairs.tsv'), str(dest / 'pso_pairs.tsv')]
        with (dest / 'split.log').open('w') as log:
            subprocess.run(args, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    print('Collected base/update ExeFS, inventories, indexes and update shaders. See v327680/split.log.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try: collect(args.source, args.output)
    except (OSError, ValueError, nup.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f'[RED] {error}\n')


if __name__ == '__main__': main()
