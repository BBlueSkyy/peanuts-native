package dev.nxnative.android;

import java.io.File;
import java.nio.file.Files;
import java.util.List;

/** Mandatory update policy against real folder and NUP readers; synthetic bytes only. */
public final class RequiredUpdateJvmTest {
    private static void check(boolean ok, String why) { if (!ok) throw new AssertionError(why); }

    public static void main(String[] args) throws Exception {
        File repo = new File(args[0]), run = new File(args[1]);
        for (String kind : List.of("valid", "base-only", "update-only", "wrong-code", "renamed", "wrong-sdk", "no-update-romfs")) {
            File dump = new File(run, kind);
            if (!kind.equals("update-only")) GameListJvmTest.version(new File(dump, "base"), GameListJvmTest.FIX_TID, 1, true);
            if (!kind.equals("base-only")) GameListJvmTest.version(new File(dump, "updates/" + (kind.equals("renamed") ? 131072 : 65536)),
                    GameListJvmTest.FIX_TID, kind.equals("wrong-code") ? 9 : 2, !kind.equals("no-update-romfs"));
            if (kind.equals("wrong-sdk")) GameListJvmTest.write(new File(dump, "updates/65536/exefs/sdk"), GameListJvmTest.nso(8, 4096));
            File nup = GameListJvmTest.nup(repo, dump, new File(run, kind + ".nup"), args[2]);
            for (File source : List.of(dump, nup)) for (boolean consent : new boolean[] {false, true}) {
                DumpLayout.Found found = DumpLayout.find(source, consent);
                boolean valid = kind.equals("valid");
                check((found.error == null) == valid, kind + ": " + source + ": " + found.error);
                check(!found.otherBuild && !found.untested, "mandatory policy must not offer Try anyway");
                if (valid) check(found.version == 65536 && found.strictBuild, "exact version");
            }
        }
        File direct = new File(run, "direct");
        GameListJvmTest.version(new File(direct, "updates/65536"), GameListJvmTest.FIX_TID, 2, false);
        File baseSource = new File(run, "source-base.nsp"), updateSource = new File(run, "source-update.nsp");
        GameListJvmTest.write(baseSource, "synthetic base source");
        GameListJvmTest.write(updateSource, "synthetic update source");
        GameListJvmTest.write(new File(direct, "nsp-direct.tsv"), "format\t1\nversion\t65536\nbase\t" + baseSource + "\nupdate\t" + updateSource + "\n");
        check(DumpLayout.find(direct, true).error == null, "direct importer retains only the update ExeFS; base remains an original source");
        Files.delete(baseSource.toPath());
        check(DumpLayout.find(direct, true).error != null, "direct missing base source");
        GameListJvmTest.write(baseSource, "synthetic base source");
        Files.delete(updateSource.toPath());
        check(DumpLayout.find(direct, true).error != null, "direct missing update source");
        File valid = new File(run, "valid");
        Pack pack = GameListJvmTest.pack(new File(run, "pack"), GameListJvmTest.FIX_TID, "65536",
                "main=" + GameListJvmTest.id(2), "sdk=" + GameListJvmTest.id(3));
        check(BuildCheck.build(pack, valid).ok(), "valid pack");
        check(!BuildCheck.build(pack, new File(run, "update-only")).ok(), "Play must still require base");
        Profile own = Profile.of(GameListJvmTest.FIX_TID);
        Profile stale = Profile.parse(GameListJvmTest.FIX_TID + "\tFixture\t0\tunknown\t0 main=" + GameListJvmTest.id(1)).get(0);
        Profile kept = Profile.kitAdded(List.of(stale), BuildConfig.NX_PROFILES).get(0);
        check(kept.requiredBaseUpdate.equals(own.requiredBaseUpdate) && kept.builds.equals(own.builds), "old kit cannot relax mandatory policy or build IDs");
        System.out.println("mandatory update folder, NUP, consent, Play and kit cases passed");
    }
}
