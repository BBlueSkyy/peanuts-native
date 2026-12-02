"""PEANUTS: Forge work units: deterministic tables, strict failure and single NUP decode."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
from test_forge_v27 import archive, block, forge
from test_split_targeted import bnsh, vs, ps, ss
import struct


class ForgeJobs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.raw = bnsh(vs(1), ps(2))
        payload = struct.pack('<II', 4, 0) + block(self.raw) + block(self.raw)
        self.path = self.root / 'test.forge'; self.path.write_bytes(archive(payload, empty_entry=True))
        self.job = (str(self.path), self.path.name)

    def plan(self):
        original = forge.ranges
        with mock.patch.object(forge, 'ranges', side_effect=lambda data: original(data, 1)):
            return ss.forge_jobs([self.job])

    def test_blocks_keep_exact_keys_pairs_and_labels(self):
        whole = ss.scan_file(self.job)
        jobs, names = self.plan()
        self.assertEqual(names, {str(self.path)}); self.assertEqual(len(jobs), 2)
        parts = [ss.scan_file(j) for j in jobs]
        keys = {}; pairs = set()
        for _, found, pr, extra in parts:
            for k, v in found.items(): keys.setdefault(k, v)
            pairs.update(pr); self.assertEqual(extra, {})
        self.assertEqual((keys, pairs), (whole[1], whole[2]))
        self.assertEqual(len(pairs), 1)

    def test_corruption_does_not_publish_partial_plan(self):
        self.path.write_bytes(self.path.read_bytes()[:-1])
        jobs, _ = self.plan()
        self.assertEqual(len(jobs), 1); self.assertIsNone(jobs[0][2][1])
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            result = ss.scan_file(jobs[0])
        self.assertEqual(result[1], {}); self.assertEqual(result[3][0], 'unreadable')

    def test_compressed_nup_once_and_owned_cleanup(self):
        import test_nup
        if not test_nup.have_zstd(): self.skipTest('zstd unavailable')
        root = self.root / 'dump'; test_nup.dump(root)
        (root / 'base/romfs/test.forge').write_bytes(self.path.read_bytes())
        packed = test_nup.write_nup(root, self.root / 'test.nup')
        virtual = str(packed) + ':base/romfs/test.forge'
        with forge.source_cache():
            first = forge.source_path(virtual); second = forge.source_path(virtual)
            assert first is not None
            self.assertEqual(first, second); self.assertNotEqual(first, virtual)
            self.assertEqual(Path(first).read_bytes(), self.path.read_bytes())
            jobs, _ = ss.forge_jobs([(virtual, 'test.forge')])
            actual = ss.scan_file(jobs[0])
            self.assertEqual(actual[1:], ss.scan_file(self.job)[1:])
            dg = ss.scan_digest([], jobs, sources=[])
        self.assertFalse(Path(first).exists())
        # Per-run names change, but job/cache identity does not.
        with forge.source_cache():
            other, _ = ss.forge_jobs([(virtual, 'test.forge')])
            self.assertEqual(ss.scan_digest([], other, sources=[]), dg)

    def test_source_verification_failure_cannot_fall_back_to_success(self):
        with mock.patch.object(forge, 'source_path', side_effect=ValueError('SHA-256 mismatch')):
            jobs, _ = ss.forge_jobs([self.job])
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            result = ss.scan_file(jobs[0])
        self.assertEqual(result[3][0], 'unreadable')
        self.assertIn('SHA-256 mismatch', result[3][1])

    def test_pipe_workers_match_serial_tables(self):
        jobs, _ = self.plan()
        serial = ss.pooled(ss.InProcess(ss._pool_init, ({}, {}, {}, None)), jobs, len(jobs))
        with mock.patch.dict(os.environ, DM_SPLIT_WORKER=sys.executable, DM_GAME='010044700DEB0000'):
            with ss.pool(2, {}, {}, {}) as pool:
                parallel = ss.pooled(pool, jobs, len(jobs))
        self.assertEqual(serial, parallel)

    def test_source_scope_cleans_up_on_failure(self):
        import test_nup
        if not test_nup.have_zstd(): self.skipTest('zstd unavailable')
        root = self.root / 'dump'; test_nup.dump(root)
        (root / 'base/romfs/test.forge').write_bytes(self.path.read_bytes())
        packed = test_nup.write_nup(root, self.root / 'test.nup')
        name = None
        with self.assertRaises(RuntimeError), forge.source_cache():
            name = forge.source_path(str(packed) + ':base/romfs/test.forge')
            assert name is not None
            raise RuntimeError('interrupted')
        assert name is not None
        self.assertFalse(Path(name).exists())


if __name__ == '__main__': unittest.main()
