package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.LinkedHashSet;

/** Supplemental shaders are checked against the prepared game, never written over its files. */
public final class DlcAssets {
    private DlcAssets() {}
    public static final String RECEIPT = "checked.tsv";

    public static String fingerprint(File pack, File library, String chain) throws IOException {
        try {
            MessageDigest hash = MessageDigest.getInstance("SHA-256");
            hash.update(("dlc-assets-1\n" + chain + "\n" + BuildConfig.NX_DLC_SOURCE + "\n").getBytes(StandardCharsets.UTF_8));
            if (pack != null && new File(pack, "pack.tsv").isFile()) hash.update(Files.readAllBytes(new File(pack, "pack.tsv").toPath()));
            if (library != null && library.isFile()) {
                // The existing library's own header names its tools, profile inputs and game.
                try (java.io.InputStream in = Files.newInputStream(library.toPath())) {
                    byte[] header = new byte[256]; int at = 0, n;
                    while (at < header.length && (n = in.read(header, at, header.length - at)) > 0) at += n;
                    hash.update(header, 0, at);
                }
                hash.update((library.length() + ":" + library.lastModified()).getBytes(StandardCharsets.UTF_8));
            }
            StringBuilder out = new StringBuilder();
            for (byte b : hash.digest()) out.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
            return out.toString();
        } catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }

    // Use Android-compatible NIO APIs rather than Java 11 Files.readString.
    private static String readReceipt(File receipt) throws IOException {
        return new String(Files.readAllBytes(receipt.toPath()), StandardCharsets.UTF_8);
    }

    public static boolean current(File assets, String fingerprint, String chain) throws IOException {
        File receipt = new File(assets, RECEIPT);
        if (!receipt.isFile()) return false;
        String[] row = readReceipt(receipt).trim().split("\t");
        if (row.length != 2 || !row[1].matches("gen-[0-9a-f-]{36}")) return false;
        File ver = new File(assets, row[1] + "/shaders/v-" + chain);
        return row[0].equals(fingerprint)
                && (new File(ver, "none").isFile() || new File(ver, "dmsh_vk.lib").isFile());
    }

    public static void publish(File assets, File generation, String fingerprint, String chain) throws IOException {
        File ver = new File(generation, "shaders/v-" + chain);
        if (!new File(ver, "none").isFile() && !new File(ver, "dmsh_vk.lib").isFile()) throw new IOException("DLC processing wrote no verified result");
        File tmp = File.createTempFile(".receipt-", ".tmp", assets);
        try {
            try (java.io.FileOutputStream out = new java.io.FileOutputStream(tmp)) {
                out.write((fingerprint + "\t" + generation.getName() + "\n").getBytes(StandardCharsets.UTF_8)); out.getFD().sync();
            }
            Files.move(tmp.toPath(), new File(assets, RECEIPT).toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } finally { tmp.delete(); }
    }

    public static boolean needsCheck(File dir, File pack, String id, String chain) throws IOException {
        File lib = DlcContainers.library(pack, id);
        String stamp = fingerprint(pack, lib, chain);
        for (String name : new LinkedHashSet<>(DlcStore.read(dir).values()))
            if (!DlcStore.REMOVED.equals(name) && !current(DlcStore.assets(dir, name), stamp, chain)) return true;
        return false;
    }

    /** Earlier completed DLC libraries also participate in key reuse and shader-pair checks. */
    public static java.util.ArrayList<String> checkedLibraries(File dir, File pack, String id, String chain, String exclude) throws IOException {
        java.util.ArrayList<String> out = new java.util.ArrayList<>();
        String stamp = fingerprint(pack, DlcContainers.library(pack, id), chain);
        for (String name : new LinkedHashSet<>(DlcStore.read(dir).values())) {
            if (DlcStore.REMOVED.equals(name) || name.equals(exclude)) continue;
            File assets = DlcStore.assets(dir, name);
            if (!current(assets, stamp, chain)) continue;
            String generation = readReceipt(new File(assets, RECEIPT)).trim().split("\t")[1];
            File lib = new File(assets, generation + "/shaders/v-" + chain + "/dmsh_vk.lib");
            if (lib.isFile()) out.add(lib.getPath());
        }
        return out;
    }

    /** Only the current manifest's libraries; a removed bundle cannot add shader libraries. */
    public static String libraries(File dir, File pack, String id, String chain) throws IOException {
        StringBuilder out = new StringBuilder();
        String stamp = fingerprint(pack, DlcContainers.library(pack, id), chain);
        for (String name : new LinkedHashSet<>(DlcStore.read(dir).values())) {
            if (DlcStore.REMOVED.equals(name)) continue;
            File assets = DlcStore.assets(dir, name);
            if (!current(assets, stamp, chain)) throw new IOException("Installed DLC needs checking. Open the game's page and launch again.");
            String generation = readReceipt(new File(assets, RECEIPT)).trim().split("\t")[1];
            File lib = new File(assets, generation + "/shaders/v-" + chain + "/dmsh_vk.lib");
            if (lib.isFile()) out.append(out.length() == 0 ? "" : ":").append(lib.getPath());
        }
        return out.toString();
    }
}
