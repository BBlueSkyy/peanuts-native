"""PEANUTS: full-scan Prepare/publication/Play agree on actual local inputs."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / p) for p in ('dm/peanuts/reuse', 'dm/games', 'dm/gfx/tools', 'scripts')]
import full_scan  # pyright: ignore[reportMissingImports] # loaded from the explicit reuse path, as on the phone
import game
import dmsh_chain
import vk_android_delta as delta
import pack_android
import partial_profile
import shader_reuse

TITLE = '010044700DEB0000'
VERSION = 'c1eff1d2d8c1'
ABI = delta.abi_digest()


def spirv():
    # A complete compute entry point, accepted by the real Vulkan 1.3 validator.
    words = [0x07230203, 0x00010000, 0, 5, 0,
             2 << 16 | 17, 1, 3 << 16 | 14, 0, 1,
             5 << 16 | 15, 5, 1, 0x6e69616d, 0,
             6 << 16 | 16, 1, 17, 1, 1, 1,
             2 << 16 | 19, 2, 3 << 16 | 33, 3, 2,
             5 << 16 | 54, 2, 1, 0, 3, 2 << 16 | 248, 4, 1 << 16 | 253, 1 << 16 | 56]
    return struct.pack('<' + 'I' * len(words), *words)


def write_library(path, profile, count=2):
    keys = sorted(full_scan.keys(profile))[:count]
    entries, mods, blob = bytearray(), bytearray(), bytearray()
    raw = spirv()
    for i, key in enumerate(keys):
        record = bytearray(64)
        struct.pack_into('<Q', record, 0, int(key, 16)); record[16:18] = bytes([5, 1])
        struct.pack_into('<I', record, 20, i)
        entries.extend(record)
        mods.extend(delta.MOD.pack(len(blob), len(raw), len(raw), 0, 0, 0)); blob.extend(raw)
    eo, bo = 128, 128 + len(entries); mo = bo; blob_off = mo + len(mods)
    pad = lambda s: s.encode().ljust(16, b'\0')
    header = delta.HEAD.pack(delta.VK['LIB_MAGIC'], 1, pad(dmsh_chain.version()), pad(VERSION), pad(TITLE), pad(dmsh_chain.inputs(profile)),
                             len(keys), eo, 0, bo, len(keys), mo, blob_off, len(blob), 64, 64, ABI.encode())
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(header + entries + mods + blob)
    dmsh_chain.write_stamp(path.parent, TITLE, dmsh_chain.inputs(profile))


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root = Path(self.tmp.name)
        src = self.root / 'source' / TITLE; src.mkdir(parents=True)
        (src / 'game.tsv').write_text(f'title_id\t{TITLE}\nname\tFixture\nshader_scan\tfull\nshader_note\tFixture\n')
        self.scan = self.root / 'split'; (self.scan / 'pkg').mkdir(parents=True)
        header = 'package\tindex\tstage\tdm_ctl_sha16\tsource\n'
        self.map = header + ''.join(f'full.bin\t{i}\tcompute\t{k:016x}\t/synthetic.forge\n' for i,k in enumerate((1, 2)))
        (src / 'shader_map.tsv').write_text(header + 'old.bin\t0\tcompute\t0000000000000001\t/partial.forge\n')
        for name in full_scan.TABLES:
            (self.scan / name).write_text(self.map if name == 'shader_map.tsv' else '# synthetic\n')
        self.source = game.load(str(src))
        self.cache = self.root / 'ondevice/lib'
        local = full_scan.make_profile(self.source, self.scan / 'pkg', self.cache.parent / 'scan-profile')
        self.local = game.load(str(local)); self.directory = self.cache / ('v-' + VERSION)
        self.library = self.directory / 'dmsh_vk.lib'; write_library(self.library, self.local)

    def publish(self): return full_scan.publish(self.source, self.local, self.directory, VERSION, ABI)

    def test_existing_library_is_preserved_and_no_translator_is_called(self):
        before = self.library.read_bytes()
        validator = mock.Mock(return_value=None)
        self.assertEqual(full_scan.publish(self.source, self.local, self.directory, VERSION, ABI, validator), 2)
        self.assertEqual(validator.call_count, 2)
        self.assertEqual(before, self.library.read_bytes())
        self.assertNotEqual(dmsh_chain.inputs(self.source), dmsh_chain.inputs(self.local))

    def test_input_table_grammar_matches_the_shared_chain(self):
        self.assertEqual(full_scan.INPUT_TABLES, tuple(dmsh_chain.INPUT_TABLES))

    def test_missing_stamp_is_reconstructed_from_verified_inputs_and_header(self):
        (self.directory / 'inputs.tsv').unlink()
        before = self.library.read_bytes(); self.publish()
        self.assertEqual(dmsh_chain.read_stamp(self.directory)['inputs'], dmsh_chain.inputs(self.local))
        self.assertEqual(self.library.read_bytes(), before)

    def test_duplicate_stamp_fields_do_not_publish_evidence(self):
        path = self.directory / 'inputs.tsv'; path.write_text(path.read_text() + 'inputs\tffffffffffff\n')
        with self.assertRaisesRegex(ValueError, 'duplicate'): self.publish()

    def test_publication_checks_every_key_and_rejects_partial_library(self):
        write_library(self.library, self.local, count=1)
        with self.assertRaisesRegex(ValueError, 'coverage'): self.publish()
        self.assertFalse((self.directory / full_scan.RECEIPT).exists())

    def test_wrong_policy_title_chain_stamp_and_payload_fail(self):
        original = self.library.read_bytes()
        for offset in (8, 24, 40, 56, 116, len(original) - 4):
            data = bytearray(original); data[offset] ^= 1; self.library.write_bytes(data)
            # The final instruction remains structurally SPIR-V but must fail an actual validator.
            if offset == len(original)-4:
                with self.assertRaisesRegex(ValueError, 'invalid instruction'):
                    full_scan.publish(self.source, self.local, self.directory, VERSION, ABI, lambda _: 'invalid instruction')
            else:
                with self.assertRaises(ValueError): self.publish()
        self.library.write_bytes(original)
        (self.directory / 'inputs.tsv').write_text(f'game\t{TITLE}\ninputs\tffffffffffff\n')
        with self.assertRaisesRegex(ValueError, 'inputs.tsv'): self.publish()

    def test_changed_translation_rows_require_new_shaders(self):
        (self.source.dir / 'game.tsv').write_text((self.source.dir / 'game.tsv').read_text() + 'nvn_cbuf\t3\n')
        with self.assertRaisesRegex(ValueError, 'configuration'):
            full_scan.publish(game.load(str(self.source.dir)), self.local, self.directory, VERSION, ABI)

    def test_android_wrapper_uses_complete_local_profile_without_a_shipped_map(self):
        # GOD EATER 3 opts into both policies, but has no shipped sample map.
        # Exercise the service wrapper around split -> translation -> real pack
        # publication, rather than invoking the full-scan helpers in isolation.
        profile = self.source.dir / 'game.tsv'
        profile.write_text(profile.read_text() + 'shader_coverage\tpartial\n')
        (self.source.dir / 'shader_map.tsv').unlink()
        self.source = game.load(str(self.source.dir))
        shutil.rmtree(self.cache.parent / 'scan-profile')
        out = self.root / 'pack'
        steps = []
        def translate(argv):
            local = game.load()
            self.assertNotEqual(local.dir, self.source.dir)
            self.assertEqual(full_scan.keys(local), {'0000000000000001', '0000000000000002'})
            self.assertEqual(local.get('shader_scan', ''), '')
            self.assertEqual(os.environ['DMSH_VK_REQUIRE_ALL'], '1')
            write_library(self.library, local)
            return 0
        def invoke(tool, argv):
            steps.append(tool.name)
            self.assertEqual(game.load().dir, self.source.dir)
            if tool.name == 'shader_split.py':
                self.assertTrue(all((self.scan / n).is_file() for n in full_scan.TABLES))
            elif tool.name == 'shader_reuse.py':
                with mock.patch.object(shader_reuse, '_main', side_effect=translate):
                    self.assertEqual(shader_reuse.main(argv), 0)
            elif tool.name == 'pack_android.py':
                args = argparse.Namespace(shader_cache=self.cache, shader_pkg=self.scan / 'pkg', in_process=True, J=1)
                with mock.patch.object(pack_android, 'vk_chain', return_value=VERSION), mock.patch.object(pack_android.subprocess, 'run', side_effect=AssertionError('unexpected translation')):
                    pack_android.pack_shaders(args, self.source, self.root, out, self.root)
            else:
                self.fail('unexpected tool')
        with mock.patch.dict(os.environ, {'DM_GAME': str(self.source.dir), 'PN_SHADER_SPLIT': str(self.scan)}), mock.patch.object(partial_profile, 'invoke', side_effect=invoke):
            partial_profile.main(['dm/gfx/tools/shader_split.py', 'synthetic-romfs', 'synthetic-main', str(self.scan / 'pkg'), *[str(self.scan / n) for n in full_scan.TABLES]])
            partial_profile.main(['dm/peanuts/reuse/shader_reuse.py', '--target', 'vulkan', str(self.scan / 'pkg'), str(self.cache)])
            partial_profile.main(['scripts/pack_android.py', '--in-process', '--out', str(out)])
            self.assertEqual(os.environ['DM_GAME'], str(self.source.dir))
        self.assertEqual(steps, ['shader_split.py', 'shader_reuse.py', 'pack_android.py'])
        self.assertFalse((self.scan.parent / 'shader-profile').exists())
        local = game.load(str(self.cache.parent / 'scan-profile' / TITLE))
        result = out / 'shaders' / ('v-' + VERSION)
        self.assertTrue((result / full_scan.RECEIPT).is_file())
        full_scan.validate(self.source, local, result / 'dmsh_vk.lib', VERSION, ABI)

    def test_actual_pack_step_publishes_dynamic_inputs_without_rebuilding(self):
        out = self.root / 'pack'
        args = argparse.Namespace(shader_cache=self.cache, shader_pkg=self.scan / 'pkg', in_process=True, J=1)
        with mock.patch.object(pack_android, 'vk_chain', return_value=VERSION), mock.patch.object(pack_android.subprocess, 'run', side_effect=AssertionError('unexpected translation')):
            result = pack_android.pack_shaders(args, self.source, self.root, out, self.root)
        self.assertEqual(result.read_bytes(), self.library.read_bytes())
        self.assertTrue((result.parent / full_scan.RECEIPT).is_file())
        self.assertEqual(dmsh_chain.read_stamp(result.parent)['inputs'], dmsh_chain.inputs(self.local))

    def test_repack_uses_published_inputs_after_original_work_was_removed(self):
        self.test_actual_pack_step_publishes_dynamic_inputs_without_rebuilding()
        out = self.root / 'pack'; shutil.rmtree(self.cache.parent / 'scan-profile')
        args = argparse.Namespace(shader_cache=out / 'shaders', shader_pkg=self.root / 'no-package', in_process=True, J=1)
        with mock.patch.object(pack_android, 'vk_chain', return_value=VERSION), mock.patch.object(pack_android.subprocess, 'run', side_effect=AssertionError('unexpected translation')):
            result = pack_android.pack_shaders(args, self.source, self.root, out, self.root)
        self.assertEqual(result.read_bytes(), self.library.read_bytes())

    @unittest.skipUnless(shutil.which('spirv-val'), 'SPIRV-Tools required')
    def test_recovery_validates_existing_modules_without_translating(self):
        before = self.library.read_bytes()
        with mock.patch.dict(__import__('os').environ, SPIRV_VAL=shutil.which('spirv-val')):
            self.assertEqual(full_scan.recover(self.source, self.local, self.directory, VERSION, ABI), 2)
        self.assertEqual(self.library.read_bytes(), before)
        self.assertTrue((self.directory / full_scan.RECEIPT).is_file())

    @unittest.skipUnless(shutil.which('spirv-val'), 'SPIRV-Tools required')
    def test_recovery_rejects_invalid_instructions_before_publication(self):
        data = bytearray(self.library.read_bytes()); data[-4:] = bytes(4); self.library.write_bytes(data)
        with mock.patch.dict(__import__('os').environ, SPIRV_VAL=shutil.which('spirv-val')):
            with self.assertRaises(ValueError): full_scan.recover(self.source, self.local, self.directory, VERSION, ABI)
        self.assertFalse((self.directory / full_scan.RECEIPT).exists())

    def test_validation_failure_never_creates_a_receipt(self):
        with self.assertRaisesRegex(ValueError, 'validator rejected'):
            full_scan.publish(self.source, self.local, self.directory, VERSION, ABI, lambda _: 'validator rejected')
        self.assertFalse((self.directory / full_scan.RECEIPT).exists())


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class Play(Fixture):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(); cls.classes = Path(cls.build.name) / 'classes'
        src = REPO / 'android/app/src/main/java/dev/nxnative/android'
        sys.path.insert(0, str(REPO / 'dm/tools/tests')); import test_nup
        stub = test_nup.Launcher.STUB.replace('public static final String NX_PROFILES', 'public static String NX_PROFILES')
        stub = stub.replace('6607c8d19abc', VERSION).replace('01b52a48538b', ABI)
        root = Path(cls.build.name); (root / 'BuildConfig.java').write_text(stub)
        (root / 'FullScanPlay.java').write_text('''package dev.nxnative.android;
import java.io.File;
public class FullScanPlay {
 public static void main(String[] a) throws Exception { // PEANUTS: cache regression propagates checked I/O failures
  String[] fields = new String[59]; java.util.Arrays.fill(fields, "");
  fields[0] = "010044700DEB0000"; fields[1] = "Fixture"; fields[2] = "1"; fields[3] = a[2]; fields[58] = a[1];
  BuildConfig.NX_PROFILES = String.join("\\t", fields);
  if (a.length > 3 && a[3].equals("cache")) { FullScanCacheJvmTest.run(new File(a[0]), fields[0]); return; } // PEANUTS: actual UI/worker cache
  String result = Pack.libraryProblem(new File(a[0]), fields[0]);
  if (a.length > 3 && a[3].equals("fallback")) {
   System.out.println(Pack.playableLibrary(new File(a[0]), fields[0]) == null && Pack.legacyLibrary(new File(a[0]), fields[0]) == null ? "BLOCK" : "PLAY"); return;
  }
  System.out.println(result == null ? "PLAY" : "BLOCK: " + result);
 }
}''')
        classes = ('Nup', 'Nsp', 'Zstd', 'Pack', 'DumpLayout', 'BuildCheck', 'RomfsCheck', 'Profile', 'ShaderLibs', 'PickedPath', 'CopyPlan')
        # PEANUTS: compile the production cache regression with the real Play reader.
        result = subprocess.run(['javac','-Xlint:all,-try','-Werror','-d',str(cls.classes),*[str(src/(c+'.java')) for c in classes],str(root/'BuildConfig.java'),str(root/'FullScanPlay.java'),str(REPO/'android/app/src/jvmtest/java/dev/nxnative/android/FullScanCacheJvmTest.java')],capture_output=True,text=True)
        if result.returncode: raise AssertionError(result.stderr)

    @classmethod
    def tearDownClass(cls): cls.build.cleanup()

    def play(self, config=None, inputs=None):
        pack = self.root / 'pack'; dst = pack / 'shaders' / self.directory.name
        if dst.exists(): shutil.rmtree(dst)
        shutil.copytree(self.directory, dst)
        result = subprocess.run(['java','-cp',str(self.classes),'dev.nxnative.android.FullScanPlay',str(pack),
                                 full_scan.config(self.source) if config is None else config, dmsh_chain.inputs(self.source) if inputs is None else inputs],capture_output=True,text=True,check=True)
        return result.stdout.strip()

    def test_async_validation_and_safe_cache_for_complete_library(self):
        # PEANUTS: the same shader count reported by the device, using synthetic modules.
        count = 33147
        (self.scan / 'shader_map.tsv').write_text('package\tindex\tstage\tdm_ctl_sha16\tsource\n' + ''.join(
            f'full.bin\t{i}\tcompute\t{i+1:016x}\t/synthetic.forge\n' for i in range(count)))
        local = full_scan.make_profile(self.source, self.scan / 'pkg', self.cache.parent / 'scan-profile')
        self.local = game.load(str(local)); write_library(self.library, self.local, count)
        self.publish()
        pack = self.root / 'pack'; dst = pack / 'shaders' / self.directory.name
        shutil.copytree(self.directory, dst)
        result = subprocess.run(['java', '-cp', str(self.classes), 'dev.nxnative.android.FullScanPlay', str(pack),
                                 full_scan.config(self.source), dmsh_chain.inputs(self.source), 'cache'], capture_output=True, text=True, check=True)
        self.assertIn('one shared validation; mutation checks passed', result.stdout)
        print(result.stdout.strip())

    def test_full_scan_accepts_its_real_local_signature(self):
        self.publish(); self.assertEqual(self.play(), 'PLAY')

    def test_full_scan_cannot_fall_back_to_a_matching_survey_stamp(self):
        self.assertTrue(self.play().startswith('BLOCK:'))
        self.assertTrue(self.play(inputs=dmsh_chain.inputs(self.local)).startswith('BLOCK:'))

    def test_fixed_profiles_still_require_the_apk_signature(self):
        self.publish(); self.assertTrue(self.play(config='').startswith('BLOCK:'))
        self.assertEqual(self.play(config='',inputs=dmsh_chain.inputs(self.local)), 'PLAY')

    def test_receipt_snapshot_library_and_header_corruption_block_play(self):
        self.publish()
        for path in (self.directory/full_scan.RECEIPT, self.directory/full_scan.SNAPSHOT/'shader_map.tsv', self.library, self.directory/'inputs.tsv'):
            original=path.read_bytes(); changed=bytearray(original); changed[-1]^=1; path.write_bytes(changed)
            self.assertTrue(self.play().startswith('BLOCK:'), path.name); path.write_bytes(original)
        self.assertTrue(self.play(config='0'*64).startswith('BLOCK:'))

    def test_33147_existing_shaders_are_validated_and_authorized_without_translation(self):
        count = 33147
        header = 'package\tindex\tstage\tdm_ctl_sha16\tsource\n'
        (self.local.dir / 'shader_map.tsv').write_text(header + ''.join(f'full.bin\t{i}\tcompute\t{i+1:016x}\t/synthetic.forge\n' for i in range(count)))
        write_library(self.library, self.local, count=count)
        original = full_scan.sha256(self.library)
        self.assertEqual(self.publish(), count)
        self.assertEqual(self.play(), 'PLAY')
        self.assertEqual(full_scan.sha256(self.library), original)

    @unittest.skipUnless(shutil.which('spirv-val'), 'SPIRV-Tools required')
    def test_replaced_library_needs_matching_evidence_before_play(self):
        self.publish()
        data = bytearray(self.library.read_bytes()); blob = delta.HEAD.unpack_from(data)[12]
        struct.pack_into('<I', data, blob + 8, 123)  # A valid replacement module with a different producer id.
        self.library.write_bytes(data)
        self.assertTrue(self.play().startswith('BLOCK:'))
        with mock.patch.dict(__import__('os').environ, SPIRV_VAL=shutil.which('spirv-val')):
            full_scan.recover(self.source, self.local, self.directory, VERSION, ABI)
        self.assertEqual(self.play(), 'PLAY')
        self.assertEqual(self.library.read_bytes(), data)

    def test_old_library_fallback_cannot_bypass_full_scan_validation(self):
        pack = self.root / 'pack'; older = pack / 'shaders/v-111111111111'; older.mkdir(parents=True)
        data = bytearray(self.library.read_bytes()); data[24:40] = b'111111111111'.ljust(16,b'\0')
        (older/'dmsh_vk.lib').write_bytes(data)
        r = subprocess.run(['java','-cp',str(self.classes),'dev.nxnative.android.FullScanPlay',str(pack),full_scan.config(self.source),dmsh_chain.inputs(self.source),'fallback'],capture_output=True,text=True,check=True)
        self.assertEqual(r.stdout.strip(), 'BLOCK')

    def test_different_local_profile_cannot_authorize_library(self):
        self.publish()
        path=self.directory/full_scan.SNAPSHOT/'shader_pairs.tsv'; path.write_text('changed\n')
        self.assertTrue(self.play().startswith('BLOCK:'))


if __name__ == '__main__': unittest.main()
