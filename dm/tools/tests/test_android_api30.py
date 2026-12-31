"""API 30 launcher regression gate. JVM tests simulate API paths, not an Android device.

In CI, ANDROID_HOME enables lint at 30/31/32/33, PN_STAGE enables the native
Prepare dependency audit against API 30 (including Python extension modules).
The inherited API 31 tests retain receiver isolation and stream coverage.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from dm.tools.tests.test_android_api31 import Api31, APP, SRC, sdk_dir


class Api30(Api31):
    MIN_SDK = 30

    @unittest.skipIf(os.environ.get('PN_SKIP_LINT') == '1', 'PN_SKIP_LINT=1')
    @unittest.skipUnless(sdk_dir() and shutil.which('java'), 'no Android SDK or JDK')
    def test_lint_new_api(self):
        for sdk in (30, 32, 33):  # API 31 runs in Api31, imported above
            with self.subTest(min_sdk=sdk):
                self.MIN_SDK = sdk
                super().test_lint_new_api()
        self.MIN_SDK = 30

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_vibrator_api_paths(self):
        """Execute the real adapter with platform fakes that reject API 31 calls on API 30."""
        files = {
            'android/os/Build.java': 'package android.os; public class Build { public static class VERSION { public static int SDK_INT; } }',
            'android/os/Vibrator.java': 'package android.os; public class Vibrator { public boolean present = true; public boolean hasVibrator() { return present; } }',
            'android/os/VibratorManager.java': '''package android.os; public class VibratorManager {
                public Vibrator v = new Vibrator(); public int[] ids = {1};
                static void modern() { if (Build.VERSION.SDK_INT < 31) throw new AssertionError("API 31 called"); }
                public Vibrator getDefaultVibrator() { modern(); return v; }
                public int[] getVibratorIds() { modern(); return ids; }
            }''',
            'android/content/Context.java': '''package android.content; import android.os.*; public class Context {
                public static final String VIBRATOR_SERVICE = "vibrator";
                public Vibrator legacy = new Vibrator(); public VibratorManager manager = new VibratorManager();
                public Object getSystemService(String name) { return legacy; }
                public <T> T getSystemService(Class<T> type) {
                    if (Build.VERSION.SDK_INT < 31) throw new AssertionError("API 31 class requested");
                    return type.cast(manager);
                }
            }''',
            'android/view/InputDevice.java': '''package android.view; import android.os.*; public class InputDevice {
                public Vibrator legacy = new Vibrator(); public VibratorManager manager = new VibratorManager();
                public Vibrator getVibrator() { return legacy; }
                public VibratorManager getVibratorManager() {
                    if (Build.VERSION.SDK_INT < 31) throw new AssertionError("API 31 called"); return manager;
                }
            }''',
            'Check.java': '''import android.os.*; import android.content.Context; import android.view.InputDevice;
                import dev.peanuts.controllers.Vibrators;
                public class Check {
                    static void check(boolean b) { if (!b) throw new AssertionError(); }
                    public static void main(String[] a) {
                        for (int sdk : new int[] {30,31,32,33,36}) {
                            Build.VERSION.SDK_INT = sdk; Context c = new Context(); InputDevice d = new InputDevice();
                            check(Vibrators.phone(c) == (sdk == 30 ? c.legacy : c.manager.v));
                            check(Vibrators.controller(d) == (sdk == 30 ? d.legacy : d.manager.v));
                            check(Vibrators.controller(null) == null);
                            d.legacy.present = false; d.manager.ids = new int[0];
                            check(Vibrators.controller(d) == null);
                            c.legacy.present = false; c.manager.v.present = false;
                            check(Vibrators.phone(c) == null);
                            c.legacy = null; c.manager = null;
                            check(Vibrators.phone(c) == null);
                        }
                        System.out.println("vibrator routing API 30/31/32/33/36 passed");
                    }
                }''',
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, code in files.items():
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code)
            sources = [str(p) for p in root.rglob('*.java')]
            sources.append(str(SRC / 'main/java/dev/peanuts/controllers/Vibrators.java'))
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(root / 'classes'), *sources], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(['java', '-cp', str(root / 'classes'), 'Check'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_audio_mode_api_paths(self):
        files = {
            'android/annotation/TargetApi.java': 'package android.annotation; public @interface TargetApi { int value(); }',
            'android/os/Build.java': 'package android.os; public class Build { public static class VERSION { public static int SDK_INT; } }',
            'android/os/Handler.java': '''package android.os; public class Handler {
                public Runnable pending;
                public boolean postDelayed(Runnable r, long delay) { pending = r; return true; }
                public boolean post(Runnable r) { r.run(); return true; }
                public void removeCallbacks(Runnable r) { if (pending == r) pending = null; }
            }''',
            'android/media/AudioManager.java': '''package android.media; import android.os.Build;
                import java.util.concurrent.Executor; public class AudioManager {
                public interface OnModeChangedListener { void onModeChanged(int mode); }
                public int mode; public OnModeChangedListener listener; public Executor executor;
                public int getMode() { return mode; }
                static void modern() { if (Build.VERSION.SDK_INT < 31) throw new AssertionError("API 31 called"); }
                public void addOnModeChangedListener(Executor e, OnModeChangedListener l) { modern(); listener=l; executor=e; }
                public void removeOnModeChangedListener(OnModeChangedListener l) { modern(); if(listener==l) listener=null; }
                public void change(int m) { mode=m; if(listener!=null) executor.execute(() -> listener.onModeChanged(m)); }
            }''',
            'dev/nxnative/android/AudioModeCheck.java': '''package dev.nxnative.android;
                import android.os.*; import android.media.AudioManager; import java.util.*;
                public class AudioModeCheck {
                    static void check(boolean b) { if(!b) throw new AssertionError(); }
                    public static void main(String[] args) {
                        for (int sdk : new int[] {30,31,32,33,36}) {
                            Build.VERSION.SDK_INT=sdk; AudioManager a=new AudioManager(); Handler h=new Handler();
                            List<Integer> got=new ArrayList<>(); AudioModeWatch w=new AudioModeWatch(a,h,got::add);
                            check(got.equals(List.of(0)));
                            a.change(2); if(sdk==30) { check(a.listener==null); h.pending.run(); }
                            check(got.equals(List.of(0,2)));
                            if(sdk==30) { h.pending.run(); check(got.equals(List.of(0,2))); }
                            a.change(0); if(sdk==30) h.pending.run(); check(got.equals(List.of(0,2,0)));
                            w.close(); check(h.pending==null && a.listener==null);
                            a.change(3); w.run(); check(got.equals(List.of(0,2,0)));
                        }
                    }
                }''',
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, code in files.items():
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code)
            sources = [str(p) for p in root.rglob('*.java')]
            sources.append(str(SRC / 'main/java/dev/nxnative/android/AudioModeWatch.java'))
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', str(root / 'classes'), *sources], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(['java', '-cp', str(root / 'classes'), 'dev.nxnative.android.AudioModeCheck'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
