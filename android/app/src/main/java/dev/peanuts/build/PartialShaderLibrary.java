package dev.peanuts.build;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;

/** Validates a full-scan library against its own inputs and the APK's required sample. No Android or Python runtime needed. */
public final class PartialShaderLibrary {
    private PartialShaderLibrary() {}
    public static final String PROFILE = "profile";
    public static final String[] TABLES = {"shader_facts.tsv", "shader_map.tsv", "shader_map.tsv.conflicts.tsv", "shader_pairs.tsv", "pso_pairs.tsv", "bf_want.tsv", "geo_mesh.tsv", "dual_want.tsv"};
    private static final List<String> DYNAMIC = Arrays.asList("shader_facts.tsv", "shader_map.tsv", "shader_pairs.tsv", "pso_pairs.tsv");
    private static final List<String> STAGES = Arrays.asList("vertex", "hull", "domain", "geometry", "pixel", "compute", "task", "mesh");

    /** Missing optional files return null; read errors must propagate. */
    public interface Inputs { InputStream open(String name) throws IOException; }
    public interface Sources {
        Inputs baseline(String titleId) throws IOException;
        List<File> legacyProfiles(File pack, String titleId) throws IOException;
    }
    private static volatile Sources sources;
    private static final Map<String, Boolean> verified = new LinkedHashMap<>();
    public static void install(Sources source) { sources = source; synchronized (verified) { verified.clear(); } }

    public static Inputs folder(File directory) {
        return name -> {
            File file = new File(directory, name);
            return file.isFile() ? new FileInputStream(file) : null;
        };
    }

    private static MessageDigest sha() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
    private static void text(MessageDigest h, String s) { h.update(s.getBytes(StandardCharsets.UTF_8)); }
    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder();
        for (byte b : bytes) out.append(Character.forDigit((b >>> 4) & 15, 16)).append(Character.forDigit(b & 15, 16));
        return out.toString();
    }
    private static BufferedReader reader(Inputs input, String name) throws IOException {
        InputStream stream = input.open(name);
        if (stream == null) throw new IOException("missing " + name);
        return new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8));
    }
    private static String rows(Inputs input) throws IOException {
        StringBuilder out = new StringBuilder();
        try (BufferedReader in = reader(input, "game.tsv")) {
            for (String line; (line = in.readLine()) != null;) {
                if (line.trim().isEmpty() || line.trim().startsWith("#")) continue;
                String[] c = line.split("\t", -1);
                for (int i = 0; i < c.length; i++) c[i] = c[i].trim();
                if (c[0].startsWith("shader_") || c[0].startsWith("nvn_")) out.append(String.join("\t", c)).append('\n');
            }
        }
        return out.toString();
    }

    /** Exactly dmsh_chain.inputs: file names, missing sentinels, raw file bytes, and ordered shader_/nvn_ rows. */
    public static String digest(Inputs input) throws IOException {
        MessageDigest h = sha(); byte[] buffer = new byte[32768];
        for (String table : TABLES) {
            text(h, "game/" + table + "\0");
            try (InputStream in = input.open(table)) {
                if (in == null) text(h, "missing");
                else for (int n; (n = in.read(buffer)) != -1;) h.update(buffer, 0, n);
            }
            h.update((byte) 0);
        }
        text(h, rows(input));
        return hex(h.digest()).substring(0, 12);
    }

    private static Map<String, Integer> keys(Inputs input) throws IOException {
        Map<String, Integer> keys = new HashMap<>();
        try (BufferedReader in = reader(input, "shader_map.tsv")) {
            for (String line; (line = in.readLine()) != null;) {
                if (line.isEmpty() || line.startsWith("#") || line.startsWith("package\t")) continue;
                String[] c = line.split("\t", -1);
                int stage = c.length >= 5 ? STAGES.indexOf(c[2]) : -1;
                if (stage < 0 || !c[0].endsWith(".bin") || !c[3].matches("[0-9a-f]{16}") || keys.put(c[3], stage) != null)
                    throw new IOException("invalid or duplicate shader map row");
            }
        }
        if (keys.isEmpty()) throw new IOException("empty shader map");
        return keys;
    }
    private static String fileDigest(Inputs input, String name) throws IOException {
        MessageDigest h = sha();
        try (InputStream in = input.open(name)) {
            if (in == null) return "missing";
            byte[] buffer = new byte[32768];
            for (int n; (n = in.read(buffer)) != -1;) h.update(buffer, 0, n);
        }
        return hex(h.digest());
    }
    private static void require(boolean ok, String reason) throws IOException { if (!ok) throw new IOException(reason); }
    private static String field(byte[] h, int at, int size) {
        int end = at; while (end < at + size && h[end] != 0) end++;
        return new String(h, at, end - at, StandardCharsets.US_ASCII);
    }
    private static long u32(ByteBuffer b, int at) { return Integer.toUnsignedLong(b.getInt(at)); }
    private static void range(long offset, long count, int stride, long size, String name) throws IOException {
        require(offset >= 128 && (offset & 7) == 0 && offset <= size && count <= (size - offset) / stride, name + " table out of file");
    }

    /** Checks every required/discovered key and the reader's structural ranges without loading the library blob into the Java heap. */
    private static void library(File lib, String id, String inputs, String chain, String vk, String abi, Map<String, Integer> keys) throws IOException {
        try (RandomAccessFile in = new RandomAccessFile(lib, "r")) {
            byte[] h = new byte[128]; in.readFully(h);
            ByteBuffer b = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN); long size = in.length();
            require(b.getInt(0) == 0x4b56534d && b.getInt(4) == 1, "invalid shader library format");
            require(id.equals(field(h, 40, 16)) && inputs.equals(field(h, 56, 16)), "shader library game or inputs differ");
            require(chain.equals(field(h, 8, 16)) && vk.equals(field(h, 24, 16)), "shader library chain differs");
            require(abi != null && abi.matches("[0-9a-f]{12}") && abi.equals(field(h, 116, 12)), "shader library ABI differs");
            long count = u32(b, 72), entries = u32(b, 76), binds = u32(b, 80), bindOff = u32(b, 84), mods = u32(b, 88), modOff = u32(b, 92);
            long blob = b.getLong(96), blobSize = b.getLong(104);
            range(entries, count, 64, size, "entry"); range(bindOff, binds, 24, size, "binding"); range(modOff, mods, 16, size, "module");
            require(blob >= 128 && blob <= size && blobSize >= 0 && blobSize <= size - blob, "shader library blob out of file");
            require(count == keys.size(), "shader library does not contain every discovered shader");
            byte[] record = new byte[64]; long previous = 0;
            in.seek(entries);
            for (long i = 0; i < count; i++) {
                in.readFully(record); ByteBuffer e = ByteBuffer.wrap(record).order(ByteOrder.LITTLE_ENDIAN);
                long key = e.getLong(0); String keyText = String.format(java.util.Locale.ROOT, "%016x", key);
                int stage = Byte.toUnsignedInt(record[16]), nmods = Byte.toUnsignedInt(record[17]);
                require((i == 0 || Long.compareUnsigned(previous, key) < 0) && Integer.valueOf(stage).equals(keys.get(keyText)), "shader library key or stage differs: " + keyText);
                require(nmods > 0 && u32(e, 20) + nmods <= mods && u32(e, 24) + Short.toUnsignedInt(e.getShort(28)) <= binds, "shader entry ranges invalid");
                long c1 = u32(e, 44) | (u32(e, 56) << 32), length = u32(e, 48);
                require(c1 >= 0 && c1 <= blobSize && length <= blobSize - c1, "shader constants out of blob");
                previous = key;
            }
            in.seek(modOff);
            for (long i = 0; i < mods; i++) {
                in.readFully(record, 0, 16); ByteBuffer m = ByteBuffer.wrap(record).order(ByteOrder.LITTLE_ENDIAN);
                long offset = u32(m, 0) | ((long) Short.toUnsignedInt(m.getShort(14)) << 32), length = u32(m, 4), stored = u32(m, 8);
                int codec = Byte.toUnsignedInt(record[13]);
                require(offset <= blobSize && stored <= blobSize - offset && (codec == 0 || codec == 1)
                        && length >= 20 && (length & 3) == 0 && (codec != 0 || length == stored), "shader module ranges invalid");
            }
        }
    }

    public static String validate(File lib, File profile, Inputs baseline, String id, String expected, String chain, String vk, String abi) {
        try {
            require(expected != null && expected.matches("[0-9a-f]{12}") && expected.equals(digest(baseline)), "APK sample inputs unavailable or stale");
            Inputs full = folder(profile);
            require(rows(baseline).equals(rows(full)), "shader options differ from APK sample");
            for (String table : TABLES) if (!DYNAMIC.contains(table))
                require(fileDigest(baseline, table).equals(fileDigest(full, table)), "static shader table differs: " + table);
            Map<String, Integer> want = keys(baseline), have = keys(full);
            require(have.entrySet().containsAll(want.entrySet()), "full shader profile lacks required sample keys or stages");
            String actual = digest(full);
            File stamp = new File(lib.getParentFile(), "inputs.tsv");
            if (stamp.isFile()) {
                Map<String, String> values = new HashMap<>();
                try (BufferedReader in = reader(folder(lib.getParentFile()), "inputs.tsv")) {
                    for (String line; (line = in.readLine()) != null;) {
                        if (line.startsWith("#") || line.isEmpty()) continue;
                        String[] c = line.split("\t", -1);
                        require(c.length == 2 && values.put(c[0], c[1]) == null, "invalid shader inputs stamp");
                    }
                }
                require(id.equals(values.get("game")) && actual.equals(values.get("inputs")), "shader stamp differs from full profile");
            }
            library(lib, id, actual, chain, vk, abi, have);
            return null;
        } catch (IOException | IllegalArgumentException e) { return "Full-scan shader validation: " + e.getMessage(); }
    }

    private static synchronized void retain(File from, File libraryDirectory) {
        File dst = new File(libraryDirectory, PROFILE), tmp = new File(libraryDirectory, "profile.recovering");
        if (dst.exists()) return;
        try {
            if (tmp.exists()) {
                File[] files = tmp.listFiles();
                if (files != null) for (File f : files) Files.delete(f.toPath());
                Files.delete(tmp.toPath());
            }
            require(tmp.mkdir(), "cannot retain full shader profile");
            for (String name : TABLES) if (new File(from, name).isFile())
                Files.copy(new File(from, name).toPath(), new File(tmp, name).toPath());
            Files.copy(new File(from, "game.tsv").toPath(), new File(tmp, "game.tsv").toPath());
            require(tmp.renameTo(dst), "cannot commit full shader profile");
        } catch (IOException e) {
            // A read-only pack can still use its validated retained job metadata.
            // No library bytes or input stamps are changed, even on interruption.
        }
    }

    private static synchronized String checked(File lib, File profile, Inputs baseline, String id, String expected, String chain, String vk, String abi) throws IOException {
        StringBuilder stamp = new StringBuilder(id + ":" + expected + ":" + chain + ":" + vk + ":" + abi);
        List<File> files = new java.util.ArrayList<>();
        files.add(lib); files.add(new File(lib.getParentFile(), "inputs.tsv")); files.add(new File(profile, "game.tsv"));
        for (String table : TABLES) files.add(new File(profile, table));
        for (File file : files) {
            stamp.append('|').append(file.getCanonicalPath()).append(':').append(file.length()).append(':');
            stamp.append(file.isFile() ? Files.getLastModifiedTime(file.toPath()).toString() : "missing");
        }
        String key = stamp.toString();
        synchronized (verified) { if (verified.containsKey(key)) return null; }
        String why = validate(lib, profile, baseline, id, expected, chain, vk, abi);
        if (why == null) synchronized (verified) {
            if (verified.size() >= 16) verified.remove(verified.keySet().iterator().next());
            verified.put(key, Boolean.TRUE);
        }
        return why;
    }

    /** Metadata fallback is only for older completed builds; no library or stamp is rewritten. */
    public static String problem(File pack, File lib, String id, String expected, String chain, String vk, String abi) {
        Sources source = sources;
        if (source == null) return "Full-scan shader validation: APK profile source is unavailable";
        try {
            Inputs baseline = source.baseline(id);
            File embedded = new File(lib.getParentFile(), PROFILE);
            if (embedded.isDirectory()) return checked(lib, embedded, baseline, id, expected, chain, vk, abi);
            String why = "Full-scan shader validation: full profile metadata is missing";
            for (File profile : source.legacyProfiles(pack, id)) {
                if (!profile.isDirectory()) continue;
                String error = checked(lib, profile, baseline, id, expected, chain, vk, abi);
                if (error == null) { retain(profile, lib.getParentFile()); return null; }
                why = error;
            }
            return why;
        } catch (IOException e) { return "Full-scan shader validation: " + e.getMessage(); }
    }
}
