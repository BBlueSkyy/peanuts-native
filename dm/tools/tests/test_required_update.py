"""Mandatory update checks use production Java readers and synthetic folder/NUP files."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import struct

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
class RequiredUpdate(unittest.TestCase):
    def compile_fixture(self, root):
        def bid(seed): return bytes((seed * 31 + i) & 255 for i in range(16)).hex()
        row = ['0100000000AB0000', 'Fixture', '0', 'unknown', f'65536 @1.0.1 main={bid(2)} sdk={bid(3)}'] + [''] * 55 + ['v65536']
        kao = ['0100956016464000', 'Kao fixture', '0', 'unknown',
               f'196608 @1.3 main={bid(4)} sdk={bid(3)};327680 @1.5 main={bid(5)} sdk={bid(3)}'] + [''] * 55 + ['v196608 v327680']
        table = '\\t'.join(row) + '\\n' + '\\t'.join(kao)
        (root / 'BuildConfig.java').write_text('package dev.nxnative.android; public final class BuildConfig {'
            f'public static final String NX_PROFILES="{table}", NX_DMSH_VK_CHAIN="c0ffee000001", NX_DMSH_VK_ABI="abc123abc123", NX_DMSH_VK_ABI_COMPAT="";}}')
        names = ('BuildCheck', 'DumpLayout', 'RomfsCheck', 'GameList', 'Frontend', 'Nup', 'Nsp', 'Zstd', 'Pack', 'Profile', 'ShaderLibs')
        sources = [SRC / f'{name}.java' for name in names] + [TESTS / f'{name}.java' for name in ('GameListJvmTest', 'RequiredUpdateJvmTest')]
        stat = root / 'android/os/StatFs.java'; stat.parent.mkdir(parents=True)
        stat.write_text('package android.os; public final class StatFs {'
                        'private final java.io.File path; public StatFs(String path) { this.path = new java.io.File(path); }'
                        'public long getAvailableBytes() { return path.getUsableSpace(); }}')
        sources += [REPO / 'android/app/src/ondevice/java/dev/nxnative/android/DumpCheck.java', stat]
        build = subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(root), *map(str, sources), str(root / 'BuildConfig.java')], capture_output=True, text=True)
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)

    def test_folders_nups_consent_and_play(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.compile_fixture(root)
            run = subprocess.run(['java', '-cp', str(root), 'dev.nxnative.android.RequiredUpdateJvmTest', str(REPO), str(root / 'cases'), sys.executable], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('cases passed', run.stdout)

    def test_build_page_accepts_each_update_in_the_actual_policy(self):
        source = (REPO / 'android/app/src/main/java/dev/peanuts/ui/GameSheet.java').read_text()
        start = source.index('    static String requiredUpdateProblem(')
        end = source.index('\n    private static String versionText', start)
        method = source[start:end]
        probe = """package dev.peanuts.ui;
import dev.nxnative.android.DumpLayout;
public final class UiRequiredUpdateProbe {
    static final class LibraryScanner {
        static final class Title { String requiredBaseUpdate = "v196608 v327680"; }
        static final class Source { long version; Source(long v) { version = v; } }
        static long baseVersion(Title title) { return 0; }
    }
    static void check(boolean ok, String reason) { if (!ok) throw new AssertionError(reason); }
""" + method + """
    public static void main(String[] args) {
        LibraryScanner.Title title = new LibraryScanner.Title();
        check(requiredUpdateProblem(title, new LibraryScanner.Source(196608)) == null, "Build must accept Kao 1.3 instead of requiring a combined update");
        check(requiredUpdateProblem(title, new LibraryScanner.Source(327680)) == null, "Build must accept Kao 1.5");
        check(requiredUpdateProblem(title, null) != null, "Base only remains refused");
        String wrong = requiredUpdateProblem(title, new LibraryScanner.Source(65536));
        check(wrong != null && wrong.contains("v196608 or v327680"), "Explain alternatives as separate updates");
        title.requiredBaseUpdate = "v1114112";
        check(requiredUpdateProblem(title, new LibraryScanner.Source(1114112)) == null, "Single update still accepted");
        check(requiredUpdateProblem(title, new LibraryScanner.Source(196608)) != null, "Single update still exact");
        for (String bad : new String[] {"v0", "v196608 garbage", "v196608 v196608", "v999999999999999999999", " "}) {
            title.requiredBaseUpdate = bad;
            check(requiredUpdateProblem(title, new LibraryScanner.Source(196608)) != null, "Malformed policy must fail closed: " + bad);
        }
        title.requiredBaseUpdate = "";
        check(requiredUpdateProblem(title, null) == null, "No policy remains unrestricted");
        System.out.println("Build page update alternatives passed");
    }
}
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); self.compile_fixture(root)
            java = root / 'UiRequiredUpdateProbe.java'; java.write_text(probe)
            build = subprocess.run(['javac', '-Xlint:all', '-Werror', '-cp', str(root), '-d', str(root), str(java)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run(['java', '-cp', str(root), 'dev.peanuts.ui.UiRequiredUpdateProbe'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)



class DesktopRequiredUpdate(unittest.TestCase):
    def test_registered_updates_reach_rewrite_output_validation(self):
        for title, version in (('0100956016464000', 196608), ('0100956016464000', 327680), ('010077B00E046000', 65536)):
            with self.subTest(title=title, version=version), tempfile.TemporaryDirectory() as directory:
                dump = Path(directory)
                lines = (REPO / 'dm/games' / title / 'game.tsv').read_text().splitlines()
                build = next(line.split('\t')[3:] for line in lines if line.startswith(f'build\tv{version}\t'))
                ids = dict(field.split('=', 1) for field in build)
                npdm = bytearray(0x100); npdm[:4] = b'META'; npdm[0x80:0x84] = b'ACI0'
                struct.pack_into('<II', npdm, 0x70, 0x80, 0x40)
                struct.pack_into('<Q', npdm, 0x90, int(title, 16))
                for part in ('base', f'updates/{version}'):
                    exe = dump / part / 'exefs'; exe.mkdir(parents=True)
                    (exe / 'main.npdm').write_bytes(npdm)
                    for module, bid in ids.items():
                        head = bytearray(0x100); head[:4] = b'NSO0'; head[0x40:0x50] = bytes.fromhex(bid)
                        (exe / module).write_bytes(head)
                    romfs = dump / part / 'romfs'; romfs.mkdir(); (romfs / 'dummy').touch()
                # A controlled stop after version/module validation, before any rewriting or output creation.
                run = subprocess.run([sys.executable, str(REPO / 'scripts/pack_android.py'), str(dump),
                    '--no-shaders', '--code-only', '--out', str(REPO / '.required-update-validation-stop')], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn('is inside the repository: packs never go there', run.stdout + run.stderr)

    def test_invalid_packages_stop_before_rewriting_even_without_shaders(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for case in ('base-only', 'update-only', 'wrong-version', 'wrong-code', 'direct-missing-base', 'direct-missing-update'):
                dump = root / case
                for version in (() if case == 'update-only' or case.startswith('direct') else ('base',)) + (() if case == 'base-only' else ('updates/' + ('1179648' if case == 'wrong-version' else '1114112'),)):
                    exe = dump / version / 'exefs'; exe.mkdir(parents=True)
                    npdm = bytearray(0x100); npdm[:4] = b'META'; npdm[0x80:0x84] = b'ACI0'
                    struct.pack_into('<II', npdm, 0x70, 0x80, 0x40)
                    struct.pack_into('<Q', npdm, 0x90, int('0100D4A00B284000', 16))
                    (exe / 'main.npdm').write_bytes(npdm)
                    for module in ('main', 'sdk', 'subsdk0', 'rtld'):
                        (exe / module).write_bytes(b'NSO0' + bytes(0xfc))
                    romfs = dump / version / 'romfs'; romfs.mkdir()
                    (romfs / 'dummy').write_bytes(b'synthetic')
                if case.startswith('direct'):
                    base, update = root / (case + '-base.nsp'), root / (case + '-update.nsp')
                    if case != 'direct-missing-base': base.write_bytes(b'synthetic base source')
                    if case != 'direct-missing-update': update.write_bytes(b'synthetic update source')
                    (dump / 'nsp-direct.tsv').write_text(f'format\t1\ntitle_id\t0100D4A00B284000\nversion\t1114112\nbase\t{base}\nupdate\t{update}\n')
                run = subprocess.run([sys.executable, str(REPO / 'scripts/pack_android.py'), str(dump), '--no-shaders', '--code-only'], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 0, case)
                self.assertIn('required update' if case == 'wrong-code' else 'requires the base game', run.stdout + run.stderr, case + run.stdout + run.stderr)


if __name__ == '__main__': unittest.main()
