package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;
import android.os.Binder;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.RemoteException;
import android.os.ResultReceiver;
import java.lang.ref.WeakReference;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

/** PEANUTS: process-death-gated index-zero relaunch, with binary launch data. */
public final class ProgramRelaunch extends Activity {
    private static final String PARAM = "program_launch_parameter", PREVIOUS = "program_previous_index";
    private static WeakReference<GameActivity> game = new WeakReference<>(null);
    private static final Binder lifetime = new Binder();
    private Intent next;
    private IBinder oldProcess;
    private IBinder.DeathRecipient death;
    private boolean launched;

    static void install(GameActivity activity) { game = new WeakReference<>(activity); }

    // Called only by the shim's ordinary Java bridge thread, never a guest thread.
    public static boolean request(int previous, byte[] parameter) {
        GameActivity activity = game.get();
        if (activity == null || previous != 0 || parameter == null || parameter.length > 0x1000) return false;
        CountDownLatch accepted = new CountDownLatch(1);
        AtomicBoolean ok = new AtomicBoolean();
        ResultReceiver ack = new ResultReceiver(new Handler(Looper.getMainLooper())) {
            @Override protected void onReceiveResult(int code, Bundle data) { ok.set(code == 1); accepted.countDown(); }
        };
        Intent again = new Intent(activity.getIntent()).setClass(activity, GameActivity.class)
                .putExtra(PARAM, parameter).putExtra(PREVIOUS, previous);
        Bundle b = new Bundle(); b.putBinder("lifetime", lifetime);
        Intent broker = new Intent(activity, ProgramRelaunch.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("next", again).putExtra("ack", ack).putExtras(b);
        activity.runOnUiThread(() -> {
            try { activity.startActivity(broker); }
            catch (RuntimeException e) { accepted.countDown(); }
        });
        try { accepted.await(); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); return false; }
        if (ok.get()) ExitWatch.stopped();
        return ok.get();
    }

    static void environment(Intent intent, List<String> env) {
        byte[] parameter = intent.getByteArrayExtra(PARAM);
        // Fresh HOME starts cannot inherit launch data from another title/run.
        env.removeIf(s -> s.startsWith("DM_LAUNCH_PARAM_HEX=") || s.startsWith("DM_PREV_PROGRAM="));
        if (parameter != null && parameter.length <= 0x1000 && intent.getIntExtra(PREVIOUS, -1) == 0) {
            StringBuilder hex = new StringBuilder(parameter.length * 2);
            for (byte value : parameter) { int v = value & 255; hex.append(Character.forDigit(v >>> 4, 16)).append(Character.forDigit(v & 15, 16)); }
            env.add("DM_LAUNCH_PARAM_HEX=" + hex); env.add("DM_PREV_PROGRAM=0");
        }
        intent.removeExtra(PARAM); intent.removeExtra(PREVIOUS);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Intent incoming = getIntent();
        ResultReceiver ack = incoming.getParcelableExtra("ack");
        next = incoming.getParcelableExtra("next");
        oldProcess = incoming.getExtras() == null ? null : incoming.getExtras().getBinder("lifetime");
        if (next == null || next.getComponent() == null || !getPackageName().equals(next.getComponent().getPackageName())
                || !GameActivity.class.getName().equals(next.getComponent().getClassName()) || oldProcess == null) {
            if (ack != null) ack.send(0, Bundle.EMPTY); finish(); return;
        }
        death = () -> runOnUiThread(this::launchAfterDeath);
        try {
            oldProcess.linkToDeath(death, 0);
            if (ack != null) ack.send(1, Bundle.EMPTY);
        } catch (RemoteException e) { launchAfterDeath(); }
    }

    private void launchAfterDeath() {
        if (launched) return;
        launched = true;
        // Binder death means the kernel has closed the old save descriptors and
        // destroyed its mappings, threads, audio and GPU context. No timed retry.
        // Clear the dead singleTask activity record so onCreate receives the new
        // binary parameter instead of the previous run's original intent.
        startActivity(next.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
        finish();
    }

    @Override protected void onDestroy() {
        if (oldProcess != null && death != null) {
            try { oldProcess.unlinkToDeath(death, 0); }
            catch (java.util.NoSuchElementException ignored) { /* already dead */ }
        }
        super.onDestroy();
    }
}
