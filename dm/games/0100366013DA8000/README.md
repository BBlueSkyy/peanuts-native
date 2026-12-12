# Gas Guzzlers Extreme — Android profile

Both owner-provided ExeFS/Control sets were inspected: v0 (1.8.0.210801) and v65536 (1.8.0.210919). The NSO build rows use the first 16 bytes of the original build IDs, as required by game.py. Both NPDMs describe an AArch64 program with program ID 0100366013DA8000 and zero system resource. Both mains import SetMemoryHeapSize and 32 movie symbols exported by subsdk0, so retain the movie module. The initial memory layout follows the non-VA heap rule in profile_guess.py; no rewritten module or heap measurement yet.

The provided base and effective update shader directories each contain 492 byte-identical PXB files. Independent bounded GLSLC section inspection found 2,778 programs, 5,556 stages, 1,344 distinct keys (656 vertex, 688 pixel), and 702 distinct VS/PS pairs. These are survey counts, not an official full RomFS split. Existing glslc_shaders/glslc_program supports the observed multi-stage GLSLC format. Use the existing full-scan Prepare policy, generating all tables from the installed dump; no incomplete map or proprietary shader bytes are shipped. No source-code changes to shader translation or HLE.

Keep original variable frame rate: no executable patch, no forced present interval and no host FPS cap.

## Integration review — 2026-12-12

The owner reports that the game is already substantially functional on Moto G100. This is device evidence reported by the owner, not a new measured run: the tested game build, driver version, frame rate and run duration were not supplied with this review. Independent base/update coverage and quantitative heap/performance checks are not claimed. The existing metadata and shader survey above are retained; no extraction, translation or completed investigation was repeated.

The branch integrates main `f380598381e86bb58b9712fa069558f4b31b9c59`, including GRID Autosport and Samurai Jack. Both build IDs, the movie module, memory layout, full-scan Prepare policy and game-controlled frame rate are unchanged. No temporary instrumentation or experimental host/shader changes were present in this PR to remove. The consolidated Android workflow includes this profile whenever it exists, including on main after a future merge, while retaining Android 12, the original virtual controls and permanent signing. PR #17 remains a draft; final integrated gameplay validation is still pending.
