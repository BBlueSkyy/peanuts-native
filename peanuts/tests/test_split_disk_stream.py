"""Bounded shader split: byte equivalence, resumability, corruption and allocation failures.

All shaders are synthetic. Real pipe workers and larger RSS measurements are
covered by bench-shader-split.py; these tests inject failures deterministically.
"""
import concurrent.futures as cf
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'dm/tools/tests'), str(ROOT / 'dm/peanuts/reuse')]
from test_split_targeted import bnsh, ps, ss, vs
import split_stream as stream


class DiskStream(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, PN_REUSE='0', DM_SPLIT_STREAM='1')
        self.env.start(); self.addCleanup(self.env.stop)
        self.jobs = []
        for i in range(12):
            path = self.root / f'f{i}.bnsh'; path.write_bytes(bnsh(vs(i % 3), ps(i % 4)))
            self.jobs.append((str(path), path.name))
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__(); self.addCleanup(self.quiet.__exit__, None, None, None)

    def cache(self): return stream.Cache(self.root / 'scan', 'same-inputs', ss.ResultUnpickler)

    def result(self, i=0, size=0):
        ctl, code = vs(i)
        code += bytes(size)
        key = ss.skey(ctl, code)
        return f'f{i}.bnsh', {key: ss.entry(f'/f{i}.bnsh#BNSH@0', 'vs', ctl, code, key)}, set(), {}

    def tables(self, cache=None):
        out = ss.split_tables([], [], self.jobs, [], 1, None, {}, cache)
        if out.get('payloads'): self.addCleanup(out['payloads'].close)
        return out

    def outputs(self, out, folder):
        folder = self.root / folder; folder.mkdir()
        ss.write_outputs(out, str(folder / 'pkg'), *[str(folder / f'{k}.tsv') for k in ('map', 'facts', 'pairs', 'pso')])
        return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob('*') if f.is_file()}

    def test_legacy_and_stream_outputs_equal_with_selection(self):
        for keep in (None, {ss.skey(*vs(1))}):
            with mock.patch.object(ss, 'KEEP', keep):
                with mock.patch.dict(os.environ, DM_SPLIT_STREAM='0'): old = self.tables()
                new = self.tables()
                self.assertEqual(self.outputs(old, f'old-{keep is None}'), self.outputs(new, f'new-{keep is None}'))

    def test_deferred_second_pass_keeps_order_and_resumes(self):
        real = ss.scan_file
        def defer(job):
            if job == self.jobs[0] and not ss.TREES: return job[1], {}, set(), 'defer'
            return real(job)
        with mock.patch.object(ss, 'scan_file', side_effect=defer):
            with mock.patch.dict(os.environ, DM_SPLIT_STREAM='0'): old = self.tables()
            new = self.tables(self.cache())
            resumed = self.tables(self.cache())
        want = self.outputs(old, 'defer-old')
        self.assertEqual(self.outputs(new, 'defer-new'), want)
        self.assertEqual(self.outputs(resumed, 'defer-resumed'), want)

    def test_payloads_deduplicate_without_retaining_code(self):
        c = self.cache(); raw = self.result(size=2 << 20)
        a, b = c.put(0, raw), c.put(1, raw)
        self.assertEqual(c.blobs.count, 1)
        self.assertLess(a.stat().st_size, 2048)
        self.assertTrue(all(isinstance(p, Path) for p in c.have.values()))
        small = c.read(b)
        self.assertEqual(len(next(iter(small[1].values()))[3]), 0x80)
        expanded = {k: c.blobs.expand(v) for k, v in small[1].items()}
        self.assertEqual((small[0], expanded, small[2], small[3]), raw)

    def test_conflicts_dlc_precedence_mesh_and_compute_facts(self):
        from test_split_nvn_dumps import TaskMesh, nvn2
        values = []
        for stage, pair in [('ms', TaskMesh().mesh()), ('ts', nvn2(6)), ('cs', nvn2(5))]:
            ctl, code = pair; key = ss.skey(ctl, code)
            values.append((key, ss.entry(f'/base#BAHS@{stage}', stage, ctl, code, key)))
        mesh, task, compute = [k for k, _ in values]
        key = ss.skey(*ps(1)); pixel = ss.entry('/base#BAHS@pixel', 'ps', *ps(1), key)
        keys = dict(values + [(key, pixel)])
        pairs = {(task, mesh, 'task'), (mesh, key, 'mesh'), ('v', key, 'prog'), ('v', key)}
        result = ('base', keys, pairs, {})
        c = self.cache(); ref = c.put(0, result)
        old = ss.tables_from_results(iter([result]), {'base'})
        new = ss.tables_from_results(iter([c.read(ref)]), {'base'}, c)
        for field in ('map', 'facts', 'pairs', 'pso', 'files'): self.assertEqual(old[field], new[field])
        self.assertIn('"mesh":', new['facts']); self.assertIn(compute, new['facts'])
        ctl, code = vs(3); k = ss.skey(ctl, code)
        dlc = ss.entry('/aoc/dlc#BNSH@0', 'vs', ctl, code, k)
        base = ss.entry('/base#BNSH@0', 'vs', ctl, code, k)
        refs = [c.put(i + 1, (str(i), {k: value}, set(), {})) for i, value in enumerate((dlc, base))]
        out = ss.tables_from_results((c.read(p) for p in refs), set(), c)
        self.assertEqual(out['keys'][k][0], base[0])
        conflict = (*base[:4], ('different signature', *base[4][1:]))
        ref = c.put(3, ('bad', {k: conflict}, set(), {}))
        with self.assertRaisesRegex(SystemExit, 'control section or code area differs'):
            ss.tables_from_results((c.read(p) for p in [*refs, ref]), set(), c)

    def test_interrupt_and_memoryerror_resume_only_unfinished_files(self):
        for error in (KeyboardInterrupt, MemoryError):
            c = self.cache(); calls = 0; real = ss.scan_file
            def scan(job):
                nonlocal calls
                calls += 1
                if calls == 4: raise error()
                return real(job)
            with mock.patch.object(ss, 'scan_file', side_effect=scan), self.assertRaises(error): self.tables(c)
            self.assertEqual(len(c.have), 3)
            self.assertFalse(list(c.root.glob('transport-*')))
            c = self.cache()
            with mock.patch.object(ss, 'scan_file', wraps=real) as read: got = self.tables(c)
            self.assertEqual(read.call_count, 9)
            self.assertEqual(self.outputs(got, error.__name__), self.outputs(self.tables(), error.__name__ + '-ref'))
            import shutil
            shutil.rmtree(self.root / 'scan')

    def test_reported_worker_memoryerror_is_never_cached(self):
        c = self.cache()
        with mock.patch.object(ss, 'scan_file', return_value=('x', {}, set(), ('unreadable', 'x: MemoryError'))), self.assertRaises(MemoryError):
            self.tables(c)
        self.assertEqual(c.have, {})

    def test_failed_unpickle_keeps_valid_cache(self):
        c = self.cache(); ref = c.put(0, self.result())
        before = ref.read_bytes()
        with mock.patch.object(c, 'unpickler', side_effect=MemoryError), self.assertRaises(MemoryError): c.get(0)
        self.assertEqual(ref.read_bytes(), before)
        self.assertIsNotNone(c.get(0))
        import split_reuse
        context = split_reuse.Context.__new__(split_reuse.Context)
        context.root, context.empty = self.root / 'reuse', {}
        context.unpickler = mock.Mock(side_effect=MemoryError)
        path = context._path('abcd'); path.parent.mkdir(parents=True); path.write_bytes(before)
        with self.assertRaises(MemoryError): context._get('abcd')
        self.assertEqual(path.read_bytes(), before)

    def test_unselected_metadata_expands_to_legacy_shape(self):
        with mock.patch.object(ss, 'KEEP', set()): result = self.result()
        c = self.cache(); ref = c.put(0, result)
        small = c.read(ref)
        self.assertEqual({k: c.blobs.expand(v) for k, v in small[1].items()}, result[1])
        self.assertEqual(c.blobs.count, 0)

    def test_corrupt_or_missing_payload_and_cut_metadata_rescan(self):
        c = self.cache()
        for i in range(4): c.put(i, self.result(i))
        c.have[0].write_bytes(b'cut')
        token = next(iter(c.read(c.have[1])[1].values()))[4][3]
        c.blobs.path(token).write_bytes(b'cut')
        token = next(iter(c.read(c.have[2])[1].values()))[4][3]
        path = c.blobs.path(token); data = bytearray(path.read_bytes()); data[-1] ^= 1; path.write_bytes(data)
        c = self.cache()
        for i in (0, 1, 2): self.assertIsNone(c.get(i))
        self.assertIsNotNone(c.get(3))

    def test_stale_temporary_transport_cleaned_and_legacy_cache_preserved(self):
        c = self.cache()
        legacy = c.root.parent / '0.pkl'; legacy.write_bytes(b'legacy')
        (c.root / 'r9.tmp').write_bytes(b'cut')
        orphan = c.root / 'transport-killed'; orphan.mkdir(); (orphan / 'large.frames').write_bytes(b'cut')
        c.put(0, self.result())
        c = self.cache()
        self.assertEqual(legacy.read_bytes(), b'legacy')
        self.assertFalse(list(c.root.rglob('*.tmp')))
        self.assertFalse(list(c.root.glob('transport-*')))
        self.assertIsNotNone(c.get(0))

    def test_bounded_futures_and_low_memory_admission(self):
        jobs = self.jobs * 8
        for available, maximum in ((1 << 40, 4), (1, 1)):
            c = self.cache(); directory = self.root / 'transport'; directory.mkdir(exist_ok=True)
            ss.STREAM_STATS = dict(max_pending=0, worker_peaks={})
            with cf.ThreadPoolExecutor(2) as ex, mock.patch.dict(os.environ, PN_SPLIT_TRANSPORT=str(directory)), mock.patch.object(stream, 'available', return_value=available):
                refs = stream.pooled(ss, ex, jobs, len(jobs), c)
            self.assertLessEqual(ss.STREAM_STATS['max_pending'], maximum)
            self.assertEqual([c.read(p)[0] for p in refs], [j[1] for j in jobs])
            self.assertFalse(list(directory.iterdir()))
            import shutil
            shutil.rmtree(self.root / 'scan')

    def test_truncated_transport_fails_and_is_removed(self):
        path = self.root / 'cut.frames'; path.write_bytes(b'cut')
        ss.STREAM_STATS = dict(worker_peaks={})
        with self.assertRaises(Exception): list(stream.receive(ss, self.cache(), ('stream', str(path), 1, 0)))
        self.assertFalse(path.exists())


if __name__ == '__main__': unittest.main()
