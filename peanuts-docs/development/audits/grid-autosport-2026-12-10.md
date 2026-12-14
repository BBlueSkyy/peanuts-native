# GRID Autosport technical review - 2026-12-10

## Consolidated 0.2.0 follow-up

The branch was updated over consolidated main without a new rendering fix. The owner-confirmed base result, pending update mode-switch failure, overlap review and conflict resolutions are tracked in the [current game note](../../../dm/games/0100DC800A602000/README.md#integration-with-consolidated-020-2026-12-11). Historical measurements below retain their original chain and device scope.

## Follow-up after the base v0 retest

The owner later supplied hash-valid NVN pairs for the two remaining base keys. Their roles, the geometry variant's three changed uniform accesses, complete SPIR-V validation, the unchanged 912 common modules and generic Android Prepare capture ingestion are recorded in the [captured base shader note](../../../dm/games/0100DC800A602000/README.md#captured-base-shaders-and-the-black-3d-scene). A device run of the corrected Prepare/library remains pending; this does not close the black-scene or live-switch investigation.

The later `f7c10d59` trace reaches new-profile naming. Its missing inline-keyboard opening response and visible/hidden transition, independent base/update callback analysis, save/shader boundaries and pending fresh-save device validation are recorded in the [new-profile note](../../../dm/games/0100DC800A602000/README.md#new-profile-name-entry). The original audit below predates that evidence and the shared HLE correction.

The later `a07b8c19` base-device trace and matching ExeFS establish a preexisting stack-region capacity defect. The profile correction, native regression, comparison with earlier revisions and remaining device validation are recorded in the [current game note](../../../dm/games/0100DC800A602000/README.md#base-v0-startup-stack-exhaustion). The audit below is the earlier snapshot; its statements about unchanged memory and unavailable base evidence apply to that audit, before this follow-up.

## Decision

Keep the existing multiversion support and optional 30/60 FPS presentation controls. Integrate current main, fix the two proven integration-test failures and reconcile the notes with recovered evidence. No rendering, memory, HLE, shader translation or performance algorithm is changed by this review. The FPS helper loses an unnecessary Java compilation dependency without changing its values. No CPU, GPU or RAM improvement is claimed.

**Not ready for merge as resolved support.** Live Docked / Handheld switching still produces a black screen reported by the owner. The recovered traces narrow the failure but do not identify its root cause. Switching remains available. A resolution requires a causal correction and an actual Moto G100 test, in both directions during gameplay. No speculative fix or mode lock is introduced.

## Provenance and scope

| Item | Revision / evidence |
| --- | --- |
| Existing support | [Draft PR #12](https://github.com/BBlueSkyy/peanuts-native/pull/12), `feat/grid-autosport-support` |
| Initial multiversion profile | `2b578bb14a12` |
| Optional 30/60 FPS presentation | `3e95b3f81e4e` |
| Previous main integration | `074a3170003b5daa07eefc1e8b2d9528b7841d56` |
| Main used for this review | `d5a7e13c`, including BioShock merge #19 and the Bulletstorm library UI correction |
| Official Peanuts main | [igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/commit/663e598b3c9381410eae6ba66be1afe7dbf587ce), `663e598b` (0.1.11), checked through GitHub during review |
| Engine/profile reference | [nxnative GRID profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100DC800A602000) |
| Recovered device traces | `0100DC800A602000-20261206-093351.log`, `0100DC800A602000-20261206-100557.log`, `0100DC800A602000-20261206-101234.log` |
| Recovered analysis inputs | Original preliminary profile/verifier, two earlier optional Graphics preference modifications, update ExeFS with all four modules and NPDM |

The original two support commits add profile data and a launcher presentation policy. They contain no GRID-specific Vulkan backend, allocator, texture-alias, HLE or executable patch. Main already contains the shared runtime corrections. The review preserves all of main and does not integrate any other experimental game branch. The complete original support history remains a parent of the published update.

## Confirmed findings and corrections

| Finding | Evidence | Correction |
| --- | --- | --- |
| Main integration conflicts in APK workflow | Both branches append different branch selectors and different games to the same workflow blocks. | Preserve both GRID and BioShock inclusion, the stable catalogue and permanent signing. Keep GRID on its experimental branch. |
| Default-cap audit inventory is stale | `test_android_stats_cap.DefaultLimit.test_the_games` fails only on the GRID tree: `0100DC800A602000` already starts at 60 under the existing opt-in presentation policy. | Add GRID to that explicit audit inventory, with the unresolved race-clock validation stated. Do not alter its default or timing behavior. |
| FPS helper introduces a Java compilation dependency | `Profile.java` now names `FrameRateCaps.GAME_OWNED`, although many existing JVM fixtures compile `Profile` alone; those builds fail with `cannot find symbol FrameRateCaps`. | Use the stored Game-owned value already used by `Profile.fpsRestart`. Existing 30/60/Game-owned policy tests continue to check the exact generated values. |
| Generated patch index is stale | `test_docs.PatchIndex.test_index_is_current` fails only on the GRID tree. | Regenerate with `dm/tools/docs_patches.py` after the main integration. |
| Documentation obscures validation boundaries | Games table says Android unverified, while the game note records owner-validated update racing; the heap is called unverified despite recovered startup measurements. The live mode-switch failure has no current status section. | Record historical device evidence, owner reports, open transition bug and missing validation separately. |

These are integration, isolated-compilation and documentation corrections. They do not establish a new graphics fix. The frame-cap feature does not correct render targets or operation-mode changes.

## Docked / Handheld investigation: unresolved

All three recovered logs are the update main build `347a44223c9537a57b3938224174e509`, on Moto G100, Android SDK 31, Adreno 650. They identify Turnip 27.0.0-R2-Oneui / Mesa 27.0.0-devel, Vulkan 1.3.367. This differs from the earlier driver versions recorded in the game note; those earlier owner reports are retained as historical reports.

The first trace uses manual display-pacing overrides and 2x resolution scaling. The other two use Game owned, no `DM_RES_SCALE` override, and `DM_OE_SCRIPT=opmode=1@60,opmode=0@80`. The failure signature therefore also occurs without the numeric presentation override and without 2x scaling. No crash, device-lost message or missing-shader report appears in these three files. That does not prove absence of driver validation errors or guarantee that every shader was exercised.

| Trace | Before docking | Mode change / resource recreation | Later sample |
| --- | --- | --- | --- |
| `100557` | Frames 2322-2331: 410 DrawArrays + 10 DrawElementsBaseVertex + 340 DrawElementsInstanced calls | Notifications 30/31 consumed; frame 2336 recreates window at 1920x1080, with texture finalization/initialization. New render targets are made and old ones finalized in subsequent frames. | Frames 2344-2443: zero draws, 200 color clears, 600 counter reports, 100 downsample calls. Presenting continues. |
| `101234` | Frames 2562-2571: 370 DrawArrays + 10 DrawElementsBaseVertex + 220 DrawElementsInstanced calls | Notifications 30/31 consumed; frame 2575 recreates window at 1920x1080; textures are created and retired. | Frames 2584-2683: zero draws, 200 color clears, 600 counter reports, 100 downsample calls. Presenting continues. |
| Undocking | Already in the clear/downsample loop | `100557` frame 3224 and `101234` frame 3334 recreate 1280x720 windows; notifications 30/31 are consumed. | `100557` continues with zero draws; `101234` ends too soon after this transition to judge recovery. |

These are NVN API invocation counts before Vulkan replay, not a screenshot or GPU draw count. Their disappearance establishes a change in guest command recording during reconstruction. The counts do not enumerate already-recorded command handles passed to QueueSubmitCommands, so they alone cannot prove that no cached draw commands are replayed. A framebuffer-cache explanation must also account for the changed command stream. A host synchronization result or resource/readback error affecting guest control flow remains possible; the trace does not identify that condition.

### Source paths followed

- `dm/host/hle_oe.c`: `oe_state_set` publishes operation/graphics state before posting enabled notifications, posts 30/31 and signals registered default-resolution events. The query reports 1920x1080 docked and 1280x720 handheld. Both notification delivery and window-size reaction are observed. This does not prove every guest query or event-wait state is correct.
- `dm/gfx/nvn/hle_nvn.c`: `WindowInitialize` takes the newly supplied texture set, records origin and interval and marks the new window textures. Guest window finalization is an intentional empty operation; the Android surface/swapchain belongs to the host, not each guest NVN window. Merely seeing that empty operation does not demonstrate a leak or require recreating the Android surface. Render-target commands snapshot texture objects for asynchronous replay; texture finalization releases the serial's image reference.
- `dm/gfx/vk_android/vka_tex.c`: `same_shape` includes storage, target, width, height, depth, mip count and sample count. A reused storage address alone does not select the old-resolution image. Registrations and generation changes invalidate texture lookups; GPU-owned same-shape content can linger briefly across object reconstruction. Image/view destruction is deferred to a fence covering the last use and the recording submission, including child/parent images.
- `dm/gfx/vk_android/vka_draw.c`: classic framebuffers are imageless and keyed by dimensions, layers and attachment requirements; the actual views are supplied at render-pass begin. Dynamic rendering also takes the current attachments. Keeping an imageless framebuffer cached does not retain a dead image attachment.
- `dm/gfx/vk_android/vka_exec.c` and worker/present paths: queue render-target state, render-pass boundaries, barriers, fence completion and presentation references remain the generic main implementation. Current main's cumulative occlusion correction is preserved. The traces contain no conditional-render command that establishes it as the cause of this GRID failure.

No per-transition texture-serial/address history, buffer readback snapshot, GPU validation capture or guest branch/state trace was recovered. The old all-call log counts calls but does not record the arguments and return values needed to identify which resource or renderer state fails. No phone is connected to repeat this under the reviewed tree. It would be speculative to add global cache eviction, force queue idle, reset every descriptor, falsify a query or suppress a notification. None is added.

The next discriminating device investigation is a matched 1x/Game-owned run through a race and both transitions, correlating the guest renderer's stop/resume condition with existing texture/pool, report/readback and command diagnostics around the last frame with draws. Runtime captures must establish the wrong value and its writer before a shared backend correction is proposed. This review does not mark the bug fixed.

## Profile, Prepare and shaders

The two registered versions and exact module IDs are retained. The recovered update NSOs pass the repository's decompression/segment-hash loader, and all four build IDs match the update row. No base ExeFS, original NVN cache or full RomFS input was recovered in this review, so the previous base extraction and shader-split results are not represented as freshly reproduced binary analysis.

Structural verification of the committed generated tables gives:

| Check | Result |
| --- | --- |
| Unique keys | 1,641: base 819, source-tagged update 822; disjoint control/code keys |
| Stage rows | 964 pixel, 658 vertex, 4 hull, 4 domain, 11 compute |
| Package indices | Contiguous, no duplicate keys or package slots |
| Vertex/pixel variation pairs | 1,258 unique: base 628, update 630; both ends exist in the map and no cross-version pair |
| Optional table | Exactly the 819 base keys; update keys carry their version source tags |
| Compute facts | 11 keys present in map; maximum local size product 672 and shared memory 21,504 bytes |
| Runtime profile schema | All 230 profiles accepted by `game.header`, including GRID |

`shader_scan full` is intentional. `full_scan` derives version-local tables and clears shipped optional/selected restrictions before requiring all scanned stages. The 819-base/822-update survey does not restrict the installed game's full library, and full-source receipts protect reuse against changing installed inputs. This is separate from the Bulletstorm UI issue, whose main correction is preserved.

After installing the missing backports.zstd dependency for Python 3.12, the focused runtime/Prepare set runs 88 cases successfully, with five skips. It includes targeted split, resume, full-scan receipt/library validation, exact-build BioShock and Bulletstorm timing regressions, GRID presentation policy and cumulative Vulkan counter reports. This uses synthetic fixtures, not full-game SPIR-V retranslation. No conversion to a targeted source inventory is justified without the original complete files and coverage evidence. No tables, chain source, chain header or translation fingerprint is changed.

Recovered update startup loads a 3.5 MB Vulkan library with 822 shaders and 918 modules. That proves a library loaded on the historical driver, not complete SPIR-V correctness or full gameplay shader coverage. Current nxnative documents 828 stages after capturing extra GLSLC outputs during first-run naming. Its Mac headless capture route and extra captured outputs are not silently substituted into Android tables. Full-game retranslation, byte comparison and `spirv-val` remain unavailable without the shader payloads and translation toolchain. New-profile onboarding/capture coverage remains open.

## HLE, memory, timing and platform

Static update analysis finds 956 main imports covering OS, HID, sockets/NIFM/SSL, VI/OE, software keyboard, web, FS/AOC, account/friends, audio/codec and other SDK areas. All actual function imports are supplied by the shipped modules or host hooks; the four remaining names are linker relocation-boundary sentinels. Static resolution is not proof of complete HLE behavior. No unbound runtime stub is reported in the recovered launches.

Existing warnings include `llgdIsConnected`, unknown NVN device items 0x60/0x61 and `nvnCommandBufferSetProvokingVertexMode`. Nxnative documents the optional graphics-debug lookup failing and the game discarding that callback table. The warnings appear before working rendering; none is a demonstrated cause of the mode-switch failure. They are retained rather than hidden. Online, DLC, all keyboard/web paths and all later gameplay services are not certified.

The profile retains the upstream-derived 4 GiB reservation, 256 MiB alias and stack regions, 3,285 MiB application pool and zero system resource. Recovered logs report a 3.13 GB heap in a 3.25 GB heap region. That is neither RSS nor a leak measurement. There is no comparable before/after gameplay route or memory peak to justify shrinking the heap/cache, changing alias lifetimes or trading graphical precision for speed.

The 30/60 FPS feature changes NVN present interval and host pacing only. Its appended optional profile column is backward compatible, and only GRID opts in. Game owned requires restart when crossing into/out of the forced-interval mode; numeric changes use the live host limiter without engine timing writes. The existing 60 default is preserved. Race clock, physics, cutscenes and all native graphics presets still require matched device timing validation. No FPS increase is claimed by this audit.

Android minimum SDK 31, ARM64 code execution and permanent APK signing/certificate verification remain unchanged. Historical Turnip initialization does not certify the proprietary Qualcomm driver or every Turnip release.

## Instrumentation and optimization decision

No GRID-specific temporary probes, forced texture dumps, debug logging or diagnostic default environment rows exist in the support diff. Therefore no runtime instrumentation was removed from source. The old logs' `DM_NVN_COUNT=1`, `DM_NVN_LOG=1`, `DM_NVN_FRAMES=6000` and scripted operation changes are user-selected settings, not compiled defaults. Normal play should clear those manual test settings; the useful opt-in diagnostics remain available for investigation.

No dead implementation or duplicate backend is introduced by GRID. The comment-only prewarm/pair seed files explicitly mean no measured prewarm inventory, not invented runtime evidence. Keep them and the generated shader tables. No evidence supports a new CPU/GPU/RAM optimization; measurable benefit is removal of the two GRID-only integration failures and the isolated-profile compilation failures, plus integration with current main, without runtime algorithm changes.

## Verification

Final broad tool comparison: both main and the reviewed tree run 2,072 cases, with exactly 23 failures, 73 errors and 94 skips after the missing Python zstd dependency is installed. The failing/error IDs match exactly; no GRID-only failure remains. The broad suite is still red. The initial no-JDK comparison isolated the two additional GRID integration failures; enabling JVM checks exposed the separate isolated-Profile compilation defect corrected here. The focused GRID/frame-cap/game-list/docs set runs 28 cases successfully, with three skips; the final docs/default-cap/frame-cap recheck runs 22 cases successfully without skips. Java tests use the installed JDK 21 compiler module; the Android workflow uses Java 17. The compiler is invoked through a temporary local launcher because this executor has the compiler module but no javac executable. No test or product source is changed to hide compiler warnings.

The remaining broad tool failures include preexisting generated advanced-settings coverage, an old Gradle-string assertion, Mac packing/host/compiler checks, missing translator/package inputs, unavailable native toolchains and a platform-sensitive writable-folder check. The comparison is under the same executor and compiler settings; it is not an all-platform pass.

The full Peanuts suite runs 1,474 cases on each tree with the same two failing IDs and 12 skips. Both failures are JDK 21 URL-constructor deprecation warnings promoted to errors in existing amiibo-picture and app-update fixtures, not GRID code. AddressSanitizer/UBSan tests run with leak detection disabled for this executor. No Peanuts-only regression remains after the Profile compilation fix.

Portable native coverage: thirteen tests pass with GCC, AddressSanitizer and UBSan: image extent allocation, zero-shared memory bookkeeping, cache limits, low-RAM policy, map budget, deferred uniforms, initial sampled content, barriers (13,451,200 sequences), live-image lookup, serial maps, texture-object ownership, image lifetimes (`t_android_imglife`, including recorded-use retirement and resizing), and shader-library loading/binding. The shader-library test uses its synthetic library; the real-library option is unavailable. LeakSanitizer is disabled because this executor uses ptrace. GCC's misleading-indentation diagnostic is disabled for the existing compact source style; memory/undefined-behavior checks remain enabled. These are CPU tests, not a Vulkan driver run.

The full host target cannot compile here because Clang is absent and the host requires Apple or Android ARM64. The graphics target additionally requires `xcrun` / Apple frameworks. Attempting the OE native target with GCC confirms the platform boundary; it is not reported as a passing HLE test. The Linux executor has no connected Moto G100, Android NDK or complete game shader package.

## Shared impact and publication

The review integrates already-merged main and removes the FPS helper's unnecessary Java type dependency; its stored value and behavior are unchanged. Its corrections touch tests, documentation and workflow conflict resolution. The original GRID launcher change is opt-in; other profiles have an empty trailing column and retain their policy. Broad suites and catalogue checks cover regression risk, but no new other-game device session was performed.

`pr_risk.py` identifies three review items: the APK workflow, Gradle build file and Gradle's long profile serialization row. The workflow appends GRID once on its experimental branch and retains the stable game list, BioShock and exact signing verification. Gradle appends one boolean profile column; it runs no new command, reads no secret and preserves all prior column positions. The long row is the existing serialization style plus that trailing column. These are necessary build/profile changes, with no new permission, network destination, binary or game data in the diff.

Three workflow catalogue simulations pass: the GRID branch contains 166 unique games; main and an unrelated branch contain 165, with the stable catalogue and BioShock retained in each. GRID is absent from those other catalogues.

Publish on the existing Draft PR #12. Update its support branch once to trigger one Android 12 APK workflow using the permanent signing key; do not dispatch a duplicate run, monitor completion, or merge main. A queued build is not proof that compilation/signing succeeded.
