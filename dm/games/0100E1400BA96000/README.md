# Darksiders Warmastered Edition

## Status

Experimental base v0 / 1.0.0. On commit `f974baecd8ad`, the owner reached a
running game at about 30 FPS with a completely black image. This revision fixes
a proven shader-discovery omission. **The corrected image is not yet validated
on the phone.** Keep `bring-up`; no merge or FPS tuning is requested.

## Tested on

Owner: Moto G100, Android 12, Snapdragon 870 / Adreno 650,
Turnip v26.3.0-R1-OneUI. Evidence: `0100E1400BA96000-20261220-092057.log`.
The fixed revision has only Linux parser, translation, library and packaging
checks. No new device frame capture or render-target readback is available.

## Builds

Only base v0, NACP 1.0.0, ARM64, SDK/NVN 5.6.0 is registered.

| Module | First 16 NSO Build ID bytes |
|---|---|
| main | `a4cc4c44c07aec14a9ea9d1a3e02aab7` |
| subsdk0 | `2ab2a250f6cfa2dcba87502b81a2f743` |
| sdk | `d32250c35c0ed7a04f560320b32d9c41` |

Original NSO integrity and Android rewrites were checked previously; those checks
are not repeated here. NPDM has 39-bit addressing and no system-resource budget.
The existing provisional heap layout and standard 64 MiB module allowance stay.

## Proven missing-shader cause

The root DSL2 cache contains 13,196 valid, distinct BNSH shaders. It does not
contain the 20 missing runtime keys. The prior scanner also read `main`, but raw
control-magic scans cannot recognize its compressed shader resources.

At `main+0x18f72b0`, a **KPKl** pack contains 77 named BNSH members in independent
4096-byte aPLib blocks. Its directory has 78 hash/offset entries: the 77 members
and their name table. Bounded directory/block decoding recovers **64 unique
shaders: 18 vertex and 46 pixel**. All 20 absent runtime keys match these decoded
bytes exactly, under the same control-section/code SHA-256 convention used by
`nvnProgramSetShaders`. No hash normalization or runtime-key change is needed.

`ssr_kpkl_main.py` reads that format through the existing main-reader registry.
It validates offsets, names, lengths, match distances, decoded size and BNSH
stage/size. Unrelated mains and literal `KPKl` strings remain unclaimed. No new
third-party dependency is required on the phone. Metadata and all member aliases
are recorded in `embedded_shaders.tsv`; no game bytes are committed.

The combined map has **13,260 keys (7,963 vertex, 5,297 pixel)**. Every original
cache row is retained byte for byte. Full scanning of the supplied cache plus
main and targeted/direct scanning reproduce all four tables byte for byte.
The rest of the 686-file RomFS is not accessible in this workspace; no fresh
extraction is necessary to recover any of the 20 observed misses.

## Why scene draws do not establish a visible final image

The missing vertex key `a8fcd22ff702d25f` belongs to 13 resources including
`finalpass.vso`, `copy.vso`, bloom, blur and luminance passes. Missing pixel key
`3c7e96c0b043dc4b` is **`finalpass_0.fso`**. Others are downsample/depth, bloom,
copy, FXAA, chromatic and sharpen shaders. At `vka_draw.c`'s non-mesh stage
resolution, a missing stage sets `bad` and returns with `VKS_SHADER` before
render-target setup and the Vulkan draw. Therefore populated scene targets and
many executed scene draws do not demonstrate that their final composition drew.
The log's 3,439 refused draws explicitly records this failure path.

Presentation was checked separately: `nvnQueuePresentTexture` passes the window
texture to `mtl_present`; the replay fills its present ticket after preceding
submissions; `present_one` acquires that texture and copies/draws it to the host
swapchain. The log records actual on-screen presents and no missing-source,
unsupported-copy, submission or present errors. That proves activity through
presentation, **not the pixel contents of each intermediate target**. Without
frame capture it does not independently establish a second presentation bug or
prove that the shader fix has restored all pixels. No speculative renderer patch
is added.

Video is a separate producer: H.264 decoding and output delivery are active,
but both requested `binkvideo.vso` (`f2620e288bc3025b`) and `binkvideo.fso`
(`29f8ad917c12b068`) were absent. These and the embedded YUV-to-RGB converter
stages are now included. No decoder or metadata change is justified by this log.

## Incremental validation

The 13,196 prior entry hashes are retained in the manifest. Only the **64 new
shaders**, plus **two existing pixel shaders required for the vertex-output
cover**, were translated. Those two reproduce their previous entry hashes
exactly. All 74 modules of this supplemental library pass Vulkan 1.3 validation
and compressed-library readback. A full combined library was not rebuilt locally.
The existing incremental shader-update path can retain the installed old entries
and add the missing ones; do not delete the existing pack or shader library.

The shader chain, Vulkan ABI and translator are unchanged (`077302b21a05`,
`05ab4fd9e776`, source `d8620367e2650772`). Updated profile inputs are
`20f631afd2df`. Generated tables/manifest and their digests are recorded in
`shader_audit.json`. The registry, bounded decoder, profile coverage and targeted
scan regression tests pass; other games' profiles and renderer code are unchanged.

## Experimental APK and open validation

The branch push requests one Android 12 Experimental APK with the permanent
signer, original controls, existing save paths and both asynchronous pipeline
paths preserved. Package: `dev.nxnative.android.peanutsexperimental`.
The signed-APK check now requires the embedded reader and all 13,260 map entries.
The workflow outcome is not monitored.

Install that candidate over the existing Experimental app and allow its shader
update; a complete new Prepare or extraction is not requested. Recheck the first
movie, menus and scene image with the same driver. Supply the run log if black
persists: a frame/target capture would then be needed to distinguish a remaining
composition defect from source-texture/presentation content. Heap measurements,
a real smoke route and default-gate validation remain open.
