# Integration of official v0.2.2-1

The integration starts from the owner fork's main `c3a741eb455827a0bdcbb49eec96274cbeb246f3` and merges exactly official `v0.2.2-1`, `7ee9f0c957e9dc88ecb4c696062a41b819a0dc36`. The shared ancestor is official `v0.2.0-1`, `24f42e1b109dde7fd6c86c4fa5b66fec12379739`, already integrated through PR #20. All earlier fork ancestry remains; no squash/replay of already integrated changes and no later release is included. There are 454 incoming commits, 747 upstream paths and 94 paths also changed by the fork.

## Resolution decisions

Git reported 40 conflicted paths, including modify/delete conflicts for the virtual-control system deliberately excluded in PR #20. Decisions:

| Area | Result |
|---|---|
| Virtual controls | Keep original TouchControls.java and native virtual-input sections byte for byte, their layout/preference namespaces, visibility and editor. Exclude upstream virtual skins/layout pages and their tests. Remove the new Activity hook which depended on the excluded editor. Retain unrelated physical controller, screen, language and launcher improvements. |
| Prepare / Job / PackService | Combine official multi-program and stale-DLC-split handling with the fork's strict base/update requirement, source validation, completed full-scan recovery, scanner invalidation and per-build capture inputs. Clear per-job capture environment before applying the selected job; preserve the checked title/build identity instead of importing another game's global capture folder. |
| NVN commands | Keep callback enable/disable and SDK 4 descriptor-pool prefixes; add the official stable command-memory size and disjoint grant/tail handling. |
| Vulkan | Retain critical-output protection, counters and replay look-ahead. Adapt bounded prioritized hints to official 144-byte learned program records and a separate hint queue; preserve official burst draining/pacing for ordinary programs. Combine release-ordered query publication with upstream dirty-page write announcements and JUMP validation. |
| Shader readers | Union the reader registrations, including the fork's embedded KPKL reader and Forge/RPF6 paths. Combine version 8 PAK handling, inline/shared archive classification, complete-scan failures and upstream Zstd/Unreal archive skipping. Use official streaming UnityFS architecture with the fork's malformed-range/decoded-size checks and a compatibility entry point. Keep disk-backed split payloads and per-build source maps. |
| Account images / VI | Retain the fork's default JPEG, null/short-buffer guards and add official JPEG format validation. Retain the bounded named-display opener with official invalid-name results. |
| Documentation / catalogs | Combine provenance and notes, then regenerate catalogs, credits and patch documentation from the merged profiles. The catalog remains all 208 shipped fork games, including every official shipped title, with 297 source/runtime profiles. |

## Local behavior preserved

No source profile file for Team Sonic Racing, ARK Ultimate, GRID Autosport, Samurai Jack or Gas Guzzlers Extreme differs from the starting main. All other fork-only profiles remain present.

- Team Sonic Racing and ARK retain profile-scoped `sb_unbounded off` (`DM_VK_SB_UNBOUNDED=0` by default); other games keep their own defaults and explicit user overrides still work.
- ARK retains `pso_protect_outputs on`, required base plus update `v1114112`, replay hints, asynchronous graphics/compute and the launcher fix. The new hint queue remains capped at 64, preserves FIFO order and retries rejected hints.
- GRID retains base/update metadata, captured shader inputs and its Handheld/Docked path; Samurai Jack, Gas Guzzlers and the other merged supports remain included.
- minSdk 31, original main app ID, permanent signing certificate and main's save/configuration roots are preserved. On this integration branch only, APK identity is `dev.nxnative.android.peanutsexperimental`, label Peanuts Experimental, version 0.2.2: it installs beside main. This separate app has its own Android-private data; main's saves/configurations are not migrated, rewritten or removed. Existing independent DLC selection and stored paths remain.

## Official changes incorporated

The exact tag brings Vulkan texture-write indexing, pending-write coverage, GPU address/uniform-copy/vertex-stream memoization, program lifetime/command recording fixes, pipeline learned-state/preparation improvements and depth/vertex behavior fixes. It also brings shared-storage save comparison and incremental commits, multi-program collection preparation, console language and rotation options, frame-generation/display/audio pacing, new readers/profiles and update recognition. Imported source profiles are not represented as device-tested on Adreno 650.

## Shader-chain consistency

The official release documents a Prepare failure because its tools and checked-in Vulkan chain header disagreed (upstream issue #3253). The merged fork likewise needs its own generated header because it retains extra translator capabilities. Run the merged tool's `vk_android_build.py --header`; it produces chain `678f5a53660f`, retaining ABI `288a138fa7d1`. This is regeneration from the requested snapshot and retained fork tools, not an integration of 0.2.2.1 or later. No equivalence/stamp-only row is fabricated. No real game extraction, shader translation or shader byte comparison is repeated. Existing compatible-ABI libraries can remain playable while normal library update logic acts; actual reuse and Prepare still require phone validation.

## Validation and delivery

Local checks and limitations are recorded below after completion. Android Actions performs APK packaging and verifies the pinned permanent signer SHA-256 `482ff0be91435830db6b1b2fc68f8836326ddb18c01d0da0f3486bb8e4fe1bfc`. Exactly one final update of this integration branch triggers its Experimental APK lane; no workflow polling, main merge, device install or game-branch update is authorized here.

The remaining device checks are Moto G100 / Android 12 / Adreno 650 with the owner's Turnip driver: existing saves and independent DLCs, familiar touch controls, cold/warm pipeline startup and frametimes, Team Sonic Racing FPS, ARK's first-frame terrain and GRID's live mode switch. No graphics or performance result is inferred from source tests.

### Completed local checks

- Launcher: all 626 Java sources, including on-device PackService, compile against Android SDK 36 with Java 17 source/target compatibility. The APK workflow retains JDK 17 and minSdk 31. Local JDK 21 prints existing deprecation/source-path warnings.
- Profiles: all 297 package/highest-build checks pass. Runtime macro/schema checks and field-for-field compile-time/runtime/seed comparison pass for all 297 profiles; environment overrides pass. Runtime version stays 25.
- Focused compatibility batch: 70 tests pass, two existing platform-dependent skips; includes production NVN command-memory behavior, API 31/signing contracts, outputs, targeted/full scanning, DLC picking/input handling and captured-shader ownership (23 assertions).
- Preservation/Vulkan batch: 18 tests pass, covering original control hashes, Android identity, selective ARK/Sonic SSBO behavior, output-protection decisions and bounded/retryable pipeline hints, plus official classic-render-pass preparation.
- Reader/profile batch: 45 tests pass, covering official Unity streaming, PAK v8a/v9/Zstd/LSLG/deletion handling, disk-backed split, strict ARK Prepare, Darksiders profile and GRID stack reservation.
- Native/JVM follow-up: 11 tests pass for learned-program format/pacing, program-launch HLE, account images and the fork's Unity range/memory checks.
- Catalog, generated patch documentation and publication checks pass. Imported TSV trailing tabs represent empty table cells and are retained from the official snapshot.

Initial checks exposed test fixtures still using the old pipeline-record shape and the old literal app-ID command despite main's existing variable-based identity. These fixtures now exercise the new record shape and real workflow identity. A first tool batch also named a nonexistent test module; the final batches above use the existing modules. The execution environment cannot run LeakSanitizer under tracing: native harness rechecks retain ASan/UBSan with `ASAN_OPTIONS=detect_leaks=0`, as in the previous integration. Python 3.12 tooling needed the Zstd compatibility package; the Actions workflow uses Python 3.14.

### Hint scheduling follow-up

A production-worker harness reproduced a semantic integration regression: a replay hint queued while normal learned work yielded to the optimizer was left waiting in the hint queue. The worker now checks for hints between normal-work waits and pacing sleeps and returns to its priority queue. It still yields to actual asynchronous draw misses, retains the official recording/pacing policy for normal programs and never puts speculative hints into the learned list. The existing pacing harness now queues a hint while the optimizer blocks ordinary work, checks that only the hint compiles, then releases the optimizer and verifies ordinary progress resumes. The test failed before this correction and passes afterward; all six scheduling/hint/classic-render-pass follow-up cases pass.

### Android 12 native build

The complete generic `nxhost` target configures, compiles C/C++/AArch64 assembly and links successfully with Android NDK r28c (28.2.13676358), arm64-v8a, ANDROID_PLATFORM=31, Release, including the Peanuts runtime, codecs, import/host services and Vulkan/LSFG. The final ELF is AArch64. All six conflicted production C units also compile separately with the real generic-host flags and API 31 NDK headers. Existing warnings remain (including const qualifiers in temporary texture wrappers); no warning-free build is claimed.

This local build uses Unix Makefiles; its first invocation reached the assembly generation step and found that generator's output directory absent. Creating the local build directory `gen/asm` allowed the cached build to finish. No source or shipped behavior was changed for this build-directory issue; the APK workflow uses Ninja. APK resource linking, packaging and the signer check are delegated to the single requested Actions build, whose completion is not monitored.

### Final Java and save checks

A complete Temurin JDK 17 compiles all 626 launcher sources against Android SDK 36. The save-specific batch passes all 60 tests, covering save backup/restore, shared-storage conflict comparison, folder selection, user isolation, locks, journal recovery and incremental commits. The initial save command could not use `--release 17` with the environment's reduced JDK 21 because its ct.sym API signatures were absent; rechecking with the same JDK major as Actions resolves that tooling failure without a source workaround. The issue forms are regenerated for the merged 208-game catalog and their check passes.
