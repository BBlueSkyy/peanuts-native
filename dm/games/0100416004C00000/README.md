# DOOM (2016): experimental Android bring-up

## Status

Experimental profile for **update 1.4.1 (v327680) only**. Requires the base plus that update. No Android boot, graphical correctness, memory use or frame rate is claimed yet. The base executable is not registered: it has not been inspected or tested here. Native 30 fps timing is retained; no 60 fps arguments, presenter rules, ticker patch, FPSLocker rows or forced resolution are installed.

Adapted from [NX Native's profile](https://github.com/seedds/nxnative/tree/c0c465fae981cc9b35f61e4042525d8ab8767568/dm/games/0100416004C00000). That revision reports 863 distinct update stages (262 vertex, 560 pixel, 6 geometry, 35 compute) and 584 vertex/pixel pairs. These are Mac reference counts, not a local shader inventory or Android validation. Its text pipeline manifest includes older captures; the existing Vulkan `ProfileManifest` path uses available programs and does not turn Metal pipeline state into Vulkan cache keys. Device-specific Vulkan pipelines are built by the existing async workers.

## Tested on

Host checks use synthetic RES indexes, raw/Deflate GLSLC programs, loose folders and DMROMFS1 images, including cumulative patch selection, geometry/compute and damaged input. No game files were supplied. Moto G100 / Snapdragon 870 / Adreno 650 / Android 12 is the requested target; neither system Qualcomm nor Turnip has been tested with this profile. The APK uses PR #23's Experimental identity/storage isolation, API 31 and the existing permanent signing workflow and virtual controls.

## Builds

| Version | Main build ID (first 16 bytes) | Evidence |
|---|---|---|
| 1.4.1, v327680 | `c638a0730217792b1ceaecf0d635f410` | NX profile; local executable/rewrite check pending |
| Base, v0 | Unknown here | Not registered or claimed supported |

SDK module: `e29be8ad6778527aa248310d0c71a8a5`, SDK 6.4.0, NVN. The NX memory layout is retained (4 GiB virtual reserve, 256 MiB alias and stack regions, application pool `0xCD500000`, no system resource); its reported startup heap request is 3.10 GiB. This is virtual layout metadata, not measured resident memory on an 8 GiB phone.

## Shader extraction and Vulkan review

The new RES v5 reader follows the latest cumulative `.pindex`, preserving references to `.resources` and earlier numbered `.patch` files. It reads only the indexed `renderProg` / `generated/nx/*.sb` members, limits index/member sizes, and decodes raw Deflate including `Z_SYNC_FLUSH`. Existing GLSLC stage decoding and VS/PS pairing handle vertex, pixel, geometry and compute. Full Prepare derives shader tables from the installed update; no guessed shader map, shader payloads or incomplete file inventory is shipped.

| NX finding | Peanuts implementation / remaining work |
|---|---|
| Halfword-aligned 16-bit index stores | Vulkan translates subword stores through a CAS/bitfield loop (`GlobalToStorage.TryGenerateStorageOp`), rather than NX's Metal read/modify/write MSL. Do not copy a Metal text rewrite. Correctness at descriptor bases ending in `...2` still needs actual DOOM SPIR-V and a device run; this is not declared fixed. |
| MegaTexture sub-region uploads | `hle_nvn.write_region_bl` already bounds dirty preparation. Vulkan `mtl_tex_write_region` already queues sub-region staging, untracks WriteTexels images and coalesces excessive pending writes. Existing regression exercises these paths; no global switch/default change. Measure upload/residency behavior during movement on the phone. |
| Shadow-atlas copies | Keep existing Vulkan copy/barrier paths. NX's `DM_NVN_FB_DEPTH_RECT` is a Metal setting, not a Vulkan configuration. Atlas correctness and copy cost need device validation. |
| Dynamic resolution | Known gap: Peanuts currently treats `nvnCommandBufferReportValue` as a 32-bit event write; NX reports a 16-byte `{value, timestamp}` counter record and fixes pre-work timestamp placement. No invented GPU times or forced scale. Automatic resolution control remains unverified and may remain inactive until that shared protocol is ported/tested separately. |
| Offline nonblocking UDP socket | Peanuts offline sockets return failure; NX identified this as a DOOM boot issue and supplies a local socket path. No network/loopback workaround is enabled without a Peanuts trace. A boot failure at socket setup needs the complete log, not a graphics tweak. |
| Critical outputs with async PSOs | Opt into existing `pso_protect_outputs`: retain atlas/depth/MRT producer outputs while graphics and compute compilation stay asynchronous. Other games' defaults remain unchanged. Timing/visual validation of this opt-in is pending. |

## Device validation

Use an isolated Experimental game/import folder, import the base and update 1.4.1, then Prepare. Start with default game settings and no diagnostic overrides. Record driver name/version and the main build ID from the log. Test a new save: logos, agreement, brightness, campaign slot, difficulty, The UAC loading, opening room, stairs, door interaction and first combat. Capture a video plus the complete Prepare/runtime logs and pipeline keys. Check floor/arms for black triangles, textures while moving, shadows, memory pressure and repeated 30 fps frame times. Check a second launch with cache. This is a manual validation route, not a measured or fabricated `smoke.tsv`.

## Files for the next validation step

See [Termux extraction commands](EXTRACTION.md). Required: base and update ExeFS (including `main.npdm`), the effective update's RomFS path/size inventory and RES indexes, and the GLSLC packages/tables generated from that update. The helper reads the imported `.nup` and copies only these small diagnostic inputs, not the multi-GB texture/audio archives. Control metadata is useful if available from an existing dump; it is not required for shader analysis. Keep all extracted code/assets local or in the private validation exchange, outside git; never include keys in the archive.

## Open

- Verify the supplied update NSOs/NPDM, rewrite and all extracted stages through Vulkan/SPIR-V validation. Resolve any confirmed halfword-alignment issue before declaring graphics correct.
- Validate offline socket startup; port the shared counter-report protocol with regressions separately if required for dynamic resolution.
- Complete Prepare, real-device boot/gameplay, shadow/MegaTexture inspection, memory/frametime measurements and a recorded Android smoke route. No measured 30 fps result yet.
- Independently inspect the base's executable and shaders if base support is requested. It is intentionally rejected by this profile today.
- Later levels and multiplayer are untested. Keep this PR draft; no merge authorization.
