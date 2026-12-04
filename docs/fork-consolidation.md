# Consolidation on Peanuts Native 0.1.11

Base: `663e598b3c9381410eae6ba66be1afe7dbf587ce`.
Branch: `consolidation/approved-0.1.11-20261203`.

The owner explicitly approved these games and reported them functional on Moto G100 / Android 12, including Bulletstorm at both 30 and 60 FPS. These reports supersede the earlier audit's lack of device evidence. This session validates integration and source behavior; it does not claim a new phone run or a shader-library rebuild. The owner approved the consolidation excluding experimental Crysis support; the correction preserves the previous full candidate in a backup branch.

## Included games

| Game | Selected version(s) | Scope and known limits |
| --- | --- | --- |
| Burnout Paradise Remastered | 1.0.0, v0 | Profile, BND2 reader and tables |
| Team Sonic Racing | 1.0.3, v131072 | Existing official profile, now in the consolidated catalogue and APK |
| Oceanhorn 2 | 1.1, v65536 | Profile, UE shader-source readers and tables |
| Stranded Deep | 1.03, v196608 | Profile, tables and the existing virtual stack-region correction |
| Milk Collection | 1.0/v0 and 1.1/v65536 | Both collection paths, selective UnityFS scan and complete private input tables |
| Outlast 2 | 1.0.0, v0 | Checked UE3 package/BulkData readers, seven NROs, deferred initial SDK 4 pool state and geometry capability declaration |
| Bulletstorm | 1.0.0, v0 | UE3 readers, EOS correction, complete private input tables; selectable 30/60 FPS, default 30 |
| Dragon Ball FighterZ | 1.0.0/v0 and 1.50/v1703936 | Separate version snapshots, build IDs and active union of shader tables; existing texture-upload options retained |
| Red Dead Redemption | 1.0.7, v458752 | Strict RPF6 reader and version-specific metadata/tables; known graphical issues remain |
| Assassin's Creed IV: Black Flag | 1.0.0, v0 | Forge/LZO, complete Prepare, module accounting, program-zero relaunch and cube views; projected shadows remain absent |

The catalogue, release selection, launcher assets and nxGames contain 162 titles. Other official games remain present. Crysis Remastered and Xenoverse 2 are excluded from this addition. The complete experimental Crysis profile, CPCK reader and opt-in UDP backend are preserved in `backup/consolidation-with-crysis-20261203`. Generic memory fixes remain in the consolidated release.

## Generic and launcher changes

- Android 12 readiness and Vulkan initialization accept a loader reporting 1.1/1.2 when the physical device satisfies the real Vulkan 1.3 and feature requirements. Promoted entry-point aliases and required dispatch failures remain checked. The reverted physical-device Vulkan 1.1 renderer is not restored.
- Compact cube/cube-array views preserve face bounds, mip ranges and ordinary 2D face registrations.
- Heap alignment, retained-tail clearing, growth-only budget checks, partial unmap ownership/atomicity and module charging are reconciled on the current dispatcher. Existing upstream hook/process-view semantics remain intact.
- Empty video EOS retains the last decoded picture timestamp, including drained reorder output. Audio and reset behavior are preserved.
- Strict archive bounds/decompression, checked UE3 envelopes/BulkData, selective UnityFS nodes and disk-backed split transport preserve source bytes while reducing aggregate worker memory. Forge includes the native LZO extension.
- Full Prepare recovery uses source names/types/content and referenced manifests, including removals and changes with preserved mtimes. Publication guards fail closed across interruption and are retired after a successful fresh Prepare.
- Partial and full scan policies occupy separate trailing profile columns. Actual bytes and library records are checked. Older/legacy fallback, sample restamping and Start anyway cannot bypass dynamic input validation. Unauthenticated adoption of legacy job metadata is disabled.
- Touch controls include individual position/size editing, visibility/appearance, finite bounds, per-screen persistence and the legacy group transforms. Official physical-controller code remains intact.
- Individual, multiple and folder DLC selection use the official Prepare/import pipeline, with saved choices, selection/omission management, title/type checks and the existing mount behavior. These changes do not assert that every possible game DLC has been tested.
- The default account image is reproduced from JPEG primitives, with bounded copies and selected-image fallback checks.

## Deliberately excluded

- Xenoverse 2 stays in its original feature branch.
- Standalone DLC installation without Prepare stays in the preserved candidate branch: its entry-only busy check does not reserve the process-wide importer against a newly started build. The official Prepare-based management remains available.
- Crysis lifetime/filesystem probes, early host-overflow bypasses, the opt-in diagnostic UDP path, shadow dumps/capture instrumentation and superseded legacy Vulkan experiments are not production dependencies. Functional callback control is retained independently.
- No shadows, Crysis graphics, RDR graphics or Xenoverse investigation is resumed here. Original branches retain their historical investigations.

## Validation

The previous 1,445-test run recorded 1,427 passes, 13 skips and five environment failures. All five passed on a targeted recheck with genuine Java 17 API symbols and ASan/UBSan configured for the traced executor. Their production/test files were unchanged from the official base. Leak detection cannot run under this executor's tracer; that limitation is explicit.

The expanded consolidated run executed 1,469 tests. Its integration findings were missing contributor/kit metadata and two stale static wiring expectations; these were corrected and rechecked. The later dynamic/full profile-column and fallback checks execute real launcher classes. Directed validation includes:

- 82 launcher/Prepare/schema/upgrade/documentation cases;
- 75 final reader, FighterZ, geometry, catalogue metadata and dynamic-library cases;
- 61 full-scan/recovery/source/Forge/RPF6 cases;
- 13 native importer tests;
- equivalence of generated constants and generic runtime data for all 227 source profiles;
- production heap/memory/dirty tracking, 12 audit modes and the account-image fixture;
- 10 normal and 10 ASan/UBSan production command-memory cases;
- loader/readiness/EOS and actual offscreen Vulkan cube sampling: 168 passes, 12 faces and seven mip levels;
- real Android SDK 36 Java compilation, 539 launcher sources.

Some counts overlap and must not be added. The memory read race requiring process_vm_readv is explicitly skipped when the executor denies it. Earlier results are reused only where the tested production implementation remains unchanged. No new Moto G100 run is claimed.

With the same pinned lint tools and interpreter, official 663e598b has 611 findings and the candidate has 606; there are zero new normalized file/rule/message findings relative to that baseline. The repository's stored lint ratchet is already stale upstream. It was not expanded to hide findings.

The Vulkan post-pass source fingerprint is updated for the geometry capability helper, with the library ABI unchanged. The helper retains native processing and its existing per-module Python fallback. Synthetic validation demonstrates the missing declaration, idempotence and unchanged unrelated modules; no game shader libraries are rebuilt in this stage.

## APK and Prepare

The single Android workflow packages the consolidated catalogue, keeps minSdk 31 and the existing `dev.nxnative.android.peanutsapi31` identity, and uses version `0.1.11.1-consolidated` (versionCode 101101). It reuses the existing permanent signing secrets, verifies the previous certificate SHA-256 and publishes only the signed APK. No key is stored in the repository.

A new game without a prepared pack requires Prepare. Black Flag, Bulletstorm, Milk and Outlast use dynamic input validation and must be prepared for this tool-chain fingerprint before Play is authorized. Prepare FighterZ separately for each selected game version/update/DLC set. For fixed official profiles, the existing ABI-compatible library/update mechanism remains available; the consolidation does not force rebuilding every official game's library.

The Android APK workflow builds the consolidated catalogue on main and the consolidation branch; separate regression validation runs on main and pull requests. Earlier validation counts describe the original consolidation, not a fresh test run after excluding Crysis. APK behavior and remaining graphics are for the owner's final Moto G100 validation.
