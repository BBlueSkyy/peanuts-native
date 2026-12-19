package dev.nxnative.android;

import java.io.File;
import java.nio.file.Path;

/** Private app pack paths recorded in a job beside the game, which another app can resume. */
final class JobPackPaths {
    private JobPackPaths() {}

    /** Only the exact app-managed Android/data layout, never a custom/shared pack folder. No access to the other app's files is attempted. */
    static boolean foreignAppPack(File pack, String packageName, String titleId) {
        Path p = pack.getAbsoluteFile().toPath().normalize();
        int n = p.getNameCount();
        return n >= 6 && p.getName(n - 6).toString().equals("Android")
                && p.getName(n - 5).toString().equals("data")
                && !p.getName(n - 4).toString().equals(packageName)
                && p.getName(n - 3).toString().equals("files")
                && p.getName(n - 2).toString().equals("packs")
                && p.getName(n - 1).toString().equals(titleId);
    }
}
