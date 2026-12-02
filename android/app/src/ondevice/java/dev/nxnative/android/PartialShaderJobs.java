// PEANUTS: locate retained metadata of completed builds without re-running Prepare.
package dev.nxnative.android;

import android.content.Context;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

public final class PartialShaderJobs {
    private PartialShaderJobs() {}
    public static void install() {
        ShaderLibs.fullScanCheck = (pack, lib, id, expected) -> dev.peanuts.build.PartialShaderLibrary.problem(pack, lib, id, expected,
                BuildConfig.NX_DMSH_CHAIN, BuildConfig.NX_DMSH_VK_CHAIN, BuildConfig.NX_DMSH_VK_ABI);
    }
    public static List<File> profiles(Context c, File pack, String titleId) throws IOException {
        List<File> profiles = new ArrayList<>();
        Pack prepared = Pack.read(pack);
        LinkedHashSet<File> jobs = new LinkedHashSet<>();
        File remembered = Job.remembered(c);
        if (remembered != null) jobs.add(remembered);
        jobs.add(new File(pack.getParentFile(), "ondevice/job.json"));
        // The library list still knows the dump when the last job was another game.
        for (Game game : Game.load(c)) {
            if (titleId.equals(game.titleId) && game.gameDir != null && !game.gameDir.isEmpty())
                jobs.add(Job.fileOf(DumpCheck.workOf(new File(game.gameDir), titleId)));
        }
        for (File file : jobs) {
            if (!file.isFile()) continue;
            try {
                Job job = Job.read(file);
                if (titleId.equals(job.titleId()) && "done".equals(job.state()) && prepared.version.equals(Long.toString(job.version()))
                        && pack.getCanonicalFile().equals(job.pack().getCanonicalFile()))
                    profiles.add(new File(job.dir(), "shader-profile/" + titleId));
            } catch (IOException e) { /* An unreadable job supplies no evidence. */ }
        }
        return profiles;
    }
}
