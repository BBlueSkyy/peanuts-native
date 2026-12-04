# Dragon Ball Xenoverse 2 (`010078D000F88000`)

**Status:** Experimental Android profile. Prepare completed on Android 12 / Adreno 650, but gameplay remains unverified. Upstream nxnative reported offline gameplay on Mac for update 1.26.01 (v2621440). This profile imports the original stock-rate registration and generated tables from [nxnative's initial port](https://github.com/seedds/nxnative/commit/d67a69af13dc6905ed01abbfa684c04975d1013d).

Nintendo SDK 10.4.1; Dimps engine, Havok, CRIWARE, NVN. Load main, subsdk0 (GLSLC), subsdk1 (NintendoSDK_movie), sdk. Preserve upstream memory layout and depth_mode zero.

## Shaders

8,014 distinct source keys in the historical map: 1,802 vertex, 6,204 pixel, 8 compute. Sources: main 3,963, data.cpk 1,640, data2.cpk 2,411. The EMZ reader in this branch handles raw Deflate wrappers before the existing BNSH scanner. The subsequent device launch confirms that the complete Vulkan library loads; gameplay remains unverified.

A complete merged update RomFS is required for local Prepare to reproduce the map. Do not accept incomplete split output or omit missing keys.

## Prepare map investigation

Resolved locally: the imported map and pairs match nxnative commit `d67a69af13dc6905ed01abbfa684c04975d1013d`. The Android log reads five entries from each of `data.cpk` and `data2.cpk`, finishes both targeted jobs, then rejects the map and starts 74 full-scan jobs.

The recovered ExeFS and seven `data.cpk` EMZ samples reproduce 5,603 keys (main 3,963; data.cpk 1,640), with no extra keys. The old main deduplication chooses the last copy: 54 source locations differ and 3,282 record indices move. Keeping verified registered occurrences reproduces every column of all 5,603 available rows exactly. EMZ decoding, CPK selection, stages, groups and hashing do not need changes.

The remaining 2,411 keys belong to `data2.cpk`; its shader payload was not recovered locally. Subsequent device validation completed Prepare, and the launch log loads all 8,014 shaders / 11,495 Vulkan modules and 110 prepared programs. Missing keys still reject the targeted result.

The fix changes the scan digest, so an old `targeted.failed` marker and cached scan results cannot force the repaired tool back into the old full scan. Resume or Retry can use the existing `.nup` and work folder without reimporting the game.

## Validation pending

Test startup and gameplay with the corrected host on Android 12 / Adreno 650 with stock timing. No 60 fps patches have been imported. This profile is not enabled in the stable release catalog.

## Startup memory accounting

The post-Prepare launch on `aeaf323a8` aborts in `nninitStartup`, with backtrace `sdk+0x144b78 main+0x12f4630`. The four loaded NSOs occupy `0x4c08000`, `0x934000`, `0x734000` and `0xda8000` bytes: `0x6a18000` in total, rounded to a 108 MiB module charge. The host reports only 64 MiB used before opening the heap, so the SDK requests `0xc9400000`, which exceeds the unchanged `0xcd500000` application pool once modules are included.

The [shared module-accounting fix](../../../docs/reference/memory.md#startup-heap-request-disagrees-with-reported-used-memory), recovered from Black Flag's `6eafe9b0`, makes the same SDK calculation request `0xc6800000` (3,176 MiB). The production-dispatcher regression accepts that request and still rejects the old one and a further 2 MiB growth. The profile, memory limits, shader inputs and both shader-chain versions are unchanged, so the existing prepared shaders can be reused. This reproduces the failing memory operation locally; it does not establish gameplay on the phone.

## Found on this game

- [Repeated shaders in main change the split map](../../../docs/reference/shaders.md#repeated-shaders-in-main-change-the-split-map).
- [Startup heap request disagrees with reported used memory](../../../docs/reference/memory.md#startup-heap-request-disagrees-with-reported-used-memory).
