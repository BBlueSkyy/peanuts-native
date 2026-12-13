package dev.peanuts.build;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** PEANUTS: sample keys remain required when Prepare discovers additional shaders. */
public final class PartialShadersJvmTest {
    private static void write(Path path, String text) throws Exception {
        Files.write(path, text.getBytes(StandardCharsets.UTF_8));
    }
    private static void check(boolean value) {
        if (!value) throw new AssertionError();
    }
    private static String row(String key, String stage) {
        return "ps_test.bin\t0\t" + stage + "\t" + key + "\t/sample\n";
    }
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("partial-shaders-");
        File profile = root.toFile();
        String a = "aaaaaaaaaaaaaaaa", b = "bbbbbbbbbbbbbbbb";
        Path map = root.resolve("full.tsv");
        try {
            write(root.resolve("game.tsv"), "shader_coverage\tpartial\n");
            write(root.resolve("shader_map.tsv"), "package\tindex\tstage\tdm_ctl_sha16\tsource\n" + row(a, "pixel"));
            write(map, row(a, "pixel") + row(b, "pixel"));
            check(PartialShaders.extendsProfile(profile, map.toFile()));
            write(map, row(b, "pixel"));
            check(!PartialShaders.extendsProfile(profile, map.toFile()));
            write(map, row(a, "vertex"));
            check(!PartialShaders.extendsProfile(profile, map.toFile()));
            write(map, "# empty\n");
            check(!PartialShaders.extendsProfile(profile, map.toFile()));
            write(map, row(a, "pixel") + row(b, "pixel"));
            write(root.resolve("game.tsv"), "name\tComplete profile\n");
            check(!PartialShaders.extendsProfile(profile, map.toFile()));
        } finally {
            for (File file : profile.listFiles()) Files.delete(file.toPath());
            Files.delete(root);
        }
        System.out.println("PartialShaders: superset, missing, stage, empty and complete-profile checks passed");
    }
}
