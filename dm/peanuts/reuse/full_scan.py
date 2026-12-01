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
