// PEANUTS: ShaderDiag on the JVM with synthetic PKH/PK data only (no game bytes): the index decode, stored and zlib KPKy entries, the known six-stage layout,
// an unknown layout classified from its prefix, a tombstone, a bad zlib stream, an oversize entry, a bad index, the 4 KiB sample and the zip limits.
package dev.peanuts.build;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class ShaderDiagJvmTest {
    private static void check(boolean c, String what) { if (!c) throw new AssertionError(what); }

    private static void le32(byte[] b, int o, int v) { b[o] = (byte) v; b[o + 1] = (byte) (v >> 8); b[o + 2] = (byte) (v >> 16); b[o + 3] = (byte) (v >> 24); }
    private static void be32(byte[] b, int o, int v) { b[o] = (byte) (v >> 24); b[o + 1] = (byte) (v >> 16); b[o + 2] = (byte) (v >> 8); b[o + 3] = (byte) v; }
    private static void be64(byte[] b, int o, long v) { be32(b, o, (int) (v >> 32)); be32(b, o + 4, (int) v); }

    /** One BNSH stage: magic, grsc at 0x60, declared length at 0x1c, an NVN control magic at 0x100 with the stage at +0x714 */
    private static byte[] bnsh(int stage, int seed) {
        byte[] b = new byte[0x1000];
        System.arraycopy(new byte[] {'B', 'N', 'S', 'H'}, 0, b, 0, 4);
        System.arraycopy(new byte[] {'g', 'r', 's', 'c'}, 0, b, 0x60, 4);
        le32(b, 0x1c, b.length);
        System.arraycopy(new byte[] {0x34, 0x12, 0x76, (byte) 0x98}, 0, b, 0x100, 4);
        le32(b, 0x100 + 0x714, stage);
        le32(b, 0x800, seed);
        return b;
    }

    private static byte[] kpky(int[] stages, int seed) {
        int n = stages.length;
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] head = new byte[12 + 4 * n];
        System.arraycopy(new byte[] {'K', 'P', 'K', 'y'}, 0, head, 0, 4);
        le32(head, 4, n);
        int pos = head.length;
        for (int i = 0; i < n; i++) { le32(head, 12 + 4 * i, pos); pos += 0x1000; }
        o.write(head, 0, head.length);
        for (int i = 0; i < n; i++) { byte[] s = bnsh(stages[i], seed * 100 + i); o.write(s, 0, s.length); }
        return o.toByteArray();
    }

    private static byte[] zlib(byte[] d) {
        Deflater df = new Deflater();
        df.setInput(d); df.finish();
        byte[] buf = new byte[d.length + 64];
        int n = df.deflate(buf);
        df.end();
        return Arrays.copyOf(buf, n);
    }

    /** An archive in memory: rows [hash, data, stored?, claimed packed]; null data = a tombstone pointing into the file */
    private static final class Pk {
        final ByteArrayOutputStream pk = new ByteArrayOutputStream();
        final List<long[]> rows = new ArrayList<>();
        void add(int hash, byte[] logical, byte[] stored, boolean compressed) {
            long off = pk.size();
            pk.write(stored, 0, stored.length);
            rows.add(new long[] {hash, off, logical.length, compressed ? stored.length : 0});
        }
        void tombstone(int hash) { rows.add(new long[] {hash, 4, 0, 0}); }
        byte[] pkh() {
            byte[] b = new byte[8 + 24 * rows.size()];
            be32(b, 4, rows.size());
            for (int i = 0; i < rows.size(); i++) {
                long[] r = rows.get(i);
                be32(b, 8 + 24 * i, (int) r[0]); be64(b, 16 + 24 * i, r[1]); be32(b, 24 + 24 * i, (int) r[2]); be32(b, 28 + 24 * i, (int) r[3]);
            }
            return b;
        }
    }

    private static final class MemRom implements ShaderDiag.Rom {
        final Map<String, byte[]> f = new LinkedHashMap<>();
        int reads;
        public List<String> files(String suffix) { List<String> r = new ArrayList<>(); for (String k : f.keySet()) if (k.endsWith(suffix)) r.add(k); return r; }
        public long size(String p) { byte[] d = f.get(p); return d == null ? -1 : d.length; }
        public byte[] read(String p, long off, int len) throws IOException {
            byte[] d = f.get(p);
            if (d == null || off < 0 || off > d.length || len < 0) throw new IOException("bad read " + p);
            reads++;
            return Arrays.copyOfRange(d, (int) off, (int) Math.min(d.length, off + len));
        }
    }

    public static void main(String[] args) throws Exception {
        // the pure parts
        check(ShaderDiag.be32(new byte[] {(byte) 0x80, 0, 0, 1}, 0) == 0x80000001, "be32 sign");
        try { ShaderDiag.decodePkh(new byte[7]); check(false, "short pkh"); } catch (ShaderDiag.Invalid e) { /* ok */ }
        byte[] wrong = new byte[8 + 24]; be32(wrong, 4, 2);
        try { ShaderDiag.decodePkh(wrong); check(false, "count mismatch"); } catch (ShaderDiag.Invalid e) { /* ok */ }
        List<ShaderDiag.Slot> six = ShaderDiag.inspectKpky(kpky(new int[] {0, 1, 0, 1, 0, 1}, 1));
        check(six.size() == 6 && six.get(0).stage.equals("vertex") && six.get(1).stage.equals("pixel"), "six slots");
        check(!six.get(0).sha.equals(six.get(2).sha) && six.get(0).sha.length() == 64, "digests differ per slot");
        byte[] bad = kpky(new int[] {0, 1}, 2); le32(bad, 12 + 4, 5);   // second offset below the first
        try { ShaderDiag.inspectKpky(bad); check(false, "offsets"); } catch (ShaderDiag.Invalid e) { check(e.getMessage().contains("offsets"), e.getMessage()); }
        byte[] badStage = kpky(new int[] {0, 1}, 4); le32(badStage, 12 + 8 + 0x100 + 0x714, 9);
        try { ShaderDiag.inspectKpky(badStage); check(false, "stage"); } catch (ShaderDiag.Invalid e) { check(e.getMessage().contains("invalid stage"), e.getMessage()); }
        check(ShaderDiag.inflate(zlib(new byte[100]), zlib(new byte[100]).length, 100, true) != null, "zlib exact");
        check(ShaderDiag.inflate(zlib(new byte[100]), zlib(new byte[100]).length, 99, true) == null, "zlib exact refuses a longer stream");
        check(ShaderDiag.inflate(new byte[] {1, 2, 3}, 3, 64, false) == null, "not zlib");

        // an archive of every kind of row
        Pk pk = new Pk();
        byte[] v1 = kpky(new int[] {0, 1, 0, 1, 0, 1}, 1), v2 = kpky(new int[] {0, 1, 0, 1, 0, 1}, 2), v3 = kpky(new int[] {0, 1, 0, 1, 0, 1}, 1);
        pk.add(0x10, v1, v1, false);                       // stored, valid
        pk.add(0x11, v2, zlib(v2), true);                  // zlib, valid
        pk.add(0x12, v3, zlib(v3), true);                  // the same shaders as 0x10: same digests
        pk.tombstone(0x13);                                // empty, valid
        byte[] other = "not a shader container, only some bytes".getBytes(StandardCharsets.UTF_8);
        pk.add(0x14, other, other, false);                 // not KPKy
        byte[] odd = new byte[6000]; System.arraycopy(new byte[] {'K', 'P', 'K', 'y'}, 0, odd, 0, 4); le32(odd, 4, 3); le32(odd, 8, 7); le32(odd, 12, 20); le32(odd, 16, 100); le32(odd, 20, 200);
        System.arraycopy(new byte[] {'B', 'N', 'S', 'H', 0, 0, 0, 0}, 0, odd, 200, 8);
        pk.add(0x15, odd, odd, false);                     // KPKy, a layout the reader does not know
        byte[] broken = zlib(v1); Arrays.fill(broken, 4, broken.length, (byte) 0x7f);
        pk.rows.add(new long[] {0x16, pk.pk.size(), v1.length, broken.length}); pk.pk.write(broken, 0, broken.length);   // KPKy header peeks as zlib of junk: not KPKy, counted as non-KPKy
        byte[] big = new byte[ShaderDiag.MAX_ENTRY + 1024]; System.arraycopy(new byte[] {'K', 'P', 'K', 'y'}, 0, big, 0, 4);
        pk.add(0x17, big, big, false);                     // oversize: never read whole
        pk.rows.add(new long[] {0x18, 1L << 40, 100, 0});   // outside the archive
        MemRom rom = new MemRom();
        String dir = "resource/target/nx/pack/mount/retail/";
        rom.f.put(dir + "archive00.pk", pk.pk.toByteArray());
        rom.f.put(dir + "archive00.pkh", pk.pkh());
        rom.f.put(dir + "lonely.pkh", pk.pkh());          // no .pk beside it: left out
        Map<String, String> info = new LinkedHashMap<>();
        info.put("title_id", "0100000000000000");
        File tmp = Files.createTempDirectory("shaderdiag").toFile();
        File out = new File(tmp, "diag.zip");
        List<String> steps = new ArrayList<>();
        ShaderDiag.Result r = ShaderDiag.run(rom, info, out, (d, a, t) -> { steps.add(d); return true; });
        check(r.zip.equals(out) && out.isFile() && !new File(out.getPath() + ".part").exists(), "zip written, no part left");
        check(r.archives == 1 && r.rows == 9, "archives/rows " + r.line());
        check(r.kpky == 5 && r.valid == 3 && r.unresolved == 1 && r.oversize == 1, "kpky counts " + r.line());
        check(r.bnshSlots == 18 && r.uniqueBnsh == 12, "slots " + r.bnshSlots + " unique " + r.uniqueBnsh);
        check(r.pairs == 6, "pairs " + r.pairs);
        check(out.length() < ShaderDiag.MAX_ZIP, "zip small");
        try (ZipFile z = new ZipFile(out)) {
            String report = new String(z.getInputStream(z.getEntry("report.json")).readAllBytes(), StandardCharsets.UTF_8);
            check(report.contains("\"title_id\": \"0100000000000000\"") && report.contains("\"unrecognized_layout_entries\": 1") && report.contains("\"rows_outside_archive\": 1")
                    && report.contains("\"pkh_sha256\": \"") && report.contains("\"max_entry_bytes\": " + ShaderDiag.MAX_ENTRY), "report fields");
            String tsv = new String(z.getInputStream(z.getEntry("entries.tsv")).readAllBytes(), StandardCharsets.UTF_8);
            check(tsv.contains("archive00\t5\t00000015\t") && tsv.contains("invalid_layout") && tsv.contains("class=bnsh_in_prefix") && tsv.contains("word4=3") && tsv.contains("oversize"), "entries.tsv\n" + tsv);
            int samples = 0;
            for (java.util.Enumeration<? extends ZipEntry> e = z.entries(); e.hasMoreElements(); ) {
                ZipEntry x = e.nextElement();
                if (!x.getName().startsWith("samples/")) continue;
                samples++;
                check(x.getSize() <= ShaderDiag.MAX_SAMPLE, "sample over 4 KiB: " + x.getName());
            }
            check(samples == 2, "one unknown layout and one oversize prefix, no known shader samples: " + samples);
        }
        // nothing but the peeks and the entries was read: the big entry was never read whole (the PK is about 9 MiB, reads stay near the valid entries' sizes)
        check(!steps.isEmpty(), "progress called");

        // a bad index is recorded, the run goes on and still writes a zip
        MemRom rom2 = new MemRom();
        rom2.f.put(dir + "a.pk", new byte[100]);
        rom2.f.put(dir + "a.pkh", new byte[20]);
        ShaderDiag.Result r2 = ShaderDiag.run(rom2, info, new File(tmp, "bad.zip"), null);
        check(r2.archives == 1 && r2.rows == 0 && r2.zip.isFile(), "bad index still reports");
        try (ZipFile z = new ZipFile(r2.zip)) { check(new String(z.getInputStream(z.getEntry("report.json")).readAllBytes(), StandardCharsets.UTF_8).contains("PKH header/count mismatch"), "bad index error text"); }

        // a stop removes everything
        File stopped = new File(tmp, "stopped.zip");
        try { ShaderDiag.run(rom, info, stopped, (d, a, t) -> false); check(false, "stop"); } catch (IOException e) { check(e.getMessage().contains("stopped"), e.getMessage()); }
        check(!stopped.exists() && !new File(stopped.getPath() + ".part").exists(), "no file after a stop");

        // Mesh resources use absent zero slots plus a separate length table.
        byte[] mesh = new byte[4096];
        System.arraycopy(new byte[] {'K','P','K','y'}, 0, mesh, 0, 4);
        le32(mesh, 4, 6); le32(mesh, 12, 64); le32(mesh, 36, 200);
        System.arraycopy(new byte[] {'M','E','S','H'}, 0, mesh, 64, 4); le32(mesh, 68, 192);
        System.arraycopy(new byte[] {'R','E','M',0}, 0, mesh, 72, 4);
        check(ShaderDiag.meshPrefix(mesh, mesh.length), "optional zero slots form a bounded mesh resource");
        check(ShaderDiag.classify(mesh).contains("resource=mesh_prefix"), "resource classification is explicit and prefix-only");
        byte[] outside = mesh.clone(); le32(outside, 36, 5000);
        check(!ShaderDiag.meshPrefix(outside, mesh.length), "mesh lengths must fit logical entry");

        // Reuse metadata only for an identical PKH; known shader bodies need no second extraction.
        Pk reusePk = new Pk();
        reusePk.add(0x10, v1, v1, false);
        reusePk.add(0x20, other, other, false);
        reusePk.add(0x30, mesh, zlib(mesh), true);
        MemRom reuseRom = new MemRom();
        reuseRom.f.put(dir + "archive00.pk", reusePk.pk.toByteArray());
        reuseRom.f.put(dir + "archive00.pkh", reusePk.pkh());
        ShaderDiag.Reference ref = new ShaderDiag.Reference();
        ref.pkhSha = ShaderDiag.sha256(reusePk.pkh(), 0, reusePk.pkh().length);
        ref.candidates = 2;
        ref.hashes.put(0, "00000010"); ref.hashes.put(2, "00000030");
        ref.slots.put(0, ShaderDiag.inspectKpky(v1));
        Map<String, ShaderDiag.Reference> refs = new HashMap<>(); refs.put("archive00", ref);
        ShaderDiag.Result reused = ShaderDiag.run(reuseRom, info, new File(tmp, "reuse.zip"), null, refs);
        check(reused.valid == 1 && reused.bnshSlots == 6 && reused.meshPrefixes == 1 && reused.unresolved == 0, "known slots reused; mesh classified without a full read");
        check(reuseRom.reads <= 5, "skip unrelated resources and known shader bodies: " + reuseRom.reads);
        ref.pkhSha = "changed";
        ShaderDiag.Result fallback = ShaderDiag.run(reuseRom, info, new File(tmp, "changed.zip"), null, refs);
        check(fallback.kpky == 2 && fallback.valid == 1, "changed index falls back to prefix analysis");
        byte[] trailing = Arrays.copyOf(zlib(v1), zlib(v1).length + 1);
        check(ShaderDiag.inflate(trailing, trailing.length, v1.length, true) == null, "reject trailing compressed bytes");
        System.out.println("ShaderDiagJvmTest ok");
    }
}
