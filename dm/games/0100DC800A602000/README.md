# GRID Autosport (0100DC800A602000)

Experimental Android profile; update racing validated by the owner. Source reference: [NXNative profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100DC800A602000). Both supplied ExeFS and NPDMs were inspected by `profile_guess.py`.

## Status

The owner validated the consolidated 0.2.0 integration (`65aa6cba`, strict UBSan follow-up `4c01bc22`) on Moto G100: the earlier functional fixes still work and base v0 works. The update's mode-switch failure persists. The resolution-event correction below fixes a reproduced HLE contract violation; its effect on the black screen still needs device validation. This is experimental support, not a release-readiness claim.

## Tested on

Historical supplied evidence: Moto G100, Snapdragon 870, Adreno 650, Android 12, Turnip 26.3.0-R1-OneUI. The base main build is `88accfc1cb2f53ea93b812481b8f054f`; the update main build is `347a44223c9537a57b3938224174e509`. No new Qualcomm system-driver or Turnip run is claimed by this source follow-up. The earlier screenshot's 30 FPS overlay is not a median/slowest-frame or elapsed-game-time measurement of both offered caps.

## Builds

| Build | SDK | Offline shader keys | Variation pairs |
|---|---|---:|---:|
| 1.4RC9 (v0) | 8.2.0 | 819 | 628 |
| 1.10.1_70328 (v655360) | 15.3.2 | 822 | 630 |
| Union | — | 1641 | 1258 |

The official `shader_split.py` generated all four tables from the provided cache and specifications files and main NSOs. The union has disjoint keys; the later build is source-tagged. These are survey tables, not full-ROMFS coverage. `shader_scan full` builds a private profile from the installed version and all available RomFS files, without restricting the Vulkan library to the survey. Both builds declare zero system resource. The original layout followed the update survey; the corrected stack/heap layout and base startup diagnosis are documented below. Recovered update logs load 822 shaders / 918 modules in a 3.5 MB Vulkan library and report a 3.13 GB heap within a 3.25 GB heap region. These are historical mapping figures, not process RSS or a new memory benchmark. The owner previously reported working base gameplay. A later base startup failure and its matching ExeFS are now available; the diagnosed address-space limit explains why previous starts did not establish that the old layout was sufficient.

## Open

- Record a reproducible `smoke.tsv` route with the actual starting save, inputs and observed frame/time threshold. Do not invent a route from the owner's gameplay confirmation.
- Generate `shader_files.tsv` from a complete split of the matching base/update files. The shipped survey cannot prove which other files contain additional shader pairs. Keep the existing full scan until this inventory is established.
- Measure median/slowest frame times and elapsed game time at 30 and 60 FPS, and verify fresh-profile reload on the update and Prepare under consolidated 0.2.0 on Moto G100.
- The existing PR combines shared code and the game profile at the owner's explicit request. The upstream split-PR rule remains a review finding; it is not waived by changing a test or adding an unrelated dependency.
- Retest both mode-switch directions in the update and the working base after the resolution-event correction below. The supplied captures predate this correction; do not claim the visual failure is fixed yet.

## Resolution-event investigation (2026-12-12)

The supplied `grid-mode.tsv` contains frames 0–4264 from `4c01bc22`; the matching `0100DC800A602000-20261212-082417.log` confirms `DM_VK_RC_LOG=20000` and NVN call counting were active. Across the whole capture, 149,519 NVN draw calls match 149,519 replay draws in total. Individual frame counts can differ because recording and replay cross frame boundaries. The final draw calls and replay draws occur in frame 2416; all 1,848 subsequent frames contain neither. Neither render-enable API is called, and the matching log contains no conditional-enable, predicate or skipped-block diagnostic. This evidence rules out conditional suppression as the explanation for this capture, including reuse of a conditional block from before the change.

Frame 2415 has 206 draw calls / replay draws; frame 2416 has 43; frame 2417 has zero. Frame 2418 recreates the NVN window, three textures and a pool. The draw stop therefore precedes that recreation in the frame ledger. Three submissions and six BeginRecording/EndRecording calls per frame continue, carrying clears, copies, barriers and timestamp reports. Program binding stops. This is loss of draw generation upstream of the Vulkan draw path, not a stopped submission queue.

The matching log records Handheld → Docked, notifications 30 then 31, a new 1920×1080 window and the docked performance configuration. It contains no focus change or new error after the transition. SGSR was already enabled before the failure; the earlier pool-eviction message is absent at this transition. Neither observation proves an alternative cause. This capture uses the owner's 60 FPS setting; the earlier 30 FPS capture is a different run.

One HLE incompatibility is proved independently of the visual symptom: `GetDefaultDisplayResolutionChangeEvent` bound its event with `EventClearMode_ManualClear` (0). Both supplied SDK versions attach it with `EventClearMode_AutoClear` (1), consistent with the [libnx API contract](https://switchbrew.github.io/libnx/applet_8h_source.html). The host's `hle_bind_system_event` forwards that mode to the SDK unchanged. With manual clear, a successful TryWait does not consume the signal; the HLE resolution getter does not clear it either.

In the update, the notification-update path at main+0xbc0f80 polls the event, sets a pending-resolution flag, queries the current dimensions and dispatches the resolution-change event even when the dimensions have not changed. The base also polls and forwards resolution changes, through a different update path; its working behavior does not validate the host's event mode. Repeated invalidation is a supported explanation for interrupted rendering, but the captures do not directly trace those internal invalidations or prove this is the only cause of the black screen.

The shared HLE correction changes only this event to AutoClear. It does not reset renderer state, alter notification order, force an operation mode, disable conditional rendering, change pools, or add a game-specific patch. The native regression records the clear mode passed to the SDK and models its consumption contract: one undock must yield one successful wait followed by 1,848 unsuccessful polls; docking and another undock must independently notify both registered observers once, with no event for an unchanged mode. Before the fix, five assertions fail; after it, all 151 `t_oe` checks pass with ASan/UBSan. The fixture models SDK wait semantics; it does not run the game or a GPU.

Additional focused regression run: 31 passed, 11 skipped (eight SPIRV-Tools-dependent cases and three JDK-dependent cases). This covers production HLE compilation/program launch, Vulkan library ABI/window/query paths and save-source checks. It does not replace device testing. No shader-chain, capture-import, Prepare, keyboard/save implementation, controls, Android API 31 or signing configuration changes accompany the correction. Keep the PR Draft and retest both versions before claiming the screen issue resolved.

## Strict UBSan callback follow-up

The `65aa6cba` fixture still fails when Clang's function-type sanitizer is restored. The registered UTF-16 setter is called through a function type using an independently declared anonymous reply struct; the standard fixture also passes typed callbacks through setters declared with `void *`. Equal payload sizes do not make those C function types compatible.

`hle_swkbd.h` now gives production code and both fixtures the same tagged UTF-16/UTF-8 payload and callback types. The fixtures retain their byte/offset and state checks, and their setters/callbacks use the matching types. The temporary `-fno-sanitize=function` exception is removed: Clang runs `-fsanitize=undefined,function` with recovery disabled. Production callback layout and keyboard behavior remain unchanged. The native Makefile tracks the new header.

Readiness cleanup removes only the unused iOS `.metallib` store hint and documents the already-consumed `shader_scan full` policy in the key reference. It does not fabricate a shader inventory, smoke route, frame-time measurement or completed phone regression. The evidence-dependent findings above remain release blockers.

The readiness checker also distinguishes the reviewed branch's configured tracking ref from another PR. A local commit ahead of its own remote is no longer reported as stacked on that remote; an actual distinct branch at the same ancestor still requires its dependency declaration. Its synthetic regression checks both cases.

## Integration with consolidated 0.2.0 (2026-12-11)

Status: the owner confirms base v0 gameplay and both Docked/Handheld transition directions work after `45c5ea77`. The update 1.10.1_70328 still turns fully black, including the HUD, after a mode change. The latest supplied trace summary reports 822 shaders / 918 modules, no newly missing shader, no failed pipelines, and a drop from 61 draws / 39 render passes per frame to zero after NVN window reinitialization. Its resource-lifetime or command-generation cause remains open. This integration neither claims to solve it nor disables mode switching.

The branch incorporates consolidated main `1cd746651a8e0590c1df1cbbd63aa3e629c97399`, retaining `45c5ea77` and earlier stack, keyboard, save-flow and capture-import corrections. The original virtual controls, Android 12 identity and permanent signing are inherited from that main. The multiversion survey tables and memory values are unchanged.

The new official runtime capture/reuse code does not replace explicit raw NVN import: its automatic boot path still depends on `/glslc_capture/` map entries. Keep `CapturedShaderInputs` and its per-executable ownership/stamps. The duplicate `captureEnvironment` reflection wrapper is removed in favor of the existing `Upstream.gameEnv` accessor; the capture inputs and their allowlist are unchanged. Prepare now combines that invalidation with the official independent code/shader kit invalidation instead of forcing both steps for every kit change. The renderer and shader-chain files are exactly consolidated main's; no GRID-specific GPU/resource change is added.

Merge resolution keeps the verified UTF-16 opening acknowledgement, initial text and visible/hidden state sequence alongside the official UTF-8 callback dispatch, optional delay and dictionary guard. The default UTF-16 path still prompts on the second Calc; the official UTF-8 path and its explicit countdown retain their timing. The launcher keeps the official column positions 47-58; the fork's presentation-lock flag moves to trailing column 59, with the prior 50-column full-scan kit format still readable. Focused JVM/native fixtures cover these boundaries.

Verification at `65aa6cba`: 428 focused cases pass across separate launcher/service and tool/graphics runs, with the affected keyboard harness rechecked after its Clang ABI adaptation. This includes 100 inline checks, 32 standard/UTF-8 checks in each dictionary-guard configuration, captured-input ownership, save UI, full/partial libraries, split/resume/version selection and the Vulkan ABI/window/occlusion/module-budget fixtures. All 269 profile configuration and static/runtime-equivalence checks pass; all 617 launcher Java sources compile. That historical fixture disabled function-type checking at its erased guest/native callback boundary; the strict UBSan follow-up above removes that exception. ASan/UBSan graphics checks run with LeakSanitizer disabled because this executor uses ptrace. These are host regressions, not device validation.

No new phone/driver run or shader-library translation is claimed for this integration. The earlier byte-comparison results below apply to the pre-0.2.0 chain. Prepare/upgrade under the new APK must use the 0.2.0 chain; this source merge does not certify the old library as current or invent an equivalence hop. Test base and update separately on Moto G100 before considering merge. The update black-screen investigation remains pending.

## Remaining validation

- Both main modules contain complete GLSL sources and import glslcCompile. The static split reports no captured runtime GLSLC outputs. NXNative records 828 stages with additional captures on the update. Android's automatic boot-capture detector still depends on known `/glslc_capture/` rows, which the shipped survey does not have. Manual capture ingestion and local translation are now covered in [the base shader follow-up](#captured-base-shaders-and-the-black-3d-scene); runtime completeness, update onboarding and reload persistence still need device coverage. Do not fabricate shader keys.
- No DLC support claim is made. Recovered update logs report a missing High Res Car Textures DLC file; those runs do not validate that DLC.

## Captured base shaders and the black 3D scene

Status: the owner subsequently confirmed base v0 gameplay and both mode-transition directions after `45c5ea77`. The investigation and library measurements below describe the pre-0.2.0 correction; the consolidated build still needs its own device check. The owner confirms the keyboard correction works and supplied a base race screenshot with the entered name, working HUD/minimap/timers and 30 FPS over a black 3D scene. Reload persistence and a separate fresh-profile update check are not established by that screenshot.

The `bc7b6dcb752d` log `0100DC800A602000-20261210-181431.log` records vertex `7046c45e4c3bf628` missing at line 1768, before the first mode change at 1820. This is distinct evidence from the older mode-switch trace that stopped recording draws. Before switching, the new run still reports substantial replay draw workloads, zero failed graphics pipelines and zero draws skipped waiting for asynchronous pipelines, with no Vulkan/device-loss error. Those workload counters do not prove every draw was submitted: `VKA_BAD_MISSING` rejects a draw before pipeline binding. The screenshot demonstrates that presentation and HUD drawing continue, not that the scene targets contain valid pixels.

The owner's `GRID-v0-shaders.zip` supplies two complete pairs. Their controls declare GPU code 1.15 and their own 0x850-byte length. Hashing each complete control/code pair reproduces its file key exactly; the records are not stale or truncated.

| Key | Payload sizes | Established shader role and limit |
| --- | --- | --- |
| `1828526ca784a4da` | control 2,128 bytes; code 4,096 bytes | Fragment image-filtering program: uses fragment coordinates, one 2D combined texture/sampler and uniform slot 0, with green-channel gathers, neighborhood/contrast operations and directional sampling characteristic of FXAA. It writes color target 0. The exact bound render target, quality preset and draw order require a frame trace; the shader alone does not supply them. |
| `7046c45e4c3bf628` | control 2,128 bytes; code 3,072 bytes | Geometry vertex program, with seven vertex attribute locations and uniform slots 0/1/2; it writes clip position and multiple varyings. It is not a covering-triangle compositor vertex shader. The static cache's nearest variant is `f5d3c49804e87bd8`; the live program changes three uniform reads in slot 0 from vec4 index 11 to index 3 (byte offsets 176 to 48). |

The two vertex variants differ in three instruction bytes and 24 control bytes at `+0x7d0..+0x7e7`; their constant segment is identical. Translation independently exposes exactly the three different uniform accesses. Aliasing the live key to the cached shader would read the wrong data. No alias, masked shader key, fixed uniform remap, skipped pass or driver workaround is introduced. The pixel dump has no code-identical static-cache shader either. Missing entries are a proven reason for these programs' draws to be omitted, but only a fresh phone run can establish whether importing them fully resolves the black scene.

### Translation and byte comparison

The pinned translator DLL fingerprints and embedded source match the repository's lock and source. The unchanged Android chain is `04a530d214c6`, with common chain `f36b2a1bcf19`; Android answers use subgroup 64 and storage-buffer alignment 64, as in the device log. SPIRV-Tools validates the complete generated libraries for Vulkan 1.3.

| Private base input set | Shaders | Modules | Result |
| --- | ---: | ---: | --- |
| Static cache/main | 819 | 912 | all translated and validated |
| Same inputs plus the two device pairs, staged by the production Java helper | 821 | 915 | all translated and validated; all 912 old modules byte-identical; exactly three new modules (the vertex and two fragment variants) |
| Same inputs plus both device pairs and the earlier independently reproduced stock-program GLSLC output | 823 | 917 | all translated and validated |

The focused regression run passed 125 tests, including 23 capture-input checks, the native keyboard fixture (90 inline and 29 non-inline checks with UBSan), the captured startup-stack layout, split/pack version handling and documentation. All 541 launcher Java sources, including PackService, compiled against the Android API. No full native/graphics suite or new phone run is claimed.

The last set covers all four keys seen in the log. The two stock-program keys `0f1427177faa6f9c` / `78348115f3b22378` were reproduced in the earlier isolated base-GLSLC probe, including a byte-identical repeat. They were not in this device ZIP. The production correction uses the player's own files; no reconstructed output, shader binary or Vulkan library is shipped in the APK or repository. An absent `GRID-v0-glslc` folder does not invalidate the two valid NVN pairs.

### Apply the capture inputs on Android

The generic [captured-input correction](../../../peanuts-docs/reference/shaders.md#captured-nvn-variants-supplied-to-android-prepare) reads the game's Extra environment when Prepare is explicitly started. Select **base v0 first**, retain the `DM_NVN_SHDUMP` line pointing to the exported folder (or `DM_NVN_SHDUMP_DIR` pointing to it), install the corrected APK and start Prepare. The folder must contain the `.ctl` and `.code` files, not only their ZIP. New inputs invalidate split/shaders/pack even if the old pack was ready; code, shader chain, memory profile, pacing and save data are preserved. Imported copies remain available after removing the diagnostic settings. A different executable build ignores that already associated export folder; use a separate folder when capturing the update.

The profile's survey tables remain unchanged: the normal full scan builds a private profile for the actual dump and adds valid captures to it. Targeted/full/resumed parsing and hash validation remain the same. Captured inputs are opt-in; no investigative frame logging is enabled by default. The new helper logs only the presence of new inputs or a source belonging to another executable. No CPU/GPU/FPS gain is claimed.

No system-driver or Turnip run of this correction was performed locally. After Prepare, test the base race **before** changing operation mode, then both toggle directions and the update. The owner later confirmed the base scene and switching work after this correction; that result does not establish update switching or validate the subsequently integrated 0.2.0 renderer. Texture contents, target lifetimes, synchronization and any remaining base-only composition failure remain unproven if black persists.

## Android gameplay and optional frame cap

The owner reported successful Prepare and racing on Moto G100 (Android 12, Adreno 650) with Turnip 26.3.0.R1-OneUI: native Graphics 30 FPS and Performance 60 FPS, both stable. Turnip 25.3.0-R8 reported device lost entering a race. The five manual display-pacing overrides unlocked the Graphics frame rate; achieved rate and race-clock accuracy with the unlocked preset are not yet confirmed.

The existing Frame rate cap menu now offers 30, 60 and Game owned via `fps_limit_present`, `fps_modes` and `fps_present_lock`. Numeric caps force NVN interval 1, display pacing at 60 Hz and the selected host frame limit; Game owned restores the original game interval after restart. No executable, save, shader or RomFS edits are used. The base is offered experimentally. Remove manual pacing overrides before testing the menu. Check race clock against wall time at both caps, including cutscenes and all presets; no claim of a sustained 60 FPS in Graphics or correct timing until tested.
The test workflow packages the title only on `feat/grid-autosport-support`; it is not added to the stable release-kit catalogue. All stable titles, including BioShock, remain in the APK.


## Live Docked / Handheld transition: open

The owner reports a black screen when switching operation mode during gameplay. The December 6 update logs reproduce the transition with `DM_OE_SCRIPT=opmode=1@60,opmode=0@80`, including a run without resolution scaling. Notifications 30 and 31 are consumed, and `WindowInitialize` reports 1920x1080 on docking and 1280x720 on undocking. Textures are initialized and finalized during both transitions.

In `0100DC800A602000-20261206-100557.log`, the ten frame summaries before docking contain 760 draw calls; a later consecutive 100-frame sample has zero draws, 200 color clears, 600 counter reports and 100 downsample calls. `0100DC800A602000-20261206-101234.log` shows the same loss of draws (600 before, zero in the later sample). The API call counts are upstream of Vulkan replay, so a stale framebuffer alone does not explain why the game stops recording draws. This does not exclude texture/buffer readback or synchronization affecting the game's state.

The review traced HLE notification ordering, window recreation, texture snapshots, shape-aware image lookup, imageless framebuffer keys and fence-delayed image destruction. It did not establish which guest condition prevents rendering from resuming. No forced flush, mode lock, skipped notification or speculative resource invalidation is added. Live switching remains available; the bug remains unresolved until a causal correction is validated on the Moto G100.

The verbose `DM_NVN_COUNT`, `DM_NVN_LOG`, `DM_NVN_FRAMES` and scripted mode changes in those logs are manually selected test settings, not defaults in this profile or the APK workflow. Clear the manual script and tracing settings for normal play; do not remove the mode-switch capability.

[Technical review and verification](../../../peanuts-docs/development/audits/grid-autosport-2026-12-10.md).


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

The old host delivered only the typed string, then returned state 1 from the very first `Calc` after `Appear`. It therefore lost v0's typed name and prevented both versions' visible/hidden completion sequence. The generic [opening-response correction](../../../peanuts-docs/reference/services.md#inline-keyboard-opening-response-and-visible-state) supplies the missing acknowledgement and observable state. The regression reproduces the old consumer failures without Vulkan or a filesystem. The UTF-16 payload remains 502 units followed by length at `+0x3ec` and cursor at `+0x3f8`; `kappa` produces length/cursor 5 and a terminator, and the limit remains 14 UTF-16 units. There is no simulated A press, automatic name, game patch or forced save write.

### Reference comparison

- [nxnative #3729](https://github.com/seedds/nxnative/pull/3729) and its [keyboard implementation](https://github.com/seedds/nxnative/blob/main/dm/host/hle_swkbd.c) establish the same opening-text/visible-state correction. Only that inline change is carried, preserving this fork's non-inline layout discovery, text checks and big-stack trampoline. No investigative delay switches or extra per-prompt acknowledgement log are introduced. Upstream's reported base test on a Mac is not Moto G100 validation. Official Peanuts' retrieved keyboard source also lacks the staged opening response.
- [libnx reply processing](https://github.com/switchbrew/libnx/blob/master/nx/source/applets/swkbd.c) distinguishes UTF-16 and UTF-8 changed/enter replies and includes the cursor/length fields used here. [Ryujinx's inline implementation](https://git.axenov.dev/Museum/ryujinx/src/commit/380b95bc59e7dc419f89df951cdc086e792cb0ff/Ryujinx.HLE/HOS/Applets/SoftwareKeyboard/SoftwareKeyboardApplet.cs) explicitly sets Shown and pushes ChangedString on MustShow. These are protocol references, not imported emulator implementations.
- [Eden's applet implementation](https://git.eden-emu.dev/eden-emu/eden/src/branch/master/src/core/hle/service/am/frontend/applet_software_keyboard.cpp) keeps initial text, cursor, encoding and appearing/shown/hidden states separately, and returns a UTF-16 text area plus changed-string metadata. Its IPC applet/frontend lifecycle differs from this SDK-hook host. [Strato at ae1566a4](https://github.com/strato-emu/strato/blob/ae1566a48285816a87e81d4aeb40bd2f4e56e60b/app/src/main/cpp/skyline/applet/swkbd/software_keyboard_applet.cpp) stubs non-foreground InlineKeyboard in `Start`, so it is not a working inline reference at that revision.

### Save and shader boundaries

Line 1163 already reports atomic save commit #1 with 34 writes, **before** name entry. No later commit or filesystem error is logged after `OK 'kappa'`. This demonstrates that the mounted save can persist earlier writes, not that a new player profile was completed. No filesystem corruption or persistence defect is established; no save-service code is changed.

The missing stages `0f1427177faa6f9c` (vertex) and `78348115f3b22378` (fragment) in that earlier log are a separate rendering gap; Vulkan lookup cannot supply a missing keyboard callback or state. The later [captured base shader follow-up](#captured-base-shaders-and-the-black-3d-scene) establishes their runtime origin with exact compiler output, validates all four observed keys and adds manual capture ingestion to Prepare. None of that changes the keyboard protocol or invents replacement shaders. Diagnostic capture remains opt-in.

### Validation boundary

The new native consumer regression fails against `f7c10d59` before the correction and passes afterward with UBSan (90 checks); the existing non-inline keyboard regression passes 29 checks. The 111 focused tests cover the keyboard, captured stack layout, applet stacks, profile schema, versioned/targeted/resumed splitting, pack version selection and documentation. A further 32 tests cover profile refresh and save handling. All 230 profile checks and static/runtime equivalence checks pass. The full native `make -C dm/host/tests GAME=0100DC800A602000 run` is blocked by missing `clang`; the two keyboard fixtures run with GCC and UBSan through their portable boundary. The new Makefile target only compiles and executes the local inline fixture, with no downloads, product commands or game data.

These are HLE/ABI checks, not an execution of either proprietary game binary or an Android save test. Keyboard images, cursor-move notifications and complete UTF-8 inline-mode emulation remain unsupported; neither GRID build selects that mode. Initial-text conversion shares the existing one-prompt-at-a-time static-buffer policy to avoid adding another 1.5 KB to a guest thread's small stack. No performance gain is claimed.

On Moto G100, use a separate test user's empty save without deleting or overwriting the existing save. For base v0 and update separately: create both requested names, confirm in the game UI, finish profile creation, reach the menu, then close/relaunch and verify the new profile and name reload. Check the usual system and Turnip drivers and retain the new log if any step fails. Importing a completed save does not validate this flow. There is no connected device here, so neither fresh-save result is marked passed and this Draft remains unready for merge as fully validated support.

### Found on this game

- [Thread stacks placed at random in the stack region](../../../peanuts-docs/reference/memory.md#thread-stacks-placed-at-random-in-the-stack-region).
- [Inline keyboard opening response and visible state](../../../peanuts-docs/reference/services.md#inline-keyboard-opening-response-and-visible-state).
- [Captured NVN variants supplied to Android Prepare](../../../peanuts-docs/reference/shaders.md#captured-nvn-variants-supplied-to-android-prepare).
