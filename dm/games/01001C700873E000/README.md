# GOD EATER 3 (Nintendo Switch)

## Status — Draft bring-up, **NOT yet playable**

Owner provided `GOD_EATER_3_Extracao.zip`: original ExeFS, NACP, NPDM and RomFS inventory for base v0 (1.0.0) and separate update v720896 (2.5.1). The update is applied to the base via BKTR. No merged/Yanu NSP is assumed.

| Build | Main Build ID (16 bytes) | Subsdk0 | SDK |
| --- | --- | --- | --- |
| Base v0 | `3887159ca9306230fcd177d9dd6a35e8` | `16577266bb9797abf6029f85025f6d35` | `184751379007f9c50fc96ba4d26a5dca` |
| Update v720896 | `c0f144f5139f542ef1aedc8cdfe34251` | `16577266bb9797abf6029f85025f6d35` | `184751379007f9c50fc96ba4d26a5dca` |

All 18 decompressed NSO segment SHA-256 digests match. NPDM flags are `0x07` (39-bit guest address space) and `sys_resource=0`. Module image+BSS totals: **195,129,344 bytes** (base), **196,673,536 bytes** (update). The 256 MiB `mem_used` figure is a provisional allowance, not a phone measurement.

The original main images expose `nvnBootstrapLoader`, `glslcCompile` and SiGfxNX-specific engine components (not Unreal). Each contains **1,759 bounded BNSH records** with **1,756 byte-distinct records**. There are **986 byte-distinct records shared** between base and update, plus 770 unique to each. These are **not validated shader-stage counts or translated SPIR-V**; see `source_audit.json`.

## Blocker — shaders stored inside PK archives

The supplied ZIP deliberately excludes the archive contents and their small `.pkh` indexes. The updated RomFS lists:

- `resource/target/nx/pack/mount/retail/archive00.pk` — 3,087,418,434 bytes; `archive00.pkh` — 1,012,208 bytes.
- `resource/target/nx/pack/mount/retail/archive01.pk` — 7,131,457,930 bytes; `archive01.pkh` — 560,888 bytes.
- `resource/target/nx/pack/mount/retail/archive_patch10.pk` — 2,499,231,605 bytes; `archive_patch10.pkh` — 559,448 bytes.

PKH is a big-endian hash-only index, with a small header and 24-byte entry rows; the PK archives contain resources such as `KPKy` (.csp shader candidates) and `BNTX` textures. See the separate God Eater 3 Android port's `tools/ge3_extract.py` (https://github.com/klark231/ge3-recomp) and https://github.com/pmodel/GE3-Extractor. This is source-format evidence, not support from another nxnative/Peanuts profile.

Historical probes used the native importer from Termux. The current Experimental APK uses that same BKTR-aware importer inside Prepare; no Termux or external scripts are required.

## PKH shader probe evidence (2026-12-20)

Received `GOD_EATER_3_Shader_Probe.zip` (SHA-256
`e1415e350a815d3618c4052ba4b6c7ceca3df780a7f89010d36028ebc52c73a1`).
ZIP CRC test passed. All three PKH indices are present, totalling **88,855 index
entries**, two empty/tombstone rows and valid bounded offsets:

| Archive | PKH rows | `KPKy` prefixes | NVN marker hits before global cap |
| --- | ---: | ---: | ---: |
| archive_patch10 | 23,310 | 446 | 101 |
| archive00 | 42,175 | 1,188 | 0 (not fully decoded) |
| archive01 | 23,370 | 1,112 | 0 (not fully decoded) |

**Critical limitation:** the first probe used a *cumulative* 96-MiB decoded
candidate budget, exhausted during `archive_patch10`. Thus the subsequent
zero counts are **not proof of absence**. There are **2,746 KPKy headers
identified**, but this is not yet a complete shader count.

The 12 saved samples (all from patch10) each contain six bounded BNSH
containers; **72 verified records**, 36 vertex + 36 pixel, whose NVN control
sections identify their stages. There are 60 unique BNSH *byte SHA-256* values
across these samples, not 60 proven runtime shader keys. The layout is a
KPKy six-slot offset table at +0x0c and embedded `BNSH\0\0\0\0` sections
with `grsc` and NVN control. All sample offsets, sizes and controls checked.

Added `peanuts/tests/ge3/ge3_shader_manifest_termux.py`, which reads the
already-generated `GOD_EATER_3_Shader_Probe.zip` indexes, scans the original
base+update via BKTR using the existing Termux importer, and records each KPKy
slot and its stage, bounded sizes and hashes. **No cumulative decoded-byte cap**;
only a per-entry 8-MiB guard, with skipped/failed entries reported explicitly.
It saves only up to two small samples per archive in
`GOD_EATER_3_Shader_Manifest.zip`; it does not re-extract the ExeFS, entire
RomFS, archives, or NSPs. Local synthetic PKH/KPKy and zlib tests passed.
This is source discovery only; no runtime shader translation or APK.

Run on Termux (with the original `GOD_EATER_3_Shader_Probe.zip` and NSPs
still in Download):

```bash
curl -fsSL https://raw.githubusercontent.com/BBlueSkyy/peanuts-native/feat/god-eater-3-support/peanuts/tests/ge3/ge3_shader_manifest_termux.py -o /sdcard/Download/ge3_shader_manifest_termux.py
python /sdcard/Download/ge3_shader_manifest_termux.py
```

## Full KPKy manifest results (2026-12-20)

User uploaded `GOD_EATER_3_Shader_Manifest.zip`, SHA-256
`ed2d77291ebb9b7f31ff2b4fba22afb4c7c1f6a604b3f813aaf9232fb68cb2fe`.
The ZIP CRC passed and the four attached real KPKy samples reproduce their
manifest slot hashes and NVN stages.

| PK archive | PKH rows | KPKy-prefix candidates | Proven six-slot KPKy groups | Valid BNSH slots | Unrecognized layouts |
| --- | ---: | ---: | ---: | ---: | ---: |
| archive_patch10 | 23,310 | 446 | 111 | 666 | 335 |
| archive00 | 42,175 | 1,188 | 392 | 2,352 | 796 |
| archive01 | 23,370 | 1,112 | 0 | 0 | 1,111 (+1 oversized) |
| **Total** | **88,855** | **2,746** | **503** | **3,018** | **2,242 (+1 oversized)** |

Confirmed six-slot groups have alternating stage slots: 1,509 vertex and
1,509 pixel, with **2,326 unique full-BNSH byte digests** across the two
archives, and **1,307 unique candidate vertex/pixel byte-digest combinations**
in paired slot positions. Only **one BNSH byte digest** is shared between
the proven patch10/archive00 groups. No actual runtime shader keys or complete
Vulkan pipelines have been computed; no translation/build performed.

**Do not call the 2,242 unrecognized layouts missing shaders.** The
manifest's six-offset parser recognizes one KPKy variant, but KPKy can be
other resource types or have alternate layouts. `archive01`'s zero proven
six-slot groups is not evidence that it has no shaders.

## Integrated diagnostic and selective reader

Use **GOD EATER 3 > Build** to select the base NSP/XCI and update 2.5.1. **Shader diagnostics > Run diagnostic** uses those choices through normal Prepare. Import is always direct for this title, including when the global direct-import setting is off. It refuses compressed or mismatched inputs instead of silently generating a NUP. No PK archive is copied. Saves, controls, asynchronous compilation and other title profiles are unchanged.

**Shader diagnostics > Share latest report** exports the diagnostic alone through Android's Share or Save to a folder flow. Share build log still includes it. The ZIP contains counts, PKH/entry/BNSH digests, errors and only necessary prefixes: at most six per archive, at most 4 KiB each, or only 80 bytes for an identified mesh prefix. No complete known shader payloads, PK/NSP, keys or saves are exported. ZIP size is capped at 4 MiB. A cached report is reused only with the same parser version, manifest digest and source file size/timestamps.

`shader_reference.json` preserves all prior Probe/Manifest metadata (88,855 rows, 2,746 candidates, 3,018 BNSH slots). The Android report supplied after commit 22bdce90 recovers the formerly omitted oversized candidate: archive01 row 7488, hash `52bfd0fb`. A reference is reused only for an identical PKH SHA-256 and matching row hashes; changed/base indices receive bounded prefix classification. The 503 already audited shader groups need no second body extraction for diagnostics. Entry reads are capped at 8 MiB; prefix reads at 16 KiB compressed / 4 KiB decoded.

The supplied Android run on Moto G100 completed in 55 seconds: 88,855 rows, 2,746 KPKy, 503 groups / 3,018 BNSH slots, 2,242 unrecognized layouts plus one oversized entry, and no unreadable entries. Its 13 unresolved prefix samples all identify **MESH/REM** resources. Their six optional sections have offsets at +12 and lengths at +36; absent sections have both words zero. This disproves the old assumption that every KPKy slot must be a BNSH shader. It does not prove the contents of every unsampled resource. The updated diagnostic reports bounded mesh prefixes separately from unknown layouts, without counting them as missing shaders.

`ssr_pkh.py` integrates the selective archive reader into the normal split registry, opted into only by this profile. It reads individual indexed entries, validates BNSH boundaries and uses the established BNSH parser for authentic NVN keys; neighboring slots are never invented as pipeline pairs. Optional sections and bounded mesh resources are recognized. Normal Build now continues after the cached/automatic diagnostic into the selective split, full local SPIR-V translation and pack creation. Run diagnostic remains a separate persisted request and stops after the report; it never starts the rewriter or translator. The profile remains experimental: no successful on-device Prepare or gameplay is claimed yet.

## Functional Prepare stage

The owner validated the integrated Android diagnostic at commit cf003459: all index references match, 88,855 PKH rows, 2,746 KPKy, 503 audited shader groups / 3,018 BNSH slots / 2,326 digests, 1,307 candidate digest pairs, **2,243 mesh prefixes**, no read/decode errors and one oversized member. The 80-byte samples confirm only the optional-section header and MESH/REM signature. They cannot establish that shaders are absent from the rest of a mesh.

Prepare therefore reads **every decoded byte of every candidate**, including the 11,793,296-byte archive01 member. Stored and zlib members are streamed in 64 KiB blocks, with length, end-of-stream, trailing-data and section-extent checks. The 8 MiB diagnostic member limit remains; the Prepare streaming limit is 128 MiB, and each retained BNSH is at most 8 MiB. Mesh prefixes do not skip body inspection. BNSH resources found late in a mesh are included. BAHS/GLSLC candidates require bounded headers and validated control/code through the existing parsers; four-byte marker matches alone do not establish shaders. Malformed BNSH spans and plausible unsupported raw controls still stop coverage. This requires the original files on the phone, not another extraction or Termux.

Single-stage BNSH programs use the existing splitter's separable-stage pixel-input cover to pad vertex outputs. The 1,307 observed adjacent VS/PS byte-digest combinations are not assumed to be real pipeline pairs. Existing multi-stage BNSH program pairs stay intact.

The title opts into the established full-scan local-profile path: all discovered keys are translated and validated, including the existing full-scan evidence/receipt checks at pack creation and Play. The shipped survey never restricts the final library. Per-archive metadata audits record complete entry digests, BNSH counts and oversized streaming; Share build log includes these under shader-audit while working files remain. No game bytes are exported by those audits.

## First on-device Prepare failure and correction

At commit ac6c432426ea, the Moto G100 completed executable rewriting and fully inspected archive01 and archive_patch10. archive01 inspected all 1,112 mesh bodies (564,636,284 decoded bytes), including the oversized member, and found no BNSH. This is body-scan evidence, distinct from the earlier prefix classification. archive_patch10 completed 446 candidates and found 666 BNSH slots. archive00 stopped at PKH entry 21443 (hash 82878caa, 4,011,252 bytes) on `BAHS` at offset 0x2792df: the reader treated a four-byte match as an unsupported shader without validating a header. Translation had not started; this was not an Android memory kill.

The corrected reader validates bounded container headers, then reuses the established BAHS/GLSLC control/code parsers. A rejected candidate advances only one byte, so even a false header whose extent covers a later BNSH cannot hide it. Genuine validated shaders enter the normal split pipeline. No surrounding bytes were exported by the failure report, so the actual marker is not asserted to be a real container or proven random data. Existing integrity errors remain fatal. Per-entry reports count rejected markers, accepted extra containers and parsed stages without exporting their bodies.

Thirty-two essential reader/profile/registry tests pass, including synthetic reproduction of the reported unaligned offset, a misleading extent before a real shader, and genuine BAHS/GLSLC fixtures. Lint and type checks pass. On-device split completion, translation and first launch still require validation. Install the updated Experimental APK and retry the existing job with its current base/update selections; no Termux or new extraction is required.

## Complete Android scan and profile handoff

The next Moto G100 run (973309242929) completed all three archive audits: **2,746 KPKy candidates, all 2,243 mesh bodies, 3,018 BNSH slots, 963,814,960 decoded bytes**, and the oversized member. No validated shader was found within the inspected mesh bodies; this conclusion now comes from full body inspection, not their prefixes. The problematic member contained four rejected marker candidates and did not stop the scan. The split saved **5,547 shaders** (495 vertex, 5,048 pixel, 4 compute) and 2,970 variation pairs; parent peak RSS was 378 MiB.

The new failure followed successful scanning and table writes: the Android `partial_profile.py` wrapper tried to require a shipped `shader_map.tsv`. This title has both `shader_coverage=partial` and `shader_scan=full`, but intentionally generates its complete tables locally. Full-scan policy now takes precedence throughout the wrapper, leaving the existing local-profile generation, translation and publication receipt checks in charge. Ordinary sampled profiles retain their required-key/stage checks; no other profile currently combines both policies.

A regression reproduces the exact missing-map error before the fix, then exercises the Android wrapper through split handoff, real local-profile creation and real pack/receipt validation. Its translator is substituted with a synthetic fixture; it does not establish device translation success. **51 essential tests passed**, including ordinary partial-profile checks and prior reader regressions; lint and types passed. The regression is included in the single Experimental build workflow. Retry the existing job after updating the APK, keeping its files and selections. No new extraction or Termux is needed. Device translation, complete Prepare and gameplay remain pending.

## Android gameplay and Vulkan replay cost (2026-12-20)

The owner reached gameplay with no perceptible graphical problems on **Moto G100 / Android 12 / Adreno 650 / Turnip v26.3.0-R1-OneUI**, update 2.5.1, main build `c0f144f5139f542ef1aedc8cdfe34251`, commit ec1e03800967. The runtime loaded **5,547 shaders / 6,505 SPIR-V modules**. This supersedes the earlier pending first-boot status. Performance is not yet satisfactory; driver coverage is this Turnip build only.

At frame 8362's five-second window: **15.0 fps**, GPU busy p50/p90 **32.9/37.7 ms**, replay **65.7 ms/frame**, texture prepare **44.8 ms/frame**, 1,770 draws. The encoder reports 15,723 dynamic-state calls (9.28 ms), 3,330 barriers (2.45 ms), 1,585 copies/clears (2.32 ms) and 859 descriptor pushes (2.02 ms). These are overlapping worker windows, not additive fractions of a single frame; even the diagnostic remainder is negative. Later frame 8533 reports GPU 21.7 ms but replay 100.1 ms / replay CPU 85.5 ms. Stable 30 fps is a target, not a measured result of the candidate below.

### Transfers and buffer ranges

The misleading `texture uploads 0 first + 0 re-uploads, ... MB` line still counts transferred texture bytes: `g_up_bytes` is incremented by image uploads and region writes in `vka_tex.c`, not buffer/pool placement. The GPU-write invalidation path increments `g_gw_late` instead of the displayed `g_reup`. The log reaches **524,288 late texture reuploads** and records storage-buffer writes spanning **0x8000000 (128 MiB)**. `stage_writes` registers the Vulkan descriptor's entire range; the default unbounded binding expands it to the placed run, causing textures across that range to be conservatively uploaded again. Pools are normally already placed (0 pool-placement time in the slow gameplay samples); occasional give-back spikes are separate. The log does not provide a complete independent count of all buffer-copy bytes.

This matches the mechanism already investigated for Sonic/ARK. It does **not** prove GOD EATER 3 never accesses beyond declared ranges. Therefore this candidate keeps `DM_VK_SB_UNBOUNDED` unchanged by default. **Use declared buffer ranges** is an opt-in game setting for the existing `DM_VK_SB_UNBOUNDED=0` comparison, with no Termux or Prepare. Disable it if lighting, effects or geometry change. No new hashing or SPIR-V write-footprint experiment is introduced.

### Reuse of unchanged depth/stencil state

`pass_begin` forgets seven classes of depth/stencil state at every render pass, a workaround for Qualcomm's driver; it applies on Turnip too. This largely explains the call volume (2,208 pass begin/end encoder calls in the same window). Vulkan dynamic state otherwise survives pass boundaries, and the backend already keeps and invalidates it correctly when command buffers or static-state helper pipelines change. The established Turnip path is documented in [Depth and stencil state lost at a new render pass](../../../peanuts-docs/reference/rendering.md#depth-and-stencil-state-lost-at-a-new-render-pass-on-qualcomms-driver-android).

**Reuse depth and stencil state** emits the existing `DM_VK_DS_PASS=0`. It is recommended automatically only for this game's **driver ID 18, version 0x06802063, Qualcomm vendor 0x5143, Adreno 650 family**. Other drivers, GPUs, missing facts and other games retain their existing behavior. The setting can be disabled for comparison. It reuses identical state; it does not remove tests, barriers, draws or synchronization, reduce resolution, or change shader compilation. The launcher option format now supports `value=0`; legacy options retain their exact encoding and enabled value 1.

The remaining descriptor cost is about 6.45 microseconds per draw, while driver-segment memoization already hits 100% of repeated inputs. Queue-submit lock/driver costs are 1.3/0.6 ms per frame, encoder drain 0.7 ms, replay CPU 54.8 ms plus 5.8 ms scheduler delay. This does not justify disabling the encoder, fences, asynchronous pipelines, or conservative resource dependencies. Barriers/copies caused by uploads should be remeasured after the buffer-range comparison. No arbitrary synchronization is removed and no descriptor or texture is reused without its existing lifetime/content checks.

Thirteen option/recommendation tests passed (including legacy behavior, zero-valued options, exact driver/GPU matching and buffer-range opt-in); 620 Java sources compiled. Runtime profile bytes, full-scan configuration and shader inputs compared identical to ec1e0380.

This is a **performance candidate**, not a confirmed speedup on the phone. Install the one Experimental APK and **Play the existing pack**: shader inputs, full-scan policy/configuration, runtime profile binary data and translation ABI are unchanged; no Prepare is required. Reproduce the same heavy area and share the integrated log. Initial comparison uses the automatic state reuse with declared buffer ranges left off; the optional buffer-range test should be separate so its effect and graphics can be assessed.

## Validation and remaining work

The available update 2.5.1 main plus all previously supplied full KPKy samples produced **1,771 distinct shaders** (191 vertex, 1,576 pixel, 4 compute). The unchanged translator generated **1,796 SPIR-V modules**, all validated for Vulkan 1.3; the serialized library was read back and every module validated again. Full-scan profile publication/evidence also passed. These are the available-source fixture results, not a claim of full RomFS shader coverage. No compiled shader library or proprietary resource is committed or distributed. See prepare_audit.json for the precise validation scope.

Synthetic tests cover late shaders beyond the old 8 MiB limit, markers split across blocks, zlib truncation/trailing bytes, optional section bounds and preservation of separable/multi-stage programs. Queue tests verify that diagnostic-only and normal Build remain distinct through a restart. The established full-scan Prepare path and launcher compilation pass.

For a first installation only, select base plus update 2.5.1 and use **Build**. The owner has now completed Prepare and reached gameplay on the driver documented above. For this performance candidate, update the Experimental APK and **Play the existing pack**; no new Prepare is needed. Broader gameplay, sustained frame times, videos, saves and other drivers remain unvalidated. Keep PR #31 Draft; no merge or build monitoring. Android 12, permanent signature, original controls, asynchronous pipelines and independent Experimental package remain unchanged.
