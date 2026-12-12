# ARK: Survival Evolved - Ultimate Survivor Edition

## Status

Experimental Android bring-up for update 2.0.15 (v1114112) only. Not tested on a real device. The base game and this exact update are mandatory; DLC is optional. Base v0 is an input to importing the patched game, not a supported runtime version. No multiversion profile, FPS patch or driver override is supplied.

## Tested on

Host verification only, on Linux x86-64. Target device: Moto G100, Snapdragon 870 / Adreno 650, Android 12. Neither the system driver nor Turnip has been tested with this profile. Boot, graphics, saves, movies, frame times, crashes and memory peak remain unmeasured. Android API 31, permanent APK signing and the fork's original virtual controls are retained.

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

## Memory

The original update NPDM declares 80 MiB system resource and a 39-bit address space. Use the existing Unreal bring-up layout: 64 GiB alias reservation, 256 MiB module/front area, 256 MiB stacks and 128 MiB initial heap. This reserves virtual space; it does not commit 64 GiB of RAM. The physical application pool remains 3,285 MiB. Leave mem_used unset so the host charges actual loaded images and BSS. The layout is provisional until a device heap check. No speculative performance switch is enabled for Adreno 650.

## Host verification

Essential regressions cover synthetic PAK v11 global and material members stored raw, Zlib and LZ4; corrupt PAK classification/indexes; failed member reads; refusal of cache-only input; folder/NUP mandatory-version checks with both consent states; Play and stale kits; and desktop rejection even with --no-shaders. Existing PAK/Oodle and full-scan publication/source-identity suites, game-list checks, Android API 31 checks and compilation of all launcher Java sources are also run. All 272 runtime profiles validate. Exact command outcomes and any readiness findings are recorded in the draft PR.

## Open

- Run Prepare against the complete effective PAK and translate all inline materials; global-cache validation cannot establish their coverage. If host-side reproduction is needed, the additional source is exactly `RomFS/ShooterGame/Content/Paks/ShooterGame-Switch.pak` from base plus update v1114112. It is needed to replay every entry and material read, not to repeat the completed name survey. Keep it outside the repository.
- Boot and test gameplay, saves and .bk2 movies on Moto G100; provide the resulting game log with exact driver version.
- Measure heap requests, loaded-image charge, resident memory peak and frame times before changing runtime/performance defaults.
- Record an actual gameplay smoke route; no fabricated smoke.tsv or device evidence is supplied. This remains a draft until those checks are available.
