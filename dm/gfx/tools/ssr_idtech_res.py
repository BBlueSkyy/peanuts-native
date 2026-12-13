# id Tech RES v5 reader, adapted from seedds/nxnative c0c465fa (idtech_res_jobs/shaders).
# Newest cumulative indexes may retain references to earlier patches.
import collections
import os
import re
import struct
import zlib
import idtech_res

MAGICS = ()
JOB = 'IDTECH_RES'


def jobs(ss, files):
    # Other formats keep their existing scan path.
    all_files = files
    candidates = [(p, r) for p, r in files if os.path.splitext(p)[1] in ('.index', '.pindex', '.resources', '.patch')]
    heads = {}
    for path, _ in candidates:
        with ss.open(path, 'rb') as f: heads[path] = f.read(4)
    files = candidates

    labels = dict(files)
    indexes, archives = {}, {}
    taken = set()
    for path, _ in files:
        if heads[path][:4] != idtech_res.MAGIC:
            continue
        stem, ext = os.path.splitext(path)
        if ext == '.index' and stem + '.resources' in labels:
            indexes.setdefault(stem, {})[0] = path
            archives.setdefault(stem, {})[0] = stem + '.resources'
        elif ext in ('.pindex', '.patch'):
            numbered = re.fullmatch(r'(.*)_([0-9]{3})', stem)
            base, number = (numbered[1], int(numbered[2])) if numbered else (stem, 1)
            if not number:
                continue
            table = indexes if ext == '.pindex' else archives
            table.setdefault(base, {})[number] = path

    jobs = []
    for stem, versions in sorted(indexes.items()):
        if 0 not in versions:
            continue
        paths = archives[stem]
        taken.update(versions.values())
        taken.update(paths.values())
        index = versions[max(versions)]
        entries = collections.defaultdict(list)
        try:
            for patch, *entry in idtech_res.shader_entries(index):
                if patch not in paths or heads[paths[patch]][:4] != idtech_res.MAGIC:
                    raise ValueError(f'RES shader references missing or invalid archive {patch}')
                entries[patch].append(entry)
        except (OSError, ValueError, struct.error) as error:
            jobs.append((index, labels[index], (JOB, None, str(error))))
            continue
        for patch, members in sorted(entries.items()):
            path = paths[patch]
            members.sort(key=lambda entry: entry[1])  # read each patch in file order
            jobs.append((path, labels[path], (JOB, members)))
        # id Tech's virtualtextures/*.mega2 are texture pages, not shader blobs.
        # Claim them only with a successfully parsed RES family: the shader
        # programs are its indexed renderProg members. A whole-file probe of
        # DOOM's multi-GB pages found a spurious Big Ant compute record and
        # exhausted phone memory. No texture bytes need to be read here.
        taken.update(p for p, r in all_files
                     if '/virtualtextures/' in '/' + r.replace('\\', '/').lower()
                     and os.path.splitext(r)[1].lower() == '.mega2')
    # An orphan RES data archive must not fall through to a multi-GB whole-file scan.
    for path, rel in files:
        if path not in taken and heads[path] == idtech_res.MAGIC and os.path.splitext(path)[1] in ('.resources', '.patch'):
            taken.add(path)
            jobs.append((path, rel, (JOB, None, 'RES data archive has no matching base .index/.resources pair')))
    return jobs, taken


def shaders(ss, path, rel, entries):
    from idtech_res import read_shader

    found = []
    with ss.open(path, 'rb') as archive:
        for name, offset, stored, size in entries:
            label = f'/{rel}#{name}@{offset:#x}'
            try:
                data = read_shader(archive, offset, stored, size)
            except (ValueError, zlib.error) as error:
                ss.red(f'{label}: {error}')
            found.extend(ss.glslc_shaders(data, label))
    return found


def scan(ss, path, rel, head, args, found, trees):
    if args[2][1] is None: ss.red(args[2][2])
    found.extend(shaders(ss, path, rel, args[2][1]))
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
