# Resident Evil 5 (010018100CD46000)

## Status

Experimental bring-up for 1.0.0 (v0) and 1.0.3 (v196608), not on the release list. The owner reports successful Prepare and gameplay of v196608 on Moto G100 / Android 12, with black cutscenes. Base remains untested. Preserve original frame pacing; no per-build executable cuts or shared translator changes.

## Tested on

The retained December 8 device logs cover v196608, main build `4e46401bf2fe53a44b69cc07fd951fe6`, on Moto G100 / Android 12 / Adreno 650 / Turnip v26.3.0-R1-OneUI. The owner subsequently validated build `beec7d46` on the Moto G100: FPS did not improve and cutscenes remain black. No separate base gameplay log or Qualcomm-driver validation is available. FPS optimization is suspended while the movie failure is investigated.

## Builds

Both NPDMs identify the same program, ARM64, zero system resource. NCA SDK add-on version is 6.6.0. The original NSO headers identify both mains and the shared sdk and subsdk0 (see game.tsv). The shared rtld is not loaded, following the normal host module convention. Imports and rewritten module extents still need verification.

## Memory

Initial non-VA application pool and reservation follow the normal Switch 1 heap layout (4 GiB reserve, 256 MiB alias and stack, hardware application pool). These are provisional, not measured. The original main, subsdk0 and sdk memory extents total about 59 MiB before rewriting. Do not assume the RE6 80 MiB used-memory correction applies: calculate mem_used from both rewritten builds using profile_guess.mem_used, then verify SetHeapSize on device.

## Shaders

Four ARC v7 files under nativeNXx64/sa/NX_64/ were supplied in both versions. Each pair is identical by SHA-256. An independent ARC/SPK inspection using the existing key algorithm reported:

| Archive | Stage records |
| --- | ---: |
| Demo.arc | 1002 |
| Game.arc | 686 |
| root.arc | 1829 |
| stage.arc | 17670 |
| Total | 21187 |

19730 unique keys (9865 vertex and 9865 pixel), 1457 duplicate records, no key conflicts in the supplied archives. The MFX metadata file is also identical across builds. This is an archive-only survey, not a complete RomFS split. No proprietary code, shader binaries, keys, or game resources are included.

## Prepare

Use the existing shader_scan full mode, as for Constance, to derive all four tables from the installed game and require complete local shader-library coverage. No partial survey map is shipped as an authoritative table. The current MT Framework ARC/SPK reader is the candidate; no shared shader-chain edits are necessary at this stage.

## Pipeline preparation

`pso_manifest.tsv` imports recorded base 1.0.0 and update 1.0.3 pipeline metadata from [NX Native, commit 54fa3f886de7753a68f3084b7ecc4b71aaca6a5b](https://github.com/seedds/nxnative/tree/54fa3f886de7753a68f3084b7ecc4b71aaca6a5b). Source: `dm/games/010018100CD46000/pso_manifest.tsv.gz`, SHA-256 `c375cf27bf5fae9c3bd87e062202cf20b9f1300c4c9e716a9d0b22dde811a9b5` (decompressed TSV: `e8eb19632a4f139b1a1d8c61888edc795089265e21d9d0daf9e74be3f1d032e1`). It contains 5,899 R rows, yielding 4,849 distinct preparation records through the existing `ProfileManifest` reader. All 9,698 referenced shader keys and their vertex/pixel stages match the retained archive survey for both versions; the four surveyed archives are identical across builds.

The source's `pso_skey` extends the reader's 440-byte layout with 64 bytes of high vertex attributes and 8 bytes of later state. Every appended byte in every RE5 row was verified zero. Import requires exactly 512 bytes per R row, stages 0/1, no merged/function variant, valid shader names and matching survey stages; it then writes the first 440 bytes unchanged. No shader code, SPIR-V or cache binary is shipped. The existing JVM manifest tests decode the resulting table independently and exercise its packaging inside tools.zip.

This supplies actual program combinations to the existing graphics-pipeline-library preparation path; earlier logs showed zero programs from the profile. It does not supply a driver-specific Vulkan pipeline cache or change draw quality, runtime defaults, graphics/compute asynchronous compilation, or other games' profiles. Preparation may take longer on a cold cache and remains cancellable. A reduction in compilation stalls and any steady-state FPS improvement require a phone comparison.

## Device findings (v196608)

Two logs from Moto G100 show H.264 output via OMX.qcom.video.decoder.avc (1920x1088 storage cropped to 1920x1080, NV12, BT.709 limited). The host returns tight 3,110,400-byte frames; replay reports buffer-to-texture copies into 1920x1080 format 0x1 and 960x540 format 0xd. This does not establish the pixels or shader bindings are correct. Original main reads width, height, crop, nv12-y-stride, nv12-y-offset, nv12-uv-offset and nv12-colorspace (v196608 main+0xce48d0). The existing host provides these keys. No guessed color-space override or transfer workaround is applied.

The existing DM_MOVIE_TRACE now also logs bounded sampled Y/U/V ranges of CPU-mode NV12 output, before it is consumed by the guest. This diagnostic does not change the pixels. Compare with a pass dump (DM_NVN_PASSDUMP, DM_NVN_PASSDUMP_ALL) and shader-specific texture stats if samples vary. The probe was tested locally on padded black/varied NV12 buffers and rejected truncated or invalid geometry under ASan/UBSan.

The retained `234056`, `234435` and `235003` runs of commit `51fc574474ac` already contain that probe: by call 256 the ranges are Y 16..233, U 60..129, V 127..181. Thus the CPU output contains picture data. In `235722`, fragment `51c1e426fc776bfe` reads texture ID 6336 / serial 10449, a 960x540 RGBX8_SRGB image, whose sampled statistics remain zero. R8 1920x1080 and RG8 960x540 buffer-to-texture copies are recorded. No matching 960x540 render-pass trace appears, even with `DM_VK_RT_LOG=960x540`. These observations locate the remaining gap between decoded planes and the composition input; they do not identify a safe correction to that producer. Synchronous graphics compilation was already tried and did not fix the movie. Do not repeat that experiment or request new shader/archive extraction for it. The NX reference has no RE5 movie correction to transplant.

The second device run with DM_VK_PSO_ASYNC=0 still reports background shader-part compilation (the separate prewarm path). Gameplay reaches 60 FPS in some scenes; GPU timing alone does not isolate the cause of slower scenes. Compare warm-cache runs in the same scene with prewarm disabled separately, then investigate wait/descriptor costs. No performance or movie fix is claimed.

The `235003` gameplay window ending at frame 4298 reports 38.7 FPS, GPU busy p50/p90 7.5/8.0 ms and replay recording 5.2 ms (4.4 ms CPU). The older `225454` window ending at frame 5941 reports 38.8 FPS, GPU 11.0/11.5 ms and recording 7.4 ms. Neither establishes a GPU-throughput bottleneck at the 16.7 ms target. Diagnostic overhead, CPU/driver scheduling, presentation and the game's timing remain relevant. No resolution reduction, storage-range override or graphics-pass removal is justified by these logs.

The branch now includes consolidated main `e6a653a0`, retaining the original controls, API 31 minimum, permanent signing and `dev.nxnative.android.peanutsexperimental` identity/storage. Only this branch includes RE5 in its test APK; the release catalogue is unchanged.

## Focused cutscene investigation

The opening sequence covered by the retained logs is pre-rendered H.264 video, decoded through `movie::Decoder` into CPU-mode NV12 and then composed by the engine. This does not classify every other story scene as a video. Decoding alone is not the remaining unknown: the existing range probes prove nonconstant Y/U/V output. The unresolved part is the chain from the plane uploads to the RGBX8_SRGB image read by composition and finally presentation.

[NX Native commit 2803116d0da424765cdd795578911692b26adcd4](https://github.com/seedds/nxnative/tree/2803116d0da424765cdd795578911692b26adcd4) was compared at `hle_movie.c`, `nvn_queue.inc` and `nvn_mtl.m`. Its Metal path exposes plane-copy strides, targets, command ordering and conditional decisions in pass dumps. It also has upload snapshot machinery and a rewriter-detected colour-index contract for newer movie SDKs. Those differences do not prove an RE5 fault; neither a colour-index override nor a copy/synchronization workaround is applied here. Its only RE5 profile file remains the previously imported pipeline metadata.

For the next run, add **`DM_MOVIE_TRACE=1`**, start the affected opening and share its normal run log. No new extraction or Prepare is required for this diagnostic. On Android the existing switch now also enables:

- Decoder probes with the CPU output address and UV-plane offset, for correlation with B2T source addresses.
- Replay metadata for target changes, texture copies/clears, cached shader keys, attempted draws/dispatches and their recorded/skipped counts, barriers, events, syncs, render conditions and presentation tickets. Source/destination formats, storage addresses, view levels/layers and row/image strides are included.
- Existing render-pass/state/descriptor logging for movie passes of any size; the old 960x540-only filter could miss a producer with another render area, or a draw that returned before opening a pass. Early skip reasons are logged within the same diagnostic window.
- Zero/nonzero-byte counts for at most the first 64 CPU-visible bytes of the first two bound uniform banks per vertex/fragment stage. These can flag an empty conversion input; they are explicitly CPU observations, not proof of GPU contents, and no uniform bytes or game pixels are dumped.

The extra replay log samples 50 ms of each half-second while a decoder is handing out video pictures, with at most 2,048 metadata lines plus one limit notice per process. Existing render-pass logging has its own bounded line budget. Sampling reaches beyond an opening fade; a missing event outside the sampled windows is not proof it never happened. Recorded draws under GPU conditions are not proof of visible pixels. The trace does not resolve missing shaders, wait for compilation, add GPU readbacks/barriers or force conditions. It changes diagnostic work/timing only; unset the switch for normal runs. No rendering correction is claimed yet, and no FPS settings are changed.

### Diagnostic run 5d6a229e

`010018100CD46000-20261213-230550.log` confirms that tracing was enabled on the requested build. The decoder's Y/U/V ranges again vary, reaching Y 16..233, U 60..129 and V 127..181 at call 256. Eight sampled B2T copies resolve to real R8/RG8 Vulkan images, with 2,073,600 and 1,036,800-byte spans and no alignment bounce. This proves the copies were recorded, not that their GPU pixels are correct.

The new distinction is the missing conversion work in the sampled command stream: all 12 selections of RGBX8_SRGB 960x540 serial 10448 are followed by a colour clear and another target selection, without a draw in that interval. The visible composition draw does exist: fragment `51c1e426fc776bfe` reads texture ID 6304 / serial 10448 with a valid view, culling/depth testing/raster discard off. All 92 complete sampled draw results report one recorded draw and zero skips; no conditional-render command was captured. These bounded observations point to why the conversion is not emitted, rather than evidence for another pipeline wait or GPU barrier. They do not prove that no unsampled conversion command exists.

The next diagnostic remains **`DM_MOVIE_TRACE=1`**. It additionally marks the video output-format objects and forwards the game's imported `MediaData::FindInt32` calls to the original SDK export exactly once, then logs the key, success/failure and successful value. At most 128 queries plus a limit notice are logged per process, independently of the replay budget and before the first picture if needed. Failed queries leave the caller's output untouched. Configure/audio/unrelated metadata is not traced; inlined or module-internal direct accessor calls may not pass through the imported hook. The loader's `guest_sym` searches original module exports, so forwarding does not call the forced import again. No metadata key or result is supplied, changed or inferred. The purpose is to identify a failed engine-side check before conversion submission; its cause is still open.

### Diagnostic run 62c7ce3e: missing frame-rate

`010018100CD46000-20261213-232732.log` records seven video output-format lookups before playback: width, height, both plane offsets, Y stride and colour space succeed; `frame-rate` alone returns false. A failed lookup's logged zero is a diagnostic placeholder, not proof that the caller received or used zero. The video decoder subsequently returns 421 pictures from 423 input packets. This confirms a missing HLE format field, independently of the sampled replay gap above.

Peanuts neither read `frame-rate` from Configure nor wrote it in `md_format`. [NX Native's movie HLE](https://github.com/seedds/nxnative/blob/2803116d0da424765cdd795578911692b26adcd4/dm/host/hle_movie.c) does both, with a default of 30 when absent. Its nearby division-by-zero example concerns Stella of The End, not MT Framework; it does not prove RE5's arithmetic or failure branch. The retained RE5 trace establishes that its player requests the key, but not whether the false return or a subsequent value check suppresses NV12 conversion. No new game-code extraction was requested to guess that branch.

The [HLE correction](../../../peanuts-docs/reference/movies.md#video-output-omits-frame-rate) propagates a positive stream rate from Configure. Without it, AVC can supply fixed progressive timing from its original SPS, including Configure's CSD/avcC before the first decoded picture. There is no fixed 30 fallback, resolution heuristic, timestamp guess or playback-cap change. Configure remains authoritative; a seek preserves the stream's rate and Stop/Reset clears it. Audio is unchanged. Local synthetic tests cover the production Configure/format/worker/reset path, Android parameter-set ingestion and SPS timing under ASan/UBSan. Full Android compilation and device validation of this correction are pending.

For validation, retain `DM_MOVIE_TRACE=1` and replay the same opening. Configure now names the rate source (`from Configure`, `from SPS`, or `unknown`); the existing lookup trace should show whether RE5 now receives a successful positive `frame-rate`. Check both the visible movie and whether the conversion target receives a draw. The missing field is corrected when the stream declares usable timing; restoration of the cutscene and the causal link to conversion submission still require that device run. No renderer or FPS patch is included; no new Prepare or extraction is needed.

## Open

- Preserve the successful update Prepare/gameplay evidence; separate base validation, complete shader inventory and measured rewritten memory budget remain undocumented.
- Identify the operation that should populate the movie composition image using the focused trace; black cutscenes remain unresolved after the integrated-build test. Do not repeat synchronous-compilation, shader extraction or pipeline-manifest experiments as movie fixes.
- FPS work is paused. Retain the preparation metadata and functional support; its last on-device comparison showed no FPS improvement.
- Qualcomm-driver coverage remains untested.
- Keep the profile out of the stable release list until validated.
