package dev.peanuts.build;

import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/** GOD EATER 3's opt-in, read-only shader analysis. No game process, saves or NUP. */
public final class Ge3Inputs {
    public static final String TITLE = "01001C700873E000";
    private Ge3Inputs() {}
    public static boolean offered(String id) { return TITLE.equalsIgnoreCase(id); }

    public static final class Selection {
        public File base, update;
        public long version;
        public List<File> files() {
            List<File> out = new ArrayList<>();
            out.add(base);
            if (update != null && !update.equals(base)) out.add(update);
            return out;
        }
    }

    /** CNMT identity/version checked by the existing native importer, never by filenames. */
    public static Selection select(List<File> inputs, long wanted) throws IOException {
        Selection s = new Selection();
        long newest = 0;
        try {
            for (File f : inputs) {
                if (f == null || !f.isFile()) throw new IOException("Choose the original base NSP/XCI and update 2.5.1 in the game's Build page.");
                String text = dev.peanuts.importer.Native.probe(f.getPath());
                if (text == null) throw new IOException("The importer could not identify a selected file. Check your files and keys in Settings.");
                JSONArray titles = new JSONArray(text);
                for (int i = 0; i < titles.length(); i++) {
                    JSONObject t = titles.getJSONObject(i);
                    if (!TITLE.equalsIgnoreCase(t.optString("app_id")))
                        throw new IOException("Choose files belonging only to GOD EATER 3.");
                    int kind = t.optInt("kind", -1);
                    if (kind == 0) s.base = f;
                    if (kind == 1 && (wanted == FileChoice.ANY || t.optLong("version") == wanted)) {
                        long v = t.optLong("version");
                        if (v > newest) { newest = v; s.update = f; }
                    }
                }
            }
            if (s.base == null) throw new IOException("The GOD EATER 3 base game is required.");
            if (wanted > 0 && s.update == null) throw new IOException("Select GOD EATER 3 update 2.5.1 (v720896).");
            if (newest != 0 && newest != 720896) throw new IOException("Shader diagnostics currently support base 1.0.0 and update 2.5.1 (v720896).");
            s.version = newest;
            if (!NspDirect.canDirect(s.files())) throw new IOException("Select uncompressed NSP/XCI files for direct analysis.");
            // Both the native RomFS spec and ExeFS extractor take the newest update in each input.
            // Refuse a mixed file whose contents would override the page's selected version.
            for (File f : s.files()) {
                JSONArray titles = new JSONArray(dev.peanuts.importer.Native.probe(f.getPath()));
                for (int i = 0; i < titles.length(); i++) {
                    JSONObject t = titles.getJSONObject(i);
                    if (t.optInt("kind", -1) == 1 && t.optLong("version") > s.version)
                        throw new IOException("A selected file contains a newer update than the chosen version. Choose separate base and update NSP/XCI files.");
                }
            }
            return s;
        } catch (IOException e) { throw e; }
        catch (Exception | LinkageError e) { throw new IOException("The native importer could not read the selected files.", e); }
    }
}
