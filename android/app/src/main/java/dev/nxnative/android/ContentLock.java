package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.util.concurrent.locks.ReentrantLock;

/** A reservation, not a busy check. Shared by builds and DLC transactions, including other app processes. */
public final class ContentLock implements AutoCloseable {
    private static final ReentrantLock LOCAL = new ReentrantLock(true);
    private static volatile Thread owner;
    private final RandomAccessFile file;
    private final FileLock lock;

    private ContentLock(RandomAccessFile f, FileLock l) { file = f; lock = l; }

    /** Worker threads only. A nested Prepare on the build's thread shares its reservation. */
    public static ContentLock acquire(File files) throws IOException {
        try { LOCAL.lockInterruptibly(); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new IOException("Content operation cancelled while waiting", e); }
        if (LOCAL.getHoldCount() > 1) return new ContentLock(null, null);
        RandomAccessFile f = null;
        try {
            if (!files.isDirectory() && !files.mkdirs()) throw new IOException("Cannot create content storage");
            f = new RandomAccessFile(new File(files, "content.lock"), "rw");
            FileLock lock = f.getChannel().lock();
            owner = Thread.currentThread();
            return new ContentLock(f, lock);
        } catch (IOException | RuntimeException e) {
            if (f != null) try { f.close(); } catch (IOException ignored) { }
            LOCAL.unlock();
            throw e;
        }
    }

    public static boolean ownedBy(Thread thread) { return thread != null && owner == thread; }

    /** Launch must never block the UI behind a long Prepare or installation. */
    public static ContentLock tryAcquire(File files) throws IOException {
        if (!LOCAL.tryLock()) throw new IOException("Content is being changed. Wait for the current operation, then launch again.");
        if (LOCAL.getHoldCount() > 1) return new ContentLock(null, null);
        RandomAccessFile f = null;
        try {
            f = new RandomAccessFile(new File(files, "content.lock"), "rw");
            FileLock l = f.getChannel().tryLock();
            if (l == null) throw new IOException("Content is being changed. Launch again when it finishes.");
            owner = Thread.currentThread();
            return new ContentLock(f, l);
        } catch (IOException | RuntimeException e) {
            if (f != null) try { f.close(); } catch (IOException ignored) { }
            LOCAL.unlock(); throw e;
        }
    }

    @Override public void close() throws IOException {
        try { if (lock != null) lock.release(); }
        finally { try { if (file != null) file.close(); } finally { if (LOCAL.getHoldCount() == 1) owner = null; LOCAL.unlock(); } }
    }
}
