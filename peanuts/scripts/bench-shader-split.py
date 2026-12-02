import argparse
import gc
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import threading
import stat


def unlinked_temporaries(pids, root):
    """TemporaryFile spools have no directory entry; include their still-open disk allocation."""
    found = {}
    for pid in pids:
        try: descriptors = list(Path(f'/proc/{pid}/fd').iterdir())
        except OSError: continue
        for fd in descriptors:
            try:
                link = os.readlink(fd)
                if not link.startswith(str(root) + os.sep) or not link.endswith(' (deleted)'): continue
                info = fd.stat()
                if stat.S_ISREG(info.st_mode): found[(info.st_dev, info.st_ino)] = info.st_size
            except OSError: pass
    return sum(found.values()), len(found)


def child(a):
    import resource
    if a.limit_mb:
        resource.setrlimit(resource.RLIMIT_AS, (a.limit_mb << 20, a.limit_mb << 20))
    sys.path.insert(0, str(Path(a.repo) / 'dm/gfx/tools'))
    import shader_split as s
    stats = dict(max_pending=0, max_retained_futures=0, max_retained_results=0, max_cache_results=0,
                 max_cache_index_paths=0, gc_objects_peak=0)
    ended = threading.Event()
    def sample_objects():
        while not ended.wait(.05): stats['gc_objects_peak'] = max(stats['gc_objects_peak'], len(gc.get_objects()))
    monitor = threading.Thread(target=sample_objects, daemon=True); monitor.start()
    add = s.ScanCache.add
    def measured_add(cache, first, results):
        answer = add(cache, first, results)
        stats['max_cache_results'] = max(stats['max_cache_results'], len(cache.have) + len(cache.new))
        return answer
    s.ScanCache.add = measured_add
    if hasattr(s, 'stream_module'):
        store = s.stream_module().Cache.put_small
        def measured_store(cache, index, result):
            answer = store(cache, index, result)
            stats['max_cache_index_paths'] = max(stats['max_cache_index_paths'], len(cache.have))
            return answer
        s.stream_module().Cache.put_small = measured_store
    wait = s.cf.wait
    def measured_wait(fs, *args, **kwargs):
        local = sys._getframe(1).f_locals
        stats['max_pending'] = max(stats['max_pending'], len(fs))
        stats['max_retained_futures'] = max(stats['max_retained_futures'], len(local.get('futures', {})))
        stats['max_retained_results'] = max(stats['max_retained_results'], sum(len(r) for r in local.get('kept', {}).values()))
        cache = local.get('cache')
        if cache is not None and isinstance(cache, s.ScanCache): stats['max_cache_results'] = max(stats['max_cache_results'], len(cache.have))
        return wait(fs, *args, **kwargs)
    s.cf.wait = measured_wait
    sys.argv = ['shader_split.py', a.romfs, a.main, str(Path(a.output)/'pkg'), *[str(Path(a.output)/n) for n in ('shader_map.tsv','shader_facts.tsv','shader_pairs.tsv','pso_pairs.tsv')]]
    try:
        s.main()
    finally:
        ended.set(); monitor.join()
        stats['gc_objects_end'] = len(gc.get_objects())
        if hasattr(s, 'STREAM_STATS'): stats['stream'] = s.STREAM_STATS
        Path(a.output, 'internal.json').write_text(json.dumps(stats))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo', required=True); p.add_argument('--romfs', required=True); p.add_argument('--main', required=True)
    p.add_argument('--output', required=True); p.add_argument('--workers', type=int, required=True)
    p.add_argument('--limit-mb', type=int, default=0); p.add_argument('--child', action='store_true')
    p.add_argument('--game', default='01003DD00D658000')
    p.add_argument('--no-resume', action='store_true', help='isolate transport/result retention from resume-cache serialization')
    a = p.parse_args()
    if a.child: return child(a)
    import psutil
    root = Path(a.output); root.mkdir(parents=True, exist_ok=True)
    tmp = root/'tmp'; tmp.mkdir(exist_ok=True)
    env = dict(os.environ, DM_GAME=a.game, J=str(a.workers), DM_SPLIT_WORKER=sys.executable,
               TMPDIR=str(tmp), DM_SPLIT_RESUME=str(root/'scan'), PN_REUSE='0', PYTHONHASHSEED='0')
    if a.no_resume: env.pop('DM_SPLIT_RESUME')
    peak, worker_sum, total, workers, temporary, count = 0, 0, 0, {}, 0, 0
    named_peak = unlinked_peak = 0
    began = time.monotonic(); last_disk = 0
    with (root/'run.log').open('w') as log:
        proc = subprocess.Popen([sys.executable, __file__, *sys.argv[1:], '--child'], env=env, stdout=log, stderr=subprocess.STDOUT)
        ps = psutil.Process(proc.pid)
        while proc.poll() is None:
            rss = ws = 0; pids = [proc.pid]
            try:
                rss = ps.memory_info().rss
                for c in ps.children(recursive=True):
                    pids.append(c.pid)
                    try:
                        m = c.memory_info().rss; workers[c.pid] = max(workers.get(c.pid, 0), m); ws += m
                    except psutil.Error: pass
            except psutil.Error: pass
            peak, worker_sum, total = max(peak,rss), max(worker_sum,ws), max(total,rss+ws)
            if time.monotonic()-last_disk > .2:
                fs = [f for folder in (tmp,root/'scan') for f in folder.rglob('*') if f.is_file()]
                sizes=[]
                for f in fs:
                    try: sizes.append(f.stat().st_size)
                    except FileNotFoundError: pass
                unlinked, unlinked_count = unlinked_temporaries(pids, tmp)
                named_peak=max(named_peak,sum(sizes));unlinked_peak=max(unlinked_peak,unlinked)
                temporary=max(temporary,sum(sizes)+unlinked);count=max(count,len(sizes)+unlinked_count);last_disk=time.monotonic()
            time.sleep(.01)
    result=dict(exit=proc.returncode,seconds=round(time.monotonic()-began,3),parent_rss=peak,workers_rss=worker_sum,
                total_rss=total,worker_peaks=list(workers.values()),temporary_bytes=temporary,temporary_files=count,workers=a.workers,
                temporary_named_bytes=named_peak,temporary_unlinked_bytes=unlinked_peak)
    if (root/'internal.json').is_file(): result.update(json.loads((root/'internal.json').read_text()))
    (root/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)


if __name__ == '__main__': main()
