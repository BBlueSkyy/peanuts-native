package dev.peanuts.build;

import android.app.Activity;
import android.app.AlertDialog;
import dev.nxnative.android.BuildConfig;
import dev.nxnative.android.DlcAssets;
import dev.nxnative.android.DlcStore;
import java.io.File;

/** Checks pending content before launch; a failed check keeps the old installation intact. */
public final class DlcUi {
    private DlcUi() {}
    private static boolean running;

    public static boolean before(Activity activity, String id, File pack, Runnable then) {
        if (running) return true;
        try {
            if (!DlcAssets.needsCheck(DlcStore.dir(activity.getFilesDir(), id), pack, id, BuildConfig.NX_DMSH_VK_CHAIN)) return false;
        } catch (Exception error) {
            new AlertDialog.Builder(activity).setTitle("Installed DLC could not be read").setMessage(error.toString()).setPositiveButton("OK", null).show();
            return true;
        }
        running = true;
        AlertDialog progress = new AlertDialog.Builder(activity).setTitle("Checking installed DLC")
                .setMessage("Checking the additional files and preparing only any shaders they need.").setCancelable(false).create();
        progress.show();
        new Thread(() -> {
            String failure = null;
            try { DlcInstall.refresh(activity.getApplicationContext(), id, pack); }
            catch (Exception | LinkageError error) { failure = error.toString(); }
            String message = failure;
            activity.runOnUiThread(() -> {
                running = false;
                try { progress.dismiss(); } catch (RuntimeException ignored) { /* the activity may have closed */ }
                if (activity.isFinishing() || activity.isDestroyed()) return;
                if (message == null) then.run();
                else new AlertDialog.Builder(activity).setTitle("DLC check stopped").setMessage(message)
                        .setPositiveButton("Retry", (d, w) -> before(activity, id, pack, then)).setNegativeButton("Close", null).show();
            });
        }, "dlc-before-launch").start();
        return true;
    }
}
