package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** Resolve DLC by full title ID, never by its filename or low bits alone. */
public final class DlcContainers {
    private DlcContainers() {}
    public static File library(File pack, String id) { return pack == null ? null : Pack.playableLibrary(pack, id); }
    public static Set<Integer> indices(File file, String appId, boolean addonOnly) throws IOException {
        Set<Integer> result = new TreeSet<>();
        Nup nup = Nup.open(file);
        if (addonOnly && nup.packages.isEmpty()) throw new IOException("Empty DLC container");
        for (Nup.Pkg pkg : nup.packages) {
            if (pkg.kind != Nup.ADDON) {
                if (addonOnly) throw new IOException("Not a DLC-only container");
                continue;
            }
            int i = DlcStore.index(appId, pkg.titleId);
            if (i < 0 || pkg.romfsDir == Nup.NONE || !result.add(i))
                throw new IOException("Invalid or foreign DLC in " + file.getName());
        }
        return result;
    }
    /** Add only validated local packages; existing embedded/pack mounts take precedence. */
    static void addLinks(File dir, String appId, Map<String,String> links, List<String> problems) {
        try {
            Map<String,Set<Integer>> checked = new java.util.HashMap<>();
            for (Map.Entry<Integer,String> e : DlcStore.read(dir).entrySet()) {
                String k = Integer.toString(e.getKey());
                if (DlcStore.REMOVED.equals(e.getValue())) {
                    links.remove(k); links.remove(k+".nup"); links.remove(k+".nsp");
                    continue;
                }
                File file = new File(dir,e.getValue());
                try {
                    Set<Integer> ids = checked.get(e.getValue());
                    if (ids == null) { ids = indices(file,appId,true); checked.put(e.getValue(),ids); }
                    if (!ids.contains(e.getKey())) throw new IOException("DLC title is absent");
                    links.remove(k); links.remove(k+".nup"); links.remove(k+".nsp");
                    links.put(k+".nup", file.getAbsolutePath());
                } catch (IOException | RuntimeException ex) {
                    problems.add("[RED] [nxlaunch] DLC " + k + ": " + ex.getMessage());
                }
            }
        } catch (IOException | RuntimeException ex) {
            problems.add("[RED] [nxlaunch] installed DLC: " + ex.getMessage());
        }
    }

    /** Full IDs present in prepared data, including direct NSP/XCI manifests. */
    public static Set<Integer> embedded(File game, File packDir, String id) throws IOException {
        Set<Integer> out = new TreeSet<>();
        Pack pack = packDir == null || !new File(packDir, "pack.tsv").isFile() ? null : Pack.read(packDir);
        if (pack != null) out.addAll(pack.aoc.keySet());
        if (DumpLayout.Direct.is(game)) out.addAll(DumpLayout.Direct.read(game).aoc.keySet());
        else if ((pack != null || game.getName().endsWith(".nup")) && Nup.isNup(game)) out.addAll(indices(game, id, false));
        return out;
    }

    /** Used by the launch log as well as the installed-content UI. */
    static List<RunVersions.Dlc> versions(File dir, String id) throws IOException {
        List<RunVersions.Dlc> out = new java.util.ArrayList<>();
        for (String name : new java.util.LinkedHashSet<>(DlcStore.read(dir).values())) {
            if (DlcStore.REMOVED.equals(name)) continue;
            for (Nup.Pkg p : Nup.open(new File(dir, name)).packages)
                if (p.kind == Nup.ADDON && DlcStore.index(id, p.titleId) > 0)
                    out.add(new RunVersions.Dlc(p.titleId, p.version, null, name));
        }
        return out;
    }
}
