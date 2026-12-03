// PEANUTS: exercise the real Pack/Profile/ShaderLibs boundary with synthetic libraries.
package dev.nxnative.android;

import dev.peanuts.build.PartialShaderLibrary;
import java.io.File;
import java.util.List;

public final class PartialShaderLibraryJvmTest {
    public static void main(String[] args) throws Exception {
        if (args[0].equals("digest")) {
            for (int i = 1; i < args.length; i++) System.out.println(PartialShaderLibrary.digest(PartialShaderLibrary.folder(new File(args[i]))));
            return;
        }
        if (args[0].equals("schema")) {
            Profile profile = Profile.of(args[1]);
            if (profile == null) throw new AssertionError("profile missing");
            System.out.println((profile.shaderPartial ? "partial" : "fixed") + "|" + profile.fullScanConfig);
            return;
        }
        File baseline = new File(args[1]), full = new File(args[2]), lib = new File(args[3]);
        String id = args[4], expected = args[5], chain = args[6], vk = args[7], abi = args[8];
        if (args[0].equals("validate")) {
            String why = PartialShaderLibrary.validate(lib, full, PartialShaderLibrary.folder(baseline), id, expected, chain, vk, abi);
            System.out.println(why == null ? "OK" : why);
            return;
        }
        PartialShaderLibrary.install(new PartialShaderLibrary.Sources() {
            @Override public PartialShaderLibrary.Inputs baseline(String title) { return PartialShaderLibrary.folder(baseline); }
            @Override public List<File> legacyProfiles(File pack, String title) { return List.of(full); }
        });
        if (!args[0].equals("missing-hook")) ShaderLibs.fullScanCheck = (pack, file, title, inputs) ->
                PartialShaderLibrary.problem(pack, file, title, inputs, chain, vk, abi);
        File pack = lib.getParentFile().getParentFile().getParentFile();
        if (args[0].equals("fallback")) {
            if (Pack.playableLibrary(pack, id) != null || Pack.legacyLibrary(pack, id) != null
                    || Pack.restamp(pack, id) != null || Pack.deltaShaders(pack, id) != -1)
                throw new AssertionError("sample metadata authorized an unvalidated library fallback");
            System.out.println("CLOSED");
            return;
        }
        String why = Pack.libraryProblem(pack, id);
        // PackCheck.shaders delegates to this same method.
        System.out.println(why == null ? "OK" : why);
        if (why == null && args[0].equals("tamper-cache")) {
            java.nio.file.Path table = new File(lib.getParentFile(), "profile/shader_pairs.tsv").toPath();
            java.nio.file.attribute.FileTime time = java.nio.file.Files.getLastModifiedTime(table);
            byte[] bytes = java.nio.file.Files.readAllBytes(table);
            // Same size and preserved mtime must not reuse an earlier acceptance.
            bytes[0] = 'x';
            java.nio.file.Files.write(table, bytes);
            java.nio.file.Files.setLastModifiedTime(table, time);
            if (Pack.libraryProblem(pack, id) == null) throw new AssertionError("stale cached acceptance");
        }
        if (why == null && args[0].equals("retained")) {
            PartialShaderLibrary.install(new PartialShaderLibrary.Sources() {
                @Override public PartialShaderLibrary.Inputs baseline(String title) { return PartialShaderLibrary.folder(baseline); }
                @Override public List<File> legacyProfiles(File path, String title) { return List.of(); }
            });
            if (Pack.libraryProblem(pack, id) != null) throw new AssertionError("retained metadata was not self-contained");
        }
    }
}
