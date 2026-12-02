package dev.peanuts.build;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;

/** Sample-derived profiles require a full scan and translation of the discovered superset. */
public final class PartialShaders {
    private PartialShaders() {}

    public static boolean partial(File profile) throws IOException {
        for (String line : Files.readAllLines(new File(profile, "game.tsv").toPath(), StandardCharsets.UTF_8)) {
            String[] c = line.split("\t");
            if (c.length == 2 && c[0].equals("shader_coverage") && c[1].trim().equals("partial")) return true;
        }
        return false;
    }

    private static Map<String, String> keys(File map) throws IOException {
        Map<String, String> out = new HashMap<>();
        for (String line : Files.readAllLines(map.toPath(), StandardCharsets.UTF_8)) {
            if (line.isEmpty() || line.startsWith("#") || line.equals("package\tindex\tstage\tdm_ctl_sha16\tsource")) continue;
            String[] c = line.split("\t", -1);
            if (c.length < 5 || !c[0].endsWith(".bin") || !c[3].matches("[0-9a-f]{16}") || out.put(c[3], c[2]) != null)
                throw new IOException("invalid or duplicate shader map row");
        }
        return out;
    }

    public static boolean extendsProfile(File profile, File map) throws IOException {
        if (!partial(profile)) return false;
        Map<String, String> want = keys(new File(profile, "shader_map.tsv")), have = keys(map);
        return !have.isEmpty() && have.entrySet().containsAll(want.entrySet());
    }
}
