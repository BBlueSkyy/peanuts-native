# Dragon Ball Xenoverse 2 (`010078D000F88000`)

**Status:** Experimental Android profile. No Android gameplay or Vulkan translation validation yet. Upstream nxnative reported offline gameplay on Mac for update 1.26.01 (v2621440). This profile imports the original stock-rate registration and generated tables from [nxnative's initial port](https://github.com/seedds/nxnative/commit/d67a69af13dc6905ed01abbfa684c04975d1013d).

Nintendo SDK 10.4.1; Dimps engine, Havok, CRIWARE, NVN. Load main, subsdk0 (GLSLC), subsdk1 (NintendoSDK_movie), sdk. Preserve upstream memory layout and depth_mode zero.

## Shaders

8,014 distinct source keys in the historical map: 1,802 vertex, 6,204 pixel, 8 compute. Sources: main 3,963, data.cpk 1,640, data2.cpk 2,411. The EMZ reader in this branch handles raw Deflate wrappers before the existing BNSH scanner. The imported map, facts and pairs are reference tables, not a claim of successful Vulkan compilation.

A complete merged update RomFS is required for local Prepare to reproduce the map. Do not accept incomplete split output or omit missing keys.

## Prepare map investigation

Resolved locally: the imported map and pairs match nxnative commit `d67a69af13dc6905ed01abbfa684c04975d1013d`. The Android log reads five entries from each of `data.cpk` and `data2.cpk`, finishes both targeted jobs, then rejects the map and starts 74 full-scan jobs.

The recovered ExeFS and seven `data.cpk` EMZ samples reproduce 5,603 keys (main 3,963; data.cpk 1,640), with no extra keys. The old main deduplication chooses the last copy: 54 source locations differ and 3,282 record indices move. Keeping verified registered occurrences reproduces every column of all 5,603 available rows exactly. EMZ decoding, CPK selection, stages, groups and hashing do not need changes.

The remaining 2,411 keys belong to `data2.cpk`; its shader payload was not recovered locally. Full 8,014-key equality, complete translation and Android gameplay remain unverified. Missing keys still reject the targeted result.

The fix changes the scan digest, so an old `targeted.failed` marker and cached scan results cannot force the repaired tool back into the old full scan. Resume or Retry can use the existing `.nup` and work folder without reimporting the game.

## Validation pending

Run the full and targeted split on the matching base + update, compare the generated tables, validate SPIR-V, then test on Android 12 on Adreno 650 with stock timing. No 60 fps patches have been imported. This profile is not enabled in the stable release catalog.

## Found on this game

- [Repeated shaders in main change the split map](../../../docs/reference/shaders.md#repeated-shaders-in-main-change-the-split-map).
