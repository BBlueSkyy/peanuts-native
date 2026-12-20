package dev.peanuts.build;

import android.content.Context;

import dev.peanuts.importer.Native;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Prepare's shader diagnostic for a game whose profile is still "bring-up" and whose game files are read directly (an NSP/XCI base with its update, chosen in the
 * library as for any game): {@link ShaderDiag} reads the .pk/.pkh archives of their RomFS through the importer's direct reader (BKTR applied, no copy of any
 * archive) and writes {@link #ZIP}, a few hundred KB, into the game's work folder; Share build log then carries it (BuildLogBundle.Zip#diag). Nothing is
 * translated and no shader library is made: this is the evidence a game's shader reader is written from.
 */
public final class ShaderDiagRun {
    /** The diagnostic's file in the work folder, and in the Share build log bundle under shader-diag/ */
    public static final String ZIP = "shader-diag.zip";
    /** The free space the diagnostic wants in the work folder: its zip is at most ShaderDiag.MAX_ZIP, the rest is margin for the temporary file */
    static final long MIN_FREE = 32L << 20;

    private ShaderDiagRun() {}

    /** A bring-up profile read directly from NSP/XCI files: the only games it runs for (a finished game profile never gets it) */
    static boolean wanted(String profileStatus, File dump) {
        return "bring-up".equals(profileStatus) && dump != null && NspDirect.isDirect(dump);
    }

    /** The diagnostic's zip is there and is newer than the game files' manifest, so the same files are not read again */
    static boolean fresh(File work, File dump) {
        File z = new File(work, ZIP);
        return z.isFile() && z.length() > 0 && z.lastModified() >= new File(dump, NspDirect.MANIFEST).lastModified();
    }

    /** The Android side of {@link ShaderDiag.Rom}: one native handle, paths resolved once from the listing */
    private static final class NativeRom implements ShaderDiag.Rom {
        final long h;
        final Map<String, long[]> index = new HashMap<>();   // path → {index, size}
        NativeRom(long h) { this.h = h; }
        @Override public List<String> files(String suffix) throws IOException {
            String[] l = Native.romfsFiles(h, suffix);
            if (l == null) throw new IOException("cannot list the game's files: " + Native.lastError());
            List<String> out = new ArrayList<>();
            for (String s : l) {
                String[] f = s.split("\t");
                if (f.length != 3) continue;
                try { index.put(f[0], new long[] {Long.parseLong(f[1]), Long.parseLong(f[2])}); out.add(f[0]); } catch (NumberFormatException e) { /* skipped */ }
            }
            return out;
        }
        private long[] at(String path) throws IOException {
            long[] i = index.get(path);
            if (i != null) return i;
            // a path the listing of another suffix did not hold (the .pk beside a .pkh): the listing of its own suffix
            String[] l = Native.romfsFiles(h, path.substring(path.lastIndexOf('.')));
            if (l != null) for (String s : l) { String[] f = s.split("\t"); if (f.length == 3 && f[0].equals(path)) { i = new long[] {Long.parseLong(f[1]), Long.parseLong(f[2])}; index.put(path, i); return i; } }
            return null;
        }
        @Override public long size(String path) throws IOException { long[] i = at(path); return i == null ? -1 : i[1]; }
        @Override public byte[] read(String path, long off, int len) throws IOException {
            long[] i = at(path);
            if (i == null) throw new IOException(path + ": not in the game's files");
            byte[] b = Native.romfsRead(h, i[0], off, len);
            if (b == null) throw new IOException(path + " at " + off + ": " + Native.lastError());
            return b;
        }
    }

    /**
     * Runs the diagnostic for the direct game files in dump and writes work/{@link #ZIP}. Blocking: the build service's worker calls it.
     * progress: percent 0-100 and a line for the card; returning false stops it.
     */
    public static ShaderDiag.Result run(Context c, File dump, File work, String titleId, java.util.function.BiPredicate<Integer, String> progress) throws IOException {
        if (!work.isDirectory() && !work.mkdirs()) throw new IOException("Cannot make the work folder.");
        if (work.getUsableSpace() < MIN_FREE) throw new IOException("Not enough free space for the diagnostic: " + BuildLogBundle.size(work.getUsableSpace()) + " free.");
        NspDirect.Manifest m = NspDirect.read(dump);
        File keys = new File(new File(c.getFilesDir(), "keys"), "prod.keys");
        if (!keys.isFile()) throw new IOException("Add your keys first in Settings › Console, then build.");
        if (Native.keys(keys.getPath()) != 0) throw new IOException("The keys could not be loaded: " + Native.lastError());
        long h = Native.romfsOpen(NspDirect.toNativeSpec(m.romfsSpec()));
        if (h == 0) throw new IOException("The game's files cannot be read: " + Native.lastError());
        try {
            Map<String, String> info = new LinkedHashMap<>();
            info.put("title_id", m.titleId);
            info.put("update_version", String.valueOf(m.version));
            ShaderDiag.Result r = ShaderDiag.run(new NativeRom(h), info, new File(work, ZIP), (detail, done, total) -> {
                int pct = total <= 0 ? 0 : (int) Math.min(100, done * 100 / total);
                return progress == null || progress.test(pct, detail);
            });
            return r;
        } finally {
            Native.romfsClose(h);
        }
    }
}
