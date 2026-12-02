"""Build experimental profiles from every shader found in the user's own dump.

The shipped tables can document a partial survey. They must never restrict the
library or a future scan of the full game. The generated profile stays local.
"""
import contextlib
import os
from pathlib import Path
import shutil

TABLES = ('shader_map.tsv', 'shader_facts.tsv', 'shader_pairs.tsv', 'pso_pairs.tsv')


def make_profile(game, package, destination):
    package, destination = Path(package), Path(destination) / game.id
    for name in TABLES:
        if not (package.parent / name).is_file():
            raise ValueError(f'full shader scan is missing {name}')
    rows = (package.parent / TABLES[0]).read_text().splitlines()
    if not any(line and not line.startswith(('#', 'package\t')) for line in rows):
        raise ValueError('full shader scan has no shader keys')
    # No selected/optional set or shipped delta manifest may constrain this map.
    if destination.exists(): shutil.rmtree(destination)
    destination.mkdir(parents=True)
    for file in game.dir.iterdir():
        if file.is_file() and file.name not in ('shader_seen.tsv', 'shader_optional.tsv', 'shader_files.tsv', 'vk_delta.tsv'):
            shutil.copyfile(file, destination / file.name)
    for name in TABLES: shutil.copyfile(package.parent / name, destination / name)
    text = (destination / 'game.tsv').read_text()
    (destination / 'game.tsv').write_text('\n'.join(line for line in text.splitlines() if not line.startswith('shader_scan\t')) + '\n')
    return destination


@contextlib.contextmanager
def environment(profile):
    previous = {key: os.environ.get(key) for key in ('DM_GAME', 'DMSH_VK_REQUIRE_ALL', 'DMSH_VK_ABSENT_FILE')}
    os.environ['DM_GAME'] = str(profile)
    os.environ['DMSH_VK_REQUIRE_ALL'] = '1'
    os.environ.pop('DMSH_VK_ABSENT_FILE', None)
    try: yield
    finally:
        for key, value in previous.items():
            if value is None: os.environ.pop(key, None)
            else: os.environ[key] = value

# The digest grammar mirrors dmsh_chain.inputs; it never substitutes a survey's
# signature for the complete local one. These files are data, not executable code.
INPUT_TABLES = ('shader_facts.tsv', 'shader_map.tsv', 'shader_map.tsv.conflicts.tsv',
                'shader_pairs.tsv', 'pso_pairs.tsv', 'bf_want.tsv', 'geo_mesh.tsv', 'dual_want.tsv')
SNAPSHOT = 'full-profile'
RECEIPT = 'full-scan.tsv'
ROWS = 'profile.rows'


def modules():
    import sys
    root = Path(__file__).resolve().parents[3]
    sys.path[:0] = [str(root / 'dm/gfx/tools'), str(root / 'dm/games')]
    import dmsh_chain
    import game
    import vk_android_delta
    return game, dmsh_chain, vk_android_delta


def profile_rows(profile):
    return ''.join(f'{k}\t{chr(9).join(v)}\n' for k, v in profile.rows
                   if k.startswith(('nvn_', 'shader_')) and k != 'shader_scan').encode()


def config(profile):
    """Inputs the local scan may NOT replace: translation rows and other tables."""
    import hashlib
    h = hashlib.sha256(b'pn-full-config-1\0' + profile_rows(profile) + b'\0')
    for name in INPUT_TABLES:
        if name not in TABLES:
            path = profile.dir / name
            h.update(name.encode() + b'\0' + (path.read_bytes() if path.is_file() else b'missing') + b'\0')
    h.update(b'chain\0' + modules()[1].version().encode())
    return h.hexdigest()


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1 << 20), b''): h.update(data)
    return h.hexdigest()


def keys(profile):
    import re
    found = set()
    for line in (profile.dir / 'shader_map.tsv').read_text().splitlines():
        if not line or line.startswith(('#', 'package\t')): continue
        row = line.split('\t')
        if len(row) < 5 or not row[0].endswith('.bin') or not re.fullmatch('[0-9a-f]{16}', row[3]):
            raise ValueError('invalid full-scan shader map row')
        if row[3] in found: raise ValueError('duplicate full-scan shader key')
        found.add(row[3])
    if not found: raise ValueError('empty full-scan shader map')
    return found


def validate(source, local, library, version, abi, validator=None):
    """Check actual inputs, exact coverage, all extents and module payloads."""
    import struct
    _game, chain, delta = modules()
    if source.get('shader_scan', '') != 'full': raise ValueError('profile does not use full shader scanning')
    if source.id != local.id or config(source) != config(local): raise ValueError('local scan translation configuration differs from the APK')
    if local.get('shader_scan', ''): raise ValueError('local translation profile must not retain shader_scan')
    wanted = keys(local)
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    lib = delta.Library(str(library))
    try:
        if (lib.game, lib.chain, lib.version, lib.abi, lib.inputs) != (source.id, chain.version(), version, abi, chain.inputs(local)):
            raise ValueError('full-scan library header differs from its profile, chain or ABI')
        if lib.blob_off + lib.blob_size != lib.size: raise ValueError('full-scan library has truncated or trailing data')
        if lib.ne != len(wanted) or set(lib.index) != wanted: raise ValueError('full-scan library shader coverage differs from the complete scan')
        previous = None
        for i in range(lib.ne):
            key, entry, _, _, mods = lib.entry(i)
            if previous is not None and key <= previous: raise ValueError('library keys are not unique and sorted')
            previous = key
            if entry[16] > delta.VK['STAGE_MS'] or not mods or mods[0][0] != delta.VK['MOD_BASE']:
                raise ValueError('invalid full-scan shader stage or missing base module')
            if len({v for v, _, _, _ in mods}) != len(mods): raise ValueError('duplicate module variant')
            for _, size, stored, codec in mods:
                raw = delta.spirv(stored, codec, zstd)
                if len(raw) != size or size % 4 or len(raw) < 20 or raw[:4] != struct.pack('<I', 0x07230203):
                    raise ValueError('invalid full-scan SPIR-V payload')
                if validator is not None:
                    problem = validator(raw)
                    if problem: raise ValueError(f'{key}: {problem}')
        stamp_file = Path(library).parent / chain.STAMP
        stamp = {}
        if stamp_file.exists():
            for line in stamp_file.read_text().splitlines():
                if not line or line.startswith('#'): continue
                row = line.split('\t')
                if len(row) != 2 or row[0] in stamp: raise ValueError('malformed or duplicate inputs.tsv field')
                stamp[row[0]] = row[1]
        if stamp_file.exists() and (stamp.get('game'), stamp.get('inputs')) != (lib.game, lib.inputs):
            raise ValueError('inputs.tsv differs from the compiled library header')
        return lib.inputs, len(wanted)
    finally: lib.close()


def publish(source, local, directory, version, abi, validator=None):
    """Publish profile evidence last; interrupted or mixed generations fail closed."""
    import uuid
    directory = Path(directory)
    library = directory / 'dmsh_vk.lib'
    inputs, count = validate(source, local, library, version, abi, validator)
    library_sha = sha256(library)
    if not (directory / 'inputs.tsv').exists():
        # Reconstruct only from the recomputed inputs and matching original header.
        modules()[1].write_stamp(str(directory), source.id, inputs)
    snapshot = directory / SNAPSHOT; snapshot.mkdir(exist_ok=True)
    receipt = directory / RECEIPT
    receipt.unlink(missing_ok=True)
    records = [('format', '1'), ('game', source.id), ('inputs', inputs), ('config', config(source)),
               ('chain', modules()[1].version()), ('vk_chain', version), ('abi', abi),
               ('shaders', str(count)), ('library_sha256', library_sha)]
    for name in (*INPUT_TABLES, ROWS):
        target = snapshot / name
        if name != ROWS and not (local.dir / name).is_file():
            target.unlink(missing_ok=True); records.append(('missing', name)); continue
        data = profile_rows(local) if name == ROWS else (local.dir / name).read_bytes()
        tmp = target.with_name(name + '.' + uuid.uuid4().hex + '.tmp')
        with tmp.open('wb') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp, target)
        records.append(('file', name + '\t' + sha256(target)))
    # Detect a writer changing the library while its evidence was being published.
    if sha256(library) != library_sha: raise ValueError('library changed while publishing full-scan evidence')
    tmp = receipt.with_suffix('.tmp')
    with tmp.open('w', newline='\n') as stream:
        stream.write(''.join(k + '\t' + v + '\n' for k, v in records)); stream.flush(); os.fsync(stream.fileno())
    os.replace(tmp, receipt)
    return count


def recover(source, local, directory, version, abi):
    """Validate existing modules with SPIRV-Tools, then add evidence; no translation."""
    # Reuse the existing validator implementation without importing the script's
    # CLI/translation path or changing the shader-chain version.
    import ast
    tool = Path(__file__).resolve().parents[2] / 'gfx/tools/vk_android_build.py'
    tree = ast.parse(tool.read_text())
    names = {'is_lib', 'SpirvValLib', 'spirv_validator'}
    body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    import ctypes
    import subprocess
    import tempfile
    import threading
    namespace = dict(__name__='_full_scan_validator', ctypes=ctypes, subprocess=subprocess, tempfile=tempfile, threading=threading, os=os)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(tool), 'exec'), namespace)
    validator = namespace['spirv_validator'](os.environ.get('SPIRV_VAL') or shutil.which('spirv-val') or '')
    return publish(source, local, directory, version, abi, validator)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='Validate and publish complete local shader profiles without changing compiled shaders')
    parser.add_argument('--config', metavar='PROFILE')
    parser.add_argument('--recover', nargs=5, metavar=('SOURCE', 'LOCAL', 'LIBRARY_DIR', 'VERSION', 'ABI'))
    args = parser.parse_args(argv)
    game, _, _ = modules()
    if args.config:
        profile = game.load(args.config)
        print(config(profile) if profile.get('shader_scan', '') == 'full' else '')
    elif args.recover:
        source, local, directory, version, abi = args.recover
        count = recover(game.load(source), game.load(local), directory, version, abi)
        print(f'full scan: validated and preserved {count} compiled shaders; no translation')
    else: parser.error('--config or --recover is required')


if __name__ == '__main__':
    try: main()
    except (OSError, ValueError) as error: raise SystemExit('[RED] ' + str(error))
