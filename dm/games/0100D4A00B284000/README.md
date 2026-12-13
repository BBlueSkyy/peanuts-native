# ARK: Survival Evolved - Ultimate Survivor Edition

## Status

Experimental Android profile for update 2.0.15 (v1114112) only. The owner validated Prepare and gameplay on Moto G100. Asynchronous pipeline compilation produced black terrain at approximately 21-27 FPS; disabling it restored terrain rendering in the tested area, with approximately 29 FPS reported. The base game and this exact update remain mandatory; DLC is optional. Base v0 is an import input, not a supported runtime version. This is not whole-game or cross-driver validation.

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

At frame 7,800 the log reports 588 graphics and 8 compute pipelines, zero creation failures, and 3,478 graphics draws skipped while pipelines compiled asynchronously. All 73 survey programs prepared successfully. Messages saying a program is not in the prewarm list or its shader parts are not cached are cache misses, not missing shaders. Skipped draws stop increasing between frames 7,500 and 7,800, which does not reconstruct earlier skipped work whose result the game retained.

The existing `vka_psosync.h` rule waits for small targets (64x64, or 128x128 per layer for layered targets), storage writes and rasterizer-discard draws. Other graphics work may be skipped until its pipeline is ready. `vka_pso.c` also permits skipped asynchronous compute dispatches. Disabling PSO async turns off that worker path as well, so the A/B does not isolate one Landscape shader, weightmap, target or graphics-versus-compute pass. It establishes that asynchronous execution is unsafe in the tested scene. The log lacks the render-target lifetime and resource dependency capture needed to broaden the shared rule safely.

The existing per-game recommendation `recommend any pso_async=off` remains a **temporary fallback**, not a root-cause fix. Without an explicit override, `Prefs.psoAsync` resolves it to false and `GameActivity` emits `DM_VK_PSO_ASYNC=0`. Other games retain their recommendations and defaults. Manual settings and explicit environment overrides take precedence. Shared diagnostics below are off by default; no Landscape shader, descriptor layout, texture format or synchronization policy is changed.

The separate D24 copy warning is a real unsupported-copy path in the original log, but the owner obtained correct terrain by changing async alone. It is not treated as proof of a Landscape translation or weightmap defect, and is not modified in this change. No extraction, shader split, shader translation or executable rewrite is repeated.

### Isolation and dependency capture

The owner then tested the same APK without another Prepare. With graphics async still at 2, compute async at 0, PCACHE/PREWARM/PSO_PREP/PSO_PREFETCH at 0 and PN_SHADERWATCH at 0, terrain recovered after a temporary black square (27-28 FPS reported). `0100D4A00B284000-20261212-174928.log` confirms those overrides. Changing **only CS_ASYNC to 1** gave the same visual result. `0100D4A00B284000-20261212-175704.log` confirms both async paths enabled; at frame 2700 it reports 424 graphics + 7 compute pipelines, zero creation failures and 3338 async skips. Thus disabling compute is not necessary under that set of conditions. It does not yet isolate PCACHE, PREWARM, PSO_PREP, PSO_PREFETCH or shaderwatch from the persistent defect, nor prove that the temporary square is a particular missing draw.

Restoring only PREWARM to 1 eliminated the temporary square in the tested area. `0100D4A00B284000-20261212-180302.log` confirms **348 keys from prior device runs, zero from a profile seed**; all 348 prepared in 21.9 seconds. At frame 2400: 346 graphics + 8 compute, zero failed, 3 async skips and a longest queued wait of 214 ms. Both async paths remain enabled. This is a warm-history result, not proof that critical first-use passes are safe.

Restoring the normal Vulkan cache with PREWARM still 0 also kept terrain correct. `0100D4A00B284000-20261212-181056.log` confirms no PCACHE override and 4,864,981 bytes read, stamped with 1874 shaders and zero stale entries. At frame 2700: 202 graphics + 7 compute, zero failed, 205 cache-only hits / 2 misses, 14 async skips and a longest wait of 164 ms. PSO_PREP, PSO_PREFETCH and shaderwatch remained off. This run cannot establish first-run safety or identify either speculative preparation path; both remain to isolate without relying on the warm cache.

Isolation continues by restoring one variable per run, keeping the same area and recording the environment and log. PCACHE's normal setting is restored by **removing its override**, not by setting it to `1` (a nonzero string is a filename). PREWARM is a thread count; a test at 1 does not exclude a race at the usual 4. A successful warm run also cannot prove a cold run safe: prewarm key history may accumulate even with PCACHE disabled. Preserve existing caches; do not delete them or rerun Prepare for this investigation.

The new opt-in [pipeline dependency capture](../../../peanuts-docs/reference/rendering.md#pipeline-dependency-capture) records candidate skipped producers and later consumers without creating/uploading textures. For an isolated run without prior prewarm keys or writes to their files, set `DM_VK_PREWARM_HISTORY=0`, `DM_VK_PCACHE=0`, `DM_VK_PREWARM=0`, `DM_VK_PSO_PREP=0`, `DM_VK_PSO_PREFETCH=0`, `PN_SHADERWATCH=0`, `DM_VK_PSO_ASYNC=2`, `DM_VK_CS_ASYNC=1` and `DM_VK_PSO_TRACE=1`. This leaves saved files intact and does not control the driver internal cache. Capture the original affected area as well as the square, and retain the log through the square's disappearance or persistent terrain corruption. No shader extraction is needed. Candidate producer keys can then be tested individually with `DM_VK_PSO_SYNC_KEYS=<key>`, keeping every other variable unchanged. Waiting for one producer is an experiment, not an automatically enabled repair. The full-scene capture, selective-wait A/B and cross-game device regressions remain pending; there is no claim of an exact Landscape pass or a generic root fix yet.

Local diagnostic validation: 19 focused tests passed, including production graphics lookup selection, compute/retyped selection policy, read-only texture snapshots, bounded provenance, cold-history path selection, mandatory update and Android/control/signing preservation. The existing native skip guard passed with UBSan. Four modified production C units passed host syntax/format checks with Android opaque-type stubs; this is not an Android runtime/GPU test. The new Python test passes pinned Ruff and Pyright. Repository-wide lint does not pass: it also reports findings/baseline inconsistencies in files unchanged by this follow-up. No global baseline was expanded or unrelated code changed.

### Captured producer chains and conservative protection

Logs `0100D4A00B284000-20261212-183621.log` and `0100D4A00B284000-20261212-183905.log` use commit 96620002822a, TRACE=1, PREWARM_HISTORY=0 and both async paths on; only PREFETCH differs (0/1). At frame 2400 they report 387/383 graphics + 7 compute, zero failed creations and 2690/1896 async skips. PREFETCH actually compiled 282 speculative programs in the second run, versus zero in the first. Both runs still showed initial black terrain. Their traces stayed below the line limit.

Both captures show 28 material variants sharing vertex key `1042302c0a21441b`, writing three 520x520 color targets. Fragment key `59f4ad9f5bd78cb5` reads their outputs into two 520x520 targets, then copies feed two 4160x4160 atlas images. Later recorded draws bind those atlas generations, including fragment keys `87b5fec621f8d027` and `26ae3a29cb4a0121`. In the first capture: producer pass 6898, composition/copy pass 6899, consumer pass 6907 (frame 1387); in the second: 7651, 7652, 7663 (frame 1618). Binding/copy observations identify candidate dependencies, not shader-branch execution. The staging/atlas layout is consistent with a retained tile cache, not proof of the engine's class name.

The owner tested selective waits for the shared vertex and composition keys. The initial black terrain improved but remained; log `0100D4A00B284000-20261212-185352.log` reports 2954 async skips and reaches the trace limit at frame 1451. No additional hashes are promoted into a runtime rule. Remaining captures include dropped scene MRT and depth outputs, which motivate the generic, opt-in [conservative output protection](../../../peanuts-docs/reference/rendering.md#conservative-output-protection). This implementation has not yet been validated on the Moto G100 and is not claimed to guarantee the first visible frame.

For the next device validation, remove `DM_VK_PSO_SYNC_KEYS` and set `DM_VK_PSO_PROTECT_OUTPUTS=1`, keeping PSO_ASYNC=2, CS_ASYNC=1, PCACHE=0, PREWARM=0, PSO_PREP=0, PSO_PREFETCH=0, PN_SHADERWATCH=0, PSO_TRACE=1 and PREWARM_HISTORY=0. Use the existing pack and Prepare results. Existing caches and shader libraries remain intact. The ARK-only async-off recommendation remains the temporary fallback until the new policy is validated; no default for other games is changed.

The launcher follow-up separately releases completed progress cards and reconciles missed ready callbacks. It does not grant readiness, remove integrity checks, invalidate a pack or restart Prepare. The two launcher regressions and three full-scan/update-gate checks passed before workspace recovery; their evidence is reused rather than rerun.

Conservative-policy implementation validation: the three new production-decision/history/worker-race tests passed with UBSan. Both modified native C units passed host syntax and format checks, and pinned Ruff/Pyright passed for the two Python regression files. The new switch-table row passed format/coverage checks while all existing rows stayed byte-identical. These checks validate the implementation, not first-visible-frame rendering or Moto G100 performance. The latter remains the required next device test with the existing pack.

## Memory

The original update NPDM declares 80 MiB system resource and a 39-bit address space. Use the existing Unreal bring-up layout: 64 GiB alias reservation, 256 MiB module/front area, 256 MiB stacks and 128 MiB initial heap. This reserves virtual space; it does not commit 64 GiB of RAM. The physical application pool remains 3,285 MiB. Leave mem_used unset so the host charges actual loaded images and BSS. The layout is provisional until a device heap check. No speculative performance switch is enabled for Adreno 650.

## Host verification

Essential regressions cover synthetic PAK v11 global and material members stored raw, Zlib and LZ4; corrupt PAK classification/indexes; failed member reads; refusal of cache-only input; folder/NUP mandatory-version checks with both consent states; Play and stale kits; and desktop rejection even with --no-shaders. Existing PAK/Oodle and full-scan publication/source-identity suites, game-list checks, Android API 31 checks and compilation of all launcher Java sources are also run. All 272 runtime profiles validate. Exact command outcomes and any readiness findings are recorded in the draft PR.

## Open

- Validate the next APK's default on Moto G100 and other gameplay areas; retain Background pipelines off. A cold pipeline cache may cause compilation stalls, which are preferable to discarded work in this profile.
- Identify the specific retained graphics/compute output using an existing render-pass/resource capture before attempting a shared asynchronous-pipeline fix. The per-game recommendation is the owner-authorized fallback, not a claim that the shared skip policy is fixed.
- Validate saves, .bk2 movies and the Qualcomm system driver. Measure memory peak and frame times before performance tuning.
- Preserve the local 36,319-shader library. Do not rebuild shaders for this settings change. The full PAK is needed only if a later issue requires host-side material reproduction; its exact path is `RomFS/ShooterGame/Content/Paks/ShooterGame-Switch.pak` from base plus update v1114112, kept outside the repository.
- Record an actual gameplay smoke route; no fabricated smoke.tsv or broader device evidence is supplied. This remains a draft until the remaining checks are available.
