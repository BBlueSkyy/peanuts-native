"""Check a standalone DLC NUP and build only shaders absent from the prepared game.

The input is an immutable, integrity-checked import. Outputs live in an unpublished
asset generation. Neither the game container nor its prepared pack is changed.
"""
import os
from pathlib import Path
import sys
import tempfile

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/peanuts/mods'), str(REPO / 'dm/tools'),
               str(REPO / 'dm/gfx/tools'), str(REPO / 'dm/games')]
import mod_shaders as shaders
import nup


def roots(container, title_id):
    image = nup.open_nup(container)
    out = []
    for package in image.packages:
        index = package.title_id - int(title_id, 16) - 0x1000
        if package.kind != nup.ADDON or not 1 <= index <= 2000 or package.romfs == nup.NONE:
            raise ValueError('DLC package is empty, invalid or belongs to another game')
        out.append(f'{container}:{package.selector}/romfs')
    if not out:
        raise ValueError('DLC container has no add-on content')
    return out


def scan(paths, split):
    import shader_split as splitter
    os.environ['DM_SPLIT_SELECTED'] = '0'
    os.environ['PN_REUSE'] = '0'
    files = []
    for index, root in enumerate(paths):
        for folder, _, names in splitter.os.walk(root):
            for name in names:
                path = splitter.os.path.join(folder, name)
                # Runtime code needs the existing rewriter/NRR pipeline, not a data-only mount.
                with splitter.open(path, 'rb') as stream:
                    header = stream.read(20)
                if header[:4] == b'NSO0' or header[16:20] in (b'NRO0', b'NRR0') or name.lower().endswith(('.nro', '.nrr')):
                    raise ValueError('This DLC brings runtime modules; install it through Prepare so its code is rewritten')
                files.append((path, f'aoc/{index}/' + splitter.posix_rel(path, root)))
    files.sort(key=lambda item: item[1])
    big, todo = splitter.scan_jobs(files)
    dictionaries = {key: value for root in paths for key, value in splitter.zs_dicts(root).items()}
    tables = splitter.split_tables([], big, todo, [], int(os.environ.get('J', '1')), None, dictionaries, None)
    try:
        splitter.write_outputs(tables, str(split / 'pkg'), *(str(split / name) for name in shaders.TABLES))
    finally:
        if tables.get('payloads'):
            tables['payloads'].close()
    return len(files)


def pair_problems(libraries, pairs):
    """Validate the modules that actually win lookup, including pairs with no new keys."""
    if not pairs:
        return []
    import vk_android_spv as spirv
    vertices, pixels = {v for v, _ in pairs}, {p for _, p in pairs}
    outputs, inputs = {}, {}
    for path in libraries:
        if path == '-' or not os.path.isfile(path):
            continue
        for key, locations in shaders.modules_io(path, vertices, spirv.SC_OUTPUT).items():
            outputs.setdefault(key, locations)
        for key, locations in shaders.modules_io(path, pixels, spirv.SC_INPUT).items():
            inputs.setdefault(key, locations)
    return [(v, p, sorted(inputs[p] - outputs[v])) for v, p in pairs
            if v in outputs and p in inputs and inputs[p] - outputs[v]]


def main(argv):
    if len(argv) not in (3, 4):
        raise ValueError('usage: dlc_prepare.py <DLC NUP> <game library or -> <new output folder> [earlier DLC libraries]')
    container, base, output = argv[:3]
    libraries = [base, *(argv[3].split('\x1f') if len(argv) == 4 else [])]
    import game
    profile = game.load()
    paths = roots(container, profile.id)
    output = Path(output)
    version = output / ('v-' + shaders.chain_version())
    version.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='dlc-check-', dir=os.environ.get('TMPDIR')) as temporary:
        work = Path(temporary)
        split = work / 'split'
        count = scan(paths, split)
        found = shaders.map_keys(split / 'shader_map.tsv')
        present = set().union(*(shaders.library_keys(library) for library in libraries))
        new = set(found) - present
        pairs = shaders.pairs_of(split)
        print(f'DLC: {count} files checked, {len(found)} shaders, {len(new)} need translation', flush=True)
        if not new:
            if pair_problems(libraries, pairs):
                raise ValueError('DLC shader pairs require updating existing vertex shaders; install this content through Prepare')
            (version / shaders.NONE).write_text('DLC scan complete; no additional shader translation needed\n')
            return 0
        local = shaders.profile_copy(profile.dir, split, work / 'profile' / profile.id)
        code = shaders.run_build(['--target', 'vulkan', str(split / 'pkg'), str(output), *sorted(new)],
                                {'DM_GAME': str(local), 'DMSH_VK_RESULTS': str(work / 'results'),
                                 'DMSH_VK_DELTA_FROM': '', 'DMSH_VK_ABSENT_FILE': '', 'DMSH_VK_REQUIRE_ALL': '1'})
        if code:
            return code
        library = version / shaders.LIB
        if not library.is_file():
            raise ValueError('DLC shader translation produced no library')
        # A new pixel shader can require padding a vertex module in the base.
        # Refuse that dependency instead of silently using an incompatible pair.
        if pair_problems([*libraries, str(library)], pairs):
            raise ValueError('DLC shader pairs require updating existing vertex shaders; install this content through Prepare')
        return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, nup.Error) as error:
        print(f'[RED] DLC processing: {error}', flush=True)
        sys.exit(1)
