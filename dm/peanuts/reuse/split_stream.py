"""Bounded split transport, disk-backed resume metadata and content-addressed payloads.

No game bytes live in a future, the global deduplication table or the resume
index. A worker scans one input at a time. Its transport is a sequence of
independent pickle records, consumed one shader at a time, with the caller's
restricted unpickler. Only analysis prefixes and signatures stay in memory.
"""
import concurrent.futures as cf
import hashlib
import os
from pathlib import Path
import pickle
import shutil
import struct
import tempfile
import time

FORMAT = 'split-stream-1'
HEADER = struct.Struct('<QQ')


def rss():
    try:
        for line in Path('/proc/self/status').read_text().splitlines():
            if line.startswith('VmHWM:'): return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 0


def available():
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'): return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 0


def dump_atomic(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    try:
        with tmp.open('wb') as f:
            pickle.dump(value, f, pickle.HIGHEST_PROTOCOL)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Blobs:
    def __init__(self, root):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)
        self.bytes = self.count = 0
        self.verified = set()

    def path(self, token):
        sha, nc, nk = token
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('invalid split payload digest')
        if not isinstance(nc, int) or not isinstance(nk, int) or min(nc, nk) < 0:
            raise ValueError('invalid split payload lengths')
        return self.root / sha[:2] / (sha + '.blob')

    def adopt(self, value):
        where, stage, ctl, code, meta = value
        if len(meta) == 4: return value
        token = None
        if meta[2]:
            header = HEADER.pack(len(ctl), len(code))
            h = hashlib.sha256(header); h.update(ctl); h.update(code)
            token = h.hexdigest(), len(ctl), len(code)
            path = self.path(token)
            if not self.valid_token(token):
                path.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
                try:
                    with os.fdopen(fd, 'wb') as f:
                        f.write(header); f.write(ctl); f.write(code)
                        f.flush(); os.fsync(f.fileno())
                    os.replace(tmp, path)
                    self.verified.add(token)
                    self.bytes += len(header) + len(ctl) + len(code); self.count += 1
                finally:
                    Path(tmp).unlink(missing_ok=True)
        return where, stage, ctl[:0x760 if stage == 'cs' else 0x80], code[:0x80], meta[:3] + (token,)

    def expand(self, value):
        if len(value[4]) != 4: return value
        if value[4][3] is None: return (*value[:4], value[4][:3])
        token = value[4][3]; path = self.path(token)
        try:
            if path.stat().st_size != HEADER.size + token[1] + token[2]:
                raise ValueError('truncated split payload')
            with path.open('rb') as f:
                head = f.read(HEADER.size)
                if HEADER.unpack(head) != tuple(token[1:]): raise ValueError('split payload lengths changed')
                ctl, code = f.read(token[1]), f.read(token[2])
            h = hashlib.sha256(head); h.update(ctl); h.update(code)
            if h.hexdigest() != token[0]: raise ValueError('split payload digest mismatch')
        except ValueError:
            path.unlink(missing_ok=True)
            raise
        return value[0], value[1], ctl, code, value[4][:3]

    def valid(self, value):
        token = value[4][3] if len(value[4]) == 4 else None
        return token is None or self.valid_token(token)

    def valid_token(self, token):
        if token in self.verified: return True
        path = self.path(token)
        try:
            if path.stat().st_size != HEADER.size + token[1] + token[2]: raise ValueError('truncated split payload')
            h = hashlib.sha256()
            with path.open('rb') as f:
                head = f.read(HEADER.size)
                if HEADER.unpack(head) != tuple(token[1:]): raise ValueError('split payload lengths changed')
                h.update(head)
                while block := f.read(1 << 16): h.update(block)
            if h.hexdigest() != token[0]: raise ValueError('split payload digest mismatch')
        except (OSError, ValueError):
            path.unlink(missing_ok=True)
            return False
        self.verified.add(token)
        return True


class Cache:
    """The resume index holds paths only; each completed input is committed alone."""
    def __init__(self, root, digest, unpickler):
        self.temporary = tempfile.TemporaryDirectory(prefix='split-store-') if root is None else None
        self.root = Path(root or self.temporary.name)
        self.root.mkdir(parents=True, exist_ok=True)
        # Keep legacy resume files intact. Their source digest cannot certify a
        # different cache format; a successful app split removes both versions.
        self.root = self.root / FORMAT
        self.root.mkdir(exist_ok=True)
        self.unpickler, self.have = unpickler, {}
        stamp = self.root / 'stream.digest'
        key = FORMAT + '\n' + digest
        if not stamp.is_file() or stamp.read_text() != key:
            for p in self.root.iterdir():
                if p.is_dir(): shutil.rmtree(p)
                else: p.unlink()
            stamp.write_text(key)
        for p in self.root.rglob('*.tmp'): p.unlink(missing_ok=True)
        for p in self.root.glob('transport-*'): shutil.rmtree(p)
        self.blobs = Blobs(self.root / 'payloads')
        self.have = {int(p.stem[1:]): p for p in self.root.glob('r*.pkl') if p.stem[1:].isdigit()}
        if self.have: print(f'resuming the split: {len(self.have)} file(s) already scanned; index on disk ({self.root})', flush=True)

    def read(self, path):
        with Path(path).open('rb') as f: result = self.unpickler(f).load()
        if not isinstance(result, tuple) or len(result) != 4 or not isinstance(result[1], dict):
            raise ValueError('invalid streamed split result')
        if not all(self.blobs.valid(v) for v in result[1].values()): raise ValueError('split payload missing')
        return result

    def get(self, index):
        path = self.have.get(index)
        if path is None: return None
        try: self.read(path)
        except MemoryError: raise
        except (OSError, ValueError, EOFError, pickle.UnpicklingError, TypeError, IndexError, KeyError):
            path.unlink(missing_ok=True); self.have.pop(index, None); return None
        return path

    def put(self, index, result):
        rel, keys, pairs, extra = result
        small = {k: self.blobs.adopt(v) for k, v in keys.items()}
        return self.put_small(index, (rel, small, pairs, extra))

    def put_small(self, index, result):
        path = self.root / (f'r{index}.pkl' if isinstance(index, int) else f'{index}.pkl')
        dump_atomic(path, result)
        if isinstance(index, int): self.have[index] = path
        return path

    def flush(self): pass   # each put is already durable; no payload graph waits for a timer

    def close(self):
        if self.temporary: self.temporary.cleanup()


def transport(ss, jobs, root):
    """Worker: no batch list or pickle.dumps copy; one shader per pickle frame."""
    fd, name = tempfile.mkstemp(dir=root, suffix='.frames')
    try:
        with os.fdopen(fd, 'wb') as f:
            pickle.dump(len(jobs), f, pickle.HIGHEST_PROTOCOL)
            for job in jobs:
                rel, keys, pairs, extra = ss.scan_file(job)
                pickle.dump((rel, len(keys), pairs, extra), f, pickle.HIGHEST_PROTOCOL)
                for item in keys.items(): pickle.dump(item, f, pickle.HIGHEST_PROTOCOL)
                del keys
        return 'stream', name, os.getpid(), rss()
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def receive(ss, cache, reply):
    _, name, pid, peak = reply
    ss.STREAM_STATS['worker_peaks'][str(pid)] = peak
    try:
        with open(name, 'rb') as f:
            jobs = ss.ResultUnpickler(f).load()
            if jobs != 1: raise ValueError('expected one input per split transport')
            for _ in range(jobs):
                rel, count, pairs, extra = ss.ResultUnpickler(f).load()
                if not isinstance(count, int) or count < 0: raise ValueError('invalid split frame count')
                keys = {}
                for _ in range(count):
                    key, value = ss.ResultUnpickler(f).load()
                    keys[key] = cache.blobs.adopt(value)
                yield rel, keys, pairs, extra
            if f.read(1): raise ValueError('trailing split transport data')
    finally:
        Path(name).unlink(missing_ok=True)


def memory_failure(result):
    extra = result[3]
    if isinstance(extra, tuple) and any('MemoryError' in str(x) for x in extra):
        raise MemoryError('a split worker exhausted memory; completed inputs remain cached')


def pooled(ss, ex, jobs, total, cache, start=0, reuse=None):
    """One input per task, at most two tasks per worker, no completed Future retention."""
    if reuse: reuse.fill_stream(cache, jobs, start)
    refs = [None] * len(jobs)
    todo = []
    done, shown = start, 0.0
    for i, job in enumerate(jobs):
        ref = cache.get(start + i)
        if ref is None: todo.append((i, job))
        else: refs[i] = ref; done += 1
    def consume(i, result):
        nonlocal done
        memory_failure(result)
        if reuse: reuse.store_stream(jobs, i, result, start, cache)
        refs[i] = cache.put(start + i, result)
        done += 1
    if isinstance(ex, ss.InProcess):
        for i, job in todo:
            ss.AT = done, total
            consume(i, ss.scan_file(job))
            if time.monotonic() - shown >= .5 or done == total:
                print(f'progress: {done}/{total}', flush=True); shown = time.monotonic()
    else:
        workers = len(ex.workers) if hasattr(ex, 'workers') else ex._max_workers
        ceiling = max(1, int(os.environ.get('DM_SPLIT_MAX_PENDING', workers * 2)))
        ceiling = min(ceiling, workers * 2)
        futures, pending_jobs = {}, iter(todo)
        exhausted = False
        try:
            while futures or not exhausted:
                free = available()
                limit = 1 if free and free < (512 << 20) else ceiling
                while len(futures) < limit and not exhausted:
                    try: i, job = next(pending_jobs)
                    except StopIteration: exhausted = True; break
                    futures[ex.submit(ss.scan_batch_streamed, [job], os.environ['PN_SPLIT_TRANSPORT'])] = i
                    ss.STREAM_STATS['max_pending'] = max(ss.STREAM_STATS['max_pending'], len(futures))
                if not futures: break
                finished, _ = cf.wait(futures, timeout=.5, return_when=cf.FIRST_COMPLETED)
                for future in finished:
                    i = futures.pop(future)
                    for result in receive(ss, cache, future.result()): consume(i, result)
                    del future
                if time.monotonic() - shown >= .5 or not futures:
                    print(f'progress: {done}/{total}', flush=True); shown = time.monotonic()
        finally:
            for future in futures: future.cancel()
            futures.clear()
    ss.AT = None
    if reuse: reuse.finish_stream(jobs)
    return refs


def run(ss, results, big, files, dumps, J, common, zdicts, cache, targeted, direct):
    ss.STREAM_STATS = dict(max_pending=0, worker_peaks={}, unique_payload_bytes=0, unique_payloads=0)
    # The cache factory constructs this before opening any legacy aggregate pickle.
    cache = cache or Cache(None, '', ss.ResultUnpickler)
    refs = [cache.put(f'main-{i}', r) for i, r in enumerate(results)]
    pnm = ss.pn_split()
    reuse = pnm.Context(common, zdicts, direct, ss.KEEP, ss.digest_sources(), ss.ResultUnpickler) if pnm else None
    old_transport = os.environ.get('PN_SPLIT_TRANSPORT')
    try:
        with tempfile.TemporaryDirectory(prefix='transport-', dir=cache.root) as directory:
            os.environ['PN_SPLIT_TRANSPORT'] = directory
            with ss.pool(J, common, {}, zdicts, direct) as ex:
                n = len(big) + len(files)
                refs.extend(pooled(ss, ex, big, n, cache))
                try: plain = pooled(ss, ex, files, n, cache, len(big), reuse)
                except Exception as error:
                    if not (pnm and isinstance(error, pnm.Stale)): raise
                    reuse.forget(cache)
                    plain = pooled(ss, ex, files, n, cache, len(big))
                refs.extend(plain)
            trees, defer = {}, []
            for ref in refs:
                rel, _, _, extra = cache.read(ref)
                if extra == 'defer': defer.append(rel)
                elif isinstance(extra, dict): trees.update(extra)
            if defer:
                import unityfs
                for key in unityfs.KNOWN_TREES: trees.setdefault(key, unityfs.known_tree(*key))
                paths = {rel: path for path, rel in files}
                with ss.pool(J, common, trees, zdicts) as ex:
                    again = pooled(ss, ex, [(paths[r], r) for r in defer], n + len(defer), cache, n)
                for ref in again:
                    result = cache.read(ref)
                    if result[3] == 'defer':
                        if targeted: raise ss.Fallback(f'found Unity serialized files without type trees ({result[0]})')
                        ss.red(f'{result[0]}: Unity serialized file without type trees, and no bundle lends a Shader tree')
                refs = [ref for ref in refs if cache.read(ref)[3] != 'defer'] + again
            if dumps:
                have = {k for ref in refs for k in cache.read(ref)[1]}
                dumps = [d for d in dumps if ss.skey(d[2], d[3]) not in have]
                refs.append(cache.put('dumps', ('nvn_shdump', ss.last_entries(dumps), ss.var_pairs(dumps), {})))
            out = ss.tables_from_results((cache.read(ref) for ref in refs), {r for _, r, *_ in big + files}, cache)
            ss.STREAM_STATS.update(unique_payload_bytes=cache.blobs.bytes, unique_payloads=cache.blobs.count, parent_peak_rss=rss())
            print(f'stream split: {len(out["keys"])} unique shaders; at most {ss.STREAM_STATS["max_pending"]} pending tasks; '
                  f'parent peak RSS {rss() // (1 << 20)} MiB; new payload data on disk {cache.blobs.bytes // (1 << 20)} MiB', flush=True)
            return out
    except BaseException:
        cache.close()
        raise
    finally:
        ss.AT = None
        if old_transport is None: os.environ.pop('PN_SPLIT_TRANSPORT', None)
        else: os.environ['PN_SPLIT_TRANSPORT'] = old_transport
