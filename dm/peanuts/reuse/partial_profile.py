#!/usr/bin/env python3
"""Prepare a full, private shader profile when the shipped tables cover a sample.

shader_coverage=partial forces a full split. The sampled keys remain mandatory;
new keys, facts and pairs are taken only from the real split, never guessed here.
The derived tables and their actual input stamp serve translation and packing.
No shader-chain source or shared APK asset is modified.
"""
import contextlib
import os
from pathlib import Path
import runpy
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
TABLES = ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')
INPUTS = ('shader_facts.tsv', 'shader_map.tsv', 'shader_map.tsv.conflicts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv', 'bf_want.tsv', 'geo_mesh.tsv', 'dual_want.tsv')


def keys(path):
    out = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#') or line == 'package\tindex\tstage\tdm_ctl_sha16\tsource':
            continue
        c = line.split('\t')
        if len(c) < 5 or not c[0].endswith('.bin') or len(c[3]) != 16 or any(x not in '0123456789abcdef' for x in c[3]):
            raise ValueError('invalid shader map row')
        if c[3] in out:
            raise ValueError('duplicate shader key in map')
        out[c[3]] = c[2]
    return out


def derive(profile, split):
    """Publish tables atomically after verifying that every baseline key is present."""
    want, have = keys(profile / TABLES[0]), keys(split / TABLES[0])
    if not have or any(have.get(k) != stage for k, stage in want.items()):
        raise ValueError('the full split lacks required sample shaders or changes their stages')
    root = split.parent / 'shader-profile'
    tmp, dst = root / (profile.name + '.tmp'), root / profile.name
    root.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    # Profiles contain metadata only. Do not carry a partial delta manifest or selection
    # into a full translation, or reuse a manifest stamped with the sampled tables.
    skip = set(TABLES) | {'shader_seen.tsv', 'vk_delta.tsv', 'c1_full.tsv', 'cb_extent.tsv'}
    for p in profile.iterdir():
        if p.is_file() and p.name not in skip:
            shutil.copyfile(p, tmp / p.name)
    for name in TABLES:
        shutil.copyfile(split / name, tmp / name)
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    print(f'partial profile: {len(want)} required sample shaders, {len(have)} shaders from the full split', flush=True)
    return root


@contextlib.contextmanager
def environment(**values):
    saved = {k: os.environ.get(k) for k in values}
    try:
        os.environ.update(values)
        yield
    finally:
        for k, value in saved.items():
            if value is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = value


def invoke(tool, argv):
    saved = sys.argv
    try:
        sys.argv = [str(tool), *argv]
        try:
            runpy.run_path(str(tool), run_name='__main__')
        except SystemExit as e:
            if e.code not in (None, 0):
                raise
    finally:
        sys.argv = saved


def publish_profile(pack, profile):
    """Keep the exact shader inputs beside the library; never rewrite its binary/header stamp."""
    sys.path.insert(0, str(ROOT / 'dm/gfx/tools'))
    import dmsh_chain
    import game
    g = game.Game(profile)
    digest = dmsh_chain.inputs(g)
    candidates = [d for d in (pack / 'shaders').glob('v-*') if (d / 'dmsh_vk.lib').is_file()
                  and (stamp := dmsh_chain.read_stamp(d)).get('game') == g.id and stamp.get('inputs') == digest]
    if not candidates:
        raise ValueError('packed shader library does not match the full profile')
    for library in candidates:
        tmp, dst = library / 'profile.tmp', library / 'profile'
        shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        for name in ('game.tsv', *INPUTS):
            if (profile / name).is_file(): shutil.copyfile(profile / name, tmp / name)
        shutil.rmtree(dst, ignore_errors=True)
        tmp.rename(dst)


def main(argv):
    if not argv:
        raise ValueError('a tool and its arguments are required')
    tool, args = ROOT / argv[0], argv[1:]
    sys.path.insert(0, str(ROOT / 'dm/games'))
    import game
    g = game.load()
    # Full-scan translation and packing own the local profile and its receipt.
    # Do not also require a shipped sample map or derive a competing profile.
    if g.get('shader_scan', '') == 'full' or g.get('shader_coverage', '') != 'partial':
        return invoke(tool, args)
    if tool.name == 'shader_split.py':
        split = Path(args[3]).parent
        with environment(DM_SPLIT_TARGETED='0', DM_SPLIT_SELECTED='0'):
            invoke(tool, args)
        derive(g.dir, split)
    elif tool.name in ('shader_reuse.py', 'pack_android.py') and '--code-only' not in args:
        split = Path(os.environ['PN_SHADER_SPLIT'])
        derived = split.parent / 'shader-profile' / g.id
        if not (derived / 'game.tsv').is_file():
            raise ValueError('the full shader profile is missing; run the split first')
        if tool.name == 'pack_android.py' and '--out' not in args:
            raise ValueError('partial shader packing requires an explicit --out')
        with environment(DM_GAMES_DIR=str(derived.parent), DM_GAMES_FIRST='1'):
            invoke(tool, args)
        if tool.name == 'pack_android.py':
            publish_profile(Path(args[args.index('--out') + 1]), derived)
    else:
        invoke(tool, args)


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, KeyError) as error:
        sys.exit('[RED] partial shader preparation: ' + str(error))
