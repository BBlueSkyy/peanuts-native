# DOOM (2016): experimental Android bring-up

## Status

Experimental profile for **update 1.4.1 (v327680) only**. Requires the base plus that update. No Android boot, graphical correctness, memory use or frame rate is claimed yet. The base executable was inspected separately but is not registered: its shader payload and runtime remain untested. Native 30 fps timing is retained; no 60 fps arguments, presenter rules, ticker patch, FPSLocker rows or forced resolution are installed.

Adapted from [NX Native's profile](https://github.com/seedds/nxnative/tree/c0c465fae981cc9b35f61e4042525d8ab8767568/dm/games/0100416004C00000). The owner's directly extracted update now independently confirms all 863 distinct stages (262 vertex, 560 pixel, 6 geometry, 35 compute) and 584 vertex/pixel pairs. Its 1,278 indexed entries reference 619 distinct GLSLC packages; every receipt SHA-256 matched. This validates the supplied shader inventory, not Android gameplay.

The copied NX manifest originally had 155 rows of 512 bytes. Peanuts `ProfileManifest` accepts 440/432 bytes, so it silently yielded **zero** programs. Every trailing 72 bytes was zero: normalize the rows to their 440-byte prefix without changing the shared parser. Remove the one obsolete 1.0 row (`767b18d94c90349a` / `228e228908c36873`), whose stages are absent from this update. The resulting 154 rows yield **120** distinct Vulkan preparation programs, using 204 shader keys, all present in the extracted update. Existing geometry stand-ins remain excluded by the parser. This is program preparation metadata, not a Metal-to-Vulkan pipeline-cache conversion; device-specific PSOs remain with the existing async workers.

## Tested on

Host checks use synthetic RES indexes, raw/Deflate GLSLC programs, loose folders and DMROMFS1 images, including cumulative patch selection, geometry/compute and damaged input. On 2026-12-13 the owner supplied separate v0/v327680 ExeFS, Control, inventories/indexes and the update GLSLC archive. No complete NUP or new extraction was needed.

With the unchanged repository translator (`dmsh_xlate` source `d8620367e2650772`, chain `077302b21a05`, Vulkan chain `05ab4fd9e776`), all **863 shaders translated**, producing **1,189 modules** (863 base, 277 uint, 48 mixed uint, one shuffle-LDS variant). All pass `spirv-val --target-env vulkan1.3` (SPIRV-Tools v2025.1); library read-back and decompression validation also pass. There are no undecoded binding slots or unrecognized binding kinds. These tests used a derived diagnostic profile over the supplied loose packages, not the complete installed RomFS; its path-dependent map is not published as a Prepare map. No chain, translator, Vulkan runtime, shader payload or compiled library is changed/shipped.

Update `main` and `sdk` both completed Android rewriting without errors. These are offline translation/rewriter checks, not boot evidence. Moto G100 / Snapdragon 870 / Adreno 650 / Android 12 remains the requested target; neither system Qualcomm nor Turnip was tested here. API 31, permanent signing, original virtual controls and the isolated Experimental APK paths remain unchanged. Moto G100 / Snapdragon 870 / Adreno 650 / Android 12 is the requested target; neither system Qualcomm nor Turnip has been tested with this profile. The APK uses PR #23's Experimental identity/storage isolation, API 31 and the existing permanent signing workflow and virtual controls.

## Builds

| Version | Main build ID (first 16 bytes) | Evidence |
|---|---|---|
| 1.4.1, v327680 | `c638a0730217792b1ceaecf0d635f410` | Owner NSO/Control inspected; Android main/sdk rewriting and shader translation passed |
| Base 1.0, v0 | `33dc2f0c8185cb4d8a91cc78be4cff55` | Owner NSO/Control inspected; 847 indexed shader entries, no base GLSLC payload or boot validation; not registered |

Update SDK module: `e29be8ad6778527aa248310d0c71a8a5`, SDK 6.4.0, NVN; matches the supplied NSO. Base SDK: `0ac561f7b400007b97516d024c903a140`. Both supplied NPDMs declare AArch64, this program ID, 39-bit address space and zero system resource. The NX memory layout is retained (4 GiB virtual reserve, 256 MiB alias and stack regions, application pool `0xCD500000`, no system resource); its reported startup heap request is 3.10 GiB. This is virtual layout metadata, not measured resident memory on an 8 GiB phone.

## Shader extraction and Vulkan review

The new RES v5 reader follows the latest cumulative `.pindex`, preserving references to `.resources` and earlier numbered `.patch` files. It reads only the indexed `renderProg` / `generated/nx/*.sb` members, limits index/member sizes, and decodes raw Deflate including `Z_SYNC_FLUSH`. Existing GLSLC stage decoding and VS/PS pairing handle vertex, pixel, geometry and compute. Full Prepare derives shader tables from the installed update; no guessed shader map, shader payloads or incomplete file inventory is shipped.

### Prepare failure on Moto G100 (2026-12-13)

The owner's Android 12 Prepare log at `eead96d1674b` found the same 863 RES shaders plus one false Big Ant compute record, `7f4710444f245d86`, inside `virtualtextures/_vmtr_q1.mega2` at `0x4787e154`. The supplied map/facts identify its impossible local size `[35661058, 2652520689, 1610711272]` and shared-memory size `2482651584`. All other shaders translated; this entry alone failed with `NodeUnableToConvertElement, Number, System.Int32`. The complete scan also reached 5,847 MiB parent RSS, with earlier low-memory kills.

After successfully parsing a RES family, the RES reader now claims `virtualtextures/*.mega2` as texture pages without opening their payloads for generic shader probing. Indexed RES shader members and unrelated loose files retain their scan paths; without a valid RES family the normal scan remains in place. This fixes container classification, with no shader hash blacklist, translator change or relaxation of `DMSH_VK_REQUIRE_ALL`. Synthetic loose-folder and DMROMFS1 regressions verify that texture payloads are never opened and valid indexed shaders/pairs remain present; the same regression fails with the previous reader. Scanner-source invalidation makes Retry repeat the split while preserving rewritten code and the existing per-shader translation cache. No new extraction or full NUP is required.

This correction still needs a new Prepare and boot test on the Moto G100. No GPU driver was exercised by the failed Prepare, so there is no Qualcomm/Turnip graphics or performance result yet.

| NX finding | Peanuts implementation / remaining work |
|---|---|
| Halfword-aligned 16-bit index stores | Vulkan translates subword stores through a CAS/bitfield loop (`GlobalToStorage.TryGenerateStorageOp`), rather than NX's Metal read/modify/write MSL. Do not copy a Metal text rewrite. The actual `38d8127afde928b3` SPIR-V subtracts the descriptor base rounded down to 64 bytes before deriving word/bit offsets, then inserts 16 bits through CAS. At NX's reported bases `0x3b9a` / `0xd602`, byte offsets `0x1a` / `0x2` select the high halfword, preserving the adjacent index. An interpreter of that emitted helper passed 128 cases (32 consecutive halfwords at both bases, with/without an injected failed CAS caused by a neighboring write). This confirms the address arithmetic/neighbor preservation, not GPU execution or an entire Vulkan memory-model proof. No new 16-bit translation patch is justified; inspect floor/arms/depth equality on the phone. |
| MegaTexture sub-region uploads | `hle_nvn.write_region_bl` already bounds dirty preparation. Vulkan `mtl_tex_write_region` already queues sub-region staging, untracks WriteTexels images and coalesces excessive pending writes. Existing regression exercises these paths; no global switch/default change. Measure upload/residency behavior during movement on the phone. |
| Shadow-atlas copies | Keep existing Vulkan copy/barrier paths. NX's `DM_NVN_FB_DEPTH_RECT` is a Metal setting, not a Vulkan configuration. Atlas correctness and copy cost need device validation. |
| Dynamic resolution | Known gap: Peanuts currently treats `nvnCommandBufferReportValue` as a 32-bit event write; NX reports a 16-byte `{value, timestamp}` counter record and fixes pre-work timestamp placement. No invented GPU times or forced scale. Automatic resolution control remains unverified and may remain inactive until that shared protocol is ported/tested separately. |
| Offline nonblocking UDP socket | Peanuts offline sockets return failure; NX identified this as a DOOM boot issue and supplies a local socket path. No network/loopback workaround is enabled without a Peanuts trace. A boot failure at socket setup needs the complete log, not a graphics tweak. |
| Critical outputs with async PSOs | Opt into existing `pso_protect_outputs`: retain atlas/depth/MRT producer outputs while graphics and compute compilation stay asynchronous. Other games' defaults remain unchanged. Timing/visual validation of this opt-in is pending. |

## Device validation

Use an isolated Experimental game/import folder, import the base and update 1.4.1, then Prepare. Start with default game settings and no diagnostic overrides. Record driver name/version and the main build ID from the log. Test a new save: logos, agreement, brightness, campaign slot, difficulty, The UAC loading, opening room, stairs, door interaction and first combat. Capture a video plus the complete Prepare/runtime logs and pipeline keys. Check floor/arms for black triangles, textures while moving, shadows, memory pressure and repeated 30 fps frame times. Check a second launch with cache. This is a manual validation route, not a measured or fabricated `smoke.tsv`.

## Files for the next validation step

See [Termux extraction commands](EXTRACTION.md). Those inputs have now been supplied directly without a NUP: base/update ExeFS and Control, per-version inventories/RES indexes, and update GLSLC packages. No repeat extraction is requested for this update. Base GLSLC payloads would still be needed for independent base shader validation. The helper reads the imported `.nup` and copies only these small diagnostic inputs, not the multi-GB texture/audio archives. Control metadata is useful if available from an existing dump; it is not required for shader analysis. Keep all extracted code/assets local or in the private validation exchange, outside git; never include keys in the archive.

## Open

- Offline update NSO/NPDM, rewriting, complete supplied shader set, manifest coverage and halfword arithmetic checks passed as above. Confirm actual geometry/depth/16-bit output correctness on Adreno; static checks cannot replace gameplay.
- Validate offline socket startup; port the shared counter-report protocol with regressions separately if required for dynamic resolution.
- Complete Prepare, real-device boot/gameplay, shadow/MegaTexture inspection, memory/frametime measurements and a recorded Android smoke route. No measured 30 fps result yet.
- Base executable/Control/NPDM metadata were inspected separately; its shader payload and gameplay remain unverified. It is intentionally rejected by this profile today.
- Later levels and multiplayer are untested. Keep this PR draft; no merge authorization.
