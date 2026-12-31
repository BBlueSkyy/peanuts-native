package dev.peanuts.controllers;

import android.content.Context;
import android.os.Build;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.view.InputDevice;

/** Phone and gamepad rumble on API 30, keeping multi-vibrator routing on API 31+. */
public final class Vibrators {
    private Vibrators() {}

    @SuppressWarnings("deprecation")
    public static Vibrator phone(Context c) {
        Vibrator v;
        if (Build.VERSION.SDK_INT >= 31) {
            VibratorManager m = c.getSystemService(VibratorManager.class);
            v = m == null ? null : m.getDefaultVibrator();
        } else v = (Vibrator) c.getSystemService(Context.VIBRATOR_SERVICE);
        return usable(v);
    }

    @SuppressWarnings("deprecation")
    public static Vibrator controller(InputDevice d) {
        if (d == null) return null;
        if (Build.VERSION.SDK_INT >= 31) {
            VibratorManager m = d.getVibratorManager();
            return m == null || m.getVibratorIds().length == 0 ? null : usable(m.getDefaultVibrator());
        }
        return usable(d.getVibrator());
    }

    private static Vibrator usable(Vibrator v) { return v != null && v.hasVibrator() ? v : null; }
}
