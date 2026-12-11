# BioShock Remastered technical review - 2026-12-10

## Decision and scope

Preserve the owner-validated Vulkan occlusion correction, offline applet, Prepare inventory, memory survey and 30/60 FPS choices. The review found catalogue/CI integration defects and stale documentation, not a demonstrated new rendering defect or a measured CPU/GPU/RAM optimization. Runtime and shader translation algorithms are unchanged by the review corrections. No performance gain is claimed.

The review branch starts from current fork main, retains the complete existing BioShock implementation and adds the verified integration fixes. It does not merge or modify main, close the existing PR, or integrate another experimental game branch.

## Revisions and provenance

| Item | Inspected revision or source |
| --- | --- |
| Fork main | `c1e59fd79cf267d9ae0f2e95d599c08baca03633` |
| Official Peanuts upstream main | `igawa6/peanuts-native`, `663e598b3c9381410eae6ba66be1afe7dbf587ce` (0.1.11) |
| Existing support | [Draft PR #14](https://github.com/BBlueSkyy/peanuts-native/pull/14), `feat/bioshock-remastered-support`, head `c31f625095cf92d8be3a774f1d28a3d1097b0a9a` |
| Profile and initial cache reader | `2695f051`; strict synthetic fixture correction `b4eb1036` |
| Verified Prepare inventory | `df500854` |
| Offline ABI, UI and extraction | `8e37eba2`, `d1dfcfb2`, `8a90e3c0`, `d7bb170b`, `df2ad9e2` |
| Embedded page and controller follow-ups | `f676e731`, `72e099a1`, `6b582a56` |
| Cumulative Vulkan occlusion | `37728880`; regression test `2d6ad710` |
| Exact-build 30/60 FPS | `83bcb891` |
| Main integration into support | `c31f6250`, includes the validated launcher UI fix from PR #16 |
| nxnative profile reference | [BioShock profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100AD10102B2000/), including display-pacing commit `7177eaf6` |
| FPS memory row reference | [FPSLocker Warehouse v4](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100AD10102B2000/D89FFAA2062E373D.yaml) |

At review time PR #14 remains open and unmerged. Neither current fork main nor official Peanuts main has the BioShock profile. The support head already contains current fork main; this review does not rebase away any validated support commit. The source support adds 21 files/changes, including shared applet/import and counter paths. Its broad impact is reviewed explicitly below.

## Confirmed findings and corrections

| Finding | Evidence and consequence | Correction |
| --- | --- | --- |
| Source-built BioShock was placed in the release-kit catalogue | `android/app/gradle.properties` adds the title but `peanuts/release-titles.txt` does not; the profile deliberately has no committed `shader_map.tsv` or kit history. Two tool tests and two release-profile tests fail. Existing [Peanuts CI](https://github.com/BBlueSkyy/peanuts-native/actions/runs/47955658045) confirms the release failures. | Restore the stable default list. Append BioShock to APKs whenever its source profile is present, preserving inclusion in the APK without fabricated tables or kit metadata. |
| Generated FPS patch index is stale | `test_docs.PatchIndex.test_index_is_current` and [Android regression CI](https://github.com/BBlueSkyy/peanuts-native/actions/runs/47955657893) fail because the new FPS row is missing from `docs/agents/game-patches.md`. | Regenerate the index with `dm/tools/docs_patches.py`. |
| Profile notes describe resolved stages as current blockers | README still says the HTML API returns failure, gameplay is unverified and no 60 FPS option exists, contradicting later commits and owner reports in the same implementation. | Reconcile the note into current/resolved/open status and separate recovered raw evidence from historical measurements and owner validation. |
| Counter tests cover only short contiguous segments | Original regression checks first-report baseline, cumulative values, reset and record layout, but not pool wrap or unavailable/error query results. | Extend the existing synthetic test to check ring wrap, lost-draw contributions, conservative unavailable/error results and slot retirement. No replay change. |

Measured integration benefit: three newly failing tool-test cases are removed; the two release-profile cases also pass. Workflow simulation confirms BioShock is present exactly once when its source profile is present and absent when the profile is missing, with every stable catalogue title retained. No extra game support is consolidated.

## Graphics, Vulkan and memory assessment

The existing counter fix has a concrete causal chain: the recorded investigation observed no ResetCounter, zero queries and constant-one reports; the old replay counted only after an explicit reset. The current replay establishes a zero baseline at the first report, accumulates subsequent query samples and retains reset semantics. Counter records are published before the completion timestamp; aligned stores use release ordering, with an unaligned memcpy/fence fallback. Results and slot resets occur after submission completion. Ring-full, skipped draws and unavailable results retain conservative visible behavior.

The first report does not reconstruct samples from earlier draws. This is an existing documented limitation, not changed into a speculative eager-counting path. The recovered files do not include a post-correction gameplay trace, so the owner report and prior recorded diagnosis do not become a fresh GPU measurement. No conditional-rendering override is enabled for BioShock.

Review followed report recording and completion through `hle_nvn.c`, `vka_exec.c`, render-pass/query boundaries, guest-pool placement/readback and deferred uniform flush paths. The new BioShock diff does not add texture-format, alias, buffer-allocation, heap-size or general barrier exceptions. Shared texture/buffer code is the existing main/upstream backend. Portable regression tests cover image allocation, zero-sharing, cache limits, map budgeting, deferred uniform writes, first-sample texture content, barriers and shader-library loading. These tests cannot prove GPU driver ordering or rendering in every game.

Keep the upstream memory survey. The recovered Android startup log reports a 3.14 GB heap within a 3.25 GB heap region and about 1.55 GiB placed pools at the point shown. These are heap/mapping figures, not process RSS, a leak measurement or a gameplay memory peak. Changing the pool, buffer storage, texture eviction or synchronization without a gameplay profile would be speculative. The shared query pool has a fixed 16,384-slot capacity; no evidence justifies resizing or batching it here.

## Profile, Prepare and SPIR-V assessment

Only update 1.0.2/v65536 is registered, with exact main and SDK IDs. The parser bounds compressed and decoded sizes, joins zlib blocks before searching cross-block records, checks stage/control/code consistency, and rejects bad streams or trailing bytes. Synthetic tests cover cross-block records, duplicate keys, invalid version/length/zlib data, source selection and exact coverage. Existing full-source verification and unreadable-source guards remain enabled.

The original full scan found 20,427 distinct shaders but failed on 366 older UE3 package summaries. Its measured parent peak RSS was 237 MiB; 81 MiB of payload data was spooled to disk. The exact-build/no-DLC source inventory now uses the verified root cache plus main, requiring 20,419 + 8 keys. The inventory is gated by title, exact build, version-set shape and absence of DLC. It does not weaken other games' scanners.

Recovered run `0100AD10102B2000-20261206-200516.log`, commit `df2ad9e21d73`, loads 20,427 shaders, 22,243 modules and a 64.0 MB library on Android SDK 31, Turnip Adreno 650, Vulkan 1.3.330. Loading is evidence of a usable translated library, not complete offline SPIR-V validation. No original shadercache, ExeFS, shader payload package or library bytes were available in this review. Full retranslation, shader equivalence and `spirv-val` across all game modules could not be repeated. Neither shader-chain version nor the profile's shader inputs is changed by the review.

## HLE and offline applet assessment

The recovered launch log has zero unbound stubs, enters nnMain, mounts transactional save/cache and direct base/update content, starts AAudio and reaches the offline page. It reports 324 forced entries referenced. This covers the observed startup imports, not every service call reachable in all levels. Later gameplay and saving are owner-confirmed; they were not repeated locally.

The added HLE is the synchronous offline page ABI: bounded TLV parsing, real local document, synchronous UI wait/input hold and reason/URL return layout. HtmlDocument selection uses CNMT type/index, matching base for BKTR and existing section integrity verification. Extraction is bounded to 64 MiB, 4,096 entries and depth 32. The UI blocks remote navigation/requests, restricts local path containment, supports same-origin embedded legal documents and keeps page-controlled exit. The test checks the argument/return ABI and path guards; importer C tests cover shared parsing and readers. No consent save or auto-acceptance is introduced.

Incomplete paths remain explicit: asynchronous OfflineWebSession, callback-URL reason 3, general browser APIs and `.nup` HtmlDocument storage. The existing 250 ms failed-page retry throttle and first-report counter baseline are documented workarounds/limitations. Removing them or pretending the broader API is implemented is not justified. No additional HLE service implementation is proven necessary by the recovered log.

## 60 FPS and platform compatibility

The exact-build FPSLocker row writes a dynamic-resolution target through `MAIN+0x29B4BA0`, offset zero. The source matches the published Warehouse row. The existing host checks the main build ID and pointer validity; synthetic tests exercise 30/60 writes, null-pointer refusal, mismatch rejection and the launcher's Game owned/30/60 choices. The host presentation interval and limiter supply pacing; the review does not alter clock scaling, physics, animation steps or cutscene code.

Current nxnative reports a matched Mac opening sample of 270 versus 540 displayed frames in nine seconds at 30/60, progressing to the ocean at about the same time. That supports the pacing approach for that sequence only. It does not establish Android gameplay, physics or cutscene equivalence. Retain 30 FPS as default and 60 FPS as experimental.

The recovered Moto G100 run proves the Android 12 legacy-loader path can initialize a Vulkan 1.3-capable Turnip driver and load the library. It is not proof for every proprietary Qualcomm driver. The legacy-loader regression covers 1.1/1.2 loaders with a 1.3 device, promoted dispatch and required-function failures. No new Vulkan feature requirement, Android permission or minimum SDK is introduced by the review. The existing [support-head APK](https://github.com/BBlueSkyy/peanuts-native/actions/runs/47955649975) completed Java compilation, APK compilation and permanent signing; it is historical CI evidence, not the review build.

## Validation and limits

- Ten BioShock-focused Python/C/JVM tests pass, including the expanded counter test.
- Fifty-four catalogue/docs, legacy Vulkan loader, targeted split and resume tests pass.
- Thirteen docs/release-profile tests pass after correction (overlap with the set above is intentional; counts are not summed).
- Nine native tests pass under AddressSanitizer and UBSan: `t_android_imgmem`, `t_android_zshare`, `t_android_texlimit`, `t_android_lowram`, `t_android_mapbudget`, `t_android_ubdefer`, `t_android_texcontent`, `t_android_gbar`, `t_android_shlib`. The barrier test enumerates 13,451,200 sequences. The real-library option of `t_android_shlib` is unavailable. LeakSanitizer is disabled because this executor uses ptrace; address and undefined-behavior checks remain enabled.
- The full `peanuts/tests` suite runs 1,474 tests successfully, with 11 skips.
- Thirteen importer CTest targets pass; the importer and modified extraction source compile with GCC. Existing unrelated GCC warnings are not represented as new failures.
- Runtime schema validation accepts all 229 profiles; BioShock package/highest-build validation passes. Environment-switch checking reports the preexisting unused `DM_VK_FG_GRID` documentation mention.
- Four workflow catalogue scenarios pass: current main without BioShock, support/review with BioShock, future main with BioShock, and an unrelated branch without the profile. Existing permanent signing/certificate verification and Android minimum SDK 31 arguments are retained.
- Broad Python comparison: main runs 2,028 cases with 23 failures, 79 errors and 121 skips. Original support runs 2,036 with 26 failures, 79 errors and 121 skips. The three added failures are the two catalogue cases and stale index; there are no newly added error IDs. A fresh final run is recorded below.

The full Mac-oriented host/graphics make targets cannot run in this Linux executor with no Apple frameworks or Clang. Native portable tests and importer compilation supplement, but do not replace, Android NDK/GPU execution. No phone is connected. No new proprietary-driver or Turnip gameplay run, full-game SPIR-V translation, long-duration RAM test or 30/60 gameplay benchmark was performed. The report does not certify absence of regressions in other games.

## Risk review

The shared runtime exposure is inherited from PR #14: every title can reach the synchronous offline applet and timestamp publication; no-reset samples-passed consumers now use real counts. Games with explicit resets preserve their path. Ring wrap and conservative fallback behavior are covered synthetically, but real-driver regression remains open. Prepare source filtering is exact-build/no-DLC gated. The review's own changes affect catalogue selection, generated documentation and tests, so they add no new gameplay synchronization risk.

`pr_risk.py` lines were reviewed by category: WebView uses a bounded local origin with intercepted requests, not a download/updater; native document reads stay within the selected title and integrity reader; test subprocesses compile/run repository fixtures; the workflow only selects test APK games and reuses existing build/sign/upload steps. No new permissions, remote code loading, credential logging, shader binaries, keys or game data are added. Stable `gradle.properties` is restored, so its long catalogue line is unchanged against main.

## Remaining base-suite failures

These reproduce on main. They are listed to avoid presenting the broad suite as green. No changes outside BioShock scope were made to silence them. Repeated subtests and import failures are listed individually in the companion table below. Mac-only facilities (`renamex_np`, libproc, lipo, Xcode and the bundled Mac SPIRV-Cross), unavailable Clang/dotnet, stale shared tables/assertions and executor filesystem behavior account for the observed groups. Equality of failing IDs establishes that this support does not add those failures; it does not prove every preexisting failure harmless.

| Result | Test ID |
| --- | --- |
| failure | `test_advanced_settings.AdvancedSettings.test_real_table_is_complete_and_valid` |
| failure | `test_android_advanced.Table.test_table_on_the_jvm` |
| failure | `test_android_profile_options.OptionTsv.test_gradle_options_of_parser` |
| failure | `test_android_saf.SaveZipJvm.test_jvm` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='patched/main.fixups.tsv')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='msl/k.metallib')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='romfs/marker')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='pso/prebuilt.tsv')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='env.txt')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='icon.jpg')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='font')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='aoc')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='profile')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='bin/clang')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='bin/swiftc')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='sdk')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='bin/codesign')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='source/launcher.c')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='source/Launcher.swift')` |
| failure | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='ios/Sources/LauncherRow.swift')` |
| failure | `test_own_compilers.NspScript.test_check_metal_runs` |
| failure | `test_svc_module_budget.ModuleBudget.test_real_dispatcher_with_sanitizers` |
| failure | `test_vka_fb_pinned_level.PinnedLevel.test_the_draw_passes_its_sampler` |
| error | `test_android_frame_rate_games.ReleaseGameCaps.test_every_release_game_offers_its_pinned_caps` |
| error | `test_host_msl.HostMSL.test_regress_cache_refreshes_shaders_before_reusing_a_host` |
| error | `unittest.loader._FailedTest.test_il2cpp_sym` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='name')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='version')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='bundle_id')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='category')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='lang')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='title_id')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='marker')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='msl_name')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (option='sign')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='host')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='patched')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='romfs')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='msl')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='tables')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='font')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='aoc')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='pso')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='env_file')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='icon')` |
| error | `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate (path='pso_pairs')` |
| error | `test_nsp_mac_app.PackReuse.test_compiler_sdk_and_resolved_sign_tool_invalidate` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='dmhost')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/main.patched.bin')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/main.fixups.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/main.gates.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/main.cuts.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/main.obs.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='patched/nro.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='msl/k.metallib')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='msl/k.json')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='msl/inputs.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='font/nintendo_ext.ttf')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='pso/gpu.mtl4a')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='pso/prebuilt.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='pso/rest_pairs.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='pso/archive.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='env.txt')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='icon.jpg')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='source/launcher.c')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='source/Launcher.swift')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='ios/Sources/LauncherSettings.swift')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='ios/Sources/LauncherRow.swift')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='host/save_sync.c')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='host/save_sync.h')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/shader_map.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/pso_manifest.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/c1_full.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/cb_extent.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/shader_pairs.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat (name='profile/pso_pairs.tsv')` |
| error | `test_nsp_mac_app.PackReuse.test_failed_atomic_replacement_drops_key_and_keeps_old_app` |
| error | `test_nsp_mac_app.PackReuse.test_failed_key_write_rolls_back_app_and_drops_key` |
| error | `test_nsp_mac_app.PackReuse.test_failed_repack_drops_key_and_keeps_old_app` |
| error | `test_nsp_mac_app.PackReuse.test_image_is_copied_once_and_its_changes_invalidate_reuse` |
| error | `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation (name='dmhost')` |
| error | `test_nsp_mac_app.PackReuse.test_output_missing_modified_mode_time_path_and_directory_invalidate` |
| error | `test_nsp_mac_app.PackReuse.test_output_path_and_optional_inputs_invalidate` |
| error | `test_nsp_mac_app.PackReuse.test_packer_source_content_invalidates` |
| error | `test_nsp_mac_app.PackReuse.test_retargeted_input_symlink_repacks` |
| error | `test_nsp_mac_app.PackReuse.test_romfs_and_aoc_stat_trees_include_paths_modes_and_empty_directories (name='romfs/marker')` |
| error | `test_nsp_mac_app.PackReuse.test_romfs_and_aoc_stat_trees_include_paths_modes_and_empty_directories (name='aoc/1/data')` |
| error | `test_nsp_mac_app.PackReuse.test_romfs_and_aoc_stat_trees_include_paths_modes_and_empty_directories` |
| error | `test_nsp_mac_app.PackReuse.test_selected_file_modes_and_file_additions_and_removals_invalidate` |
| error | `test_nsp_mac_app.PackReuse.test_split_pairs_fallback_is_selected_only_without_profile_pairs` |
| error | `test_ooz_split.Fallback.test_other_tables_game_decoder_again` |
| error | `unittest.loader._FailedTest.test_regress` |
| error | `test_spirv_cross_pin.Pin.test_pinned_release_and_licences` |
| error | `test_spirv_cross_pin.Pin.test_universal` |
| error | `unittest.loader._FailedTest.test_split_d3cpk` |
| error | `unittest.loader._FailedTest.test_split_nndx` |
| error | `unittest.loader._FailedTest.test_split_redengine` |
| error | `unittest.loader._FailedTest.test_split_ttdat` |
| error | `unittest.loader._FailedTest.test_split_viper` |
| error | `test_vk_android_locate.OpenPacks.test_real_package_files_and_windows_wrapper` |
| error | `test_vk_android_upgrade.Table.test_hops_reach_this_tree` |
| error | `test_xlate_bin_lock.XlateBinLock.test_desktop_dlls_are_the_locked_ones` |

## Final verification

Fresh final `dm/tools/tests` run: 2,036 cases, 23 failures, 79 errors, 121 skips. Failing test IDs match main exactly; no added failure or error IDs remain. The three original support-only tool failures are resolved. The broad suite remains red for the explicitly listed main/environment failures. The final focused set (BioShock, docs and release profiles) runs 23 tests successfully.
