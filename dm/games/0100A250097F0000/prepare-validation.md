# FighterZ Prepare validation — 2026-12-04

Base: `5b35dcc362ff689adf9c66931818337619ee7497` (main, including Constance).
Branch: `fix/dbfz-prepare`. No profile data, native runtime, translator source,
translation ABI or signing credentials changed.

## Evidence and parser verification

The attached build-log ZIP was read in full: summary, job state, rewrite log,
both split attempts, build log and logcat. Historical `split.zip`, `split.log`
and APK summary were recovered from the earlier FighterZ investigation.
The real split's map is byte-identical to the preserved v1703936 snapshot.

`DBFZ_SPLIT_DIR=<extracted split> python -m unittest dm/tools/tests/test_dbfz_multiversion.py`
executes the optional private corpus check. It reads all 12,545 package records,
recomputes each key, checks its stage/control/code and package index, round-trips
every record through reconstructed LSLG/zlib envelopes, and recomputes the map,
compute facts, pairs and PSO table with the current splitter. All data rows match
the original 1.50 tables, including source offsets; `profile_differs` accepts the
complete result and the existing missing-key regression still rejects a missing
required shader. The original archive envelopes and PAK directory index are not
in this corpus; no claim of real NSP-to-PAK end-to-end replay is made.

The synthetic regression at offset `0x316` failed before the fix with the same
unreadable-member error. Tests selecting the build-specific files also failed
before the fix: the update's second pak was omitted. An integration fixture now
runs full and targeted scans of both builds through compressed legacy PAKs,
including a shared shader moved into another pak; tables and payloads match
byte-for-byte without falling back. Snapshot edits invalidate old scan caches.

## Targeted test results

| Command / suite | Tests run | Result |
|---|---:|---|
| `unittest discover -s dm/tools/tests -p 'test_split*.py'` | 207 | passed |
| FighterZ corpus, LSLG, all PAK readers, RomFS readers, NUP, update and Prepare recovery suites | 91 | passed, 4 skipped |
| `unittest discover -s peanuts/tests -p 'test_split*.py'` | 33 | passed |
| `unittest discover -s peanuts/tests -p 'test_ue3*.py'` | 23 | passed |
| `unittest discover -s peanuts/tests -p 'test_nsp_direct*.py'` | 10 | passed, none skipped |
| `unittest dm/tools/tests/test_docs.py` | 11 | passed |

The direct-read suite ran with a locally built `libnximport` and `direct_test`,
covering synthetic encrypted NSP/XCI, LZ4, DLC, seek/mmap, update application and
extracted-folder parity. JVM tests ran through OpenJDK 21. Native import code was
compiled without modification. Four checks were skipped for macOS CommonCrypto,
the `zstd` command and the macOS `xattr` command.

For the 91-test reader group, the files are `test_dbfz_multiversion`,
`test_uepak_lslg`, `test_uepak_archive`, `test_uepak_v1`, `test_uepak_v7`,
`test_uepak_v9`, `test_uepak_deleted`, `test_uepak_key`, `test_uepak_iostore`,
`test_romfs_read`, `test_romfs_image`, `test_romfs_identity`, `test_nup`,
`test_nup_meta`, `test_android_update`, and `test_full_scan_prepare`, under
`dm/tools/tests/`. Set `DBFZ_SPLIT_DIR` to include the real-payload test.

## Strict SPIR-V build

The portable committed translator DLLs were run with .NET 10.0.114, with their
locked fingerprints and embedded source identity checked. The private build used
the original complete v1703936 metadata and real package records; it did not set
`DMSH_VK_REQUIRE_ALL=0` or relax missing-shader/validation checks.

`vk_android_build.py --target vulkan <real pkg> <private cache>` translated
12,545 of 12,545 shaders: 272 compute, 3 geometry, 9,433 pixel and 2,837 vertex.
All 16,352 generated modules passed `spirv-val --target-env vulkan1.3`, using
SPIRV-Tools 2025.1. The Vulkan library was 57.9 MB. Chain `f36b2a1bcf19`, Vulkan
chain `04a530d214c6`, source `d8620367e2650772`; none changed for this reader fix.
No generated binary or game payload is committed.

## Whole-suite baseline comparison

`python -m unittest discover -s dm/tools/tests` ran 2,064 tests: 22 failures,
73 errors, 308 skipped. An independent untouched checkout of the exact base ran
2,055 tests: the same 22 failures and 73 errors, 307 skipped. The additional skip
is the optional private real-payload test without its environment variable.
The failure/error identities including every subcase were compared and match
exactly. These are baseline/environment limitations, not a green whole-suite claim.

The pinned `lint_python.py` check also remains red on both checkouts: 606
findings, 381 baseline entries, 233 new relative to the existing ratchet and 8
fixed-but-still-listed entries. Normalized per-file/rule/message counts match
exactly between the candidate and untouched main; this fix adds no finding and
does not rewrite the ratchet. The new tests have no Ruff findings.

Baseline failing/error test identities (subcases counted):

| Test | Failing/error cases |
|---|---:|
| `test_advanced_settings.AdvancedSettings.test_real_table_is_complete_and_valid` | 1 |
| `test_android_profile_options.OptionTsv.test_gradle_options_of_parser` | 1 |
| `test_host_msl.HostMSL.test_regress_cache_refreshes_shaders_before_reusing_a_host` | 1 |
| `test_nsp_mac_app.PackReuse.test_all_metadata_sign_identity_and_selected_paths_invalidate` | 20 |
| `test_nsp_mac_app.PackReuse.test_compiler_sdk_and_resolved_sign_tool_invalidate` | 1 |
| `test_nsp_mac_app.PackReuse.test_each_selected_file_content_invalidates_even_with_same_stat` | 29 |
| `test_nsp_mac_app.PackReuse.test_failed_atomic_replacement_drops_key_and_keeps_old_app` | 1 |
| `test_nsp_mac_app.PackReuse.test_failed_key_write_rolls_back_app_and_drops_key` | 1 |
| `test_nsp_mac_app.PackReuse.test_failed_repack_drops_key_and_keeps_old_app` | 1 |
| `test_nsp_mac_app.PackReuse.test_image_is_copied_once_and_its_changes_invalidate_reuse` | 1 |
| `test_nsp_mac_app.PackReuse.test_missing_selected_inputs_fail_before_reuse_or_partial_creation` | 17 |
| `test_nsp_mac_app.PackReuse.test_output_missing_modified_mode_time_path_and_directory_invalidate` | 1 |
| `test_nsp_mac_app.PackReuse.test_output_path_and_optional_inputs_invalidate` | 1 |
| `test_nsp_mac_app.PackReuse.test_packer_source_content_invalidates` | 1 |
| `test_nsp_mac_app.PackReuse.test_retargeted_input_symlink_repacks` | 1 |
| `test_nsp_mac_app.PackReuse.test_romfs_and_aoc_stat_trees_include_paths_modes_and_empty_directories` | 3 |
| `test_nsp_mac_app.PackReuse.test_selected_file_modes_and_file_additions_and_removals_invalidate` | 1 |
| `test_nsp_mac_app.PackReuse.test_split_pairs_fallback_is_selected_only_without_profile_pairs` | 1 |
| `test_ooz_split.Fallback.test_other_tables_game_decoder_again` | 1 |
| `test_own_compilers.NspScript.test_check_metal_runs` | 1 |
| `test_spirv_cross_pin.Pin.test_pinned_release_and_licences` | 1 |
| `test_spirv_cross_pin.Pin.test_universal` | 1 |
| `test_svc_module_budget.ModuleBudget.test_real_dispatcher_with_sanitizers` | 1 |
| `test_vk_android_locate.OpenPacks.test_real_package_files_and_windows_wrapper` | 1 |
| `test_vk_android_upgrade.Table.test_hops_reach_this_tree` | 1 |
| `test_vk_encoder_wait.EncoderWait.test_ring_sleep_flush_and_wrap` | 1 |
| `test_vka_fb_pinned_level.PinnedLevel.test_the_draw_passes_its_sampler` | 1 |
| `test_vka_write_region.WriteRegionCoalesce.test_region_write_coalescing_and_refcounts` | 1 |
| `test_xlate_bin_lock.XlateBinLock.test_desktop_dlls_are_the_locked_ones` | 1 |
| `unittest.loader._FailedTest.test_regress` | 1 |

## Limits and on-device follow-up

The original PAK/NSP source bytes, the 53 v0-only code/control records and a
connected Moto G100 were unavailable. Preserved v0 metadata hashes, membership,
stages, Build IDs and pair filtering are tested; fresh v0 shader translation and
on-device Prepare/gameplay remain unverified. The raw PAK directory index is
needed to enumerate the exact 199 missing members from the report. No evidence
requires a redump, removal of integrity checks or reimporting the game.

The existing APK split stamp repeats split and dependent steps while retaining
identification, valid rewritten modules and the import/direct source. Split
caches include reader and per-version-map contents, so a stopped corrected scan
can resume but old incompatible results cannot be reused.

The Android workflow remains API 31 with the permanent certificate check. Its
push filter includes only this additional fix branch to start the single APK
build on publication. No workflow dispatch or rerun is needed in addition.
