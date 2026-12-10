# GRID Autosport (0100DC800A602000)

Experimental Android profile; update racing validated by the owner. Source reference: [NXNative profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100DC800A602000). Both supplied ExeFS and NPDMs were inspected by `profile_guess.py`.

| Build | SDK | Offline shader keys | Variation pairs |
|---|---|---:|---:|
| 1.4RC9 (v0) | 8.2.0 | 819 | 628 |
| 1.10.1_70328 (v655360) | 15.3.2 | 822 | 630 |
| Union | — | 1641 | 1258 |

The official `shader_split.py` generated all four tables from the provided cache and specifications files and main NSOs. The union has disjoint keys; the later build is source-tagged. These are survey tables, not full-ROMFS coverage. `shader_scan full` builds a private profile from the installed version and all available RomFS files, without restricting the Vulkan library to the survey. Both builds declare zero system resource. The original layout followed the update survey; the corrected stack/heap layout and base startup diagnosis are documented below. Recovered update logs load 822 shaders / 918 modules in a 3.5 MB Vulkan library and report a 3.13 GB heap within a 3.25 GB heap region. These are historical mapping figures, not process RSS or a new memory benchmark. The owner previously reported working base gameplay. A later base startup failure and its matching ExeFS are now available; the diagnosed address-space limit explains why previous starts did not establish that the old layout was sufficient.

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


## Base v0 startup stack exhaustion

Status: cause established and profile corrected; the later `f7c10d59` Moto G100 trace reaches the profile-name screen. Race/gameplay regression coverage is still pending.

`0100DC800A602000-20261210-121618.log` is a v0 run on commit `a07b8c19`, Moto G100, Android 12, Adreno 650, Turnip 26.3.0-R1-OneUI. The profile matches all four original module build IDs and the NPDM program ID; the log loads 819 shaders / 912 modules and a 3.4 MB library. The failure is after Prepare, while creating another worker thread.

The matching SDK 8.2.0 binary resolves the backtrace to `__nnmusl_CreateThread` -> `nn::os::CreateThread` -> `ThreadManager::CreateThread` -> `CreateAliasStackUnsafe`. The allocator call at `sdk+0x334158` returns zero; the branch at `sdk+0x33415c` takes the assertion path whose return address is `sdk+0x3341ec`. This is why `Break#1 reason=0 Result=0` reaches `sdk+0x389994`. Result zero is an assertion without an attached failing Result, not a successful operation to skip. The allocator makes up to 512 randomized free-region queries before returning zero.

Reconstructing MapMemory and UnmapMemory leaves 34 live stacks, 172.875 MiB mapped, including 21 stacks of 8 MiB. There are 83.125 MiB of unmapped bytes in total, but the largest contiguous hole is `0x789000` (7.535 MiB), smaller than the next 8 MiB request even before its guard space. The matching main thread wrapper selects a minimum 8 MiB stack. The failure occurs before a MapMemory attempt, explaining the absence of a `MapMemory refused` line.

The unrelated startup NVN warnings for device items 0x60/0x61 are retained. They are not on the abort path and changing them would not create stack address space. Break handling, SDK code and thread creation semantics are unchanged.

| Address-space allocation | Before | Corrected |
| --- | ---: | ---: |
| Stack region | 256 MiB | 2 GiB |
| Total reservation | 4 GiB | 5.75 GiB |
| Heap region | 3.25 GiB | 3.25 GiB |
| Alias region | 256 MiB | 256 MiB |
| Application pool | 3,285 MiB | 3,285 MiB |

The new stack capacity matches Horizon's 39-bit stack-region size and the general correction described in [nxnative issue #3730](https://github.com/seedds/nxnative/issues/3730#issuecomment-7578905896). That issue contains the same base backtrace, successful local 512 MiB / 1 GiB boot checks, and upstream's 2 GiB Mac/entitled-iOS host policy. Its device verification is not an Android verification. This fork keeps the correction in GRID's existing profile, applying to both builds without importing Apple-specific platform policy or changing other titles. Extra reservation is virtual address space, not a new physical-memory pool; the heap and application-memory limits do not grow.

The initial support `2b578bb1`, frame-cap revision `3e95b3f8`, previous integration `074a3170` and reviewed `a07b8c19` all use the same old 256 MiB stack / 4 GiB reservation. Memory SVCs, guest thread code and rewriter/SDK patches are byte-identical across that support interval. No earlier successful base raw trace was recovered to identify its exact commit or allocation layout. The demonstrated cause is a preexisting profile-capacity defect, not a newly introduced stack limit in the main integration; randomized placement can change whether an old run reaches this failure.

The regression test `peanuts/tests/test_grid_stack_memory.py` replays the captured live mappings through the production MapMemory, QueryMemory and GetInfo dispatcher using its existing POSIX platform boundary. It reproduces the 7.535 MiB maximum hole with the old profile, cannot fit another guarded 8 MiB stack before the correction, and maps/unmaps that stack with the new profile. Heap, alias and application-pool capacities are checked in both cases, under UBSan. This proves the capacity correction, not an Android boot or full-game memory peak. The focused run passes 116 cases (stack regression, generic-profile installation, profile schema, versioned/targeted/resumed shader split, pack version selection, frame-cap policy and documentation). The static-header/runtime-decoder equivalence gate passes all 230 profiles; the final documentation recheck passes 11 cases.

The runtime profile installed in the failed run comes from the bundled APK asset, with no mod profile override. Its memory fields are refreshed on APK update. Shader tables, chain versions and rewritten game code are unchanged; this pack does not require Prepare again solely for this memory correction. Custom mod/remote-kit profiles can override the bundled profile and are not validated by this run.

The later `0100DC800A602000-20261210-130049.log` identifies base v0 and `f7c10d593418`, passes startup and reaches name entry. This confirms progress beyond the old abort in that run, not update or full-game memory validation. The separate live Docked/Handheld black-screen issue remains open; this startup correction makes no claim to resolve it.

## New-profile name entry

Status: two HLE protocol defects established and corrected generically; creating and reloading a fresh save on Moto G100 is **not yet validated** for either build.

The base log `0100DC800A602000-20261210-130049.log` reports `Initialize`, `Appear` with a 14-character limit and `OK 'kappa'` at lines 1204-1206. That last line records the native dialog result before the game's callbacks run; it is not an acknowledgement that the game accepted the name. Matching original base and update ExeFS were reused. Both explicitly select UTF-16 (`SetUtf8Mode(false)`), so this failure is not evidence of an SDK encoding mismatch.

| Consumer check | Base v0, SDK 8.2.0 | Update v655360, SDK 15.3.2 |
| --- | --- | --- |
| Main build ID | `88accfc1cb2f53ea93b812481b8f054f` | `347a44223c9537a57b3938224174e509` |
| Changed-string callback | `main+0x23c930`: first notification clears the opening flag at object offset `+0x6b` and is discarded; later notifications generate character events up to cursor `+0x3f8` | `main+0x13a9f28`: generates character events from the change in UTF-16 length `+0x3ec`; it does not share v0's first-notification discard |
| Enter callback | `main+0x23ca60`: empty; typing must reach changed-string and confirmation remains in the game UI | `main+0x13aa0c4`: consumes text and length when its completion handler exists |
| Keyboard-finished event | `Calc` call at `main+0x23cc0c`; visible states 2..5 set the latch at `+0xd8`, then state below 2 emits the finished event at `main+0x23cc80` | `Calc` call at `main+0x807c10`; visible states set the same latch at `main+0x807cac`, then state below 2 emits the finished event at `main+0x807d38` |

The old host delivered only the typed string, then returned state 1 from the very first `Calc` after `Appear`. It therefore lost v0's typed name and prevented both versions' visible/hidden completion sequence. The generic [opening-response correction](../../../docs/reference/services.md#inline-keyboard-opening-response-and-visible-state) supplies the missing acknowledgement and observable state. The regression reproduces the old consumer failures without Vulkan or a filesystem. The UTF-16 payload remains 502 units followed by length at `+0x3ec` and cursor at `+0x3f8`; `kappa` produces length/cursor 5 and a terminator, and the limit remains 14 UTF-16 units. There is no simulated A press, automatic name, game patch or forced save write.

### Reference comparison

- [nxnative #3729](https://github.com/seedds/nxnative/pull/3729) and its [keyboard implementation](https://github.com/seedds/nxnative/blob/main/dm/host/hle_swkbd.c) establish the same opening-text/visible-state correction. Only that inline change is carried, preserving this fork's non-inline layout discovery, text checks and big-stack trampoline. No investigative delay switches or extra per-prompt acknowledgement log are introduced. Upstream's reported base test on a Mac is not Moto G100 validation. Official Peanuts' retrieved keyboard source also lacks the staged opening response.
- [libnx reply processing](https://github.com/switchbrew/libnx/blob/master/nx/source/applets/swkbd.c) distinguishes UTF-16 and UTF-8 changed/enter replies and includes the cursor/length fields used here. [Ryujinx's inline implementation](https://git.axenov.dev/Museum/ryujinx/src/commit/380b95bc59e7dc419f89df951cdc086e792cb0ff/Ryujinx.HLE/HOS/Applets/SoftwareKeyboard/SoftwareKeyboardApplet.cs) explicitly sets Shown and pushes ChangedString on MustShow. These are protocol references, not imported emulator implementations.
- [Eden's applet implementation](https://git.eden-emu.dev/eden-emu/eden/src/branch/master/src/core/hle/service/am/frontend/applet_software_keyboard.cpp) keeps initial text, cursor, encoding and appearing/shown/hidden states separately, and returns a UTF-16 text area plus changed-string metadata. Its IPC applet/frontend lifecycle differs from this SDK-hook host. [Strato at ae1566a4](https://github.com/strato-emu/strato/blob/ae1566a48285816a87e81d4aeb40bd2f4e56e60b/app/src/main/cpp/skyline/applet/swkbd/software_keyboard_applet.cpp) stubs non-foreground InlineKeyboard in `Start`, so it is not a working inline reference at that revision.

### Save and shader boundaries

Line 1163 already reports atomic save commit #1 with 34 writes, **before** name entry. No later commit or filesystem error is logged after `OK 'kappa'`. This demonstrates that the mounted save can persist earlier writes, not that a new player profile was completed. No filesystem corruption or persistence defect is established; no save-service code is changed.

The missing stages `0f1427177faa6f9c` (vertex) and `78348115f3b22378` (fragment) at lines 1208-1209 are a real, separate rendering coverage gap. Neither key is in the current shader tables. `vka_prog_shaders` marks missing stages while resolving the Vulkan library; that path cannot supply the missing keyboard acknowledgement or visible state. Conversely, the keyboard correction does not supply their GPU code and cannot guarantee that the next UI is fully visible. The log contains keys, not control/code payloads; their precise visual role is unproven. GRID also compiles GLSL at runtime; a relationship to those exact stages needs a capture, not an invented table row or substitution. Existing `DM_GLSLC_CAPTURE` / `DM_NVN_SHDUMP` diagnostics can collect outputs/control-code if a subsequent run still requests them; they are not enabled by default here. No shader, chain, Prepare or profile input is changed.

### Validation boundary

The new native consumer regression fails against `f7c10d59` before the correction and passes afterward with UBSan (90 checks); the existing non-inline keyboard regression passes 29 checks. The 111 focused tests cover the keyboard, captured stack layout, applet stacks, profile schema, versioned/targeted/resumed splitting, pack version selection and documentation. A further 32 tests cover profile refresh and save handling. All 230 profile checks and static/runtime equivalence checks pass. The full native `make -C dm/host/tests GAME=0100DC800A602000 run` is blocked by missing `clang`; the two keyboard fixtures run with GCC and UBSan through their portable boundary. The new Makefile target only compiles and executes the local inline fixture, with no downloads, product commands or game data.

These are HLE/ABI checks, not an execution of either proprietary game binary or an Android save test. Keyboard images, cursor-move notifications and complete UTF-8 inline-mode emulation remain unsupported; neither GRID build selects that mode. Initial-text conversion shares the existing one-prompt-at-a-time static-buffer policy to avoid adding another 1.5 KB to a guest thread's small stack. No performance gain is claimed.

On Moto G100, use a separate test user's empty save without deleting or overwriting the existing save. For base v0 and update separately: create both requested names, confirm in the game UI, finish profile creation, reach the menu, then close/relaunch and verify the new profile and name reload. Check the usual system and Turnip drivers and retain the new log if any step fails. Importing a completed save does not validate this flow. There is no connected device here, so neither fresh-save result is marked passed and this Draft remains unready for merge as fully validated support.

### Found on this game

- [Thread stacks placed at random in the stack region](../../../docs/reference/memory.md#thread-stacks-placed-at-random-in-the-stack-region).
- [Inline keyboard opening response and visible state](../../../docs/reference/services.md#inline-keyboard-opening-response-and-visible-state).
