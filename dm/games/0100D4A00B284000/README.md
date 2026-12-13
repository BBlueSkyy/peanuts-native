# ARK: Survival Evolved - Ultimate Survivor Edition

## Status

Experimental Android profile for update 2.0.15 (v1114112) only. The owner validated Prepare and gameplay on Moto G100. The owner subsequently validated conservative output protection on commit `29bbe85511d6` with both asynchronous pipeline paths enabled; the profile now enables it automatically. The base game and this exact update remain mandatory; DLC is optional. Base v0 is an import input, not a supported runtime version. This is not whole-game or cross-driver validation.

## Tested on

The attached `0100D4A00B284000-20261212-172230.log` identifies commit `dc55f349547d`, main build `2b70b1a7b478fca344ab397c5f5eb121`, Moto G100 / Adreno 650, Android SDK 31 and Turnip v26.3.0-R1-OneUI (Vulkan 1.3.354). It covers approximately 269 seconds and 8,079 frames. The owner subsequently reports correct terrain with `DM_VK_PSO_ASYNC=0`; that second test has no attached runtime log, frame-time series or independent driver report. The Qualcomm system driver, other areas, saves and movies remain unverified. Android API 31, permanent APK signing and the fork's original virtual controls are retained.

## Builds

| Display | Package | Main build ID | SDK component |
|---|---|---|---|
| 2.0.15 | v1114112 | `2b70b1a7b478fca344ab397c5f5eb121` | 18.3.7 |

All four module IDs in game.tsv come from the supplied update ExeFS. Load main, subsdk0 (NintendoSDK_movie) and sdk; rtld identifies the update but is not a loaded module. The source modules passed the shared NSO segment and hash checks. Android rewriting completed for all three, producing 117,357,060 / 7,320,196 / 13,365,960 bytes respectively. These file extents do not measure resident memory. The unchanged rewriter recognized FMallocBinned3 and the Unreal engine-region setup.

## Required inputs and Prepare

`require_base_update v1114112` is enforced in dump validation, Prepare, worker startup before recovery, desktop packing and Play. A retained Try anyway job cannot relax it. Folder and NUP dumps must retain the base main and NPDM. Direct NSP/XCI mode instead requires both original sources, since its importer retains only the effective update ExeFS. The update must have the expected module IDs under the exact package version and supply its effective RomFS. Base-only, update-only, renamed versions, wrong module IDs and base-RomFS fallback are refused. Downloaded kits cannot replace the APK's mandatory version, module IDs or full-scan policy. The game sheet explains the requirement and does not offer Build anyway for another version.

Prepare reads the imported effective base-plus-update view directly; no manual material extraction is needed. `shader_scan full` bypasses targeted scanning from the shipped survey and produces private tables for every discovered key, fact and pair. The installed RomFS must include `ShooterGame/Content/Paks/ShooterGame-Switch.pak`; an extracted global cache alone is refused. Existing PAK v11, Oodle/Kraken, LZ4, Zlib and LSLG readers are reused. Inline packages, including material .uexp files, are enumerated alongside the global cache. PAK classification/index failures now stop a full scan, and member read failures prevent publishing partial tables. Translation requires all discovered shaders and validates the resulting SPIR-V before publication.

The earlier PAK survey is reused: effective PAK v11, approximately 7.02 GiB, unencrypted index, 146,079 entries and no named ShaderArchive libraries. This is supplied evidence; the complete PAK was not included in the host attachments and was not re-extracted here.

## Shader survey

The committed tables are generated metadata from the supplied global cache only, not a complete shader inventory: 1,533 unique keys (829 pixel, 73 vertex, 628 compute, 3 geometry). The separately supplied hair texture's .uasset/.uexp/.ubulk subset added no shaders. The existing inline reader and official splitter table writer were used; no hand-authored keys, offsets or pairs were introduced.

All 1,533 keys translated using unchanged shader chain `077302b21a05` and Vulkan chain `05ab4fd9e776`. All 1,857 generated modules passed `spirv-val --target-env vulkan1.3`: 1,533 base, 267 uint, 8 uint_mixed and 49 shuffle_lds variants. No shader payload, compiled library, game executable, asset or key is committed or attached to the PR.

## Asynchronous pipelines

The first device Prepare produced a local library with 36,319 shaders and 41,681 modules, inputs `ba87fcbe6683`, on the unchanged chains above. This is the runtime library's reported coverage, not a claim that the global-cache survey covers all material permutations.

The initial run reported 588 graphics and 8 compute pipelines, zero creation failures and 3,478 graphics draws skipped during asynchronous compilation. Missing prewarm entries/parts are preparation warnings, not failed runtime shaders. Synchronous graphics restored the terrain, motivating the earlier temporary fallback.

Controlled owner tests retained both async paths. Compute async on/off had equivalent results. Warm prewarm history (348 keys) reduced skips to 3; the normal Vulkan cache yielded 205 hits, 2 misses and 14 skips. Neither established cold-start safety. PSO_PREP=1 with PCACHE=0 did not exercise preparation because its cache path was empty. Paired prefetch off/on captures still showed initial black terrain, with 2690/1896 skips and zero creation failures; prefetch compiled 282 programs in the latter.

Logs `0100D4A00B284000-20261212-183621.log` and `0100D4A00B284000-20261212-183905.log` captured 28 material variants sharing VS `1042302c0a21441b` writing three 520x520 color targets. FS `59f4ad9f5bd78cb5` combines those outputs into two targets, copied to 4160x4160 atlas generations bound by later draws. The staging/atlas layout is consistent with a retained tile cache. These binding/copy observations are candidate dependencies, not proof of shader-branch execution or an engine class name. Selective waits for those two keys improved but did not eliminate the defect; dropped scene MRT/depth outputs remained. No shader hashes are part of the rendering policy.

The owner validated commit `29bbe85511d6` on Moto G100 with both async paths and conservative output protection enabled, reporting that the policy worked. The profile now opts into [conservative output protection](../../../peanuts-docs/reference/rendering.md#conservative-output-protection) through `pso_protect_outputs on`. Background pipelines uses its normal enabled default, and compute keeps its normal async default. The async-off recommendation and temporary trace/hash-selection/history-isolation mechanisms have been removed. No manual environment configuration is required with default settings; explicit player overrides still take precedence. Other profiles remain opted out. The existing pack, caches, shader library and Prepare results remain valid.

The launcher follow-up separately releases completed progress cards and reconciles missed ready callbacks. It does not grant readiness, remove integrity checks, invalidate a pack or restart Prepare. Its previously passed launcher and full-scan/update regressions are retained.

This is owner-reported validation of the structural policy in the tested area, not whole-game, cross-driver or timing coverage. Shader translation, descriptors, formats and GPU barriers are unchanged. Cold-start waits are expected when critical pending work must be retained.

### Frametime follow-up

The owner reports visible 150-400 ms interruptions with the otherwise correct policy. Video `1002943552.mp4` shows correctly rendered terrain and a burst of long frames as gameplay starts (approximately 23-32 seconds); its overlay is not a per-pipeline timing trace. Log `0100D4A00B284000-20261213-102643.log` identifies commit 29bbe85511d6, both async paths on, and PCACHE/PREWARM/PREP/PREFETCH/history disabled. At frame 3600: 396 graphics + 8 compute, zero failed creations, 434 skipped draws and 90 MRT + 39 depth/stencil + 18 first-frame protected pipelines, totaling 8920 ms. Its 1917 new programs had zero background part compiles. Frame 1628 reports 427.9 ms total, 398.0 ms recording and 373.3 ms creating pipelines, with the optimizer also busy. Some long frames have no pipeline creation, so not all pauses can be attributed to this policy.

The refinement retains every protection rule. A bounded replay look-ahead queues base shader parts of upcoming recorded graphics programs ahead of speculative program registration, using only already finalized stage keys. It stops at transfers, synchronization, conditional rendering and control flow, preserves live state, never reads guest buffers and never records GPU work. Hints are bounded, deduplicated and optional; variants and final pipeline state remain authoritative at the actual draw. This needs no saved history and can use the in-memory Vulkan cache even with disk caching disabled; an explicit PREFETCH=0 still disables hints.

A foreground takeover now remains pending until its compilation finishes, preventing the optimizer/prefetch idle check from treating that compile as absent. Long-frame kept-result accounting includes output protection, which the old counter omitted. Local tests check these scheduling/recording invariants; reduced stuttering is not yet measured on the phone. The final APK restores ordinary enabled async/prefetch defaults without manual diagnostic variables. Existing explicit user overrides remain effective.

### Selective storage-buffer range default

The owner validated commit `620a6bd9a284` on Moto G100, reporting smoother gameplay with the terrain correction preserved. The owner then observed additional performance improvement with `DM_VK_SB_UNBOUNDED=0` and explicitly requested that default for ARK. No quantified FPS/frame-time comparison, new capture or broad visual coverage accompanied this observation.

The profile now selects `sb_unbounded off`, using the same reusable profile mechanism as Team Sonic Racing's PR #24. It changes the default at the existing descriptor-range decision; explicit environment overrides still win. Only ARK opts in on this branch. Other game profiles keep their previous behavior. Critical-output protection, graphics/compute async, pipeline anticipation, launcher completion, the exact mandatory update and existing packs remain unchanged.

This is a selective performance/compatibility exception, not a generic storage-buffer fix. Declared ranges can restrict legitimate accesses beyond the declared size (reads can become zero, writes can be discarded); there is no proof that every ARK shader avoids those accesses. Tests cover actual descriptor selection, explicit overrides, zero-size full-range behavior, device limits, virtual-pool windows and unplaced buffers, and compare generic/per-title profile fields. They do not replace gameplay checks of terrain, shadows, particles and streaming. Retire this exception only when a core solution preserves legitimate larger accesses and matches the validated bounded-mode frame times with broader graphical regression coverage. No shader extraction, translation or new Prepare is required.

Local selective-default validation: five focused tests passed (production descriptor modes/overrides plus existing virtual-window regressions), with the new descriptor matrix under UBSan. Native generic/per-title equivalence passed for all 272 profiles; renderer syntax/format checks passed in both host modes. Pinned Ruff/Pyright and generated documentation checks passed. Only ARK changes its default on this branch. These checks preserve the known rendering policy but do not establish whole-game graphical coverage for bounded storage ranges.

## Memory

The original update NPDM declares 80 MiB system resource and a 39-bit address space. Use the existing Unreal bring-up layout: 64 GiB alias reservation, 256 MiB module/front area, 256 MiB stacks and 128 MiB initial heap. This reserves virtual space; it does not commit 64 GiB of RAM. The physical application pool remains 3,285 MiB. Leave mem_used unset so the host charges actual loaded images and BSS. The layout is provisional until a device heap check. No speculative performance switch is enabled for Adreno 650.

## Host verification

Essential regressions cover synthetic PAK v11 global and material members stored raw, Zlib and LZ4; corrupt PAK classification/indexes; failed member reads; refusal of cache-only input; folder/NUP mandatory-version checks with both consent states; Play and stale kits; and desktop rejection even with --no-shaders. Existing PAK/Oodle and full-scan publication/source-identity suites, game-list checks, Android API 31 checks and compilation of all launcher Java sources are also run. All 272 runtime profiles validate. Exact command outcomes and any readiness findings are recorded in the draft PR.

## Open

- Validate the final automatic defaults on Moto G100 and other gameplay areas, including a cold start. The structural policy preserves critical outputs while both async paths stay enabled; it is not a complete resource dependency graph.
- Validate saves, .bk2 movies and the Qualcomm system driver. Measure memory peak and frame times before performance tuning.
- Preserve the local 36,319-shader library. Do not rebuild shaders for this settings change. The full PAK is needed only if a later issue requires host-side material reproduction; its exact path is `RomFS/ShooterGame/Content/Paks/ShooterGame-Switch.pak` from base plus update v1114112, kept outside the repository.
- Record an actual gameplay smoke route; no fabricated smoke.tsv or broader device evidence is supplied. This remains a draft until the remaining checks are available.

## Default-policy follow-up validation

Eight focused production-code tests passed with UBSan: existing output protection/default selection plus bounded look-ahead, finalized keys, priority queue pressure/retry, takeover lifetime and frame-wait accounting. Five native C units passed host syntax/format checks using Android opaque-type stubs; the two existing texture const-qualification warnings remain. All runtime profile headers validated with only ARK opted in; switch registries, pinned Ruff/Pyright and generated patch documentation passed. The exact Android regression failure (missing Gas Guzzlers row in the game index) now passes its GameNotes test. Earlier launcher/update/control checks are reused. These checks do not measure the refinement's frametime benefit; final device validation is pending with the existing pack and normal defaults.

### Consolidated APK runtime-profile correction

Android run 49117205541 stopped at nxGenericProfiles: the per-title header emitted PSO_PROTECT_OUTPUTS, but the generic encoder had no scalar/layout mapping for it. The field is now appended to the runtime schema and all four C regions regenerated. The exact check-all guard and native field-by-field equivalence passed for all 272 profiles; six focused tests and generic-mode renderer syntax/format checks passed. The APK supplies the regenerated runtime profile assets on update; no pack/shader rewrite or new Prepare is required. Rendering rules and pipeline scheduling remain unchanged by this build correction.
