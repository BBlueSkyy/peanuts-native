"""RES shader selection through the splitter's loose and image paths."""

import contextlib
import io
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from dm.tools.tests.test_split_gzip import fz, ss
import ssr_idtech_res
import idtech_res
import romfs
import romfs_image


def index(*entries):
    body = bytearray(struct.pack('>I', len(entries)))
    for patch, name, stored, size in entries:
        body += bytes(4)
        for field in (b'renderProg', b'', name):
            body += struct.pack('<I', len(field)) + field
        body += idtech_res.ENTRY_TAIL.pack(4, size, stored, patch)
    return idtech_res.MAGIC + struct.pack('>I', len(body)) + bytes(24) + body


class IdTechRes(unittest.TestCase):
    def test_texture_pages_are_not_probed_as_shader_blobs(self):
        from dm.tools.tests.test_split_bigant import blob
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'romfs'; root.mkdir()
            program = fz.glslc([fz.VS, fz.PS])
            shader = struct.pack('>II', 1, len(program)) + program
            files = {
                'base/game.index': index((0, b'generated/nx/a.sb', len(shader), len(shader))),
                'base/game.resources': idtech_res.MAGIC + shader,
                # A synthetic valid-looking record proves the old probe finds
                # shaders in texture bytes; no game payload is used.
                'virtualtextures/_vmtr_q1.mega2': blob(),
                'other/source.bin': program,
                'other/keep.mega2': program,
            }
            for name, data in files.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
            image = root.with_suffix('.img'); romfs_image.pack(root, image)
            for base in (root, image):
                with self.subTest(base=base):
                    paths = [(str(romfs.Path(base) / name), name) for name in files]
                    original_open = ss.open
                    def guarded_open(path, *args, **kwargs):
                        if str(path).endswith('_vmtr_q1.mega2'):
                            self.fail('texture payload was opened by shader scan')
                        return original_open(path, *args, **kwargs)
                    with mock.patch.object(ss, 'open', guarded_open):
                        jobs, loose = ss.scan_jobs(paths)
                        self.assertEqual([r for _, r in loose], ['other/source.bin', 'other/keep.mega2'])
                        self.assertEqual(len(jobs), 1)
                        _, keys, pairs, _ = ss.scan_file(jobs[0])
                    self.assertEqual(set(keys), {ss.skey(*fz.VS), ss.skey(*fz.PS)})
                    self.assertEqual(len(pairs), 1)

    def test_texture_extension_without_valid_res_family_keeps_normal_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            texture = root / '_vmtr_q1.mega2'; texture.write_bytes(b'ordinary file')
            files = [(str(texture), 'virtualtextures/_vmtr_q1.mega2')]
            self.assertEqual(ss.scan_jobs(files), ([], files))
            idx = root / 'game.index'; idx.write_bytes(idtech_res.MAGIC)
            data = root / 'game.resources'; data.write_bytes(idtech_res.MAGIC)
            jobs, loose = ss.scan_jobs(files + [(str(idx), idx.name), (str(data), data.name)])
            self.assertEqual(loose, files)
            self.assertIsNone(jobs[0][2][1])

    def test_latest_index_can_reference_both_patch_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'romfs'
            root.mkdir()
            glslc = fz.glslc([fz.VS, fz.PS])
            shader = struct.pack('>II', 42, len(glslc)) + glslc
            deflater = zlib.compressobj(wbits=-15)
            compressed = deflater.compress(shader) + deflater.flush(zlib.Z_SYNC_FLUSH)
            files = {
                'test.index': index((0, b'generated/nx/obsolete.sb', 1, 1)),
                'test.pindex': index((1, b'generated/nx/obsolete.sb', 1, 1)),
                'test_002.pindex': index((1, b'generated/nx/first.sb', len(shader), len(shader)),
                                         (2, b'generated/nx/second.sb', len(compressed), len(shader)),
                                         (2, b'generated/decls/renderprog/source.decl', 1, 1)),
                'test.resources': idtech_res.MAGIC,
                'test.patch': idtech_res.MAGIC + shader,
                'test_002.patch': idtech_res.MAGIC + compressed,
                'master.index': idtech_res.MAGIC,
            }
            for name, data in files.items():
                (root / name).write_bytes(data)
            image = root.with_suffix('.img')
            romfs_image.pack(root, image)
            for base in (root, image):
                with self.subTest(root=base):
                    paths = [(str(romfs.Path(base) / name), name) for name in files]
                    jobs, loose = ss.scan_jobs(paths)
                    self.assertEqual([rel for _, rel in loose], ['master.index'])
                    self.assertEqual([rel for _, rel, _ in jobs], ['test.patch', 'test_002.patch'])
                    pair = (ss.skey(*fz.VS), ss.skey(*fz.PS))
                    for job in jobs:
                        _, keys, pairs, extra = ss.scan_file(job)
                        self.assertEqual(set(keys), set(pair))
                        self.assertEqual(pairs, {pair})
                        self.assertEqual(extra, {})

    def test_reject_bad_shader_bounds(self):
        with self.assertRaisesRegex(ValueError, 'truncated RES shader'):
            idtech_res.read_shader(io.BytesIO(b'1234'), 2, 4, 4)
        with self.assertRaisesRegex(ValueError, 'invalid RES shader binary length'):
            idtech_res.read_shader(io.BytesIO(bytes(9)), 0, 9, 9)


class ResStages(unittest.TestCase):
    def test_geometry_and_compute_reach_existing_glslc_decoder(self):
        # Native synthetic control sections: SDK6 compute has a local-size marker.
        gs = fz.stage(0x1061)
        ctl, code = fz.stage(0)
        ctl = bytearray(ctl)
        struct.pack_into('<3I', ctl, 0x748, 8, 1, 1)
        code = bytearray(code); code[:4] = ss.CS_MAGIC
        programs = [fz.glslc([fz.VS, gs, fz.PS]), fz.glslc([(bytes(ctl), bytes(code))])]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries, archive = [], bytearray(idtech_res.MAGIC)
            for i, program in enumerate(programs):
                shader = struct.pack('>II', i, len(program)) + program
                entries.append((f'generated/nx/{i}.sb', len(archive), len(shader), len(shader)))
                archive.extend(shader)
            path = root / 'game.resources'; path.write_bytes(archive)
            _, keys, pairs, _ = ss.scan_file((str(path), path.name, (ssr_idtech_res.JOB, entries)))
            self.assertEqual({v[1] for v in keys.values()}, {'vs', 'gs', 'ps', 'cs'})
            self.assertEqual(len(pairs), 1)

    def test_missing_patch_refuses_scan_instead_of_using_obsolete_shaders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {'game.index': index((0, b'generated/nx/old.sb', 1, 1)),
                     'game.pindex': index((2, b'generated/nx/missing.sb', 1, 1)),
                     'game.resources': idtech_res.MAGIC}
            for name, data in files.items(): (root / name).write_bytes(data)
            jobs, loose = ss.scan_jobs([(str(root / n), n) for n in files])
            self.assertEqual(loose, [])
            with contextlib.redirect_stdout(io.StringIO()) as log:
                _, keys, pairs, _ = ss.scan_file(jobs[0])
            self.assertEqual(keys, {})
            self.assertEqual(pairs, set())
            self.assertIn('missing or invalid archive 2', log.getvalue())

    def test_non_res_files_keep_their_scan_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'not-res.resources'; path.write_bytes(b'OTHER')
            files = [(str(path), path.name)]
            self.assertEqual(ssr_idtech_res.jobs(ss._SS, files), ([], set()))

    def test_bad_index_and_deflate_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.index'
            for data in (b'bad', idtech_res.MAGIC + struct.pack('>I', 0xffffffff) + bytes(24),
                         index((0, b'generated/nx/a.sb', 1, 1))[:-1]):
                path.write_bytes(data)
                with self.assertRaises((ValueError, struct.error)):
                    list(idtech_res.shader_entries(path))
        with self.assertRaises((ValueError, zlib.error)):
            idtech_res.read_shader(io.BytesIO(b'BAD DEFLATE'), 0, 11, 100)

    def test_orphan_res_data_never_uses_whole_file_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'game.resources'; path.write_bytes(idtech_res.MAGIC)
            jobs, loose = ss.scan_jobs([(str(path), path.name)])
            self.assertEqual(loose, [])
            self.assertEqual(len(jobs), 1)
            self.assertIsNone(jobs[0][2][1])
            self.assertIn('no matching base', jobs[0][2][2])
