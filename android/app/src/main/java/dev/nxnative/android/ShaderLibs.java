package dev.nxnative.android;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;   // PEANUTS: full-scan evidence
import java.util.HashMap;   // PEANUTS: full-scan evidence
import java.util.Map;   // PEANUTS: full-scan evidence
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.TreeSet;

/**
 * The shader libraries of a pack folder (shaders/v-&lt;V&gt;/dmsh_vk.lib) and their delta update (peanuts-docs/development/android/SHADERS.md#delta-updates), as the launcher decides them:
 * <ul>
 * <li>{@link #playable}: a library of another version the host plays while this version's library is being made: its header names the game and carries this APK's
 * DMSH_VK_ABI, or else one of the older ABIs the host also plays (DMSH_VK_ABI_COMPAT, vka_abi_compat.h), the rule of the replay's own choice (vka_shader.c lib_load,
 * vka_shlib_check); the newest such one, as the replay takes it.</li>
 * <li>{@link #toTranslate}: how many shaders the update translates from the older libraries the pack has, from the profile's delta manifest "from" rows (Profile.delta),
 * and {@link #minutes} the time that takes on the phone.</li>
 * <li>{@link #restamp}: an older library that is this version's byte for byte but for the header's version and abi (the manifest's "stamp" rows, Profile.stamp) becomes
 * this version's library by rewriting those fields: no update job at all (peanuts-docs/development/android/SHADERS.md#restamp).</li>
 * <li>{@link #selection}: the shaders Prepare builds for a profile with a selected set (shader_seen.tsv), not every shader of its map.</li>
 * </ul>
 * No Android classes: the JVM test (android/app/src/jvmtest ShaderLibsJvmTest, dm/tools/tests/test_android_shader_delta.py) runs it on the Mac.
 */
final class ShaderLibs {
    private ShaderLibs() {}

    // PEANUTS begin: full-scan profile validation supplied at application startup, also injectable on the JVM.
    interface FullScanCheck { String problem(File pack, File lib, String titleId, String expectedInputs); }
    static volatile FullScanCheck fullScanCheck;
    static String fullScanProblem(File pack, File lib, String titleId, String expectedInputs) {
        FullScanCheck check = fullScanCheck;
        if (check == null) return "Full-scan shader validation: APK profile source is unavailable";
        return FullScanLibrary.partialProblem(pack, lib, titleId, expectedInputs, check);
    }
    // PEANUTS end

    static final int MAGIC = 0x4B56534D;   // dmsh_abi_vk.h DMSH_VK_LIB_MAGIC, DMSH_VK_LIB_VERSION
    static final int VERSION = 1;

    /** What the launcher reads of a library's header (dmsh_vk_header: chain at 8, vk_chain at 24, game at 40, inputs at 56, abi at 116, 12 characters) */
    static final class Header {
        String chain, vkChain, game, inputs, abi;
    }

    private static String text(byte[] h, int off, int n) {
        int e = off;
        while (e < off + n && h[e] != 0) e++;
        return new String(h, off, e - off, StandardCharsets.US_ASCII);
    }

    /** The header of a library file; null when it is not one this app reads (short, another magic or format) */
    static Header header(File lib) {
        byte[] h = new byte[128];
        try (RandomAccessFile f = new RandomAccessFile(lib, "r")) {
            f.readFully(h);
        } catch (IOException e) {
            return null;
        }
        int magic = (h[0] & 0xff) | (h[1] & 0xff) << 8 | (h[2] & 0xff) << 16 | (h[3] & 0xff) << 24, version = (h[4] & 0xff) | (h[5] & 0xff) << 8 | (h[6] & 0xff) << 16 | (h[7] & 0xff) << 24;
        if (magic != MAGIC || version != VERSION) return null;
        Header r = new Header();
        r.chain = text(h, 8, 16);
        r.vkChain = text(h, 24, 16);
        r.game = text(h, 40, 16);
        r.inputs = text(h, 56, 16);
        String a = text(h, 116, 12);
        r.abi = a.matches("[0-9a-f]{12}") ? a : "";   // zero in a library made before the field: played by its own version only
        return r;
    }

    /** The v-&lt;V&gt; folders of a pack folder that hold a library */
    private static File[] libraries(File packDir) {
        File[] l = new File(packDir, "shaders").listFiles(f -> f.getName().startsWith("v-") && new File(f, "dmsh_vk.lib").isFile());
        return l == null ? new File[0] : l;
    }

    /**
     * The library of another version than current the host plays (the newest one whose header names titleId and carries abi; when there is none, the newest that carries
     * one of compat, the older ABIs this APK's host also plays), null when none. current: this APK's DMSH_VK_CHAIN (its own library is the launcher's usual check, not this
     * one); abi: its DMSH_VK_ABI; compat: its DMSH_VK_ABI_COMPAT (vka_abi_compat.h: space-separated, "" or null = none), the order of vka_shader.c lib_load
     */
    static File playable(File packDir, String titleId, String current, String abi, String compat) {
        if (abi == null || !abi.matches("[0-9a-f]{12}")) return null;
        Set<String> older = new HashSet<>();
        if (compat != null) for (String c : compat.trim().split("\\s+")) if (c.matches("[0-9a-f]{12}") && !c.equals(abi)) older.add(c);
        File best = null, bestOlder = null;
        for (File d : libraries(packDir)) {
            if (d.getName().equals("v-" + current)) continue;
            File lib = new File(d, "dmsh_vk.lib");
            Header h = header(lib);
            if (h == null || !titleId.equals(h.game)) continue;
            if (abi.equals(h.abi)) { if (best == null || lib.lastModified() > best.lastModified()) best = lib; }
            else if (older.contains(h.abi) && (bestOlder == null || lib.lastModified() > bestOlder.lastModified())) bestOlder = lib;
        }
        return best != null ? best : bestOlder;
    }

    /** As above with no older ABIs */
    static File playable(File packDir, String titleId, String current, String abi) { return playable(packDir, titleId, current, abi, null); }

    /**
     * A library of another version made before the header's abi field (no ABI: whether the host reads it the same is not known), the newest; null when none. The host plays
     * it as a last resort, after any library of its ABI (vka_shader.c lib_load), with a warning instead of drawing nothing; the launcher does not block Play on it and
     * suggests one more shader update, after which updates are deltas of the same ABI
     */
    static File legacy(File packDir, String titleId, String current) {
        File best = null;
        for (File d : libraries(packDir)) {
            if (d.getName().equals("v-" + current)) continue;
            File lib = new File(d, "dmsh_vk.lib");
            Header h = header(lib);
            if (h == null || !titleId.equals(h.game) || !h.abi.isEmpty()) continue;
            if (best == null || lib.lastModified() > best.lastModified()) best = lib;
        }
        return best;
    }

    /** The warning for a game played on such a library */
    static final String LEGACY_WARNING = "This game's shaders were made before versioned shader updates, so this app version cannot update them in part. "
            + "You can keep playing on them, but updating the shaders once more with Prepare shaders is suggested: after that, shader fixes arrive as small incremental updates.";

    /** The versions of the libraries of titleId's game a pack folder has, other than current (what a delta update can start from) */
    static List<String> older(File packDir, String titleId, String current) {
        List<String> out = new java.util.ArrayList<>();
        for (File d : libraries(packDir)) {
            String v = d.getName().substring(2);
            Header h = header(new File(d, "dmsh_vk.lib"));
            if (!v.equals(current) && h != null && titleId.equals(h.game)) out.add(v);
        }
        return out;
    }

    /**
     * How many shaders a delta update translates when the pack has the older versions given: the fewest of the profile's "from" rows (delta: "version=count,…", from the
     * manifest's from rows) for those versions; -1 when the manifest has none of them (the update then translates as many as a full build, or more as the tool finds)
     */
    static int toTranslate(String delta, List<String> versions) {
        int best = -1;
        if (delta == null) return -1;
        for (String row : delta.split(",")) {
            int eq = row.indexOf('=');
            if (eq <= 0 || !versions.contains(row.substring(0, eq).trim())) continue;
            try {
                int n = Integer.parseInt(row.substring(eq + 1).trim());
                if (n >= 0 && (best < 0 || n < best)) best = n;
            } catch (NumberFormatException e) {
                // a malformed row is not a measurement
            }
        }
        return best;
    }

    /**
     * The phone's time for a shaders step that translates n shaders, as "a-b" minutes: the split of the dump (4-8 min, android/ONDEVICE.md "Time and power"), each shader
     * translated (45-80 ms: the step's 20-35 min for DKB's 22,852 less the split), and the library written and checked (about 1 min)
     */
    static int[] minutes(int n) {
        int lo = 4 + 1 + (int) Math.round(n * 0.045 / 60), hi = 8 + 1 + (int) Math.ceil(n * 0.080 / 60);
        return new int[] {lo, Math.max(hi, lo + 1)};
    }

    // ---- Restamp: the manifest's "stamp" rows (vk_android_delta.py STAMP_FIELDS, restamped_header) ----

    static final int STAMP_VERSION_AT = 24, STAMP_VERSION_LEN = 16, STAMP_ABI_AT = 116, STAMP_ABI_LEN = 12;
    private static final Object RESTAMP = new Object();   // one restamp at a time (two cards may name the same pack)

    /**
     * Writes this version's library (shaders/v-&lt;current&gt;/) from an older one of the pack that a "stamp" row names, when the pack has none of its own: the older file's
     * SHA-256 must be the row's first hash; it is copied with its header's version set to current and its abi to abi, into shaders/.restamp-&lt;current&gt;/ with the
     * older folder's inputs.tsv, and moved in by rename only when the copy's SHA-256 is the row's second hash (the Mac's library of this version, byte for byte). The
     * older library stays. stamps: "version:old SHA-256:new SHA-256", ';' between them. → the older version taken over, null when none was (nothing changed then)
     */
    static String restamp(File packDir, String titleId, String current, String abi, String stamps) {
        if (stamps == null || stamps.isEmpty() || current == null || !current.matches("[0-9a-f]{12}") || abi == null || !abi.matches("[0-9a-f]{12}")) return null;
        File sh = new File(packDir, "shaders"), want = new File(sh, "v-" + current), tmp = new File(sh, ".restamp-" + current);
        synchronized (RESTAMP) {
            if (new File(want, "dmsh_vk.lib").isFile()) return null;
            for (String row : stamps.split(";")) {
                String[] c = row.trim().split(":");
                if (c.length != 3 || !c[0].matches("[0-9a-f]{12}") || c[0].equals(current) || !c[1].matches("[0-9a-f]{64}") || !c[2].matches("[0-9a-f]{64}")) continue;
                File from = new File(sh, "v-" + c[0]), lib = new File(from, "dmsh_vk.lib");
                Header h = header(lib);
                if (h == null || !titleId.equals(h.game)) continue;
                try {
                    if (!c[1].equals(sha256(lib))) continue;   // not the library the Mac compared (damaged, or made by other tools)
                    if (sh.getUsableSpace() < lib.length() + (64L << 20)) return null;
                    deleteTree(tmp);
                    if (!tmp.mkdirs()) continue;
                    if (!c[2].equals(copyStamped(lib, new File(tmp, "dmsh_vk.lib"), current, abi))) { deleteTree(tmp); continue; }
                    File in = new File(from, "inputs.tsv");
                    if (in.isFile()) Files.copy(in.toPath(), new File(tmp, "inputs.tsv").toPath());
                    if (want.isDirectory()) want.delete();   // an empty folder of this version (a stopped job's): only an empty one goes
                    if (!tmp.renameTo(want)) { deleteTree(tmp); continue; }
                    return c[0];
                } catch (IOException | NoSuchAlgorithmException e) {
                    deleteTree(tmp);
                }
            }
        }
        return null;
    }

    private static String hex(byte[] d) {
        StringBuilder b = new StringBuilder();
        for (byte x : d) b.append(String.format(Locale.ROOT, "%02x", x & 0xff));
        return b.toString();
    }

    static String sha256(File f) throws IOException, NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[1 << 20];
        try (InputStream in = new FileInputStream(f)) {
            for (int n; (n = in.read(buf)) > 0; ) md.update(buf, 0, n);
        }
        return hex(md.digest());
    }

    /** Copies a library with its version and abi fields set (as vk_android_delta.py restamped_header), synced; → the copy's SHA-256 */
    private static String copyStamped(File src, File dst, String version, String abi) throws IOException, NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[1 << 20];
        try (InputStream in = new FileInputStream(src); FileOutputStream out = new FileOutputStream(dst)) {
            byte[] h = new byte[128];
            for (int got = 0, n; got < h.length; got += n) if ((n = in.read(h, got, h.length - got)) < 0) throw new IOException("short library");
            java.util.Arrays.fill(h, STAMP_VERSION_AT, STAMP_VERSION_AT + STAMP_VERSION_LEN, (byte) 0);
            byte[] v = version.getBytes(StandardCharsets.US_ASCII);
            System.arraycopy(v, 0, h, STAMP_VERSION_AT, Math.min(v.length, STAMP_VERSION_LEN));
            java.util.Arrays.fill(h, STAMP_ABI_AT, STAMP_ABI_AT + STAMP_ABI_LEN, (byte) 0);
            byte[] a = abi.getBytes(StandardCharsets.US_ASCII);
            System.arraycopy(a, 0, h, STAMP_ABI_AT, Math.min(a.length, STAMP_ABI_LEN));
            out.write(h); md.update(h);
            for (int n; (n = in.read(buf)) > 0; ) { out.write(buf, 0, n); md.update(buf, 0, n); }
            out.getFD().sync();
        }
        return hex(md.digest());
    }

    private static void deleteTree(File f) {
        File[] l = f.listFiles();
        if (l != null) for (File x : l) deleteTree(x);
        f.delete();
    }

    /**
     * A game card's state while a background shader update runs (MainActivity's card, from the update's job): "Ready · updating shaders 1,234 / 22,852 · about 12 min
     * left", "Ready · shader update paused 1,234 / 22,852", or without the count while the job has none yet. eta: Job.etaText ("" while unknown)
     */
    static String updatingText(Locale l, long done, long total, String eta, boolean paused) {
        String count = total > 0 ? String.format(l, " %,d / %,d", Math.min(done, total), total) : "";
        return (paused ? "Ready · shader update paused" : "Ready · updating shaders") + count + (!paused && eta != null && !eta.isEmpty() ? " · " + eta : "");
    }

    static String minutesText(int n) {
        int[] m = minutes(n);
        return String.format(Locale.ROOT, "about %d-%d minutes", m[0], m[1]);
    }

    /**
     * A whole Prepare (the code rewritten, then every shader of the game's map, n: Profile.shaderTotal) as "a-b" minutes: the rewrite's 2-5 minutes on the phone
     * (Donkey Kong Bananza 74 s, ONDEVICE.md "Phone test status") and the shaders step as {@link #minutes}. DKB (22,852 shaders) 24-45, Mario Kart World (11,604) 16-30
     */
    static String jobMinutesText(int n) {
        int[] m = minutes(n);
        return String.format(Locale.ROOT, "about %d-%d minutes", m[0] + 2, m[1] + 5);
    }

    /** The profile's selected shader set: its file in dm/games/&lt;title ID&gt;/ (rows "key&lt;TAB&gt;stage"; peanuts-docs/development/android/SHADERS.md "Selected shaders") */
    static final String SELECTED = "shader_seen.tsv";

    /**
     * The shader keys the shaders step passes to vk_android_build.py for a profile with a selected set ({@link #SELECTED}): its keys that the profile's shader_map.tsv
     * has (column 4), sorted, each once; the tool adds the pixel shaders paired with them (dmsh_build.py build_keys). null when the profile has no selected set: the
     * step then builds every shader of the map. The same keys the Mac's selected build takes (peanuts-docs/development/development.md, Building selected Mac shaders), so the phone's
     * library is the Mac's.
     */
    static List<String> selection(File profile) throws IOException {
        File seen = new File(profile, SELECTED);
        if (!seen.isFile()) return null;
        Set<String> map = new HashSet<>();
        for (String l : Files.readAllLines(new File(profile, "shader_map.tsv").toPath(), StandardCharsets.UTF_8)) {
            if (l.isEmpty() || l.startsWith("#") || l.startsWith("package\t")) continue;
            String[] c = l.split("\t", 5);
            if (c.length > 3) map.add(c[3]);
        }
        TreeSet<String> keys = new TreeSet<>();
        for (String l : Files.readAllLines(seen.toPath(), StandardCharsets.UTF_8)) {
            if (l.length() < 16 || !l.substring(0, 16).matches("[0-9a-f]{16}")) continue;
            String k = l.substring(0, 16);
            if (map.contains(k)) keys.add(k);
        }
        return new ArrayList<>(keys);
    }

    /** The profile's keys that a dump of one of its registered builds may lack: column 1 of dm/games/&lt;title ID&gt;/shader_optional.tsv (scripts/pack_android.py optional_keys) */
    static final String OPTIONAL = "shader_optional.tsv";

    /** The keys of a shader_map.tsv (column 4 of its package rows, as pack_android.py map_keys reads them) */
    static Set<String> mapKeys(File map) throws IOException {
        Set<String> keys = new HashSet<>();
        for (String l : Files.readAllLines(map.toPath(), StandardCharsets.UTF_8)) {
            String[] c = l.split("\t", 6);
            if (c.length > 4 && c[0].endsWith(".bin")) keys.add(c[3]);
        }
        return keys;
    }

    /**
     * The keys of the profile's shader_map.tsv that a split's map (splitMap) lacks, sorted, when the split is the profile's but for keys its {@link #OPTIONAL} names
     * (a registered build of the game without a few of its shaders: Mario Kart World's 1.8.0 as an update, peanuts-docs/reference/packing.md "A game with several registered
     * builds"); null when the split has a key the profile's map does not, lacks one that is not optional, or lacks none. The shaders step then builds the map's other keys.
     */
    static List<String> absentOptional(File profile, File splitMap) throws IOException { return absentOptional(profile, splitMap, -1); }   // PEANUTS: the form without a version

    // PEANUTS begin: a profile whose shader tables are the union of several versions of the game (game.tsv shader_versions), prepared from a dump of one of them.
    // shader_split.py prefixes the source of a shader that first appears in a later version with that version (/v1507328/Common/..., main@v1507328; the first
    // version's rows carry none), so a dump of one listed version may lack exactly the rows tagged with the other listed versions: they count as optional
    // (absentOptional below), with no failure and no Try anyway. Mario Kart 8 Deluxe's tables are 4.0.0's and 4.0.1's: 135 of 29,785 rows are 4.0.1's own, and
    // a dump of 4.0.0 was refused for them (2026-11-15). The tags do not say which untagged rows a later version dropped: such a dump is refused as before,
    // unless shader_optional.tsv names them. scripts/pack_android.py may_lack is the same rule on the PC
    /** game.tsv's shader_versions ("v0", "v327680"): the versions the profile's shader tables are the union of; empty when it names none or cannot be read */
    static List<String> shaderVersions(File profile) {
        List<String> out = new ArrayList<>();
        try {
            for (String l : Files.readAllLines(new File(profile, "game.tsv").toPath(), StandardCharsets.UTF_8)) {
                String[] c = l.split("\t", 2);
                if (c.length == 2 && c[0].trim().equals("shader_versions")) for (String v : c[1].trim().split("\\s+")) if (v.matches("v[0-9]+")) out.add(v);
            }
        } catch (IOException e) {
            out.clear();
        }
        return out;
    }

    /** The listed versions other than the dump's, when the dump's version is listed; else none (a single-version profile, a version the tables were not made from) */
    static List<String> otherVersions(File profile, long version) {
        List<String> listed = shaderVersions(profile);
        if (!listed.contains("v" + version)) return new ArrayList<>();
        listed.removeIf(v -> v.equals("v" + version));
        return listed;
    }

    /** The keys of the profile's map whose source is tagged with a listed version other than the dump's: shaders only those versions have */
    static Set<String> otherVersionKeys(File profile, long version) throws IOException {
        Set<String> keys = new HashSet<>();
        List<String> others = otherVersions(profile, version);
        if (others.isEmpty()) return keys;
        for (String l : Files.readAllLines(new File(profile, "shader_map.tsv").toPath(), StandardCharsets.UTF_8)) {
            String[] c = l.split("\t", 6);
            if (c.length <= 4 || !c[0].endsWith(".bin")) continue;
            for (String v : others) {
                int at = c[4].indexOf("@" + v), end = at + v.length() + 1;
                if (c[4].startsWith("/" + v + "/") || at >= 0 && (end >= c[4].length() || !Character.isDigit(c[4].charAt(end)))) { keys.add(c[3]); break; }
            }
        }
        return keys;
    }

    /** The one line for the log when a dump lacks only what other listed versions have (PackService), as scripts/pack_android.py prints it */
    static String otherVersionsLine(int theirs, int total, List<String> others, long version) {
        return String.format(java.util.Locale.US, "%,d of %,d shaders in this app's table belong to other versions of the game (%s): not needed for v%d", theirs, total,
                String.join(", ", others), version);
    }
    // PEANUTS end

    /** PEANUTS: version, the dump's (-1: not given): the keys only another listed version has (otherVersionKeys) may be lacking too, with or without the file */
    static List<String> absentOptional(File profile, File splitMap, long version) throws IOException {
        File opt = new File(profile, OPTIONAL);
        Set<String> optional = otherVersionKeys(profile, version);   // PEANUTS (was: no shader_optional.tsv, nothing optional)
        if (!opt.isFile() && optional.isEmpty()) return null;   // PEANUTS: && optional.isEmpty()
        Set<String> want = mapKeys(new File(profile, "shader_map.tsv")), have = mapKeys(splitMap);
        if (!want.containsAll(have)) return null;
        if (opt.isFile())   // PEANUTS: the file is no longer the only source
        for (String l : Files.readAllLines(opt.toPath(), StandardCharsets.UTF_8)) if (!l.isEmpty() && !l.startsWith("#")) optional.add(l.split("\t", 2)[0]);
        TreeSet<String> absent = new TreeSet<>(want);
        absent.removeAll(have);
        return !absent.isEmpty() && optional.containsAll(absent) ? new ArrayList<>(absent) : null;
    }

    // PEANUTS begin: the three rules of scripts/pack_android.py that the phone's Prepare keeps too (PackService): may_lack, lacking_shaders' one case that names
    // add-on content, and no_nvn_shaders
    /** The keys a dump of this version may lack with no failure: shader_optional.tsv's, and those only another listed version has (pack_android.py may_lack) */
    static Set<String> mayLack(File profile, long version) throws IOException {
        Set<String> keys = otherVersionKeys(profile, version);
        File opt = new File(profile, OPTIONAL);
        if (opt.isFile()) for (String l : Files.readAllLines(opt.toPath(), StandardCharsets.UTF_8)) if (!l.isEmpty() && !l.startsWith("#")) keys.add(l.split("\t", 2)[0]);
        return keys;
    }

    /**
     * Whether add-on content (DLC) that was not imported is named as a possible reason for the shaders a split lacks: only when nothing else is known to explain
     * them. missing: the shaders it lacks beyond mayLack; absent: those of them whose file the dump does not have (every one of them, or the dump differs for
     * another reason); addons: the add-on packages the dump holds (none); listed: game.tsv's shader_versions, which must be the dump's version alone (a union
     * of versions, a profile that names none, or a dump of another version: a missing file is then more likely another version's)
     */
    static boolean addonCase(int missing, int absent, int addons, List<String> listed, long version) {
        return missing > 0 && absent == missing && addons == 0 && listed.size() == 1 && listed.get(0).equals("v" + version);
    }

    /** Whether the profile says its game has no NVN shaders for a split to find: game.tsv's shader_note says "no NVN shaders", or the profile lists the shaders
     *  captured from a run instead (vk_capture.tsv, gl_capture.tsv). A split that reads no shader of any other game is a failure (PackService.emptySplit) */
    static boolean noNvnShaders(File profile) {
        if (new File(profile, "vk_capture.tsv").isFile() || new File(profile, "gl_capture.tsv").isFile()) return true;
        try {
            for (String l : Files.readAllLines(new File(profile, "game.tsv").toPath(), StandardCharsets.UTF_8)) {
                String[] c = l.split("\t", 2);
                if (c.length == 2 && c[0].trim().equals("shader_note") && c[1].toLowerCase(java.util.Locale.ROOT).contains("no nvn shaders")) return true;
            }
        } catch (IOException e) { /* no game.tsv to say so */ }
        return false;
    }
    // PEANUTS end

    // PEANUTS begin: where the shaders a split lacks come from, so a failed comparison can tell files the import does not have (add-on content that was not
    // imported) from files that are there with other shaders (PackService.splitMatchesProfile, PrepareText.addonNotImported)
    /**
     * The keys of the profile's map (profileMap) that a split's map lacks → the RomFS path its row's source names, sorted by key: the source up to its first '#'
     * ("/Course/Gu_Cloud/course.ptcl" of "/Course/Gu_Cloud/course.ptcl#BNSH@0xab000#var0"; a file inside a container keeps the container's path before its own),
     * "" for a source that is no RomFS path (main, a run-time save)
     */
    static java.util.SortedMap<String, String> missingSources(File profileMap, File splitMap) throws IOException {
        Set<String> have = mapKeys(splitMap);
        java.util.SortedMap<String, String> out = new java.util.TreeMap<>();
        for (String l : Files.readAllLines(profileMap.toPath(), StandardCharsets.UTF_8)) {
            String[] c = l.split("\t", 6);
            if (c.length <= 4 || !c[0].endsWith(".bin") || have.contains(c[3]) || out.containsKey(c[3])) continue;
            int h = c[4].indexOf('#');
            String src = h < 0 ? c[4] : c[4].substring(0, h);
            out.put(c[3], src.startsWith("/") ? src : "");
        }
        return out;
    }
    // PEANUTS end

    // PEANUTS(upstream-candidate) begin: published full-scan evidence shares the library validation seam.
    /** Complete-scan evidence, published after validation. Neither headers nor input stamps are rewritten. */
    static final class FullScanLibrary {
        private FullScanLibrary() {}
        private static final String RECOVERY_PENDING = ".full-scan-recovery-pending";
        static boolean recoveryPending(File directory) {
            return Files.exists(new File(directory, RECOVERY_PENDING).toPath(), java.nio.file.LinkOption.NOFOLLOW_LINKS);
        }
        static void recoveryBegin(File directory) throws IOException {
            // Visible before the validator can publish a receipt. A crash leaves it blocking Play.
            try (java.io.FileOutputStream out = new java.io.FileOutputStream(new File(directory, RECOVERY_PENDING))) {
                out.write(1); out.getFD().sync();
            }
        }
        static void recoveryEnd(File directory, boolean committed) throws IOException {
            // If cleanup fails, retain the guard rather than expose the rejected receipt.
            if (!committed) Files.deleteIfExists(new File(directory, "full-scan.tsv").toPath());
            Files.deleteIfExists(new File(directory, RECOVERY_PENDING).toPath());
        }
        static final String PENDING = "Checking prepared shaders…";
        private static volatile Thread uiThread;
        private static final java.util.concurrent.ExecutorService CHECKS = java.util.concurrent.Executors.newSingleThreadExecutor(r -> {
            Thread t = new Thread(r, "nx-shader-integrity"); t.setDaemon(true); return t;
        });
        private static final Map<List<String>, Check> CHECKED = new HashMap<>();
        private static final Set<Runnable> LISTENERS = new java.util.concurrent.CopyOnWriteArraySet<>();
        static void uiThread(Thread thread) { uiThread = thread; }
        static void listen(Runnable listener) { LISTENERS.add(listener); listener.run(); }
        static void unlisten(Runnable listener) { LISTENERS.remove(listener); }
        private static final class Check {
            final List<Object> identity;
            final java.util.concurrent.FutureTask<String> task;
            Check(List<Object> identity, java.util.concurrent.Callable<String> work) {
                this.identity = identity; task = new java.util.concurrent.FutureTask<>(work);
            }
        }
        private static final String[] TABLES = {"shader_facts.tsv", "shader_map.tsv", "shader_map.tsv.conflicts.tsv", "shader_pairs.tsv", "pso_pairs.tsv", "bf_want.tsv", "geo_mesh.tsv", "dual_want.tsv"};
        private static final java.util.regex.Pattern KEY = java.util.regex.Pattern.compile("[0-9a-f]{16}");
        private static final Set<String> SCANNED = new HashSet<>(Arrays.asList("shader_facts.tsv", "shader_map.tsv", "shader_pairs.tsv", "pso_pairs.tsv"));
        private static MessageDigest digest() {
            try { return MessageDigest.getInstance("SHA-256"); }
            catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
        }
        private static String hex(byte[] data) {
            StringBuilder out = new StringBuilder();
            for (byte b : data) out.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
            return out.toString();
        }
        private static byte[] bytes(String text) { return text.getBytes(StandardCharsets.UTF_8); }
        private static void zero(MessageDigest h) { h.update((byte) 0); }
        private static void file(MessageDigest h, File path) throws IOException {
            if (Files.isSymbolicLink(path.toPath())) throw new IOException("symbolic link in full-scan evidence");
            try (InputStream stream = Files.newInputStream(path.toPath())) {
                byte[] buffer = new byte[1 << 16]; int n;
                while ((n = stream.read(buffer)) != -1) h.update(buffer, 0, n);
            }
        }
        private static String sha(File path) throws IOException { MessageDigest h = digest(); file(h, path); return hex(h.digest()); }
        private static String text(byte[] data, int at, int n) {
            int end = at; while (end < at + n && data[end] != 0) end++;
            return new String(data, at, end - at, StandardCharsets.US_ASCII);
        }
        private static long u32(byte[] data, int at) {
            return (data[at] & 255L) | (data[at+1] & 255L) << 8 | (data[at+2] & 255L) << 16 | (data[at+3] & 255L) << 24;
        }
        private static void equal(String actual, String expected, String what) throws IOException {
            if (!java.util.Objects.equals(expected, actual)) throw new IOException("full-scan " + what + " mismatch");
        }

        // Metadata is only a reuse guard for a check already made in this process.
        // ctime (nanoseconds) and inode/device are essential: size/mtime alone
        // allow an overwritten or atomically replaced file to reuse old trust.
        private static Object identity(File path) throws IOException {
            try {
                Map<String, Object> a = Files.readAttributes(path.toPath(), "unix:dev,ino,mode,size,lastModifiedTime,ctime", java.nio.file.LinkOption.NOFOLLOW_LINKS);
                if (!a.containsKey("ctime") || !a.containsKey("ino") || !a.containsKey("dev")) throw new IOException("storage cannot track shader changes");
                return a;
            } catch (java.nio.file.NoSuchFileException e) { return "missing"; }
        }
        private static List<Object> generation(File directory) throws IOException {
            List<Object> out = new ArrayList<>();
            out.add(directory.getCanonicalPath()); out.add(identity(directory));
            for (String name : new String[] {"full-scan.tsv", "inputs.tsv", "dmsh_vk.lib", "full-profile", RECOVERY_PENDING}) out.add(identity(new File(directory, name)));
            File snapshot = new File(directory, "full-profile");
            for (String name : TABLES) out.add(identity(new File(snapshot, name)));
            out.add(identity(new File(snapshot, "profile.rows")));
            return out;
        }

        // The partial-profile verifier used to hash/parse every table and every
        // library record synchronously, even during Home card readiness checks.
        // Use the same executor and completion listeners as full-scan checks.
        // A generation is scoped to the installed hook, pack, inputs, library and
        // all files the retained-profile validator consumes. Never cache on
        // size/mtime alone, nor cache an unverified acceptance.
        private static List<Object> partialGeneration(File lib, FullScanCheck verifier) throws IOException {
            File directory = lib.getParentFile(), snapshot = new File(directory, "profile");
            List<Object> out = new ArrayList<>();
            out.add(verifier);
            out.add(directory.getCanonicalPath());
            out.add(identity(directory));
            out.add(identity(lib));
            out.add(identity(new File(directory, "inputs.tsv")));
            out.add(identity(snapshot));
            out.add(identity(new File(snapshot, "game.tsv")));
            for (String name : TABLES) out.add(identity(new File(snapshot, name)));
            return out;
        }

        static String partialProblem(File pack, File lib, String titleId, String expectedInputs, FullScanCheck verifier) {
            // JVM tools and legacy metadata recovery are synchronous when no UI
            // thread was registered. Android does not adopt legacy job metadata.
            if (uiThread == null) return verifier.problem(pack, lib, titleId, expectedInputs);
            try {
                List<Object> before = partialGeneration(lib, verifier);
                List<String> key = Arrays.asList("partial", pack.getAbsolutePath(), lib.getAbsolutePath(), titleId, expectedInputs);
                Check check;
                synchronized (CHECKED) {
                    check = CHECKED.get(key);
                    if (check == null || !check.identity.equals(before)) {
                        check = new Check(before, () -> {
                            try {
                                String result = verifier.problem(pack, lib, titleId, expectedInputs);
                                if (!before.equals(partialGeneration(lib, verifier)))
                                    return "Full-scan shader validation: shader files changed during validation";
                                return result;
                            } catch (IOException | RuntimeException e) {
                                return "Full-scan shader validation: " + e.getMessage();
                            }
                        });
                        CHECKED.put(key, check);
                        Check queued = check;
                        CHECKS.execute(() -> {
                            queued.task.run();
                            // Stale jobs must not rebuild the library UI.
                            synchronized (CHECKED) { if (CHECKED.get(key) != queued) return; }
                            for (Runnable listener : LISTENERS) listener.run();
                        });
                    }
                }
                if (Thread.currentThread() == uiThread && !check.task.isDone()) return PENDING;
                String result = check.task.get();
                // Also check after awaiting the worker, in case Prepare replaced
                // the generation while this caller waited.
                if (!before.equals(partialGeneration(lib, verifier))) return PENDING;
                return result;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return "Shader validation interrupted.";
            } catch (IOException | RuntimeException | java.util.concurrent.ExecutionException e) {
                return "Full-scan shader validation: " + e.getMessage();
            }
        }

        /** Null only for checked bytes. On the UI thread an unchecked generation stays pending. */
        public static String problem(File directory, String titleId, String config, String version, String abi) {
            try {
                if (recoveryPending(directory)) return "The prepared shaders are still being checked. Run Prepare to finish the check.";
                List<Object> before = generation(directory);
                List<String> key = Arrays.asList(directory.getAbsolutePath(), titleId, config, version, abi);
                Check check;
                synchronized (CHECKED) {
                    check = CHECKED.get(key);
                    if (check == null || !check.identity.equals(before)) {
                        check = new Check(before, () -> {
                            String result;
                            try {
                                validate(directory, titleId, config, version, abi);
                                if (!before.equals(generation(directory))) throw new IOException("shader files changed during validation");
                                result = null;
                            } catch (IOException | RuntimeException e) { result = "The prepared full-scan shaders could not be validated: " + e.getMessage(); }
                            return result;
                        });
                        CHECKED.put(key, check);
                        Check queued = check;
                        CHECKS.execute(() -> { queued.task.run(); for (Runnable listener : LISTENERS) listener.run(); });
                    }
                }
                if (Thread.currentThread() == uiThread && !check.task.isDone()) return PENDING;
                return check.task.get();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt(); return "Shader validation interrupted.";
            } catch (IOException | RuntimeException | java.util.concurrent.ExecutionException e) {
                return "The prepared full-scan shaders could not be validated: " + e.getMessage();
            }
        }

        private static void validate(File directory, String titleId, String config, String version, String abi) throws IOException {
            if (recoveryPending(directory)) throw new IOException("source recovery has not committed");
            if (!config.matches("[0-9a-f]{64}")) throw new IOException("missing APK full-scan policy");
            File receipt = new File(directory, "full-scan.tsv"), snapshot = new File(directory, "full-profile");
            if (Files.isSymbolicLink(snapshot.toPath()) || Files.isSymbolicLink(receipt.toPath())) throw new IOException("symbolic link in full-scan evidence");
            String receiptHash = sha(receipt);
            Map<String, String> values = new HashMap<>(), files = new HashMap<>(); Set<String> missing = new HashSet<>();
            for (String line : Files.readAllLines(receipt.toPath(), StandardCharsets.UTF_8)) {
                String[] row = line.split("\t", -1);
                if (row.length == 3 && row[0].equals("file")) {
                    if (files.put(row[1], row[2]) != null || missing.contains(row[1])) throw new IOException("duplicate evidence file");
                } else if (row.length == 2 && row[0].equals("missing")) {
                    if (!missing.add(row[1]) || files.containsKey(row[1])) throw new IOException("duplicate missing file");
                } else if (row.length == 2) {
                    if (values.put(row[0], row[1]) != null) throw new IOException("duplicate evidence field");
                } else throw new IOException("malformed full-scan evidence");
            }
            equal(values.get("format"), "1", "format"); equal(values.get("game"), titleId, "title");
            String chain = values.getOrDefault("chain", "");
            if (!chain.matches("[0-9a-f]{12}")) throw new IOException("invalid full-scan chain");
            equal(values.get("config"), config, "configuration");
            equal(values.get("vk_chain"), version, "Vulkan chain"); equal(values.get("abi"), abi, "ABI");
            Set<String> expected = new HashSet<>(Arrays.asList(TABLES)); expected.add("profile.rows");
            Set<String> recorded = new HashSet<>(files.keySet()); recorded.addAll(missing);
            if (!recorded.equals(expected) || !files.keySet().containsAll(SCANNED) || !files.containsKey("profile.rows")) throw new IOException("incomplete input evidence");
            for (String name : expected) {
                File path = new File(snapshot, name);
                if (missing.contains(name)) { if (path.exists()) throw new IOException("unexpected input " + name); }
                else equal(sha(path), files.get(name), "input " + name);
            }
            File rows = new File(snapshot, "profile.rows");
            MessageDigest inputs = digest(), policy = digest();
            policy.update(bytes("pn-full-config-1")); zero(policy); file(policy, rows); zero(policy);
            for (String name : TABLES) {
                File path = new File(snapshot, name);
                inputs.update(bytes("game/" + name)); zero(inputs);
                if (missing.contains(name)) inputs.update(bytes("missing")); else file(inputs, path);
                zero(inputs);
                if (!SCANNED.contains(name)) {
                    policy.update(bytes(name)); zero(policy);
                    if (missing.contains(name)) policy.update(bytes("missing")); else file(policy, path);
                    zero(policy);
                }
            }
            file(inputs, rows);
            policy.update(bytes("chain\0" + chain));
            equal(hex(policy.digest()), config, "APK translation policy");
            String actualInputs = hex(inputs.digest()).substring(0, 12);
            equal(values.get("inputs"), actualInputs, "inputs");
            File library = new File(directory, "dmsh_vk.lib");
            long librarySize = library.length(), libraryTime = library.lastModified();
            equal(sha(library), values.get("library_sha256"), "library SHA-256");
            Map<String, String> stamp = new HashMap<>();
            for (String line : Files.readAllLines(new File(directory, "inputs.tsv").toPath(), StandardCharsets.UTF_8)) {
                if (line.startsWith("#") || line.isEmpty()) continue;
                String[] row = line.split("\t", -1);
                if (row.length != 2 || stamp.put(row[0], row[1]) != null) throw new IOException("malformed input stamp");
            }
            equal(stamp.get("game"), titleId, "stamp title"); equal(stamp.get("inputs"), actualInputs, "stamp inputs");
            TreeSet<String> keys = new TreeSet<>();
            for (String line : Files.readAllLines(new File(snapshot, "shader_map.tsv").toPath(), StandardCharsets.UTF_8)) {
                if (line.isEmpty() || line.startsWith("#") || line.startsWith("package\t")) continue;
                String[] row = line.split("\t", -1);
                if (row.length < 5 || !row[0].endsWith(".bin") || !KEY.matcher(row[3]).matches() || !keys.add(row[3])) throw new IOException("invalid full shader map");
            }
            if (keys.isEmpty()) throw new IOException("empty full shader map");
            equal(values.get("shaders"), String.valueOf(keys.size()), "shader count");
            try (RandomAccessFile stream = new RandomAccessFile(library, "r")) {
                byte[] h = new byte[128]; stream.readFully(h);
                if (u32(h, 0) != 0x4b56534dL || u32(h, 4) != 1) throw new IOException("invalid library header");
                equal(text(h, 8, 16), chain, "header chain"); equal(text(h, 24, 16), version, "header Vulkan chain");
                equal(text(h, 40, 16), titleId, "header title"); equal(text(h, 56, 16), actualInputs, "header inputs");
                equal(text(h, 116, 12), abi, "header ABI");
                long count = u32(h, 72), offset = u32(h, 76);
                if (count != keys.size() || offset < 128 || offset + 64 * count > stream.length()) throw new IOException("invalid library index");
                // Read the index in batches, not one 64-byte syscall per shader.
                byte[] records = new byte[64 * 1024]; stream.seek(offset);
                java.util.Iterator<String> expectedKeys = keys.iterator();
                for (long at = 0; at < count; at += 1024) {
                    int n = (int) Math.min(1024, count - at);
                    stream.readFully(records, 0, n * 64);
                    for (int i = 0; i < n; i++) {
                        long value = u32(records, i * 64) | u32(records, i * 64 + 4) << 32;
                        if (value != Long.parseUnsignedLong(expectedKeys.next(), 16)) throw new IOException("full-scan key coverage mismatch");
                    }
                }
            }
            equal(sha(receipt), receiptHash, "publication generation");
            if (librarySize != library.length() || libraryTime != library.lastModified()) throw new IOException("library changed during validation");
        }
    }

    // PEANUTS(upstream-candidate) end
}
