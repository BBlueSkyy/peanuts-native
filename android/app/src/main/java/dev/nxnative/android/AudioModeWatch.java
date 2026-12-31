package dev.nxnative.android;

import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import java.util.function.IntConsumer;

/** Audio mode changes without phone-state permissions; API 30 samples only while the game owns this watch. */
final class AudioModeWatch implements Runnable {
    private final AudioManager audio;
    private final Handler ui;
    private final IntConsumer changed;
    private final Runnable stop;
    private int last;
    private boolean closed;

    AudioModeWatch(AudioManager audio, Handler ui, IntConsumer changed) {
        this.audio = audio; this.ui = ui; this.changed = changed;
        last = audio.getMode();
        if (Build.VERSION.SDK_INT >= 31) stop = modern(audio, ui, changed);
        else { stop = null; ui.postDelayed(this, 250); }
        changed.accept(last);
    }

    @android.annotation.TargetApi(31)
    private static Runnable modern(AudioManager audio, Handler ui, IntConsumer changed) {
        AudioManager.OnModeChangedListener listener = changed::accept;
        audio.addOnModeChangedListener(command -> ui.post(command), listener);
        return () -> audio.removeOnModeChangedListener(listener);
    }

    @Override public void run() {
        if (closed) return;
        int mode = audio.getMode();
        if (mode != last) { last = mode; changed.accept(mode); }
        ui.postDelayed(this, 250);
    }

    void close() { closed = true; ui.removeCallbacks(this); if (stop != null) stop.run(); }
}
