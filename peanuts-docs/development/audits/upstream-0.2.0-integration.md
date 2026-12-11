# Selective upstream 0.2.0 integration

## Scope and source snapshots

- Fork base: `d5a7e13c732da5960ed6604539c7c1948650c514` (main at the start).
- Official release: `v0.2.0-1`, commit `24f42e1b109dde7fd6c86c4fa5b66fec12379739`.
- Common ancestor: `663e598b3c9381410eae6ba66be1afe7dbf587ce` (0.1.11).
- Integration branch: `integration/upstream-0.2.0`. Main was excluded from integration writes; the owner subsequently authorized its merge after Moto G100 validation and the final checks below. Experimental refs remain excluded.
- The upstream range contains 644 commits and changes 2,862 paths. The fork range contains 104 commits and changes 293 paths. The initial merge reported 56 unresolved paths, including documentation relocations and independent additions of the same games.

The [commit inventory](upstream-0.2.0-commits.tsv) enumerates the entire official range. The [fork-path inventory](upstream-0.2.0-fork-paths.tsv) accounts for every fork path, its original Git blob, destination and resulting digest. Unmodified official changes are imported from the release, rather than reimplemented. Review of overlapping code and the regression comparison are described below. The inventories are a coverage record, not proof of gameplay on every title.

## Virtual controls: explicit exclusion

`TouchControls.java` is byte-for-byte identical to the fork base (SHA-256 `78d061c6b3447a325ae75dc542290cf8ecfad36181d6efa2dcf23ee1057b5306`). The complete virtual-input sections of `input_map.c` and `input_map.h` are also byte-for-byte identical. This preserves drawing, hit testing, pointer ownership, dragging, per-control sizing, group migration, screen-shape layouts and preference keys.

The new `dev.peanuts.touch` model, painter, editor, settings page, color page, floating/swipe-stick helper and their manifest activities are excluded. New touch tuning and contact-area JNI interfaces are excluded. Settings and the quick menu use the existing controls. Auto hides on connection and restores on the last disconnection as before. New physical-controller setup, per-device maps, artwork and player joining are retained; their new virtual-player takeover option is excluded.

`peanuts/tests/test_upstream_020_preservation.py` pins these requirements, the profile schema, Android 12 and signing identity. Player documentation describes the retained controls.

## Overlap and redundancy decisions

| Area | Evidence and decision |
|---|---|
| Cumulative occlusion reports | Fork commit `37728880` and upstream's first-report implementation solve the same missing-reset problem. Use the official cumulative baseline and submission-end query reclamation. Keep the fork's release publication of the completion timestamp and unaligned-address handling. Synthetic no-reset, reset, wrap, unavailable-result and publication cases pass. |
| Cube views | Both trees handle cube counts, but upstream also widens some explicit 2D face views when the shader asks for a cube. This is not equivalent to the fork's bounded registration rules. Keep its explicit cube validation and six-face cube-array support; retain the other official view improvements. Production view tests pass. |
| Geometry SPIR-V capability | The official translator still lacks the fork's geometry `ViewportIndex` capability helper. Keep `spv_caps.py` and its chain contribution. Do not assert byte identity with official shader libraries. |
| Memory | Keep shared module accounting for GetInfo, SetHeapSize and physical maps, shrinking/reopening behavior and bounds. Combine it with the official Switch alias layout and selectable map-limit pool. Preserve 108 MiB module accounting and 3,176 MiB heap for Xenoverse 2 within the same 3,285 MiB application pool. |
| CNMT program selection | The old index-zero-only restriction is superseded by official multi-program selection. Generalize the fork's checked parser to the selected index, retaining complete-table bounds and duplicate-record rejection. Importer tests pass. |
| Program relaunch | Official multi-program support does not replace the fork's process-death-gated self-relaunch. Keep the binary, index-zero Binder handoff and use the official bridge for other program indices. Apply legacy parameter cleanup before official handoff parameters, so the previous index is not erased. |
| Offline HTML | Official auto-acceptance is not equivalent to the fork's working local WebView. Keep the real offline document applet, same-origin embedded documents, BKTR extraction and virtual gamepad input. Apply the official dialog styling to its error dialog. |
| Prepare schema | Official columns 47–56 conflict with the fork's former columns 47–48. Preserve official columns intact and append partial coverage at 57 and full-scan policy at 58. Update both producer and consumer and their JVM fixtures. Cached 49-column fork indexes retain their partial/full-scan fields through a backward-compatible parser; a policy is not interpreted as the new code flag. |
| Shader readers and caches | Retain bounded Forge work units, strict RPF6 decoding, UE3 spooling/LSLG, selective Unity resource streaming, per-build FighterZ locations, main deduplication, full-scan receipts, asynchronous readiness and the streamed payload store. Integrate the official reader registry, DNBC reader, cache indexing, result batching and dependency-closure hashing. Custom TTARCH2 and Forge/RPF jobs are dispatched before catch-all archive readers. Resume integrity and unreadable-result retry remain enforced. |
| Texture-follow keys | Preserve FighterZ's existing `tex_flush_upload` and `tex_dirty_upload` overrides. The official rule retains a distinct legacy-key path; their redundancy is not proved. The regression explicitly permits only these preexisting overrides. |
| Red Dead Redemption | Both maps contain the same 3,583 shader keys. Preserve the fork's build rows, sources and cap policy. Add official pair records (88 extra rows) and its old-Qualcomm push-descriptor opt-out. The catalog contains one entry with combined credits. |
| Burnout Paradise | Both maps contain the same 376 keys. Preserve the fork map and settings, add official display-interval policy and combine catalog credits. |
| FighterZ | The fork map has 12,595 keys, including all 12,542 official keys and 53 additional base-version keys. Preserve the entire fork map, per-build maps, 1.0.0/1.50 build metadata and Prepare fixes. |
| DLCs and saves | Keep independent multi-file/folder DLC selection and validation. Keep the application ID, permanent signer, save roots, user-save layout and installed preference namespaces. Import-save improvements are included. Existing saves are never rewritten or deleted as part of this integration. Real save loading remains a device check. |

No complete fork correction is dropped merely because an official commit has a similar title. The two tables enumerate the source changes; original kit-note provenance is retained alongside the official histories. The APK includes the previously packaged Constance and BioShock profiles explicitly, as well as the other fork games: 207 catalog cards and 268 source profiles.

## Official improvements retained

The release's graphics, shader translation, synchronization, host/service, save-request, memory, audio and compatibility changes are imported. So are shader translation batching, reuse across app updates, dependency-based scan invalidation, Home idle rendering changes, theming and dialogs, the physical Controllers page, session reports, save import and the remaining launcher improvements. Official translator and third-party version changes come from the exact release snapshot. The fork makes no independent third-party edits.

The shader chain header is generated from the merged tools. No unverified shader-equivalence row or fabricated upgrade hop is added. The upstream's historical binary-upgrade path already stops before its current chain; the fork's geometry capability also changes the chain. A shader rebuild may therefore be necessary. Changed-shader reuse is integrated, but its actual reuse rate and performance are unmeasured on the Moto G100.

## Validation

See the final test results appended below. The complete tool and Peanuts suites were run, with failures compared against separate checkouts of the starting main and official release. Focused preservation tests cover real production C paths and JVM consumers rather than relying only on merge success.

No Android device or original game shader payload was used during the initial integration audit. Full SPIR-V translation and byte comparison of real game libraries, coverage of both GPU drivers and measured frame times remain outside that source audit. The owner's subsequent Moto G100 validation is recorded below.

## Device validation before merge

1. Install over the existing signed Android 12 app. Confirm the signer, installed saves and user settings remain accessible.
2. Check the familiar controls and editor, multi-touch, resizing, rotation and saved positions. Connect/disconnect a physical controller and verify Auto/On/Off behavior.
3. Test Prepare on existing packs and both supported FighterZ builds; test a full-scan title and Constance's update. Record whether shaders were reused or rebuilt.
4. Load existing saves and create/reload a new save. Exercise multiple independently selected DLCs in FighterZ or Xenoverse 2.
5. Check BioShock's offline pages, Xenoverse 2 startup and gameplay, and the other owner-added games. Compare the system driver and Turnip on the Moto G100.

One signed Android 12 build is triggered by the final push of this integration branch. No merge, experimental-branch update, build polling or device installation is performed.

## Final local results

| Check | Result |
|---|---|
| Complete Python tool suite | 2,183 tests executed; 9 failed/error results and 137 skipped in the broad run. The ancestry-window failure passed after completing the merge commit. The other 8 cases also fail in the official release checkout. |
| Complete Peanuts suite | 1,905 tests executed; 9 failed results and 11 skipped in the broad run. Four new catalog/help checks were corrected and retested. The remaining 5 failures reproduce on the official release with this JDK. |
| Final catalog, settings help, credits, documentation, preservation invariants and rewriter ancestry follow-up | 43 tests passed. |
| Cached-index and Prepare follow-up | 54 tests executed, 5 skipped, no failures; legacy 49-column indexes and the current 59-column format preserve their scan policies. |
| Focused production/JVM preservation suite | 90 tests executed, 6 skipped, no failures. Includes touch/editor persistence, DLC selection, full/partial shader receipts, movie EOS, command allocation with ASan/UBSan, cube views and module budgets. |
| Native memory/heap/dirty-page/account-image targets | Passed: 4 KiB and 16 KiB pages, constrained/unconstrained/Switch pool, heap audit, profile budgets, retained/shrunk pages, dirty tracking and image fallback. |
| Importer | All 14 CTest cases passed. |
| Source/runtime profile validation | All 268 profiles passed; runtime profile schema and C regions agree. Runtime version remains 25. |
| Launcher Java against Android SDK 36 | All 616 sources compiled, including PackService. The build still targets Java 17 and minSdk 31. |
| Publication gate | Clean; no private data or forbidden attribution in the integration delta. |

The remaining tool cases are the removed desktop/Mac host tests (`test_nsp.Host`, `test_regress`, `test_own_compilers`), two Mach-O SPIRV-Cross execution checks on Linux, the existing `Any` omission in the synthetic Vulkan locator fixture, the historical shader-upgrade path, and the existing save-ZIP JVM failure. The five remaining Peanuts results are the amiibo-picture, app-updater and three fake-Nextendo JVM checks: their `-Xlint:all -Werror` compilation treats JDK 21's deprecated URL constructor as an error; the official checkout reproduces them. They are not presented as passes. The signed APK workflow uses JDK 17.

The complete native host `run` target was attempted and remains blocked by upstream desktop-specific fixtures (including old CommonCrypto references in `t_nro.c`) on this Linux host. Its portable preservation targets above pass. No game/GPU/device coverage is inferred from those tests.

No whole-suite rerun is claimed after the final small help/catalog fixes: the affected 43 follow-up tests passed, and the production launcher compilation and preservation suite cover the resulting integration. CI and the device remain independent validation.

## Readiness CI follow-up (2026-12-11)

Android APK run 48698357872 failed because its standalone `javac` source list omitted `OnlineEnv`, which `Readiness.gameEnv` uses to exclude launcher-only online keys. Both Android workflows now compile the real `OnlineEnv.java` alongside `Readiness.java` and its JVM tests. The runtime filter and all existing checks remain intact.

A regression executes the actual Test readiness shell block from each workflow with a fresh temporary output directory and isolated classpath. It reproduced the missing-package error in both workflows before the fix and passes after it. All 30 focused tests passed (readiness, online environment policy, recommendations, presentation prewait, known drivers and integration preservation), with no skips. All 616 launcher Java sources also compiled against Android SDK 36. Local compilation used JDK 21 with Java 17 source/API compatibility; the Android workflows retain Temurin 17.

This follow-up changes no production Java or native code, APK identity, signing configuration, virtual controls, profiles or save handling. Commit `d44e17d6` remains the integration parent. APK packaging/signing and Moto G100 runtime validation remain separate checks; no merge or experimental branch update is included.

## Native OE build follow-up (2026-12-11)

APK run 48771050438 passed readiness and launcher Java compilation, then failed compiling `hle_oe.c`: the integration retained a second `nxhost_program_callback` and second registrations/definitions of TryPopLaunchParameter, GetPreviousProgramIndex and ExecuteProgram. The redundant block is removed. Its three function bodies matched the retained binary-parameter and self-relaunch helpers after whitespace normalization; the callback definition was identical. The unified entry points still dispatch to those helpers, or to the official file-parameter and multi-program bridge.

The unmodified production translation unit reproduced the CI errors locally before the removal and passes C syntax compilation afterward, including its real HLE registration macros. Both Android workflows now run that check and the native launch tests before building the APK. The OE harness calls the production C bodies; on x86 only, its AArch64 stack trampolines are replaced with direct C registrations for the host test.

All 17 focused tests passed without skips: the production translation-unit check, the complete OE and binary launch-state harnesses with ASan/UBSan, five integration-preservation invariants, two applet-stack checks, six save-UI wiring checks and the Vulkan loader compatibility harness. The added OE checks cover binary parameters containing NUL bytes, one-time consumption, short buffers, previous program indices, index-zero self-relaunch and nonzero multi-program dispatch with both callbacks installed. Existing file-parameter, notification, operation-mode, acceptance/refusal and concurrent-call checks remain enabled.

No production behavior is rewritten in this follow-up: only the proven duplicate native block is deleted. The readiness fix, original controls, signer, API 31 identity, save paths, profiles and experimental refs remain intact. Full Android linking/packaging and real-device execution are still separate validation steps; no local APK success or Moto G100 gameplay result is claimed.

## Final pre-merge review (2026-12-11)

The owner reports that APK run 48822356316 works correctly on the Moto G100 with Android 12, including the fork's original virtual controls, and authorizes the merge after this review. This is the owner's device result; no driver version, individual game coverage or frame-time measurements are inferred from it.

The APK job completed all compilation, readiness, native launch, launcher Java and permanent-signing steps. Its actual signer certificate SHA-256 is `482ff0be91435830db6b1b2fc68f8836326ddb18c01d0da0f3486bb8e4fe1bfc`, matching the pinned permanent signer. Min SDK 31 and `peanutsapi31` remain unchanged. The final workflow drops its temporary integration-branch trigger and uses version `0.2.0`; removing the suffix preserves version code 200000, so it does not create a downgrade from the tested APK.

Review of the fork's production delta against the official release and of shipped profile/build options found no added temporary diagnostics or enabled trace settings to remove. Existing upstream logging, crash reporting and opt-in diagnostic facilities are retained. Original controls and native virtual-input sections still match the pinned starting-main hashes. No game profile, save layout, DLC implementation, permanent key or production runtime source is changed by this final cleanup.

One outstanding CI fixture failure was corrected: the offscreen cube test extracted `vka_rp_end` without its new `vka_rcg_close` dependency. It now extracts the real close implementation too, records its conditional-render command, and checks that it closes inside the pass exactly once while a closed condition issues no extra command. Strict compilation and UBSan pass with real llvmpipe offscreen rendering: 12 faces at seven mip levels retain their contents across 168 passes, and cube/cube-array samples match. The production rendering code and assertions remain intact.

The full-suite run also exposed a race in the unchanged official amiibo fixture (blob `01cf0016b0643229d84b4709dbc33dd00d2fb66b`): it observed a worker's new state before the worker had posted its event outside the mutex. Its existing bounded wait now observes both state and event; the exact-once notification assertions and time limits remain unchanged. No amiibo runtime code changes. Local native sanitizers use leak detection off because LeakSanitizer cannot run under this execution environment's tracing; ASan and UBSan remain active.

The complete Android runtime and Xenoverse validation command blocks pass locally with JDK 17, Clang 19 and a required Vulkan driver; portable native memory/account targets pass, all 14 importer CTests pass, and all 268 source/runtime profiles validate. Full-suite results and the final head/check state are recorded in the PR at merge time. Historical broad-suite platform limitations above are not reclassified as successful runs. No experimental branch or PR is updated by this merge process.
