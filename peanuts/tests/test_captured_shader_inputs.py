"""Configured GPU captures must reach a rebuild without crossing executable builds."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src/main/java/dev/peanuts/build/CapturedShaderInputs.java'

NATIVE = r'''
package dev.peanuts.build;
import java.nio.file.*;
import java.io.*;
import java.util.*;

public final class CapturedShaderInputsTest {
    static int checks;
    static void check(boolean b, String message) { checks++; if (!b) throw new AssertionError(message); }
    static void put(Path root, String name, byte[] bytes) throws Exception { Files.createDirectories(root); Files.write(root.resolve(name), bytes); }
    static byte[] ctl() { return new byte[0x850]; }
    static byte[] glslc() { byte[] b = new byte[0x48]; b[0]=(byte)0x91; b[1]=0x68; b[2]=(byte)0x86; b[3]=0x19; b[0x44]=0x48; return b; }
    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]), raw = root.resolve("selected raw"), glsl = root.resolve("selected glsl"), work = root.resolve("work");
        String key = "7046c45e4c3bf628", build = "base-main-and-sdk", update = "update-main-and-sdk";
        File pack = root.resolve("pack").toFile();
        put(raw, key + ".ctl", ctl()); put(raw, key + ".code", new byte[] {7,4,6});
        String env = "DM_VK_PSO_ASYNC=2\nDM_NVN_SHDUMP=" + raw + "\nDM_GLSLC_CAPTURE=" + glsl + "\n";
        CapturedShaderInputs.Snapshot s = CapturedShaderInputs.sync(work.toFile(), build, env);
        check(s.changed, "new paired GPU captures must invalidate the old ready library");
        check(s.files == 2, "both control and code must be staged");
        Map<String,String> paths = CapturedShaderInputs.environment(work.resolve("ondevice").toFile());
        check(paths.size() == 1 && paths.containsKey("DM_NVN_SHDUMP_DIR"), "pass only shader input paths to the packer");
        Path staged = Paths.get(paths.get("DM_NVN_SHDUMP_DIR"));
        check(!staged.equals(raw), "stage a private copy, never make Prepare depend on a transient export");
        check(Arrays.equals(Files.readAllBytes(staged.resolve(key + ".code")), new byte[]{7,4,6}), "GPU code bytes must survive staging");
        check(CapturedShaderInputs.sync(work.toFile(), build, env).changed, "failed/cancelled Prepare must leave captures pending");
        check(!s.inPack(pack), "an older ready library has no capture stamp");
        s.prepared(pack);
        check(s.inPack(pack), "successful Prepare stamps its actual pack");
        check(!s.inPack(root.resolve("other pack").toFile()), "preparing one destination cannot validate another old pack");
        check(!CapturedShaderInputs.sync(work.toFile(), build, env).changed, "unchanged successful inputs must not rebuild again");
        check(!CapturedShaderInputs.sync(work.toFile(), build, "").changed, "removing diagnostics keeps the imported shader data");
        check(CapturedShaderInputs.environment(work.resolve("ondevice").toFile()).containsKey("DM_NVN_SHDUMP_DIR"), "retained data still reaches a later Prepare");

        // Equal length and timestamp are not an input identity.
        java.nio.file.attribute.FileTime time = Files.getLastModifiedTime(raw.resolve(key + ".code"));
        put(raw, key + ".code", new byte[]{1,2,3}); Files.setLastModifiedTime(raw.resolve(key + ".code"), time);
        s = CapturedShaderInputs.sync(work.toFile(), build, env);
        check(s.changed, "a same-size capture edit must rebuild");
        check(Arrays.equals(Files.readAllBytes(staged.resolve(key + ".code")), new byte[]{1,2,3}), "edited bytes must reach the owned copy");
        s.prepared(pack);

        // A title's base/update share settings; a source first imported for
        // one checked module identity must not be reused for the other.
        s = CapturedShaderInputs.sync(work.toFile(), update, env);
        check(!s.changed && s.files == 0 && s.otherBuildSources == 1, "base captures must not enter the update library");
        check(CapturedShaderInputs.environment(work.resolve("ondevice").toFile()).isEmpty(), "clear the previous job's capture input paths");
        check(!CapturedShaderInputs.sync(work.toFile(), build, "").changed, "returning to base preserves its completed captures");

        // New outputs are recognized after an old library was already ready.
        put(glsl, "0123456789abcdef.glslc", glslc());
        s = CapturedShaderInputs.sync(work.toFile(), build, env);
        check(s.changed && s.files == 3, "new GLSLC outputs must join the next split");
        paths = CapturedShaderInputs.environment(work.resolve("ondevice").toFile());
        check(paths.containsKey("DM_GLSLC_CAPTURE") && paths.size() == 2, "both capture readers must receive their inputs");
        s.prepared(pack);

        // No binary-format acceptance is claimed by this I/O helper: the
        // production splitter verifies stage, bounds and control/code hash.
        Path empty = root.resolve("other work"), partial = root.resolve("partial");
        put(partial, "bad.code", new byte[]{1}); put(partial, "0123456789abcdef.code", new byte[]{2});
        put(partial, "notes.txt", new byte[]{3});
        s = CapturedShaderInputs.sync(empty.toFile(), build, "DM_NVN_SHDUMP=" + partial);
        check(!s.changed && s.files == 0, "ignore unpaired dumps and unrelated files");
        check(CapturedShaderInputs.environment(empty.resolve("ondevice").toFile()).isEmpty(), "unconfigured games retain normal Prepare behavior");
        check(Files.exists(raw.resolve(key + ".ctl")) && Files.exists(raw.resolve(key + ".code")), "never remove player exports");
        check(Files.readAllBytes(raw.resolve(key + ".code"))[0] == 1, "never rewrite the source capture");
        System.out.println("captured shader inputs: " + checks + " checks passed");
    }
}
'''


@unittest.skipUnless(shutil.which('java') and shutil.which('javac'), 'JDK required')
class CapturedShaderInputs(unittest.TestCase):
    def test_capture_staging_and_rebuild_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'CapturedShaderInputsTest.java'
            source.write_text(NATIVE)
            build = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(root), str(SRC), str(source)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run(['java', '-cp', str(root), 'dev.peanuts.build.CapturedShaderInputsTest', str(root / 'data')], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            print(run.stdout, end='')


if __name__ == '__main__':
    unittest.main()
