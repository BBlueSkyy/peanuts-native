package dev.peanuts.build;

import android.content.Context;
import dev.nxnative.android.ContentLock;
import dev.nxnative.android.DlcAssets;
import dev.nxnative.android.DlcContainers;
import dev.nxnative.android.DlcStore;
import dev.peanuts.PeanutsPrefs;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;

/** Verified immutable containers plus one atomic manifest. No prepared game is modified. */
public final class DlcInstall {
    private DlcInstall() {}

    public static int install(Context c, String id, File game, File pack, List<File> sources, FileChoice take) throws Exception {
        try (ContentLock reservation = ContentLock.acquire(c.getFilesDir())) {
            if (dev.peanuts.pack.PackImport.busy(id)) throw new IOException("Finish importing the game's pack first");
            File dir = DlcStore.dir(c.getFilesDir(), id);
            Map<Integer,String> entries = DlcStore.read(dir);
            Set<Integer> existing = DlcContainers.embedded(game, pack, id);
            for (Map.Entry<Integer,String> e : entries.entrySet()) {
                if (DlcStore.REMOVED.equals(e.getValue())) existing.remove(e.getKey());
                else {
                    try {
                        if (DlcContainers.indices(new File(dir, e.getValue()), id, true).contains(e.getKey())) existing.add(e.getKey());
                        else existing.remove(e.getKey());
                    } catch (IOException | RuntimeException broken) { existing.remove(e.getKey()); }
                }
            }
            if (Importer.keys(PeanutsPrefs.keysFile(c)) != 0) throw new IOException("Cannot load keys: " + Importer.lastError());
            Set<Integer> expected = new TreeSet<>();
            List<File> inputs = new ArrayList<>();
            for (File f : sources) {
                if (!BuildRequest.isDlcFile(f)) throw new IOException("DLC file missing or unsupported: " + f.getName());
                org.json.JSONArray titles = new org.json.JSONArray(Importer.probe(f));
                Set<Integer> ids = new TreeSet<>();
                for (int j = 0; j < titles.length(); j++) {
                    org.json.JSONObject t = titles.getJSONObject(j);
                    String tid = t.optString("title_id");
                    if (t.optInt("kind", -1) != 2 || !id.equalsIgnoreCase(t.optString("app_id")) || !tid.matches("[0-9a-fA-F]{16}"))
                        throw new IOException("Not a DLC-only dump for this game: " + f.getName());
                    int index = DlcStore.index(id, Long.parseUnsignedLong(tid, 16));
                    if (index < 0) throw new IOException("Invalid DLC title ID: " + tid);
                    if (take.dlc(tid)) ids.add(index);
                }
                ids.removeAll(existing);
                if (!ids.isEmpty() && !inputs.contains(f)) { inputs.add(f); expected.addAll(ids); }
            }
            if (inputs.isEmpty()) return 0;
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot create DLC folder");
            File out = new File(dir, "dlc-" + UUID.randomUUID() + ".nup");
            boolean committed = false;
            try {
                List<String> excluded = new ArrayList<>(take.without);
                long app = Long.parseUnsignedLong(id, 16);
                for (int i : existing) excluded.add(String.format(java.util.Locale.ROOT, "%016X", app + 0x1000L + i));
                FileChoice selected = new FileChoice(FileChoice.NONE, excluded);
                Importer.cancel(false);
                if (Importer.writeNup(out, inputs, id, selected, (step, done, total) -> {}) != 0)
                    throw new IOException("DLC import failed: " + Importer.lastError());
                if (!DlcContainers.indices(out, id, true).equals(expected)) throw new IOException("Imported DLC titles do not match the selected dumps");
                try (java.io.RandomAccessFile sync = new java.io.RandomAccessFile(out, "rw")) { sync.getFD().sync(); }
                if (pack != null && new File(pack, "pack.tsv").isFile()) DlcProcessor.check(c, id, pack, out);
                for (int i : expected) entries.put(i, out.getName());
                DlcStore.write(dir, entries);
                committed = true;
                return expected.size();
            } finally {
                // A process ending before the index rename leaves only an unreferenced file.
                if (!committed) out.delete();
            }
        }
    }

    public static void remove(Context c, String id, int index) throws IOException {
        try (ContentLock reservation = ContentLock.acquire(c.getFilesDir())) {
            DlcStore.remove(DlcStore.dir(c.getFilesDir(), id), index);
        }
    }

    /** DLC installed before Prepare and APK/game updates converge here before the next launch. */
    public static void refresh(Context c, String id, File pack) throws Exception {
        try (ContentLock reservation = ContentLock.acquire(c.getFilesDir())) {
            File dir = DlcStore.dir(c.getFilesDir(), id);
            String stamp = DlcAssets.fingerprint(pack, DlcContainers.library(pack, id), dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN);
            for (String name : new java.util.LinkedHashSet<>(DlcStore.read(dir).values()))
                if (!DlcStore.REMOVED.equals(name) && !DlcAssets.current(DlcStore.assets(dir, name), stamp, dev.nxnative.android.BuildConfig.NX_DMSH_VK_CHAIN))
                    DlcProcessor.check(c, id, pack, new File(dir, name));
        }
    }
}
