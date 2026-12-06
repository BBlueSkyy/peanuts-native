# BioShock Remastered (0100AD10102B2000) — experimental Android Prepare

Source profile: [nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100AD10102B2000/), update v65536 (1.0.2), SDK 9, NVN, Unreal Engine 3. The upstream Mac tests reach the opening ocean. This is not evidence of Android gameplay.

## Scope

* Port the registered build IDs and memory survey unchanged; memory is not yet measured on Android.
* Keep stock game pacing, normally 30 FPS. No executable patches or 60 FPS override.
* Recognize the v13 shadercache.nx file with bounded, strict zlib decoding. Records can straddle block boundaries. The original profile reports 5,557 blocks, 182,079,141 decoded bytes, 20,419 distinct cache shader keys and eight main shaders (20,427 total).
* Full scan: no generated shader table or shader binary is published here. Prepare must derive them from the user's installed 1.0.2. The expected count is a diagnostic target, not a claim of local verification.
* Do not import Mac-specific pipeline manifests or modify the existing heap, Vulkan or Android compatibility code.

## Known blockers and validation

The source profile uses a real HTML applet for two first-run legal pages. Its JavaScript window.close() returns exit reason 4; the game writes its own FirstRun.nx afterward. Peanuts' dm/host/hle_offline.c currently returns RES_FAIL from ShowOfflineHtmlPage. This port does not fake acceptance or alter save files. A real local HTML applet (including HtmlDocument extraction and correct return ABI), or a user's legitimately created existing save, must be investigated before claiming first-run gameplay.

The Android shader count, SPIR-V translation, memory behavior, applet and gameplay are unverified. The base v0 is not registered. Synthetic tests cover the cache format without game files. If actual Prepare differs, collect the split/Prepare log and the update's shadercache.nx and ExeFS (main/sdk) if needed, not the entire RomFS.
