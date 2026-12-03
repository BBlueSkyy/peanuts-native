// PEANUTS: exercise the production full-scan cache and its UI/worker boundary.
package dev.nxnative.android;

import java.io.File;
import java.io.RandomAccessFile;
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

final class FullScanCacheJvmTest {
    private static Object field(String name) throws Exception {
        Field f = ShaderLibs.FullScanLibrary.class.getDeclaredField(name); f.setAccessible(true); return f.get(null);
    }
    private static Object current() throws Exception {
        Map<?, ?> checked = (Map<?, ?>) field("CHECKED");
        synchronized (checked) { return checked.values().iterator().next(); }
    }
    private static void check(boolean ok, String message) { if (!ok) throw new AssertionError(message); }
    static void run(File pack, String title) throws Exception {
        ShaderLibs.FullScanLibrary.uiThread(Thread.currentThread());
        CountDownLatch started = new CountDownLatch(1), release = new CountDownLatch(1);
        ((ExecutorService) field("CHECKS")).execute(() -> {
            started.countDown(); try { release.await(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        });
        check(started.await(5, TimeUnit.SECONDS), "worker did not start");
        AtomicReference<String> result = new AtomicReference<>("not completed");
        long begin = System.nanoTime();
        for (int i = 0; i < 20; i++) check(ShaderLibs.FullScanLibrary.PENDING.equals(Pack.libraryProblem(pack, title)), "UI must not authorize unchecked bytes");
        long pendingNs = System.nanoTime() - begin;
        Object initial = current();
        Thread waiter = new Thread(() -> result.set(Pack.libraryProblem(pack, title)));
        waiter.start(); release.countDown(); waiter.join(15000);
        check(!waiter.isAlive() && result.get() == null, "valid library did not authorize Play: " + result.get());
        check(initial == current(), "UI and service duplicated validation");
        begin = System.nanoTime();
        for (int i = 0; i < 100; i++) check(Pack.libraryProblem(pack, title) == null, "unchanged generation lost trust");
        long cachedNs = System.nanoTime() - begin;
        check(initial == current(), "unchanged generation was rehashed");
        File lib = Pack.libraryOf(pack); check(lib != null, "missing fixture");
        byte[] original = Files.readAllBytes(lib.toPath()); FileTime modified = Files.getLastModifiedTime(lib.toPath());
        try (RandomAccessFile out = new RandomAccessFile(lib, "rw")) { out.seek(original.length - 1); out.write(original[original.length - 1] ^ 1); }
        Files.setLastModifiedTime(lib.toPath(), modified);
        check(ShaderLibs.FullScanLibrary.PENDING.equals(Pack.libraryProblem(pack, title)), "same-size/mtime corruption reused trust");
        Object corrupt = current(); check(corrupt != initial, "ctime change ignored");
        check(blocking(pack, title) != null, "corrupt payload authorized Play");
        Files.write(lib.toPath(), original); Files.setLastModifiedTime(lib.toPath(), modified);
        check(blocking(pack, title) == null, "restored bytes not revalidated");
        Object restored = current();
        File replacement = new File(lib.getParentFile(), "replacement.tmp");
        Files.write(replacement.toPath(), original); Files.setLastModifiedTime(replacement.toPath(), modified);
        Files.move(replacement.toPath(), lib.toPath(), StandardCopyOption.REPLACE_EXISTING);
        check(blocking(pack, title) == null && current() != restored, "replacement reused old inode trust");
        for (String name : new String[] {"inputs.tsv", "full-scan.tsv", "full-profile/shader_map.tsv", "full-profile/profile.rows"}) {
            File file = new File(lib.getParentFile(), name); byte[] before = Files.readAllBytes(file.toPath()); FileTime time = Files.getLastModifiedTime(file.toPath());
            byte[] damaged = before.clone(); damaged[0] ^= 1; Files.write(file.toPath(), damaged); Files.setLastModifiedTime(file.toPath(), time);
            check(blocking(pack, title) != null, "corrupt evidence authorized Play: " + name);
            Files.write(file.toPath(), before); check(blocking(pack, title) == null, "restored evidence did not validate: " + name);
        }
        File absent = new File(lib.getParentFile(), "full-profile/dual_want.tsv");
        Files.write(absent.toPath(), new byte[]{1}); check(blocking(pack, title) != null, "new optional input ignored"); Files.delete(absent.toPath());
        check(blocking(pack, title) == null, "removed unexpected input not revalidated");
        check(java.util.Arrays.equals(original, Files.readAllBytes(lib.toPath())), "compiled shaders changed");
        ShaderLibs.FullScanLibrary.uiThread(null);
        System.out.printf(java.util.Locale.ROOT, "cache: 20 pending calls %.2f ms; 100 cached calls %.2f ms; one shared validation; mutation checks passed%n", pendingNs / 1e6, cachedNs / 1e6);
    }
    private static String blocking(File pack, String title) throws Exception {
        AtomicReference<String> result = new AtomicReference<>("not completed");
        Thread worker = new Thread(() -> result.set(Pack.libraryProblem(pack, title))); worker.start(); worker.join(15000);
        check(!worker.isAlive(), "validation did not finish"); return result.get();
    }
}
