# DOOM (2016): experimental Android bring-up

## Status

Experimental profile for **update 1.4.1 (v327680) only**. Requires the base plus that update. The owner booted and played this update on Moto G100 / Adreno 650 / Android 12 with Turnip v26.3.0-R1-OneUI at `0b14bb801cb3`. The game works, but heavy scenes run at a reported 6–16 fps; `DM_VK_SB_UNBOUNDED=0` brought no perceptible improvement. Correctness and 30 fps performance are not fully validated. The base executable was inspected separately but is not registered: its shader payload and runtime remain untested. Native 30 fps timing is retained; no 60 fps arguments, presenter rules, ticker patch, FPSLocker rows or forced resolution are installed.

Adapted from [NX Native's profile](https://github.com/seedds/nxnative/tree/c0c465fae981cc9b35f61e4042525d8ab8767568/dm/games/0100416004C00000). The owner's directly extracted update now independently confirms all 863 distinct stages (262 vertex, 560 pixel, 6 geometry, 35 compute) and 584 vertex/pixel pairs. Its 1,278 indexed entries reference 619 distinct GLSLC packages; every receipt SHA-256 matched. This validates the supplied shader inventory, not Android gameplay.

The copied NX manifest originally had 155 rows of 512 bytes. Peanuts `ProfileManifest` accepts 440/432 bytes, so it silently yielded **zero** programs. Every trailing 72 bytes was zero: normalize the rows to their 440-byte prefix without changing the shared parser. Remove the one obsolete 1.0 row (`767b18d94c90349a` / `228e228908c36873`), whose stages are absent from this update. The resulting 154 rows yield **120** distinct Vulkan preparation programs, using 204 shader keys, all present in the extracted update. Existing geometry stand-ins remain excluded by the parser. This is program preparation metadata, not a Metal-to-Vulkan pipeline-cache conversion; device-specific PSOs remain with the existing async workers.

## Tested on

Host checks use synthetic RES indexes, raw/Deflate GLSLC programs, loose folders and DMROMFS1 images, including cumulative patch selection, geometry/compute and damaged input. On 2026-12-13 the owner supplied separate v0/v327680 ExeFS, Control, inventories/indexes and the update GLSLC archive. No complete NUP or new extraction was needed.

With the unchanged repository translator (`dmsh_xlate` source `d8620367e2650772`, chain `077302b21a05`, Vulkan chain `05ab4fd9e776`), all **863 shaders translated**, producing **1,189 modules** (863 base, 277 uint, 48 mixed uint, one shuffle-LDS variant). All pass `spirv-val --target-env vulkan1.3` (SPIRV-Tools v2025.1); library read-back and decompression validation also pass. There are no undecoded binding slots or unrecognized binding kinds. These tests used a derived diagnostic profile over the supplied loose packages, not the complete installed RomFS; its path-dependent map is not published as a Prepare map. That offline validation used the original chain and translator; no shader payload or compiled library is shipped. The later runtime counter-report correction is described below.

Update `main` and `sdk` both completed Android rewriting without errors. The later owner log confirms runtime main build `c638a0730217792b1ceaecf0d635f410` and update v327680, matching this profile's package build. It covers 7,200 presented frames, past 394 seconds, with no crash before background suspension. Qualcomm's system driver has not been tested. API 31, permanent signing, original virtual controls and PR #23's isolated Experimental identity/storage remain unchanged.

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

The subsequent runtime log at `0b14bb801cb3` confirms that Prepare completed and gameplay was reached; the performance review below uses that run.

| NX finding | Peanuts implementation / remaining work |
|---|---|
| Halfword-aligned 16-bit index stores | Vulkan translates subword stores through a CAS/bitfield loop (`GlobalToStorage.TryGenerateStorageOp`), rather than NX's Metal read/modify/write MSL. Do not copy a Metal text rewrite. The actual `38d8127afde928b3` SPIR-V subtracts the descriptor base rounded down to 64 bytes before deriving word/bit offsets, then inserts 16 bits through CAS. At NX's reported bases `0x3b9a` / `0xd602`, byte offsets `0x1a` / `0x2` select the high halfword, preserving the adjacent index. An interpreter of that emitted helper passed 128 cases (32 consecutive halfwords at both bases, with/without an injected failed CAS caused by a neighboring write). This confirms the address arithmetic/neighbor preservation, not GPU execution or an entire Vulkan memory-model proof. No new 16-bit translation patch is justified; inspect floor/arms/depth equality on the phone. |
| MegaTexture sub-region uploads | `hle_nvn.write_region_bl` already bounds dirty preparation. Vulkan `mtl_tex_write_region` already queues sub-region staging, untracks WriteTexels images and coalesces excessive pending writes. Existing regression exercises these paths; no global switch/default change. Measure upload/residency behavior during movement on the phone. |
| Shadow-atlas copies | Keep existing Vulkan copy/barrier paths. NX's `DM_NVN_FB_DEPTH_RECT` is a Metal setting, not a Vulkan configuration. Atlas correctness and copy cost need device validation. |
| Dynamic resolution | Correct the demonstrated `ReportValue` protocol mismatch using the existing Vulkan timestamp query path, as detailed below. Actual game resolution changes and performance after this fix still need device validation. |
| Offline nonblocking UDP socket | Peanuts offline sockets return failure; NX identified this as a DOOM boot issue and supplies a local socket path. No network/loopback workaround is enabled without a Peanuts trace. A boot failure at socket setup needs the complete log, not a graphics tweak. |
| Critical outputs with async PSOs | Opt into existing `pso_protect_outputs`: retain atlas/depth/MRT producer outputs while graphics and compute compilation stay asynchronous. Other games' defaults remain unchanged. Timing/visual validation of this opt-in is pending. |

## Performance review (2026-12-13)

Compared NX `c0c465fae981cc9b35f61e4042525d8ab8767568` against Peanuts `0b14bb801cb3` before editing runtime code. Evidence is the owner's `0100416004C00000-20261213-190055.zip` runtime log (SHA-256 `b374ab1754f7ce4683202baae76cc4f389737d7a665acc716adfd18be2da9ac2`), not an assumption that Apple performance transfers to Adreno.

| Area | NX / Peanuts comparison and evidence | Action |
|---|---|---|
| MegaTexture writes | NX `DM_NVN_WT_SUBREGION` avoids full deswizzle uploads using Metal staging and a writable VM alias. Peanuts already bounds `write_region_bl` preparation and queues `vkCmdCopyBufferToImage` rectangles in `mtl_tex_write_region`, untracking WriteTexels-managed images. The owner log explicitly shows 16x16 BC7 updates of 256 bytes. Peanuts increments `g_reup` for each region copy, so the cumulative 687,467 counter is **not** a count of whole-texture uploads. | Preserve the existing Vulkan implementation; a Metal switch or VM alias is not a drop-in optimization. |
| Coalescing | The log shows region copies coalescing into a whole-image upload (e.g. 682 pending writes for serial 99). This diagnostic prints only its first eight events, so it cannot establish the ongoing rate or cost. | Do not change the threshold without comparable transfer timings. |
| Shadow atlas | NX `DM_NVN_FB_DEPTH_RECT` bounds snapshots needed by Metal feedback. Peanuts uses the existing image directly, pass splits and attachment feedback handling (`view_of` / `depth_sampled`); it has no matching whole-atlas snapshot cache to trim. At frame 7,200 the replay averaged 75 passes, 11 clears/copies and 2.3 depth feedback splits per frame. No per-copy atlas sizes/timings were captured. | Keep copy regions, barriers and shadows intact; there is no evidence for deleting these operations. |
| GPU timers / dynamic resolution | Peanuts HLE incorrectly lowered `ReportValue` to a four-byte `SignalEvent`. NX documents SDK 6.4.0 `REPORT_ONLY / FOUR_WORDS`, writing `{(uint64_t)value, gpu_timestamp}`. Vulkan already supports timestamp queries at each command's position (segment mode is enabled in the owner log). Its pre-work query is physically before the following work, unlike Metal's former segment-end proxy. | Add `OP_REPORT_VALUE` with the correct 16-byte publication via the existing query path. No forced scale, thresholds, 60 fps arguments or invented GPU timings. |

The heavy sections are substantially GPU-bound: frame 5,400 had frame/GPU medians **61.42/59.75 ms**, frame 6,600 **76.06/74.13 ms**, and frame 7,200 **116.30/116.34 ms**, GPU p95 **160.75 ms**. At frame 7,200 reported uploads averaged only **0.17 MB/frame**, replay recording **9.49 ms/frame**, and submit/present median **0.24 ms**. Individual slow frames such as 7,043/7,044 report no first uploads or reuploads while GPU time remains about 166–169 ms. These distinguish the steady GPU cost from loading/streaming and occasional synchronous pipeline creation; the trace does not identify which shader or pass dominates that cost. Bounded storage buffers are not selected automatically because the owner's A/B test did not help.

The correction zero-extends all uint32 payloads and publishes the GPU timestamp on completion. In-flight conditional rendering uses the explicit payload rather than treating it as a zero-valued timestamp counter. Capture relocation and shadow-output bounds cover all 16 bytes; queue wait scanning keeps the existing semaphore ordering. `SignalEvent` stays a four-byte write. Existing ReportCounter/occlusion behavior, async compilers, shader translation and stock 30 fps pacing remain unchanged.

Nine focused tests pass, including the existing WriteTexels coalescing and output-protection regressions (local LeakSanitizer disabled because it cannot run under ptrace; ASan/UBSan remain active). The new native tests execute the production HLE recording, capture walker, Vulkan query/completion and conditional readers with synthetic query results under UBSan: pre/post-work 160 ms bracket, empty bracket, zero/high payloads, no early publication, conditional comparisons, unaligned destinations, query exhaustion/unavailable fallback and ordinary SignalEvent/ReportCounter. Timestamp conversion also passes its 25 native checks. Host syntax checks cover the changed runtime translation units with Android platform declarations stubbed; they are not an Android link or GPU run. The Experimental APK is the next device test: **the timer protocol is fixed, but improved fps and actual dynamic resolution changes are not yet measured**. Retry gameplay with the existing prepared pack; no new extraction or Prepare is required for this runtime-only change.

## Device validation

Use an isolated Experimental game/import folder, import the base and update 1.4.1, then Prepare. Start with default game settings and no diagnostic overrides. Record driver name/version and the main build ID from the log. Test a new save: logos, agreement, brightness, campaign slot, difficulty, The UAC loading, opening room, stairs, door interaction and first combat. Capture a video plus the complete Prepare/runtime logs and pipeline keys. Check floor/arms for black triangles, textures while moving, shadows, memory pressure and repeated 30 fps frame times. Check a second launch with cache. This is a manual validation route, not a measured or fabricated `smoke.tsv`.

## Files for the next validation step

See [Termux extraction commands](EXTRACTION.md). Those inputs have now been supplied directly without a NUP: base/update ExeFS and Control, per-version inventories/RES indexes, and update GLSLC packages. No repeat extraction is requested for this update. Base GLSLC payloads would still be needed for independent base shader validation. The helper reads the imported `.nup` and copies only these small diagnostic inputs, not the multi-GB texture/audio archives. Control metadata is useful if available from an existing dump; it is not required for shader analysis. Keep all extracted code/assets local or in the private validation exchange, outside git; never include keys in the archive.

## Open

- Offline update NSO/NPDM, rewriting, complete supplied shader set, manifest coverage and halfword arithmetic checks passed as above. Confirm actual geometry/depth/16-bit output correctness on Adreno; static checks cannot replace gameplay.
- The log contains repeated offline UDP socket warnings despite reaching gameplay; no socket patch is justified by this performance trace. Validate dynamic resolution and timer behavior with the corrected runtime.
- Prepare and boot/gameplay were reached on the named Turnip build. Validate the new timer fix, inspect shadows/MegaTextures, measure updated frametimes and record an Android smoke route. No measured sustained 30 fps result yet.
- Base executable/Control/NPDM metadata were inspected separately; its shader payload and gameplay remain unverified. It is intentionally rejected by this profile today.
- Later levels and multiplayer are untested. Keep this PR draft; no merge authorization.
