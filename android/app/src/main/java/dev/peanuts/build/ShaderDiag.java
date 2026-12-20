package dev.peanuts.build;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.zip.DataFormatException;
import java.util.zip.Inflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Selective shader diagnostic of a game whose shaders sit in {@code .pk}/{@code .pkh} archives (the PKH index: big-endian, 8-byte header and 24 bytes a row;
 * entries stored or zlib), the on-device form of the Termux probes of GOD EATER 3 (peanuts/tests/ge3). It reads the game's RomFS (base + update, BKTR applied)
 * through a {@link Rom}, never copies an archive: the index of each archive, then for every row a 256-byte peek, and for a KPKy entry (the shader container) that
 * one entry, at most {@link #MAX_ENTRY} bytes, once; a layout it does not recognise is classified from its first {@link #MAX_SAMPLE} bytes. Output is one small
 * zip: report.json (counts, hashes, limits, errors), entries.tsv (one line a KPKy entry) and samples/ (at most {@link #MAX_SAMPLE} bytes each, a few an archive).
 * BNSH digests are of the bytes, evidence only: not the NVN runtime shader keys, and nothing here translates a shader. Pure JDK, no Android classes (jvmtest).
 * Memory: one entry (and its inflated form) at a time, 2 x {@link #MAX_ENTRY} at most; the zip stays under {@link #MAX_ZIP}.
 */
public final class ShaderDiag {
    public static final String TITLE = "01001C700873E000", ZIP = "shader-diag.zip", VERSION = "2";
    public static final int MAX_ENTRY = 8 << 20, MAX_SAMPLE = 4096, MAX_PKH = 8 << 20, PEEK = 256, PREFIX_READ = 16384;
    public static final int VALID_SAMPLES = 0, UNRESOLVED_SAMPLES = 6, MAX_ARCHIVES = 16, MAX_ROWS = 300_000;
    public static final long MAX_ZIP = 4L << 20;
    private static final int MAX_TSV = 3 << 20, MAX_ERRORS = 100, MAX_READ_FAILS = 50;
    private static final String[] STAGES = {"vertex", "pixel", "tess_control", "tess_eval", "geometry", "compute"};
    private static final byte[] KPKY = {'K', 'P', 'K', 'y'}, BNSH = {'B', 'N', 'S', 'H', 0, 0, 0, 0}, CONTROL = {0x34, 0x12, 0x76, (byte) 0x98}, GRSC = {'g', 'r', 's', 'c'};

    private ShaderDiag() {}

    /** The game's RomFS as the diagnostic reads it */
    public interface Rom {
        /** Paths of every file ending in suffix */
        List<String> files(String suffix) throws IOException;
        /** A file's size, -1 when it is not there */
        long size(String path) throws IOException;
        /** Up to len bytes from off (fewer at the end of the file) */
        byte[] read(String path, long off, int len) throws IOException;
    }

    public interface Progress {
        /** false stops the diagnostic */
        boolean on(String detail, long done, long total);
    }

    /** Bundled Probe/Manifest metadata, usable only with an identical PKH digest. */
    static final class Reference {
        String pkhSha;
        int candidates, omittedOversize;
        final Map<Integer, String> hashes = new LinkedHashMap<>();
        final Map<Integer, List<Slot>> slots = new LinkedHashMap<>();
    }

    /** What a run found, for the card and the log */
    public static final class Result {
        public File zip;
        public int archives, rows, kpky, valid, unresolved, oversize, decodeFailed, readFailed, meshPrefixes;
        public long bnshSlots, uniqueBnsh, pairs;
        public String line() {
            return String.format(Locale.ROOT, "%d archives, %,d index rows, %,d KPKy (%,d shader groups with %,d BNSH stages, %,d mesh prefixes, %,d unrecognised, %,d oversize, %,d unreadable)",
                    archives, rows, kpky, valid, bnshSlots, meshPrefixes, unresolved, oversize, decodeFailed + readFailed);
        }
    }

    /** One decoded PKH row */
    static final class Row { int hash, size, packed; long off; int rawSize() { return packed != 0 ? packed : size; } }

    /** Thrown for an index or entry that is not what this reader knows: recorded, never fatal for the run */
    static final class Invalid extends Exception { private static final long serialVersionUID = 1L; Invalid(String m) { super(m); } }

    static int le32(byte[] b, int o) { return (b[o] & 255) | (b[o + 1] & 255) << 8 | (b[o + 2] & 255) << 16 | (b[o + 3] & 255) << 24; }
    static int be32(byte[] b, int o) { return (b[o] & 255) << 24 | (b[o + 1] & 255) << 16 | (b[o + 2] & 255) << 8 | (b[o + 3] & 255); }
    static long be64(byte[] b, int o) { return (be32(b, o) & 0xffffffffL) << 32 | (be32(b, o + 4) & 0xffffffffL); }

    static String hex(byte[] d) { StringBuilder s = new StringBuilder(); for (byte x : d) s.append(String.format(Locale.ROOT, "%02x", x & 255)); return s.toString(); }

    static String sha256(byte[] b, int off, int len) {
        try { MessageDigest m = MessageDigest.getInstance("SHA-256"); m.update(b, off, len); return hex(m.digest()); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    /** The rows of a PKH index; the archive's length bounds every non-empty row, an empty one (size 0: a tombstone, valid) may point anywhere */
    static List<Row> decodePkh(byte[] b) throws Invalid {
        if (b.length < 8 || b.length > MAX_PKH) throw new Invalid("PKH size " + b.length + " outside 8.." + MAX_PKH);
        long count = be32(b, 4) & 0xffffffffL;
        if (count <= 0 || count >= MAX_ROWS || b.length != 8 + count * 24) throw new Invalid("PKH header/count mismatch (count " + count + ", " + b.length + " bytes)");
        List<Row> rows = new ArrayList<>((int) count);
        for (int i = 0; i < count; i++) {
            int o = 8 + 24 * i;
            Row r = new Row();
            r.hash = be32(b, o);
            r.off = be64(b, o + 8);
            r.size = be32(b, o + 16);
            r.packed = be32(b, o + 20);
            rows.add(r);
        }
        return rows;
    }

    /** Inflates up to max bytes of zlib data; null when it is not zlib. exact: the stream must end and hold exactly max bytes (a whole entry) */
    static byte[] inflate(byte[] in, int inLen, int max, boolean exact) {
        Inflater inf = new Inflater();
        try {
            inf.setInput(in, 0, inLen);
            byte[] out = new byte[max];
            int n = 0;
            while (n < max && !inf.finished()) {
                int k = inf.inflate(out, n, max - n);
                if (k == 0) break;
                n += k;
            }
            if (exact) {
                if (!inf.finished() || n != max || inf.getRemaining() != 0) return null;
                return out;
            }
            byte[] cut = new byte[n];
            System.arraycopy(out, 0, cut, 0, n);
            return cut;
        } catch (DataFormatException e) {
            return null;
        } finally {
            inf.end();
        }
    }

    static boolean startsWith(byte[] d, int off, byte[] m) {
        if (off < 0 || off + m.length > d.length) return false;
        for (int i = 0; i < m.length; i++) if (d[off + i] != m[i]) return false;
        return true;
    }

    static int find(byte[] d, byte[] m, int from, int to) {
        for (int i = Math.max(0, from); i + m.length <= Math.min(d.length, to); i++) if (startsWith(d, i, m)) return i;
        return -1;
    }

    /** One BNSH stage of a KPKy */
    static final class Slot { int index; String stage; String sha; int size; }

    /** The layout this reader knows (the six-slot one of GOD EATER 3: count, flags, a table of offsets, one BNSH per offset, the stage in its NVN control at +0x714) */
    static List<Slot> inspectKpky(byte[] blob) throws Invalid {
        if (blob.length < 64 || !startsWith(blob, 0, KPKY)) throw new Invalid("not KPKy");
        int count = le32(blob, 4);
        if (count < 1 || count > 16 || 12 + count * 4 > blob.length) throw new Invalid("KPKy BNSH count out of range: " + count);
        long[] pos = new long[count];
        for (int i = 0; i < count; i++) pos[i] = le32(blob, 12 + 4 * i) & 0xffffffffL;
        if (pos[0] < 12 + 4 * count || pos[count - 1] >= blob.length) throw new Invalid("KPKy offsets not bounded");
        for (int i = 1; i < count; i++) if (pos[i - 1] >= pos[i]) throw new Invalid("KPKy offsets not increasing");
        List<Slot> out = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            int off = (int) pos[i], end = i + 1 < count ? (int) pos[i + 1] : blob.length, len = end - off;
            if (len < 0x900 || !startsWith(blob, off, BNSH) || !startsWith(blob, off + 0x60, GRSC)) throw new Invalid("KPKy stage " + i + " missing BNSH/grsc");
            int declared = le32(blob, off + 0x1c);
            if (declared < 0x900 || declared > len) throw new Invalid("KPKy stage " + i + " BNSH declared length invalid");
            int ctrl = find(blob, CONTROL, off + 0x80, off + Math.min(len, 0x1200));
            if (ctrl < 0 || ctrl - off + 0x718 > declared) throw new Invalid("KPKy stage " + i + " control missing");
            int st = le32(blob, ctrl + 0x714);
            if (st < 0 || st >= STAGES.length) throw new Invalid("KPKy stage " + i + " invalid stage " + st);
            Slot s = new Slot();
            s.index = i; s.stage = STAGES[st]; s.sha = sha256(blob, off, declared); s.size = declared;
            out.add(s);
        }
        return out;
    }

    /** A layout this reader does not know, from the first bytes only: what it says about itself, no assumption of six shaders */
    static String classify(byte[] d) {
        if (d.length < 16) return "class=short_or_unreadable;len=" + d.length;
        StringBuilder s = new StringBuilder();
        s.append(startsWith(d, 0, KPKY) ? "class=" : "class=not_kpky_or_unreadable;magic=").append(startsWith(d, 0, KPKY) ? "" : hex(slice(d, 0, 4)));
        int count = le32(d, 4), flags = le32(d, 8);
        List<Integer> bn = all(d, BNSH), nc = all(d, CONTROL);
        if (startsWith(d, 0, KPKY)) s.append(bn.isEmpty() ? "kpky_no_bnsh_in_prefix" : "bnsh_in_prefix");
        s.append(";word4=").append(count & 0xffffffffL).append(";word8=").append(flags & 0xffffffffL);
        s.append(";offsets=");
        int n = (count >= 0 && count <= 32 && d.length >= 12 + 4 * count) ? count : 8;
        for (int i = 0; i < n && 12 + 4 * i + 4 <= d.length && i < 8; i++) s.append(i == 0 ? "" : ",").append(le32(d, 12 + 4 * i) & 0xffffffffL);
        s.append(";bnsh_at=").append(join(bn)).append(";nvn_control_at=").append(join(nc));
        if (meshPrefix(d, Long.MAX_VALUE)) s.append(";resource=mesh_prefix;coverage=prefix_only");
        return s.toString();
    }

    /** Six optional sections have separate offset/length tables; zero slots are absent, not invalid BNSH offsets. */
    static boolean meshPrefix(byte[] d, long logicalSize) {
        if (d.length < 80 || !startsWith(d, 0, KPKY) || le32(d, 4) != 6 || le32(d, 8) != 0) return false;
        long end = 64;
        for (int i = 0; i < 6; i++) {
            long off = le32(d, 12 + 4*i) & 0xffffffffL, size = le32(d, 36 + 4*i) & 0xffffffffL;
            if (off == 0 && size == 0) continue;
            if (off < end || size == 0 || off > logicalSize || size > logicalSize-off) return false;
            end = off + size;
        }
        int first = le32(d, 12);
        return first == 64 && startsWith(d, first, new byte[] {'M','E','S','H'})
                && startsWith(d, first+8, new byte[] {'R','E','M',0})
                && (le32(d, first+4) & 0xffffffffL) + 8 == (le32(d, 36) & 0xffffffffL);
    }

    private static byte[] slice(byte[] d, int o, int n) { byte[] r = new byte[Math.min(n, Math.max(0, d.length - o))]; System.arraycopy(d, o, r, 0, r.length); return r; }
    private static List<Integer> all(byte[] d, byte[] m) { List<Integer> r = new ArrayList<>(); for (int i = 0; i + m.length <= d.length && r.size() < 20; i++) if (startsWith(d, i, m)) r.add(i); return r; }
    private static String join(List<Integer> l) { StringBuilder s = new StringBuilder(); for (int i = 0; i < l.size(); i++) s.append(i == 0 ? "" : ",").append(l.get(i)); return s.toString(); }

    /** A signature that makes samples of different layouts: class, word4 and the size band, so a few samples cover the kinds, not the first few entries */
    private static String signature(String cls, int size) { return cls.split(";bnsh_at")[0].replaceAll("offsets=[^;]*;?", "") + ";band=" + (32 - Integer.numberOfLeadingZeros(size)) / 3; }

    private static final class Archive {
        String name; long pkSize, pkhSize; String pkhSha = ""; String error = "";
        int rows, empty, nonKpky, kpky, valid, unresolved, oversize, decodeFailed, readFailed, badBounds;
        long slots; Map<String, Integer> stages = new TreeMap<>(); Map<String, Integer> classes = new TreeMap<>();
        Set<String> unique = new HashSet<>(); Set<String> pairs = new HashSet<>();
        int validSamples, unresolvedSamples; Set<String> sigs = new HashSet<>();
        boolean referenceReused; int skipped, reusedSlots, meshPrefixes;
    }

    /**
     * Runs over every {@code .pkh} that has its {@code .pk} beside it. info: facts for the report's header (title ID, versions), written as given.
     * The zip is written to outZip's ".part" and renamed when whole; a stop (progress returns false) or a failure deletes it.
     */
    public static Result run(Rom rom, Map<String, String> info, File outZip, Progress progress) throws IOException {
        return run(rom, info, outZip, progress, java.util.Collections.emptyMap());
    }

    static Result run(Rom rom, Map<String, String> info, File outZip, Progress progress, Map<String, Reference> references) throws IOException {
        List<String> pkhs = rom.files(".pkh");
        List<String> work = new ArrayList<>();
        for (String h : pkhs) {
            String pk = h.substring(0, h.length() - 1);
            if (work.size() < MAX_ARCHIVES && rom.size(pk) > 0) work.add(h);
        }
        java.util.Collections.sort(work);
        Result res = new Result();
        List<Archive> arcs = new ArrayList<>();
        ByteArrayOutputStream tsv = new ByteArrayOutputStream();
        Map<String, byte[]> samples = new LinkedHashMap<>();
        boolean tsvCut = false;
        tsv.write("archive\tindex\thash\toffset\tsize\tpacked\tstatus\tdetail\n".getBytes(StandardCharsets.UTF_8));
        long total = 0, done = 0;
        List<List<Row>> indexes = new ArrayList<>();
        for (String h : work) {   // the indexes first: their row counts are the progress total
            Archive a = new Archive();
            a.name = h.substring(h.lastIndexOf('/') + 1, h.length() - 4);
            arcs.add(a);
            a.pkSize = rom.size(h.substring(0, h.length() - 1));
            a.pkhSize = rom.size(h);
            List<Row> rows = null;
            try {
                if (a.pkhSize < 8 || a.pkhSize > MAX_PKH) throw new Invalid("PKH size " + a.pkhSize + " outside 8.." + MAX_PKH);
                byte[] idx = rom.read(h, 0, (int) a.pkhSize);
                a.pkhSha = sha256(idx, 0, idx.length);
                rows = decodePkh(idx);
            } catch (Invalid e) { a.error = e.getMessage(); }
            indexes.add(rows);
            if (rows != null) total += rows.size();
        }
        for (int ai = 0; ai < arcs.size(); ai++) {
            Archive a = arcs.get(ai);
            List<Row> rows = indexes.get(ai);
            String pk = work.get(ai).substring(0, work.get(ai).length() - 1);
            if (rows == null) continue;
            a.rows = rows.size();
            Reference ref = references.get(a.name);
            if (ref != null && a.pkhSha.equals(ref.pkhSha)) {
                a.referenceReused = true;
                for (Map.Entry<Integer, String> e : ref.hashes.entrySet())
                    if (e.getKey() < 0 || e.getKey() >= rows.size() || !e.getValue().equals(String.format(Locale.ROOT, "%08x", rows.get(e.getKey()).hash))) a.referenceReused = false;
            }
            int fails = 0;
            for (int i = 0; i < rows.size(); i++, done++) {
                if (i % 512 == 0 && progress != null && !progress.on(a.name + " " + i + "/" + rows.size(), done, total)) throw new IOException("The diagnostic was stopped.");
                Row r = rows.get(i);
                if (r.size == 0) { if (r.packed != 0 || r.off < 0 || r.off > a.pkSize) a.badBounds++; else a.empty++; continue; }
                long raw = r.rawSize() & 0xffffffffL;
                if (r.off < 0 || r.off > a.pkSize || raw > a.pkSize - r.off) { a.badBounds++; continue; }
                boolean oversize = (r.size & 0xffffffffL) > MAX_ENTRY || raw > MAX_ENTRY;
                // The prior manifest omitted one oversized KPKy row number.
                // Inspect every oversized row to recover it, never skip it blindly.
                if (a.referenceReused && !ref.hashes.containsKey(i) && !(ref.omittedOversize > 0 && oversize)) { a.skipped++; a.nonKpky++; continue; }
                String hash = String.format(Locale.ROOT, "%08x", r.hash);
                byte[] head, blob = null;
                String status, detail = "";
                try {
                    byte[] raw0 = rom.read(pk, r.off, (int) Math.min(PEEK, raw));
                    head = r.packed == 0 || r.packed == r.size ? raw0 : inflate(raw0, raw0.length, 64, false);
                    fails = 0;
                } catch (IOException e) {
                    a.readFailed++;
                    if (++fails >= MAX_READ_FAILS) { a.error = "stopped after " + MAX_READ_FAILS + " consecutive range read errors"; break; }
                    continue;
                }
                if (head == null || head.length < Math.min(r.size & 0xffffffffL, 4)) { a.decodeFailed++; continue; }
                if (!startsWith(head, 0, KPKY)) { a.nonKpky++; continue; }
                a.kpky++;
                byte[] prefix = null;
                List<Slot> slots = null;
                if (a.referenceReused && ref.slots.containsKey(i)) {
                    slots = ref.slots.get(i);
                    a.valid++; a.reusedSlots += slots.size(); status = "audited_reference";
                } else if (meshPrefix(head, r.size & 0xffffffffL)) {
                    // PEEK's raw stored bytes can include the first section; the
                    // inflated 64-byte probe cannot, so use the bounded prefix below.
                    a.meshPrefixes++; status = "mesh_prefix"; prefix = slice(head, 0, 80);
                    if (oversize) a.oversize++;
                } else if (a.referenceReused && ref.hashes.containsKey(i) && !ref.slots.containsKey(i)) {
                    prefix = prefix(rom, pk, r, raw);
                    if (prefix != null && meshPrefix(prefix, r.size & 0xffffffffL)) { a.meshPrefixes++; status = "mesh_prefix"; }
                    else { a.unresolved++; status = "unrecognized_prefix"; }
                    if (oversize) a.oversize++;
                } else if (oversize) {
                    a.oversize++; status = "oversize"; detail = "size " + (r.size & 0xffffffffL) + " packed " + raw;
                    prefix = prefix(rom, pk, r, raw);
                } else {
                    try {
                        byte[] buf = rom.read(pk, r.off, (int) raw);
                        blob = buf.length == raw ? (r.packed == 0 || r.packed == r.size ? buf : inflate(buf, buf.length, r.size, true)) : null;
                    } catch (IOException e) { blob = null; detail = "range read failed"; }
                    if (blob == null) {
                        a.decodeFailed++; status = "decode_failed"; if (detail.isEmpty()) detail = "read or zlib failed";
                        prefix = prefix(rom, pk, r, raw);
                    } else {
                        try {
                            slots = inspectKpky(blob);
                            a.valid++; status = "ok";
                        } catch (Invalid e) {
                            a.unresolved++; status = "invalid_layout"; detail = e.getMessage();
                            prefix = slice(blob, 0, MAX_SAMPLE);
                        }
                    }
                }
                StringBuilder line = new StringBuilder();
                if (slots != null) {
                    StringBuilder sl = new StringBuilder();
                    for (Slot s : slots) {
                        sl.append(sl.length() == 0 ? "" : ",").append(s.stage).append(':').append(s.sha).append(':').append(s.size);
                        a.stages.merge(s.stage, 1, Integer::sum);
                        if (a.unique.size() < 200_000) a.unique.add(s.sha);
                    }
                    a.slots += slots.size();
                    for (int k = 0; k + 1 < slots.size(); k++)
                        if (slots.get(k).stage.equals("vertex") && slots.get(k + 1).stage.equals("pixel") && a.pairs.size() < 200_000) a.pairs.add(slots.get(k).sha + ":" + slots.get(k + 1).sha);
                    detail = sl.toString();
                } else if (prefix != null) {
                    if (meshPrefix(prefix, r.size & 0xffffffffL) && !status.equals("mesh_prefix")) {
                        a.meshPrefixes++;
                        if (status.equals("invalid_layout")) a.unresolved--;
                        status = "mesh_prefix";
                    }
                    String cls = classify(prefix);
                    a.classes.merge(cls.substring(0, cls.indexOf(';') < 0 ? cls.length() : cls.indexOf(';')), 1, Integer::sum);
                    detail = detail + (detail.isEmpty() ? "" : " | ") + cls;
                    String sig = signature(cls, r.size);
                    if (a.unresolvedSamples < UNRESOLVED_SAMPLES && a.sigs.add(sig)) { samples.put("samples/" + a.name + "_" + hash + "_" + i + "_unresolved.bin", status.equals("mesh_prefix") ? slice(prefix, 0, 80) : prefix); a.unresolvedSamples++; }
                }
                line.append(a.name).append('\t').append(i).append('\t').append(hash).append('\t').append(r.off).append('\t').append(r.size & 0xffffffffL).append('\t').append(raw).append('\t').append(status).append('\t').append(detail.replace('\t', ' ').replace('\n', ' ')).append('\n');
                byte[] lb = line.toString().getBytes(StandardCharsets.UTF_8);
                if (tsv.size() + lb.length <= MAX_TSV) tsv.write(lb); else tsvCut = true;
            }
            if (a.referenceReused && a.kpky != ref.candidates) a.error = "KPKy candidate count differs from the audited manifest";
        }
        Set<String> unique = new HashSet<>(), pairs = new HashSet<>();
        for (Archive a : arcs) {
            res.archives++; res.rows += a.rows; res.kpky += a.kpky; res.valid += a.valid; res.unresolved += a.unresolved; res.oversize += a.oversize;
            res.decodeFailed += a.decodeFailed; res.readFailed += a.readFailed; res.bnshSlots += a.slots;
            res.meshPrefixes += a.meshPrefixes;
            unique.addAll(a.unique); pairs.addAll(a.pairs);
        }
        res.uniqueBnsh = unique.size();
        res.pairs = pairs.size();
        String json = report(info, arcs, res, tsvCut);
        File part = new File(outZip.getPath() + ".part");
        try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(part))) {
            z.setLevel(6);
            put(z, "report.json", json.getBytes(StandardCharsets.UTF_8));
            put(z, "entries.tsv", tsv.toByteArray());
            long budget = MAX_ZIP - 512 * 1024;
            for (Map.Entry<String, byte[]> e : samples.entrySet()) {
                if (budget < e.getValue().length) break;
                budget -= e.getValue().length;
                put(z, e.getKey(), e.getValue());
            }
        } catch (IOException | RuntimeException e) {
            part.delete();
            throw e;
        }
        if (part.length() > MAX_ZIP) { part.delete(); throw new IOException("The diagnostic ZIP would be larger than " + MAX_ZIP + " bytes."); }
        try { java.nio.file.Files.move(part.toPath(), outZip.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING); }
        catch (IOException e) { part.delete(); throw e; }
        res.zip = outZip;
        return res;
    }

    private static byte[] prefix(Rom rom, String pk, Row r, long raw) {
        try {
            byte[] b = rom.read(pk, r.off, (int) Math.min(PREFIX_READ, raw));
            return r.packed == 0 || r.packed == r.size ? slice(b, 0, MAX_SAMPLE) : inflate(b, b.length, MAX_SAMPLE, false);
        } catch (IOException e) { return null; }
    }

    private static void put(ZipOutputStream z, String name, byte[] data) throws IOException {
        ZipEntry e = new ZipEntry(name);
        e.setTime(0);   // the same bytes for the same findings
        z.putNextEntry(e);
        z.write(data);
        z.closeEntry();
    }

    private static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 0x20) b.append(String.format(Locale.ROOT, "\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }

    private static String map(Map<String, Integer> m) {
        StringBuilder s = new StringBuilder("{");
        for (Map.Entry<String, Integer> e : m.entrySet()) s.append(s.length() > 1 ? ", " : "").append(q(e.getKey())).append(": ").append(e.getValue());
        return s.append('}').toString();
    }

    private static String report(Map<String, String> info, List<Archive> arcs, Result r, boolean tsvCut) {
        StringBuilder s = new StringBuilder("{\n");
        s.append("  \"tool\": \"peanuts shader diagnostic ").append(VERSION).append("\",\n");
        for (Map.Entry<String, String> e : info.entrySet()) s.append("  ").append(q(e.getKey())).append(": ").append(q(e.getValue())).append(",\n");
        s.append("  \"limits\": {\"max_entry_bytes\": ").append(MAX_ENTRY).append(", \"max_sample_bytes\": ").append(MAX_SAMPLE).append(", \"max_zip_bytes\": ").append(MAX_ZIP)
                .append(", \"peek_bytes\": ").append(PEEK).append(", \"prefix_read_bytes\": ").append(PREFIX_READ).append("},\n");
        s.append("  \"totals\": {\"archives\": ").append(r.archives).append(", \"index_rows\": ").append(r.rows).append(", \"kpky_entries\": ").append(r.kpky)
                .append(", \"valid_kpky_entries\": ").append(r.valid).append(", \"unrecognized_layout_entries\": ").append(r.unresolved)
                .append(", \"oversize_kpky_entries\": ").append(r.oversize).append(", \"decode_failed_entries\": ").append(r.decodeFailed)
                .append(", \"read_failed_entries\": ").append(r.readFailed).append(", \"bnsh_stage_slots\": ").append(r.bnshSlots)
                .append(", \"mesh_prefix_entries\": ").append(r.meshPrefixes)
                .append(", \"distinct_bnsh_byte_digests\": ").append(r.uniqueBnsh).append(", \"distinct_adjacent_vertex_pixel_digest_pairs\": ").append(r.pairs)
                .append(", \"entries_tsv_truncated\": ").append(tsvCut).append("},\n");
        s.append("  \"archives\": {\n");
        int n = 0;
        for (Archive a : arcs) {
            s.append(n++ == 0 ? "" : ",\n").append("    ").append(q(a.name)).append(": {\"pk_bytes\": ").append(a.pkSize).append(", \"pkh_bytes\": ").append(a.pkhSize)
                    .append(", \"pkh_sha256\": ").append(q(a.pkhSha)).append(", \"index_rows\": ").append(a.rows).append(", \"empty_rows\": ").append(a.empty)
                    .append(", \"rows_outside_archive\": ").append(a.badBounds).append(", \"non_kpky_rows\": ").append(a.nonKpky).append(", \"kpky_entries\": ").append(a.kpky)
                    .append(", \"valid_kpky_entries\": ").append(a.valid).append(", \"unrecognized_layout_entries\": ").append(a.unresolved)
                    .append(", \"oversize_kpky_entries\": ").append(a.oversize).append(", \"decode_failed_entries\": ").append(a.decodeFailed)
                    .append(", \"read_failed_rows\": ").append(a.readFailed).append(", \"bnsh_stage_slots\": ").append(a.slots)
                    .append(", \"distinct_bnsh_byte_digests\": ").append(a.unique.size()).append(", \"stage_counts\": ").append(map(a.stages))
                    .append(", \"reference_reused\": ").append(a.referenceReused).append(", \"non_candidates_skipped\": ").append(a.skipped).append(", \"audited_bnsh_slots_reused\": ").append(a.reusedSlots)
                    .append(", \"mesh_prefix_entries\": ").append(a.meshPrefixes)
                    .append(", \"unrecognized_classes\": ").append(map(a.classes)).append(", \"error\": ").append(q(a.error)).append("}");
        }
        s.append("\n  },\n");
        s.append("  \"note\": \"BNSH digests are of the bytes: evidence only, not NVN runtime shader keys. An unrecognized layout is not a missing shader. Nothing was translated.\"\n}\n");
        return s.toString();
    }
}
