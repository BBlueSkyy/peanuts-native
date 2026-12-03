# Assassin's Creed: The Rebel Collection (`010044700DEB0000`)

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.

Experimental Black Flag base v0 (1.0.0), NintendoSDK 8.2.0, Anvil/Scimitar, NVN. The archive scanner, full local preparation path and index-zero relaunch are implemented. The owner completed Prepare with 33,147 shaders on Moto G100. The owner confirms that `13491deb` fixes black materials and ambient lighting, at approximately 30 FPS. The new Turnip v25.3.0-R8 / Vulkan 1.3.325 log reaches frame 7,641 without a crash, with 440 graphics pipelines and zero creation failures. Projected shadows are reported missing; their cause is still open. This is not release-supported. <!-- PEANUTS: current device startup status -->

## Program and build identity

The first supplied ExeFS belongs to program index 0, `010044700DEB0000`, whose RomFS index lists 120 files and 28 Forge archives, including `DataNX.forge` and `videos/ac4bf_logo.bik`. Its main build starts `85f5d5ab6187f60289071e09d41163e2`; the SDK starts `3ae34e689d7a35f13cbf42bfd672af8b`. These are the exact 16-byte identifiers used by the profile, not truncated strings from the survey report.

The second supplied ExeFS belongs to index 1, `010044700DEB0001`, with main `3def0e36aa8c659218c86f040cba74e0`. Its RomFS index has 11 files, including `videos/acr_logo.bik`, and no Forge archives. It is not another Black Flag build. The importer now selects the index-zero Program, Control and Data records by CNMT content ID offset, independently of record order. It refuses truncated tables and duplicate primary records. Rogue and general multiprogram packaging remain outside this change.

Both NPDMs specify ARM64 and zero system resource. The virtual address reservation and application pool follow the existing non-VAM profile rule. These are not measurements of runtime RAM. Main and SDK rewriting for Android completed locally; main had zero profile cuts. The ExecuteProgram-following UDF was not removed.

## Verified partial shader survey

Only `main`, `DataNX_Intro.forge` and `DataNX_TitleScreen.forge` were supplied. `DataNX.forge` and the other archives were not available. The committed tables document these inputs only.

| Input | Entries | Blocks | Chunks | Compressed chunks verified | Unique shader keys |
|---|---:|---:|---:|---:|---:|
| TitleScreen | 2 | 2 | 37 | 35 | 0 |
| Intro | 5,643 | 11,284 | 27,475 | 18,841 | 5,843 |
| Main executable | — | — | — | — | 326 |

Intro decodes to 555,697,907 bytes. Its shaders are 3,972 vertex and 1,871 pixel keys. Main adds 76 vertex and 250 pixel keys: the real scanner produced 6,169 unique keys in total, 4,048 vertex and 2,121 pixel. Every compressed chunk in both supplied archives matched the independent lzokay decoder byte for byte. The earlier liblzo2 comparison remains historical evidence; this session's independent decoder was lzokay.

The largest observed decoded block is 93,359,156 bytes. The reader streams large blocks into a named temporary file and scans its mapping, closing both after each block; small blocks remain in memory. It does not raise the existing 128 MiB per-allocation decoding bound. Dependency byte extents, linked index tables, entry overlap, block boundaries, both chunk widths and decoded lengths are checked before use. Real samples use version-1 block headers; version 2 is verified synthetically, including sizes above 65,535 bytes. A sparse archive above 1 GiB and a block larger than the bytes-iterator budget passed the incremental-reader tests. <!-- PEANUTS -->

A serial cold scan of the supplied executable and both archives took 26.37 seconds and peaked at 437,132 KiB RSS (about 427 MiB), including extraction and table generation. This measures the local partial scanner, not complete Android Prepare, shader translation, or gameplay memory.

## Full Android Prepare

`shader_scan full` makes this experimental profile scan every file in the user's selected dump. It disables targeted scanning from the partial survey. Any unreadable file stops this mode. Completed file results remain resumable under the existing source/input digest, so reader changes invalidate old results.

The shaders step builds a private local profile from all four generated tables, with no selected set, optional exclusions or shipped delta manifest. It requires every scanned key to translate successfully. Library result caching and full reuse checks use that generated profile, including its new fragment-input cover. The pack step validates the library against the local profile. The generated tables and libraries stay on the user's device; no game binaries or shader payloads are published.

The single-stage coverage produces 3,972 vertex/fragment pairs. Its selected fragment reads generic locations 0 through 8, including location 3. Genuine multi-stage variations retain their own pairs. Deduplication also preserves independent-stage use when the same vertex appears in a genuine pair elsewhere. This covers the interface-padding prerequisite reported in [nxnative #1378](https://github.com/seedds/nxnative/issues/1378); successful SPIR-V and Adreno pipeline creation still require validation.

## Program relaunch and display

`nn::oe::ExecuteProgram(0, parameter, size)` transfers the binary parameter to a broker in the launcher's process, then requests the existing graceful shutdown. The broker acknowledges before shutdown and waits for the old process's Binder lifetime to end before launching a new game process. It clears the dead activity record, retaining the launch intent's paths and user identity, and passes the previous index as zero. Existing committed saves use their normal paths and are neither deleted nor overwritten by the handoff. The call never returns into guest code. Unsupported program indices fail explicitly instead of continuing through the caller's trap.

`TryPopLaunchParameter` supplies the binary payload once, with bounded copying; `GetPreviousProgramIndex` returns zero after a relaunch and -1 on a fresh HOME start. `nn::vi::OpenDisplay("Default")` returns the same object as `OpenDefaultDisplay`, clearing the output and failing for invalid names. Android process handoff and save continuity remain untested on a device.

## Validation and open limits

- 57 focused reader/scanner/resume tests passed; 180 cache, reuse and packaging tests passed with one skipped; two additional full-local-profile integration tests passed with a synthetic translator.
- The importer's nine native tests passed under ASan/UBSan (LeakSanitizer disabled because the executor uses ptrace). The standalone binary launch-parameter ABI passed ASan/UBSan.
- Main and SDK Android rewrites completed. Host OE and VI sources compiled to LLVM IR using the test platform declarations; this is not a linked Android host build.
- The broad tool suite ran 1,792 tests: 17 failures, 71 errors and 242 skips. An isolated unmodified checkout ran 1,783 tests with exactly the same failure/error signatures and counts. The revised checkout adds nine passing tool tests. The pinned lint run also had identical diagnostics to that checkout. These comparisons do not make the overall suite green.
- The initial survey lacked .NET and SPIRV-Tools. The subsequent performance review below translated every supplied Intro shader and validated its modules. The complete dump remains unavailable. <!-- PEANUTS -->
- No complete dump scan, real version-2 archive, full Android Prepare memory measurement, system-driver run, Turnip run or opening combat test was possible. The APK remains an experiment for the Moto G100; later missions, Rogue and the full campaign remain unverified.

## Found on this game

<!-- PEANUTS: shadow investigation. -->
- Missing projected shadows with no shader errors (known accepted limitation; no investigation in this consolidation).

<!-- PEANUTS: rendering review. -->
- [Compact cube ranges rejected as single-face views](../../../docs/reference/nvn-objects.md#compact-cube-ranges-rejected-as-single-face-views).
- [Checking render-target preservation across passes](../../../docs/reference/rendering.md#checking-render-target-preservation-across-passes).
- [Complete local shader metadata versus partial prewarm tables](../../../docs/reference/shaders.md#complete-local-shader-metadata-versus-partial-prewarm-tables).

<!-- PEANUTS: startup review. -->
- [Full-scan integrity checks stall the launcher](../../../docs/reference/shaders.md#full-scan-integrity-checks-stall-the-launcher).
- [Startup heap request disagrees with reported used memory](../../../docs/reference/memory.md#startup-heap-request-disagrees-with-reported-used-memory).
- [Vulkan 1.1 loader with a Vulkan 1.3 device](../../../docs/reference/rendering.md#vulkan-11-loader-with-a-vulkan-13-device).

<!-- PEANUTS: full-scan publication/launch consistency. -->
- [Complete-scan shaders rejected by Play](../../../docs/reference/shaders.md#complete-scan-shaders-rejected-by-play).

<!-- PEANUTS: generic preparation improvements. -->
- [Forge scanning stalls before translation](../../../docs/reference/shaders.md#forge-scanning-stalls-before-translation).
- [Bounded Forge extraction and complete local shader profiles](../../../docs/reference/shaders.md#bounded-forge-extraction-and-complete-local-shader-profiles).
- [Non-returning index-zero program relaunch](../../../docs/reference/services.md#non-returning-index-zero-program-relaunch).

References: [nxnative #1248](https://github.com/seedds/nxnative/issues/1248), [#1378](https://github.com/seedds/nxnative/issues/1378), [v27 reader commit](https://github.com/seedds/nxnative/commit/5e907fb80).

<!-- PEANUTS: measured scanner and translation review. -->
## Prepare performance review

The supplied Android 12 build log is from the preceding branch head. Its split started at 22:25:58 and was still at 104/120 at 22:50:22: 24 min 24 s in this attachment, with four pipe workers requested and no low-memory exit recorded for that run. It contains repeated counts rather than per-archive timings, so the precise archives occupying 72/120 and 104/120 cannot be identified retrospectively. The new [generic scanner implementation](../../../docs/reference/shaders.md#forge-scanning-stalls-before-translation) records work-unit timings and PIDs.

### Measured supplied Intro scan

These are Linux x86-64 / CPython 3.12 measurements against original head `dbf076b5`, without a profiler. They include planning, shader extraction, deduplication, interface cover, package/table generation, and file hashing. Both native runs reproduce every generated package and all four tables byte for byte.

| Mode | Wall time | Parent peak RSS | Largest worker peak RSS | Unique keys | Pairs |
|---|---:|---:|---:|---:|---:|
| Original Python, serial | 12.160 s | 339.4 MiB | — | 5,843 | 3,972 |
| Native LZO, serial work units | 1.823 s | 171.7 MiB | — | 5,843 | 3,972 |
| Native LZO, four pipe workers | 0.741 s | 108.5 MiB | 169.8 MiB | 5,843 | 3,972 |

The wall-time improvements in this sample are 6.7x and 16.4x. RSS values are per process, not aggregate memory. Four distinct worker PIDs processed the 31 Intro work units. A block-only decode/hash pass took 10.482 s in Python and 0.496 s natively (21.1x); the CPU times were 10.476 s and 0.495 s. An earlier profiled run attributed over 95% of scan time to Python decoding; its instrumented timings are not used for these speedup claims.

Intro's complete decoded-stream SHA-256 is `26101da9f47cee0f23e59f42f1ad3a8cc67e69c2ce5a5716dfe4d852e05dfe0f`. All 18,878 compressed chunks across Intro, TitleScreen and both supplied DLC archives matched both the Python reference and independent lzokay decoder. Raw and zstd NUP scans of all four samples also reproduced the same shader packages and tables as loose files. The four-worker NUP runs took 0.936 s (raw) and 1.751 s (zstd), including source preparation. The outer zstd source was decoded once and shared across work units, rather than once per worker.

Synthetic checks cover a sparse archive above 1 GiB, a genuinely decoded 1 GiB + 32 KiB version-2 block, wide chunk sizes, cross-chunk shaders, valid zero-size entries, corrupt indexes/dependencies/chunks, pipe-worker equality and source cleanup on failure. Native tests include deterministic malformed-stream comparisons and 500,000 bounded ASan/UBSan trials. No test relaxes the unreadable-file failure of full scan mode.

### Translation and validation

With the locked desktop translator running on .NET SDK 10.0.114, all 5,843 Intro shaders translated successfully: 6,714 SPIR-V modules (5,843 base plus 871 unsigned-output variants), all accepted by SPIRV-Tools 2025.1 for Vulkan 1.3. The library is approximately 18.6 MB, from 72.7 MB uncompressed SPIR-V. Independent cold baseline/current translations produced the identical 18,550,010-byte library, SHA-256 `cd737ea30245f0cad399f3fb5d2835cfff5296472643c9703137742c02772a20`. Translation is unchanged by this patch. The desktop run used four translator calls; Android still uses the existing bounded translator gate and interpreter workers. A large split speedup does not predict a translation speedup.

These results do not measure the full 120-file dump, the largest missing Forge, aggregate phone memory, Android NativeAOT translation, Adreno pipeline creation, or gameplay. No phone or GPU-driver run was performed in this review. Single huge blocks remain indivisible to preserve cross-chunk shader integrity. Compressed NUP sources still require one temporary decoded copy, and large decoded Forge blocks still require temporary mapped storage. Timings on the Moto G100 must be measured with the new APK.

### Review validation limits

The broad tool suite ran 1,807 tests (18 failures, 72 errors, 244 skips); a detached original checkout ran 1,795 with identical failure/error test names and counts. Pinned lint diagnostics likewise match the original checkout after normalization of line numbers. These are unchanged baselines, not green suites. The Peanuts suite ran 826 tests with two LeakSanitizer errors under the executor's ptrace restrictions; both affected tests passed when rerun with leak detection disabled. Focused Forge, resume, output-marker, shader-upgrade, scanner-version and documentation checks passed; native decoder sanitizers used ASan/UBSan with leak detection disabled. Mac host/Metal tests could not run in this Linux environment. No complete APK was built locally; the reviewed Android 12 workflow builds it from source after publication.

## Full-scan Play validation

<!-- PEANUTS: preserve completed on-device results without weakening integrity. -->
The user reports that Prepare completed 33,147/33,147 shaders on the Moto G100 after `7aa37762`, then Play rejected library inputs `7e49a4f07b8a` against APK inputs `58e0f599411e`. The latter is reproducible from the committed partial survey. The full local library correctly uses its own scanned tables, so those signatures are not expected to match. The supplied report does not include the completed library or full local tables; its exact bytes have not been inspected here.

The [generic correction](../../../docs/reference/shaders.md#complete-scan-shaders-rejected-by-play) gives complete local inputs one consistent validation/publication/launch path. No library header or input signature is rewritten. The completed job's retained `scan-profile` can supply the original tables for a validation-only recovery, provided the job's scanner stamp, source modification times, pack identity and current translation policy remain compatible. After updating the APK, Prepare offers to check the completed shaders. Successful recovery validates all existing SPIR-V, publishes evidence and preserves the library bytes and actual shader count. A new scan request or changed source files use ordinary Prepare instead.

Synthetic regression coverage includes 33,147 existing shader entries; real SPIRV-Tools accepts the valid fixture and rejects invalid instructions. Tests cover actual pack publication, repacking after removal of the old work profile, JVM Play authorization, fixed-profile behavior, missing/mixed/corrupt evidence, wrong policy/header/stamp, partial libraries, old-library bypass attempts, and the service's success/failure/interruption and changed-source recovery paths. These are synthetic tool/JVM tests, not a new run on the phone or either GPU driver. The Forge/LZO scheduling, decoder and scanner signature of `7aa37762` remain unchanged.

The focused full-library suite passed 32 cases, including actual JVM launch checks and the 33,147-entry fixture; the extracted production service/job methods passed success, failure, interruption, changed-source, fresh-scan and missing-provenance cases. The pack-script suite passed 86 cases, shader-upgrade checks passed 20, and documentation checks passed 11. The broad tool suite retained the original checkout's 17 failures and 71 errors (Mac/dependency fixtures), with the same failing test names; this is not a green broad suite. Pinned lint added no diagnostics relative to `7aa37762`. The scanner source stamp was independently recomputed and is identical before/after, preserving valid scan progress.


<!-- PEANUTS begin: startup review after 02740c00. -->
## Startup review

The supplied log identifies Moto G100, Android SDK 31, main build `85f5d5ab6187f60289071e09d41163e2`, SDK 8.2.0 and commit `02740c00`. The owner reports that all 33,147 shaders are compiled and Play passes the input check. The host then rejects its loader instance 1.1 despite readiness reporting Turnip device Vulkan 1.3.354, and GetInfo's 64 MiB used report makes the SDK request `0xc9400000` of heap against 106 MiB of actual modules. The three generic fixes above preserve the library format, shader chain, full-scan policy and scanner signature; no Prepare or translation is requested for an unchanged verified library.

The Vulkan integration restores `4907fe31` from PR #1 and its readiness tests, plus the driver-mapping and legal memory-probe diagnostics from `dc998b7c`/`87e7941e`. The Android 12 Java stream guards, API 33 guards, internal receiver signature permissions and Binder compatibility source were already present. Later PR #1 changes for devices below Vulkan 1.3 (classic-render fallback, static state, conservative barriers and scaled depth/stencil transfer) are separate from this 1.3 Turnip path and were not imported; the device requirement stays 1.3. No other branch's profiles, gameplay modifications or shader chain files were copied.

On the executor's JDK 21, the same synthetic 33,147-entry, 7,292,468-byte library was checked before/after. First blocking validation took 197.965 / 118.391 ms. Twenty repeated checks took 1,066.087 / 9.136 ms (about 117 times faster); process peak RSS for first plus repeated checks was 389,104 / 82,364 KiB. These include JVM allocations and JIT effects; they do not predict Moto G100 timings. All 33,147 keys and library bytes were preserved, SHA-256 `b8484dd9fb1dfdfb64bbd2c0e316ef35cc65b1d5e178419e4d281e8dc96ddaf2`. A separate blocked-worker test proves UI calls return pending without doing the SHA/key scan and share the service's one check. Files are not trusted from metadata until that full check has succeeded in this process.

Validation includes full-scan Prepare/publication/Play regressions, real SPIRV-Tools checks, asynchronous cache corruption/replacement cases, recovered readiness decisions, native loader dispatch tests and the real memory dispatcher under UBSan. The logged module sizes now permit a 3,178 MiB heap within the unchanged 3,285 MiB pool. No Moto G100 run or complete local APK build was possible; driver WSI, actual launcher latency, relaunch and gameplay remain for device validation. The APK workflow is reviewed before the single branch-triggered build; its SDK-dependent lint/staged-binary checks run only where their prerequisites are available.
<!-- PEANUTS end -->

<!-- PEANUTS begin: gameplay rendering review; distinguish evidence from inference. -->
## Rendering review

The supplied Moto G100 / Android 12 log from `6eafe9b0` confirms Vulkan 1.3.354, a 3.10 GiB heap, 33,147 library entries / 37,414 modules, 397 graphics pipelines with zero failures, and over 1,500 frames without a crash before user shutdown. The screenshot shows black character, vegetation and foreground geometry, with visible sky, fog and HUD. The owner reproduced the picture with another Turnip driver and with `DM_VK_PSO_ASYNC=0`; neither changed the persistent fault. These observations supersede the historical startup blockers above, without validating later missions or either program's relaunch.

**Confirmed faults:** eight diagnostics reject texture ID 364 for fragment shader `17d0b7a2e4e77697`, binding 261, shape `0x3`. Image serial 456 is 64x64, six physical layers, seven mip levels, format `0x9a` (BGRA8 UNORM). Its registration overrides a 2D-array texture to cube target 8 with `layers 0+1`. Android treated the compact cube count as one physical face, then rejected it at `na < 6`; that descriptor read as unbound. The [generic fix](../../../docs/reference/nvn-objects.md#compact-cube-ranges-rejected-as-single-face-views) follows Metal's bounded conversion and also accepts one-cube cube arrays. It creates a view over existing faces, with no image replacement, synthesized content, driver switch or game-key exception. Invalid ranges still fail. A bounded diagnostic records the original range, normalized faces, mip range and image ownership.

**Shader and lighting limits:** the partial map identifies this key as pixel `ps_main.bin` index 97, `main#BNSH@0x39490ec#var0`; the shipped facts table has no body rows. A filtered, mipmapped cube is compatible with an environment/reflection input, so losing it can remove a lighting contribution. Its instructions, sampled branch, dependency on shadows and final material contribution cannot be established from this log and screenshot. The actual shader/library payload and a pass capture were unavailable. Do not call the entire black-material problem resolved until the corrected APK is tested; no separate shadow, swizzle, format or render-target corruption is demonstrated by the attachment.

**Other paths audited:** `id_view` uses each library binding's dimension and checks formats against the backing image; view cache keys include type, format, aspect, swizzle and subresources. GPU-owned content is kept rather than uploaded again from stale guest bytes. `vka_draw` uses LOAD/STORE for attachments and publishes color/depth/shader writes at pass end. The [offscreen regression](../../../docs/reference/rendering.md#checking-render-target-preservation-across-passes) exercises these production paths rather than adding speculative flushes. Runtime stage selection and descriptor/output facts come from the [complete local library](../../../docs/reference/shaders.md#complete-local-shader-metadata-versus-partial-prewarm-tables); partial profile pairs affect prewarming, not which shader runs.

**Validation:** the exact reported registration fails against `6eafe9b0` and passes with the fix. Native UBSan tests cover cube and cube-array shapes, ordinary face views, bounded ranges, mip windows, swizzles, depth/stencil aspects, storage views, non-square/MSAA/3D incompatibility and ordinary arrays. Linux Vulkan 1.3 llvmpipe (LLVM 19.1.7) preserves distinct colors across 12 faces x 7 mip levels through 168 passes, checks transfer readback, then samples all face directions through cube, one-cube-array and two-cube-array descriptors at binding 261. Synthetic SPIR-V is assembled and validated with SPIRV-Tools; no game payload is included. A native 33,147-entry synthetic library exercises library-only keys, descriptor walking, output facts and binding-sensitive cache stamps. These checks do not measure phone FPS, establish driver coverage, validate every real lighting pass or replace Android WSI/gameplay testing. Existing UBSan content-ownership and format-list tests also pass, as does the barrier scheduler over 13,451,200 command sequences. The 36 Prepare/publication/Play regressions, readiness, loader dispatch, module-budget, three source-level API 31 checks and 11 documentation checks pass; no full APK build or real-device run was performed locally.

No translator, shader ABI, chain header, profile input, scanner source or full-scan policy changed. The existing validated 33,147-shader library is reusable without another full Prepare. Launcher integrity checks, memory accounting, Android 12 loader/device compatibility and Forge/LZO optimizations remain in place.
<!-- PEANUTS end -->

<!-- PEANUTS begin: shadow investigation, diagnostic changes are not a visual fix. -->
## Shadow investigation

The owner confirms correct textures and ambient lighting after `13491deb`, with projected shadows the remaining visible problem. The supplied follow-up log identifies Moto G100, Android 12 / SDK 31, main build prefix `85F5D5AB6187F602`, SDK 8.2.0, Turnip v25.3.0-R8 / Vulkan 1.3.325, all 33,147 entries and 37,414 modules, no binding-261 rejection, 440 graphics pipelines with zero failures, and frame 7,641 before user shutdown. A long interval in this log is an explicit background pause; it is not evidence of a gameplay GPU stall.

**What the attachment establishes:** a single `target 3072x768 VkFormat 129: 9515008 bytes` line means that one D24S8 image was allocated. The extra bytes are consistent with tiled allocation/compression metadata, not a content measurement. Dimensions and format alone do not identify a shadow atlas. The log contains no ordered attachment trace, sampler comparison state or depth readback, so neither atlas purpose nor whether the missing contribution fails at generation or sampling can yet be determined. There is no confirmed Black Flag shadow fix in this update.

**Audit:** sampler comparison mode and the eight NVN compare functions map to Vulkan enable/op and Metal compare functions in the same order; cache identity includes those fields. The [Ryujinx Vulkan sampler backend](https://git.axenov.dev/Museum/ryujinx/src/commit/8e119a1e9694416289c4c4c7ed38c408c096f9a2/Ryujinx.Graphics.Vulkan/SamplerHolder.cs) likewise selects CompareRToTexture and converts the comparison operator. Linear depth comparison keeps its guest filter, independently of ordinary color FILTER_LINEAR support. NVN near=-w versus near=0 selects the existing clip-depth specialization; viewport and dynamic depth test/write/compare/bias paths have not been changed speculatively. The vendored Ryujinx Maxwell decoder carries its comparison reference as a separate operand and emits `OpImageSampleDrefImplicitLod`, `OpImageSampleDrefExplicitLod` or `OpImageDrefGather`; the wrapper preserves this depth dimension in library bindings. The real game modules were not attached, so this does not prove which instructions or PCF path its sun shader executes.

The Mario Tennis Fever fixes are already present: strict single-layer mip-child sharing in `vka_tex.c`, plus scaled depth-copy rendering in `vka_exec.c` for formats without BLIT_DST. Sharing still requires the parent to be made first and a matching block-linear layout, format, single sample/layer and mip extent. A child made first, an array/layer alias or a differently shaped overlapping depth image is outside that proof. No such missing alias is established by the attachment, and no broad reinterpretation/copy rule has been added without evidence. Depth attachment LOAD/STORE and pass-end early/late-fragment-test dependencies are present.

**Measured synthetic checks:** the new offscreen fixture rasterizes distinct 0.25/0.75 depths into D24S8 and D32, across two mip levels; LOAD/STORE passes and transfer readback preserve the results. Production samplers and view/pass functions then pass all eight compare operations, nearest and linear PCF, white-border comparison, depth-only versus stencil-only views, and mip-child view offsets: 256 comparison results. Comparison-disabled samplers remain distinct cache objects. This path passed before changing diagnostic behavior: it does not reproduce or fix the game's missing shadows. The native diagnostic test also executes production copy/completion code under UBSan, checking depth-only transfer sizes, combined-format aspect selection, aligned offsets, duplicate aliases, deferred statistics, invalid inputs and one-shot scheduling. Diagnostic images and their copy buffer remain held across a timeout and are released only after the original completion fence succeeds; the regression exercises timeout/retry. The existing native mip-layout test also passes against production `nvn_tex.c`.

**Next evidence:** the generic diagnostic update (known accepted limitation; no investigation in this consolidation) adds sampler compare/function fields and depth-only screenshot readback with min/max, zero/one and nonfinite counts. It changes no normal render state, shader input or translation chain. With the diagnostic APK, set these in the game's Extra environment before starting:

```text
DM_VK_TEX_PEEK=all
DM_VK_TEX_PEEK_FROM=1200
DM_VK_TEX_PEEK_LINES=1200
DM_VK_RT_LOG=3072x768
DM_VK_RT_LOG_LINES=800
DM_VK_IMG_DUMP=3072x768,129
DM_VK_IMG_DUMP_FRAME=1800
```

Enter gameplay before frame 1,800 and remain until the scheduled capture is logged. `DM_VK_IMG_DUMP_FRAME` requests one capture on the first valid presented game image at or after that frame; it does not require an adb/control-file client. Share the run log first: it contains numeric depth statistics and serials to correlate with draws/bindings. Mixed depth values prove populated texels, not that a particular caster or cascade is correct. Spatial analysis still needs the private image dump or a frame capture, and comparison samplers alone do not prove the target's lighting purpose. Remove these diagnostic settings for normal play; trace/readback costs apply only while requested. No phone run, Adreno validation or FPS measurement of this diagnostic APK was possible here. Existing validated shaders remain reusable without a full Prepare. The cube/full-library/feedback regressions, 36 Prepare/publication/Play cases, readiness, loader dispatch, memory budget, three source-level API 31 checks, 11 documentation checks and changed Python Ruff checks also pass. No full APK was built locally.
<!-- PEANUTS end -->

## Integration with Peanuts 0.1.10

Merged official main `7fa6ddbf4ac60422320c04c3a48672d3fb11f92c` into the existing Black Flag history. The Forge scanner, native LZO decoder, bounded parallel jobs, verified resume results, program-index-zero relaunch, module memory accounting, Android 12 guards, legacy loader/device separation, complete-library integrity checks and asynchronous Play validation remain. The build IDs and all four shader survey tables are unchanged from `9d531031`.

The fork's bounded cube/cube-array normalization stays enabled without an environment override. Upstream's optional single-cube fallback remains for profiles that explicitly request it; ordinary face views are not widened by default. Upstream sampler-pool growth to eight pools, compressed-alias scheduling, feedback-loop state, mod shader libraries and other rendering changes are retained. Test fixtures now model the additional pass fields. The full-scan policy moves to profile column 47 after upstream option groups, local play and thread tuning, preserving those columns and guest Vulkan validation. Forge source-cache ownership encloses the official Oodle retry/publication flow; mmap readers use substring searches rather than byte-membership tests.

The official Vulkan chain is `67daf7a35f16` (previously `c1eff1d2d8c1`), with ABI `288a138fa7d1` and front chain `f36b2a1bcf19`. All chain tools, headers and compatibility evidence are identical to official main. **Run Prepare shaders for this update.** The old library and reuse records are retained, and the normal reuse/check path decides which translation work can be kept. A full-scan library of an older chain cannot bypass current-version evidence. No version, hash or integrity check is altered to authorize it. Scanner source changes invalidate old resume results normally; no promise of a scan-free update is made.

Validation on Linux: 26 Forge/native-decoder tests, 36 full-scan Prepare/publication/Play tests, 192 split tests, 14 Oodle split tests, 82 pack-tool tests, pack ZIP import/export, 134 launcher shader tests, readiness and API-31 source checks. Native ASan/UBSan runs cover 500,000 malformed LZO streams, program launch and importer CNMT selection; the real memory dispatcher passes 4/16 KiB and large-module budgets under UBSan. Offscreen llvmpipe Vulkan preserves 12 faces by seven mips over 168 passes and passes 256 depth-comparison cases. The complete 33,147-entry synthetic library, feedback mip and remaining Vulkan ownership/range tests pass. All 529 launcher Java sources compile against Android platform 36; the changed host/Vulkan/launcher C sources pass NDK r28c syntax compilation targeting API 31. These are source and synthetic regressions, not a local complete APK or a phone run.

One broader upstream mesh-fixture regeneration test fails with installed SPIRV-Tools 2025.1: `CullPrimitiveEXT` in `mesh_tri.spvasm` is not a boolean array. Its generator, fixtures and generated header are unchanged from official main; no mesh shader workaround was introduced in this integration. The branch APK workflow uses the relevant Black Flag regressions instead of this unrelated regeneration test.

Projected shadows remain unresolved on-device. Upstream alias visibility, feedback and shader-input improvements may affect rendering, but no capture establishes a Black Flag shadow correction. Moto G100 system/Turnip gameplay, actual Prepare completion, memory/FPS and Android WSI validation remain outstanding for the new APK.
