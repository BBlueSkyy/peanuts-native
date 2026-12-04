package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InterruptedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.function.BooleanSupplier;

/** A worker-only digest of the source file set and bytes, excluding generated outputs. */
final class FullScanSources {
    private FullScanSources() {}

    static String digest(File dump, File work, File pack, BooleanSupplier stopped) throws IOException {
        return digest(dump, work, pack, java.util.Collections.emptyList(), stopped);
    }

    static String digest(File dump, File work, File pack, List<File> referenced, BooleanSupplier stopped) throws IOException {
        Path root = dump.getAbsoluteFile().toPath().normalize();
        if (Files.isSymbolicLink(root)) throw new IOException("Symbolic link in source files");
        root = root.toRealPath();
        Path[] excluded = {work.getCanonicalFile().toPath(), pack.getCanonicalFile().toPath()};
        for (Path output : excluded) if (root.startsWith(output)) throw new IOException("Source is inside a generated output folder");
        MessageDigest hash;
        try { hash = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
        text(hash, "pn-full-sources-1"); // bump when the inventory encoding changes
        text(hash, root.toString());
        byte[] buffer = new byte[1 << 16];
        visit(root, root, excluded, hash, stopped, buffer);
        // Direct NSP/XCI folders keep only a manifest; the referenced base/update/DLC
        // archives can live outside it and are inputs to the very same scan.
        java.util.Set<Path> extras = new java.util.TreeSet<>();
        for (File file : referenced) {
            Path path = file.getAbsoluteFile().toPath().normalize();
            for (Path output : excluded) if (path.startsWith(output)) throw new IOException("Referenced source is a generated output");
            if (!path.startsWith(root)) extras.add(path);
        }
        for (Path extra : extras) {
            text(hash, extra.toString());
            visit(extra, extra, excluded, hash, stopped, buffer);
        }
        StringBuilder result = new StringBuilder(64);
        for (byte b : hash.digest()) { result.append(Character.forDigit((b >>> 4) & 15, 16)); result.append(Character.forDigit(b & 15, 16)); }
        return result.toString();
    }

    private static void check(BooleanSupplier stopped) throws InterruptedIOException {
        if (Thread.currentThread().isInterrupted() || stopped.getAsBoolean()) throw new InterruptedIOException("Source validation interrupted");
    }

    private static void text(MessageDigest hash, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        int size = bytes.length;
        for (int shift = 24; shift >= 0; shift -= 8) hash.update((byte) (size >>> shift));
        hash.update(bytes);
    }

    private static boolean same(BasicFileAttributes before, BasicFileAttributes after) {
        return before.isRegularFile() == after.isRegularFile() && before.isDirectory() == after.isDirectory()
                && before.isSymbolicLink() == after.isSymbolicLink() && before.size() == after.size()
                && before.lastModifiedTime().equals(after.lastModifiedTime()) && Objects.equals(before.fileKey(), after.fileKey());
    }

    private static List<Path> children(Path directory, Path[] excluded) throws IOException {
        List<Path> paths = new ArrayList<>();
        try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
            for (Path path : entries) {
                boolean output = false;
                for (Path skip : excluded) if (path.equals(skip)) { output = true; break; }
                if (!output) paths.add(path);
            }
        }
        paths.sort(Comparator.comparing(path -> path.getFileName().toString()));
        return paths;
    }

    private static void visit(Path root, Path path, Path[] excluded, MessageDigest hash, BooleanSupplier stopped, byte[] buffer) throws IOException {
        check(stopped);
        if (root.relativize(path).getNameCount() > 256) throw new IOException("Source directory nesting is too deep");
        BasicFileAttributes before = Files.readAttributes(path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (before.isSymbolicLink()) throw new IOException("Symbolic link in source files: " + path);
        text(hash, root.relativize(path).toString().replace(File.separatorChar, '/'));
        if (before.isDirectory()) {
            hash.update((byte) 'd');
            List<Path> entries = children(path, excluded);
            for (Path entry : entries) visit(root, entry, excluded, hash, stopped, buffer);
            if (!entries.equals(children(path, excluded))) throw new IOException("Source file set changed during validation");
            BasicFileAttributes after = Files.readAttributes(path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!after.isDirectory() || !Objects.equals(before.fileKey(), after.fileKey())) throw new IOException("Source directory changed during validation");
            hash.update((byte) 'e');
        } else if (before.isRegularFile()) {
            hash.update((byte) 'f');
            for (int shift = 56; shift >= 0; shift -= 8) hash.update((byte) (before.size() >>> shift));
            long bytes = 0;
            try (InputStream stream = Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS)) {
                int n;
                while ((n = stream.read(buffer)) != -1) { check(stopped); hash.update(buffer, 0, n); bytes += n; }
            }
            BasicFileAttributes after = Files.readAttributes(path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (bytes != before.size() || !same(before, after)) throw new IOException("Source file changed during validation: " + path);
        } else throw new IOException("Unsupported source file: " + path);
    }
}
