package dev.peanuts.build;

import android.content.Context;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.List;

/** APK metadata access without starting or unpacking the Python packer. */
public final class PartialShaderAssets {
    private PartialShaderAssets() {}
    public static void install(Context context) {
        Context app = context.getApplicationContext();
        PartialShaderLibrary.install(new PartialShaderLibrary.Sources() {
            @Override public PartialShaderLibrary.Inputs baseline(String id) throws IOException {
                if (!id.matches("[0-9A-F]{16}")) throw new IOException("invalid title ID");
                return name -> {
                    try { return app.getAssets().open("partial-profiles/" + id + "/" + name); }
                    catch (FileNotFoundException e) { return null; }
                };
            }
            @Override public List<File> legacyProfiles(File pack, String id) throws IOException {
                // Old builds left the full derived profile in the completed job's
                // work directory, even after deleting split/lib/results. Only jobs
                // naming this exact pack and title are candidates.
                return dev.nxnative.android.PartialShaderJobs.profiles(app, pack, id);
            }
        });
        dev.nxnative.android.PartialShaderJobs.install();
    }
}
