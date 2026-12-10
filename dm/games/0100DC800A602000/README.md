# GRID Autosport (0100DC800A602000)

Experimental Android profile; update racing validated by the owner. Source reference: [NXNative profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100DC800A602000). Both supplied ExeFS and NPDMs were inspected by `profile_guess.py`.

| Build | SDK | Offline shader keys | Variation pairs |
|---|---|---:|---:|
| 1.4RC9 (v0) | 8.2.0 | 819 | 628 |
| 1.10.1_70328 (v655360) | 15.3.2 | 822 | 630 |
| Union | — | 1641 | 1258 |

The official `shader_split.py` generated all four tables from the provided cache and specifications files and main NSOs. The union has disjoint keys; the later build is source-tagged. These are survey tables, not full-ROMFS coverage. `shader_scan full` builds a private profile from the installed version and all available RomFS files, without restricting the Vulkan library to the survey. Both builds declare zero system resource, and the profile guess agrees with the upstream 4 GiB reservation, 256 MiB alias and stack regions and 3285 MiB application pool. Recovered update logs load 822 shaders / 918 modules in a 3.5 MB Vulkan library and report a 3.13 GB heap within a 3.25 GB heap region. These are historical mapping figures, not process RSS or a new memory benchmark. The owner has reported working base gameplay; no base runtime trace was recovered for this review.

## Remaining validation

- Both main modules contain complete GLSL sources and import glslcCompile. The static split reports no captured runtime GLSLC outputs. NXNative records 828 stages with additional captures on the update. The existing Android automatic capture detector needs known `/glslc_capture/` keys, which are not available here. Do not fabricate keys or assume runtime coverage. A device capture/rebuild path must be validated if new shaders are requested. Initial onboarding and inline keyboard behavior also require testing.
- No DLC support claim is made. Recovered update logs report a missing High Res Car Textures DLC file; those runs do not validate that DLC.

## Android gameplay and optional frame cap

The owner reported successful Prepare and racing on Moto G100 (Android 12, Adreno 650) with Turnip 26.3.0.R1-OneUI: native Graphics 30 FPS and Performance 60 FPS, both stable. Turnip 25.3.0-R8 reported device lost entering a race. The five manual display-pacing overrides unlocked the Graphics frame rate; achieved rate and race-clock accuracy with the unlocked preset are not yet confirmed.

The existing Frame rate cap menu now offers 30, 60 and Game owned via `fps_limit_present`, `fps_modes` and `fps_present_lock`. Numeric caps force NVN interval 1, display pacing at 60 Hz and the selected host frame limit; Game owned restores the original game interval after restart. No executable, save, shader or RomFS edits are used. The base is offered experimentally. Remove manual pacing overrides before testing the menu. Check race clock against wall time at both caps, including cutscenes and all presets; no claim of a sustained 60 FPS in Graphics or correct timing until tested.
The test workflow packages the title only on `feat/grid-autosport-support`; it is not added to the stable release-kit catalogue. All stable titles, including BioShock, remain in the APK.


## Live Docked / Handheld transition: open

The owner reports a black screen when switching operation mode during gameplay. The December 6 update logs reproduce the transition with `DM_OE_SCRIPT=opmode=1@60,opmode=0@80`, including a run without resolution scaling. Notifications 30 and 31 are consumed, and `WindowInitialize` reports 1920x1080 on docking and 1280x720 on undocking. Textures are initialized and finalized during both transitions.

In `0100DC800A602000-20261206-100557.log`, the ten frame summaries before docking contain 760 draw calls; a later consecutive 100-frame sample has zero draws, 200 color clears, 600 counter reports and 100 downsample calls. `0100DC800A602000-20261206-101234.log` shows the same loss of draws (600 before, zero in the later sample). The API call counts are upstream of Vulkan replay, so a stale framebuffer alone does not explain why the game stops recording draws. This does not exclude texture/buffer readback or synchronization affecting the game's state.

The review traced HLE notification ordering, window recreation, texture snapshots, shape-aware image lookup, imageless framebuffer keys and fence-delayed image destruction. It did not establish which guest condition prevents rendering from resuming. No forced flush, mode lock, skipped notification or speculative resource invalidation is added. Live switching remains available; the bug remains unresolved until a causal correction is validated on the Moto G100.

The verbose `DM_NVN_COUNT`, `DM_NVN_LOG`, `DM_NVN_FRAMES` and scripted mode changes in those logs are manually selected test settings, not defaults in this profile or the APK workflow. Clear the manual script and tracing settings for normal play; do not remove the mode-switch capability.

[Technical review and verification](../../../docs/audits/grid-autosport-2026-12-10.md).
