package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import java.util.concurrent.atomic.AtomicInteger;

public final class FullScanSourcesJvmTest {
    private static void check(boolean value, String why) { if (!value) throw new AssertionError(why); }
    private static String digest(Path root, Path work, Path pack) throws IOException {
        return FullScanSources.digest(root.toFile(), work.toFile(), pack.toFile(), () -> false);
    }
    private static void rejected(Path root, Path work, Path pack) throws IOException {
        try { digest(root, work, pack); throw new AssertionError("unreadable source accepted"); }
        catch (IOException expected) { /* Missing or unsupported inputs fail closed. */ }
    }
    private static void remove(Path path) throws IOException {
        if (Files.isDirectory(path) && !Files.isSymbolicLink(path)) {
            try (java.nio.file.DirectoryStream<Path> entries = Files.newDirectoryStream(path)) {
                for (Path entry : entries) remove(entry);
            }
        }
        Files.deleteIfExists(path);
    }

    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("full-scan-source-");
        try {
            Path root = Files.createDirectory(temp.resolve("dump"));
            Path work = root.resolve("work"), pack = root.resolve("pack");
            Path one = root.resolve("one.forge"), two = root.resolve("two.forge");
            Files.write(one, new byte[] {1, 2}); Files.write(two, new byte[] {3, 4});
            Files.createDirectories(root.resolve("nested/empty"));
            String original = digest(root, work, pack);
            check(original.equals(digest(root, work, pack)), "unchanged source changed identity");
            Files.createDirectories(work); Files.write(work.resolve("partial"), new byte[] {9});
            Files.createDirectories(pack); Files.write(pack.resolve("library"), new byte[] {8});
            check(original.equals(digest(root, work, pack)), "generated output affected source identity");

            FileTime old = Files.getLastModifiedTime(one);
            Files.write(one, new byte[] {5, 6}); Files.setLastModifiedTime(one, old);
            check(!original.equals(digest(root, work, pack)), "changed bytes with preserved mtime accepted");
            Files.write(one, new byte[] {1, 2}); Files.setLastModifiedTime(one, old);
            check(original.equals(digest(root, work, pack)), "identical source bytes rejected");

            Path replacement = work.resolve("replacement"); Files.write(replacement, new byte[] {7, 8});
            Files.setLastModifiedTime(replacement, old);
            Files.move(replacement, one, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            check(!original.equals(digest(root, work, pack)), "atomic replacement accepted");
            Files.write(one, new byte[] {1, 2});
            Files.delete(two);
            check(!original.equals(digest(root, work, pack)), "deleted source accepted");
            Files.write(two, new byte[] {3, 4});
            Files.move(two, root.resolve("renamed.forge"));
            check(!original.equals(digest(root, work, pack)), "renamed source accepted");
            Files.move(root.resolve("renamed.forge"), two);
            Files.delete(root.resolve("nested/empty"));
            check(!original.equals(digest(root, work, pack)), "removed directory accepted");
            Files.createDirectory(root.resolve("nested/empty"));
            check(original.equals(digest(root, work, pack)), "restored source inventory differs");

            Path link = root.resolve("linked.forge"); Files.createSymbolicLink(link, one);
            rejected(root, work, pack); Files.delete(link);
            Path rootLink = temp.resolve("dump-link"); Files.createSymbolicLink(rootLink, root);
            rejected(rootLink, work, pack); Files.delete(rootLink);
            rejected(root, root, pack);

            // Mutate the directory while the real production reader hashes a file.
            AtomicInteger calls = new AtomicInteger();
            try {
                FullScanSources.digest(root.toFile(), work.toFile(), pack.toFile(), () -> {
                    if (calls.incrementAndGet() == 4) {
                        try { Files.write(root.resolve("late.forge"), new byte[] {1}); }
                        catch (IOException e) { throw new RuntimeException(e); }
                    }
                    return false;
                });
                throw new AssertionError("source change during traversal accepted");
            } catch (IOException expected) { /* The before/after inventory differs. */ }
            Files.deleteIfExists(root.resolve("late.forge"));
            calls.set(0);
            try {
                FullScanSources.digest(root.toFile(), work.toFile(), pack.toFile(), () -> {
                    if (calls.incrementAndGet() == 5) {
                        try {
                            Path changed = work.resolve("changed");
                            Files.write(changed, new byte[] {7, 8});
                            Files.setLastModifiedTime(changed, Files.getLastModifiedTime(one));
                            Files.move(changed, one, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
                        } catch (IOException e) { throw new RuntimeException(e); }
                    }
                    return false;
                });
                throw new AssertionError("replacement during file read accepted");
            } catch (IOException expected) { /* A descriptor for the old inode cannot bless the replacement. */ }
            try {
                FullScanSources.digest(root.toFile(), work.toFile(), pack.toFile(), () -> true);
                throw new AssertionError("cancellation ignored");
            } catch (InterruptedIOException expected) { /* No completed receipt on cancellation. */ }

            Path nup = temp.resolve("game.nup"); Files.write(nup, new byte[] {1, 2, 3});
            String nupHash = digest(nup, work, pack);
            FileTime time = Files.getLastModifiedTime(nup); Files.write(nup, new byte[] {3, 2, 1}); Files.setLastModifiedTime(nup, time);
            check(!nupHash.equals(digest(nup, work, pack)), "changed NUP accepted");
            Files.delete(nup); rejected(nup, work, pack);
            System.out.println("full-scan source identity cases passed");
        } finally { remove(temp); }
    }
}
