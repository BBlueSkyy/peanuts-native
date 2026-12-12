"""Full-scan input stamps, launcher acceptance, existing-library recovery and runtime reader parity. No game data."""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'dm/gfx/tools'), str(ROOT / 'dm/games')]
import dmsh_chain
import game

spec = importlib.util.spec_from_file_location('partial_profile', ROOT / 'dm/peanuts/reuse/partial_profile.py')
partial = importlib.util.module_from_spec(spec); spec.loader.exec_module(partial)
SRC = ROOT / 'android/app/src/main/java'
ID = '010000F00DF00D00'
ID = ID.ljust(16, '0')
A, B, C = '0000000000000001', '1000000000000002', 'f000000000000003'
CHAIN = re.search(r'#define DMSH_CHAIN "([^"]+)"', (ROOT / 'dm/gfx/nvn/dmsh_chain.h').read_text())[1]
VK = re.search(r'#define DMSH_VK_CHAIN "([^"]+)"', (ROOT / 'dm/gfx/nvn/dmsh_chain_vk.h').read_text())[1]
ABI = re.search(r'#define DMSH_VK_ABI "([^"]+)"', (ROOT / 'dm/gfx/nvn/dmsh_chain_vk.h').read_text())[1]


def table(keys):
    return 'package\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(f'ps_test.bin\t{i}\tpixel\t{k}\t/source\n' for i, k in enumerate(keys))


def library(path, keys, inputs):
    count = len(keys); eo = 128; bo = mo = eo + count * 64; blob = mo + count * 16
    head = struct.pack('<II16s16s16s16s6IQQHH12s', 0x4b56534d, 1, CHAIN.encode(), VK.encode(), ID.encode(), inputs.encode(),
                       count, eo, 0, bo, count, mo, blob, count * 20, 32, 16, ABI.encode())
    entries = bytearray(count * 64)
    for i, k in enumerate(sorted(keys)):
        struct.pack_into('<Q', entries, i * 64, int(k, 16)); entries[i * 64 + 16:i * 64 + 18] = bytes([4, 1])
        struct.pack_into('<I', entries, i * 64 + 20, i)
    modules = b''.join(struct.pack('<IIIBBH', i * 20, 20, 20, 0, 0, 0) for i in range(count))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(head + entries + modules + struct.pack('<5I', 0x07230203, 0x10300, 0, 1, 0) * count)
    (path.parent / 'inputs.tsv').write_text(f'game\t{ID}\ninputs\t{inputs}\n')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class PartialLibrary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.root = Path(cls.tmp.name); cls.classes = cls.root / 'classes'
        stub = cls.root / 'BuildConfig.java'
        stub.write_text('package dev.nxnative.android; public final class BuildConfig {\n'
                        'public static final String NX_PROFILES = System.getProperty("profiles", "");\n'
                        + ''.join(f'public static final String {key} = "{value}";\n' for key, value in {
                            'NX_DMSH_VK_CHAIN': VK, 'NX_DMSH_VK_ABI': ABI, 'NX_DMSH_VK_ABI_COMPAT': ''}.items()) + '}\n')
        names = ('Pack', 'Profile', 'ShaderLibs', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Nup', 'Nsp', 'Zstd', 'PickedPath', 'CopyPlan')
        files = [SRC / f'dev/nxnative/android/{n}.java' for n in names]
        files += [SRC / 'dev/peanuts/build/PartialShaderLibrary.java', ROOT / 'android/app/src/jvmtest/java/dev/nxnative/android/PartialShaderLibraryJvmTest.java', stub]
        subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(cls.classes), *map(str, files)], check=True, capture_output=True, text=True)
        cls.runtime = None
        compiler = shutil.which('clang') or shutil.which('cc')
        if compiler:
            source = cls.root / 'reader.c'; cls.runtime = cls.root / 'reader'
            source.write_text('#include "vka_shlib.h"\n#include <stdio.h>\n'
                              'int main(int n, char **a) { (void)n; vka_shlib l; char error[256];\n'
                              'if (!vka_shlib_open(&l,a[1],a[2],a[3],a[4],a[5],error,sizeof error)) { puts(error); return 1; }\n'
                              'for (unsigned i=0;i<l.h->entry_count;i++) if (!vka_shlib_find(&l,l.ent[i].key)) return 2;\n'
                              'puts("OK"); vka_shlib_close(&l); return 0; }\n')
            subprocess.run([compiler, '-O1', '-fsanitize=address,undefined', '-I' + str(ROOT / 'dm/gfx/vk_android'), str(source),
                            str(ROOT / 'dm/gfx/vk_android/vka_shlib.c'), str(ROOT / 'dm/third_party/zstd/zstddeclib.c'), '-o', str(cls.runtime)],
                           check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_partial_and_full_scan_schema_columns_are_independent(self):
        cells = [ID, 'Test', '1', '0123456789ab'] + [''] * 55
        cells[57], cells[58] = 'partial', 'a' * 64
        run = subprocess.run(['java', '-Dprofiles=' + '\t'.join(cells), '-cp', str(self.classes),
                              'dev.nxnative.android.PartialShaderLibraryJvmTest', 'schema', ID], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stdout.strip(), 'partial|' + 'a' * 64)

    def test_legacy_cached_fork_profile_keeps_both_scan_fields(self):
        cells = [ID, 'Test', '1', '0123456789ab'] + [''] * 45
        cells[47], cells[48] = 'partial', 'a' * 64
        run = subprocess.run(['java', '-Dprofiles=' + '\t'.join(cells), '-cp', str(self.classes),
                              'dev.nxnative.android.PartialShaderLibraryJvmTest', 'schema', ID], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stdout.strip(), 'partial|' + 'a' * 64)

    def setUp(self):
        self.tmpcase = tempfile.TemporaryDirectory(); self.addCleanup(self.tmpcase.cleanup); self.work = Path(self.tmpcase.name)
        self.baseline = self.work / 'baseline' / ID; self.baseline.mkdir(parents=True)
        (self.baseline / 'game.tsv').write_text(f'title_id\t{ID}\nshader_coverage\tpartial\nshader_note\tSample\nnvn_texbuf_slots\t4\n')
        (self.baseline / 'shader_map.tsv').write_text(table([A]))
        (self.baseline / 'bf_want.tsv').write_text('# static answers\n')
        self.split = self.work / 'job/split'; self.split.mkdir(parents=True)
        for name in partial.TABLES:
            (self.split / name).write_text(table([A, B, C]) if name == 'shader_map.tsv' else '# full scan\n')
        self.full = partial.derive(self.baseline, self.split) / ID
        self.expected = dmsh_chain.inputs(game.Game(self.baseline)); self.actual = dmsh_chain.inputs(game.Game(self.full))
        self.lib = self.work / 'pack' / 'shaders' / ('v-' + VK) / 'dmsh_vk.lib'; library(self.lib, [A, B, C], self.actual)

    def java(self, command='validate', partial_flag=True, expected=None, args=None):
        cells = [ID, 'Test', '1', expected or self.expected, '0 main=0123456789abcdef0123456789abcdef'] + [''] * 52 + ['partial' if partial_flag else '']
        r = subprocess.run(['java', '-Dprofiles=' + '\t'.join(cells), '-cp', str(self.classes), 'dev.nxnative.android.PartialShaderLibraryJvmTest', command,
                            *(args or list(map(str, [self.baseline, self.full, self.lib, ID, expected or self.expected, CHAIN, VK, ABI])))], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def test_real_profile_digests_match_python_for_all_profiles(self):
        dirs = sorted(p.parent for p in (ROOT / 'dm/games').glob('[0-9A-F]*/game.tsv'))
        got = self.java('digest', args=list(map(str, dirs))).splitlines()
        self.assertEqual(got, [dmsh_chain.inputs(game.Game(p)) for p in dirs])
        self.assertEqual(list(partial.INPUTS), dmsh_chain.INPUT_TABLES)

    def test_full_superset_is_accepted_by_real_launcher_and_runtime(self):
        self.assertNotEqual(self.expected, self.actual)
        before = hashlib.sha256(self.lib.read_bytes()).digest(); stamp = (self.lib.parent / 'inputs.tsv').read_bytes()
        self.assertEqual(self.java(), 'OK')
        self.assertEqual(self.java('retained'), 'OK')
        self.assertTrue((self.lib.parent / 'profile/shader_map.tsv').is_file())
        self.assertEqual(hashlib.sha256(self.lib.read_bytes()).digest(), before)
        self.assertEqual((self.lib.parent / 'inputs.tsv').read_bytes(), stamp)
        if self.runtime:
            r = subprocess.run([str(self.runtime), str(self.lib), CHAIN, VK, ID, ABI], env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'), capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'OK'), r.stderr)

    def test_complete_profile_keeps_exact_digest_requirement(self):
        self.assertIn('other shader tables', self.java('pack', partial_flag=False))
        self.assertEqual(self.java('pack', partial_flag=False, expected=self.actual), 'OK')

    def test_partial_profile_fails_closed_without_startup_hook(self):
        self.assertIn('source is unavailable', self.java('missing-hook'))

    def test_old_library_and_survey_manifest_cannot_bypass_partial_validation(self):
        old = self.lib.parent.with_name('v-0123456789ab') / self.lib.name
        old.parent.mkdir()
        payload = bytearray(self.lib.read_bytes())
        payload[24:40] = b'0123456789ab' + bytes(4)
        old.write_bytes(payload)
        self.lib.unlink()
        self.assertEqual(self.java('fallback'), 'CLOSED')
        payload[116:128] = bytes(12)
        old.write_bytes(payload)
        self.assertEqual(self.java('fallback'), 'CLOSED')

    def test_missing_metadata_and_bad_embedded_metadata_do_not_fall_back(self):
        moved = self.full.with_name('temporarily-away'); self.full.rename(moved)
        self.assertIn('metadata is missing', self.java('pack'))
        moved.rename(self.full)
        partial.publish_profile(self.lib.parents[2], self.full)
        (self.lib.parent / 'profile/shader_map.tsv').write_text(table([B, C]))
        self.assertIn('required sample', self.java('pack'))

    def test_partial_readiness_is_async_cached_and_invalidated(self):
        self.assertEqual(self.java('async'), 'OK')

    def test_profile_changes_with_preserved_size_and_mtime_are_revalidated(self):
        self.assertEqual(self.java('tamper-cache'), 'OK')

    def test_key_stage_count_and_structural_corruption_are_rejected(self):
        original = self.lib.read_bytes()
        for offset, value in [(0, b'FAIL'), (4, struct.pack('<I', 2)), (8, b'0' * 12), (24, b'0' * 12), (40, b'0' * 16),
                              (56, self.expected.encode()), (116, b'0' * 12), (72, struct.pack('<I', 4)),
                              (76, struct.pack('<I', 0xfffffff8)), (96, struct.pack('<Q', len(original) + 1)),
                              (128 + 16, b'\x00'), (128 + 17, b'\x00'), (128 + 44, struct.pack('<I', 0xffffffff)),
                              (128 + 3 * 64, struct.pack('<I', 0xffffffff))]:
            with self.subTest(offset=offset):
                data = bytearray(original); data[offset:offset + len(value)] = value; self.lib.write_bytes(data)
                self.assertNotEqual(self.java(), 'OK')
        self.lib.write_bytes(original[:-1]); self.assertNotEqual(self.java(), 'OK')

    def test_missing_baseline_shader_or_discovered_shader_is_rejected(self):
        (self.full / 'shader_map.tsv').write_text(table([B, C]))
        library(self.lib, [B, C], dmsh_chain.inputs(game.Game(self.full)))
        self.assertIn('required sample', self.java())
        (self.full / 'shader_map.tsv').write_text(table([A, B, C])); library(self.lib, [A, B], self.actual)
        self.assertIn('every discovered', self.java())

    def test_metadata_options_stamp_and_sample_are_bound(self):
        for name in ('game.tsv', 'bf_want.tsv', 'shader_pairs.tsv'):
            p = self.full / name; original = p.read_bytes()
            p.write_bytes(original + (b'shader_changed\t1\n' if name == 'game.tsv' else b'changed\n'))
            self.assertNotEqual(self.java(), 'OK'); p.write_bytes(original)
        p = self.lib.parent / 'inputs.tsv'; p.write_text(f'game\t{ID}\ninputs\t{self.expected}\n')
        self.assertNotEqual(self.java(), 'OK')
        p.unlink(); self.assertEqual(self.java(), 'OK')  # header alone still binds the actual profile
        self.assertIn('unavailable or stale', self.java(expected='0' * 12))

    def test_packer_retains_profile_and_rejects_unrelated_library(self):
        pack = self.lib.parents[2]; before = self.lib.read_bytes()
        partial.publish_profile(pack, self.full)
        self.assertEqual(self.lib.read_bytes(), before)
        for name in partial.INPUTS:
            p = self.full / name; copied = self.lib.parent / 'profile' / name
            self.assertEqual(copied.read_bytes() if copied.exists() else None, p.read_bytes() if p.exists() else None)
        (self.lib.parent / 'inputs.tsv').write_text('game\tother\ninputs\twrong\n')
        with self.assertRaises(ValueError): partial.publish_profile(pack, self.full)

    def test_partial_flag_asset_and_launcher_hooks_are_wired(self):
        gradle = (ROOT / 'android/app/build.gradle').read_text()
        self.assertIn("tasks.register('nxPartialProfiles', Sync)", gradle)
        self.assertIn('partial-profiles', gradle)
        jobs = (ROOT / 'android/app/src/ondevice/java/dev/nxnative/android/PartialShaderJobs.java').read_text()
        self.assertIn('return java.util.Collections.emptyList();', jobs)
        self.assertNotIn('Job.read(', jobs)
        self.assertIn("tsvRows(g, 'shader_coverage')", gradle)
        self.assertIn('PartialShaderAssets.install(this)', (SRC / 'dev/nxnative/android/NxApp.java').read_text())
        self.assertIn('return Pack.libraryProblem(packDir, titleId)', (SRC / 'dev/nxnative/android/PackCheck.java').read_text())


if __name__ == '__main__': unittest.main()
