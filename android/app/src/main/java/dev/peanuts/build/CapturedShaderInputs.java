package dev.peanuts.build;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Explicit shader capture inputs; never a shader replacement or a format decoder. */
public final class CapturedShaderInputs {
    private static final String ENV_FILE = "captured-shaders.env";
    private CapturedShaderInputs() {}

    public static final class Snapshot {
        public final boolean changed;
        public final int files, otherBuildSources;
        private final File marker;
        private final String digest;
        private Snapshot(File marker, String digest, int files, int other) throws IOException {
            this.marker = marker; this.digest = digest; this.files = files; otherBuildSources = other;
            changed = files > 0 && !digest.equals(text(marker));
        }
        /** Only after a successful split, translation and pack. Failed jobs remain pending. */
        public void prepared(File pack) throws IOException {
            if (files > 0) { write(new File(pack, "captured-shaders.sha256"), digest); write(marker, digest); }
        }
        public boolean inPack(File pack) throws IOException {
            return files == 0 || digest.equals(text(new File(pack, "captured-shaders.sha256")));
        }
    }

    /**
     * The checked module identities select an owned input folder. An external
     * folder is pinned on its first import: base/update share game settings,
     * but a base export must never silently become the update's shader input.
     */
    public static Snapshot sync(File work, String identity, String environment) throws IOException {
        if (identity == null || identity.isEmpty()) throw new IOException("Captured shaders need the checked executable identity.");
        File root = new File(work, "captured-shaders"), active = new File(root, hash(identity.getBytes(StandardCharsets.UTF_8)));
        String raw = null, glsl = null;
        for (String line : (environment == null ? "" : environment).split("\n")) {
            line = line.trim(); int eq = line.indexOf('=');
            if (eq <= 0 || line.startsWith("#")) continue;
            String key = line.substring(0, eq).trim(), value = line.substring(eq + 1).trim();
            if (key.equals("DM_NVN_SHDUMP") || key.equals("DM_NVN_SHDUMP_DIR")) raw = value;
            if (key.equals("DM_GLSLC_CAPTURE")) glsl = value;
        }
        int other = stage(root, active, identity, raw, "nvn_shdump", false)
                + stage(root, active, identity, glsl, "glslc_capture", true);
        Map<String, String> env = new LinkedHashMap<>();
        List<File> inputs = new ArrayList<>();
        for (String kind : new String[]{"nvn_shdump", "glslc_capture"}) {
            File dir = new File(active, kind);
            List<File> files = inputs(dir, kind.equals("glslc_capture"));
            if (files.isEmpty()) continue;
            env.put(kind.equals("nvn_shdump") ? "DM_NVN_SHDUMP_DIR" : "DM_GLSLC_CAPTURE", dir.getCanonicalPath());
            inputs.addAll(files);
        }
        MessageDigest digest = sha();
        for (File f : inputs) {
            digest.update((f.getParentFile().getName() + "/" + f.getName() + "\n").getBytes(StandardCharsets.UTF_8));
            digest.update(fileHash(f));
        }
        StringBuilder lines = new StringBuilder();
        for (Map.Entry<String, String> e : env.entrySet()) lines.append(e.getKey()).append('=').append(e.getValue()).append('\n');
        write(new File(new File(work, "ondevice"), ENV_FILE), lines.toString());
        return new Snapshot(new File(active, "prepared.sha256"), hex(digest.digest()), inputs.size(), other);
    }

    private static int stage(File root, File active, String identity, String path, String kind, boolean glsl) throws IOException {
        if (path == null || path.isEmpty()) return 0;
        if (path.indexOf('\r') >= 0 || path.indexOf('\0') >= 0) throw new IOException("Invalid captured shader input path.");
        File source = new File(path).getCanonicalFile();
        List<File> inputs = inputs(source, glsl);
        if (inputs.isEmpty()) return 0;
        File pin = new File(new File(root, "sources"), hash((kind + "\n" + source).getBytes(StandardCharsets.UTF_8)) + ".build");
        String owner = text(pin);
        if (!owner.isEmpty() && !owner.equals(identity)) return 1;
        File destination = new File(active, kind);
        for (File input : inputs) {
            File output = new File(destination, input.getName());
            if (output.isFile() && Arrays.equals(fileHash(input), fileHash(output))) continue;
            mkdir(destination);
            File tmp = new File(destination, input.getName() + ".tmp");
            Files.copy(input.toPath(), tmp.toPath(), StandardCopyOption.REPLACE_EXISTING);
            move(tmp, output);
        }
        write(pin, identity);
        return 0;
    }

    private static List<File> inputs(File dir, boolean glsl) throws IOException {
        File[] entries = dir.listFiles();
        List<File> out = new ArrayList<>();
        if (entries == null) {
            if (dir.isDirectory()) throw new IOException("Cannot read the captured shader input folder.");
            return out;
        }
        Arrays.sort(entries, (a, b) -> a.getName().compareTo(b.getName()));
        for (File f : entries) {
            if (!f.isFile()) continue;
            String n = f.getName();
            if (glsl) {
                if (n.matches("[0-9a-f]{16}\\.glslc") && f.length() >= 0x48 && f.length() <= (64L << 20)) out.add(f);
            } else if (n.matches("[0-9a-f]{16}\\.code") && f.length() > 0 && f.length() < (1L << 24)) {
                File ctl = new File(dir, n.substring(0, 16) + ".ctl");
                if (ctl.isFile() && ctl.length() >= 0x48 && ctl.length() <= 0x880) { out.add(ctl); out.add(f); }
            }
        }
        return out;
    }

    /** Only these two input paths cross into the packer; no gameplay settings. */
    public static Map<String, String> environment(File ondevice) throws IOException {
        Map<String, String> out = new LinkedHashMap<>();
        for (String line : text(new File(ondevice, ENV_FILE)).split("\n")) {
            int eq = line.indexOf('='); if (eq <= 0) continue;
            String key = line.substring(0, eq), value = line.substring(eq + 1);
            if ((key.equals("DM_NVN_SHDUMP_DIR") || key.equals("DM_GLSLC_CAPTURE")) && !value.isEmpty()) out.put(key, value);
        }
        return out;
    }
    private static void mkdir(File dir) throws IOException {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot make the captured shader input folder.");
    }
    private static String text(File file) throws IOException { return file.isFile() ? new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8) : ""; }
    private static void write(File file, String text) throws IOException {
        if (file.isFile() && text.equals(text(file))) return;
        mkdir(file.getParentFile());
        File tmp = new File(file.getParentFile(), file.getName() + ".tmp");
        Files.write(tmp.toPath(), text.getBytes(StandardCharsets.UTF_8)); move(tmp, file);
    }
    private static void move(File from, File to) throws IOException {
        try { Files.move(from.toPath(), to.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING); }
        catch (AtomicMoveNotSupportedException e) { Files.move(from.toPath(), to.toPath(), StandardCopyOption.REPLACE_EXISTING); }
    }
    private static MessageDigest sha() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
    private static byte[] fileHash(File file) throws IOException {
        MessageDigest digest = sha(); byte[] buffer = new byte[16384];
        try (InputStream input = Files.newInputStream(file.toPath())) { for (int n; (n = input.read(buffer)) != -1;) digest.update(buffer, 0, n); }
        return digest.digest();
    }
    private static String hash(byte[] bytes) { return hex(sha().digest(bytes)); }
    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) out.append(Character.forDigit((b >>> 4) & 15, 16)).append(Character.forDigit(b & 15, 16));
        return out.toString();
    }
}
