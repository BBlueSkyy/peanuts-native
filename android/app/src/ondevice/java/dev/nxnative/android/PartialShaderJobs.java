// PEANUTS: install full-profile library validation without starting the packer.
package dev.nxnative.android;

import android.content.Context;
import java.io.File;
import java.io.IOException;
import java.util.List;

public final class PartialShaderJobs {
    private PartialShaderJobs() {}
    public static void install() {
        ShaderLibs.fullScanCheck = (pack, lib, id, expected) -> dev.peanuts.build.PartialShaderLibrary.problem(pack, lib, id, expected,
                BuildConfig.NX_DMSH_CHAIN, BuildConfig.NX_DMSH_VK_CHAIN, BuildConfig.NX_DMSH_VK_ABI);
    }
    public static List<File> profiles(Context c, File pack, String titleId) throws IOException {
        // Only metadata published beside the matching library is accepted. Old
        // job directories have no source-content provenance: ordinary Prepare
        // must republish their full profile instead of adopting stale results.
        return java.util.Collections.emptyList();
    }
}
