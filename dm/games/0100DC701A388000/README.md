# THE KING OF FIGHTERS XIII GLOBAL MATCH (Nintendo Switch)

## Status: 84 shaders validated; owner reports functional gameplay on Moto G100

A candidate `game.tsv` is now registered for the **exact Yanu-merged v0
container** with NACP display version 1.0.3. Its original NSO modules,
Build IDs, SDK, NPDM and RomFS *inventory* have been inspected and validated.
The original unmerged base v0 and the standalone update package have
**not** been inspected. The original full RomFS has not been supplied, but all
71 standalone shader binaries have been supplied in a second ZIP. The original
splitter and Vulkan translator now pass for **84/84 shaders, 86 SPIR-V modules**.
Android module rewrite, local pack assembly and the native shader-library reader
also pass. The owner reports full functionality on Moto G100, but no new
run log or reproducible timing trace has been attached to this PR. Full shader scan stays
enabled so the installed complete RomFS determines the device shader library.

| Item | Evidence |
|---|---|
| Name | THE KING OF FIGHTERS XIII GLOBAL MATCH |
| Title ID | `0100DC701A388000` (public Switch release catalogues; must be verified against the user's dump) |
| Switch release | 2023-11-16, SNK |
| Version from provided NACP | **1.0.3** (Yanu-merged NSP container reports CNMT v0) |
| Graphics API | **NVN**, `main` imports `nvnBootstrapLoader` and GLSLC functions |
| Shader sources | 19 valid BNSH records in `main` (17 unique keys); 71 confirmed BNSH shaders from RomFS |
| Runtime status | Desktop checks passed; owner reports KOF XIII fully functional on Moto G100 (log not attached) |

Official patch source: https://www.snk-corp.co.jp/us/games/kof13gm/

Do **not** turn a community cheat's 8-byte BID prefix into a 16-byte
`game.tsv` Build ID. Do **not** infer that a game primarily rendered in 2D
uses OpenGL, Vulkan, NVN or any particular shader container.

## Metadata-only survey on existing extracted files

Use original ExeFS from the game base (and standalone update, when available).
This report extracts no proprietary game code or asset bytes; it records
validated NSO Build IDs, basic module/NPDM facts, graphics-related imports
and optional RomFS file names, sizes and extensions.

From the repository root, on Termux or another Python environment:

```sh
python3 -m pip install lz4
python3 peanuts/tests/kof13/survey.py \
  --base-exefs "/path/to/base/exefs" \
  --update-exefs "/path/to/update/exefs" \
  --output "/sdcard/Download/KOF13_survey.json"
```

If only the base is extracted, omit `--update-exefs`. For an already
extracted RomFS, optionally add `--romfs "/path/to/romfs"`. This option
walks names and file sizes without reading asset contents; it is optional
so no full RomFS extraction is needed solely for this initial survey.

The ExeFS directories must contain the **original** `main`, `sdk` and
any `subsdk*` modules (plus `main.npdm` when available), not rewritten
Android modules. The tool validates each NSO's stored segment hashes using
the repository's own `dm/tools/nso.py`. In a Termux environment using
ZBIC-compressed NSOs, follow that loader's stated decoder requirement;
never treat an unavailable decoder as a validated module.

Share the generated `KOF13_survey.json`, not full NSP/XCI images. The
report deliberately excludes code, shader contents and saves. The report
may contain RomFS filenames and relative paths; inspect it before sharing.

## Profile implementation requirements

1. Confirm original base v0 and standalone update package metadata when
   available. **Do not** reuse the Yanu-fused build IDs for either one;
   the only registered candidate row is the merged CNMT v0 package.
2. The renderer is NVN. All 71 .pso/.vso files have been validated as
   single-stage BNSH; the standard BNSH reader handles their layout.
   The original splitter, SPIR-V translator and Vulkan reflection passed
   against all supplied shader files and the original main.
   Do not invent shader pairs or suppress translation errors.
3. The exact merged-build `game.tsv` is registered with
   `shader_scan full`. All supplied shaders translate without patches.
   Owner reports gameplay functional on Moto G100. A complete device log
   is still unavailable; the desktop shader-only RomFS view is not the
   complete game inventory.
4. Test on Moto G100 / Android 12 in this order: Prepare, boot, menus,
   offline Training, local Versus, graphics, input, audio and saves.
   Online rollback is out of scope until separately proven.
5. Preserve permanent APK signature, the fork's original virtual controls,
   graphical/compute asynchronous compilation and existing game profiles.
   No global HLE changes or speculative FPS patches.

A single Experimental Android 12 build is appropriate **only after a
complete candidate profile and meaningful static checks exist**. This
The owner has now verified functionality on the Moto G100 and authorized
merge conditionally on the final regression review.

## Evidence from the user's Yanu extraction (2026-12-16)

Uploaded archive: `KOF_XIII_Global_Match_Yanu_Extracao.zip`, 11 entries,
20.52 MiB uncompressed. It contains `EXTRACAO.json`, full original
ExeFS code modules, NACP/NPDM, two inventories and no RomFS asset contents.

- NACP: title `THE KING OF FIGHTERS XIII GLOBAL MATCH`, publisher
  `SNK CORPORATION`, display version **1.0.3**.
- EXTRACAO.json records the Yanu-merged CNMT as `kind=0, version=0`.
  `base_v0_recovered=false`. This is *not proof* of support for the
  unmerged base or a standalone update.
- Every original NSO (including rtld) has all three decompressed segment
  hashes matching its header:
  - main `002972371bb1c36860c1257deb534fb7`
  - subsdk0 `1e3f59ac437a9dd4725b5107916ada7e`
  - subsdk1 `368f01d5cb42f06cd125dc739d036719`
  - sdk `8618895246b420329b77746b960a66ab`
  - rtld `7501abfe55fa41cffeb46bd619bdcbf4` (host replaces rtld).
- The Nintendo SDK's embedded version is **15.3.2**. NPDM META
  flags at +0x0c are `0x27` (64-bit, 39-bit space) and resource
  reservation at +0x14 is `0`.
- Cross-module dynamic symbol audit: 822 main imports, 90 subsdk0
  imports, 667 subsdk1 imports; all were found among supplied module
  exports except usual linker start/end sentinels (and the SDK's user
  exception stack symbol). This does *not* prove HLE coverage.
- Combined `main/subsdk0/subsdk1/sdk` memory images + BSS occupy
  ~234.02 MiB before host rewrite overhead. `mem_used=256 MiB` is a
  conservative provisional budget, **not** a measured device heap.
- ExeFS `main` imports `nvnBootstrapLoader` and `glslcCompile`.
  `subsdk0` supplies GLSLC. It holds **19 valid BNSH archives**, each
  one variation and stage. Their NVN control/code size, stage and header
  checks passed: 5 vertex + 14 pixel records = **17 unique keys**.
  There is no complete GLSLC binary in the four module images.
- RomFS inventory lists **7,899 files / 2.921 GiB**. Of those,
  `shader/` contains **60 .pso + 11 .vso**, combined **609,368 bytes
  (595 KiB)**. There are also 2,302 DDS textures, 4,114 PNG textures,
  21 MP4 videos, Wwise BNK/WEM audio and Lua resources.
- The first ZIP listed but did not contain the 71 shader binaries.
  The **second uploaded ZIP now contains all 71 files** (60 .pso, 11 .vso),
  exactly matching the inventory's cumulative 609,368 bytes. All are
  BNSH, not an unknown proprietary container. Neither this nor the
  static executable scan proves that every shader requested at runtime
  will be available, or that all 84 distinct programs translate to SPIR-V.

### Shader-payload audit (uploaded on 2026-12-16)

Second uploaded archive: `KOF_XIII_Global_Match_shader_v1.0.3_Yanu.zip`.
The file has exactly **71 shader/** entries with sizes matching the original
RomFS inventory (60 `.pso`, 11 `.vso`, 609,368 bytes uncompressed).
Every entry starts with `BNSH\\0\\0\\0\\0`, and its BNSH size matches
the file's full length. The archive reader's section/variation/descriptor
bounds, NVN control magic, code-size field, graphics header, SPH stage
and runtime key hashing were checked without error.

| Shader origin | BNSH records | Distinct keys |
|---|---:|---:|
| RomFS `shader/` | 71 | 67 |
| Original `main` | 19 | 17 |
| Combined | **90** | **84** |

The unique union contains **15 vertex** and **69 pixel** shaders;
no compute/geometry/tessellation stages were identified in these inputs.
The combined key sets have zero overlap between RomFS and main.
Six redundant records map to existing keys; all duplicates have
identical stage and control+code content. No CRC, region or stage errors.

All standalone files are **single-stage** BNSH archives. Thus,
`shader_pairs.tsv` cannot be inferred by filename or by treating
`.pso` and `.vso` with similar names as proven runtime pairings.
The existing generic `shader_split.py` handles the identified BNSH
format. Avoid a new KOF-only shader decoder.

The original `main` imports `glslcCompile`, but a scan of `main`
found no embedded `#version` GLSL source and the RomFS inventory
contains no `.vert`, `.frag` or `.glsl` files. This lowers the
likelihood of a missing runtime compilation input; it does not
establish the absence of dynamically generated programs.

A metadata-only audit utility is committed alongside this note:

```sh
python3 peanuts/tests/kof13/shader_audit.py \\
  --exefs-zip "/path/to/KOF_XIII_Global_Match_Yanu_Extracao.zip" \\
  --shader-zip "/path/to/KOF_XIII_Global_Match_shader_v1.0.3_Yanu.zip" \\
  --expect-yanu-103 --output "/path/to/kof13-shaders.json"
```

The audit tool is retained under `peanuts/tests/kof13/`, outside the
packaged game profile, so it does not change either the app or kit tools.zip.
It rechecks the original `main` via the repository's own
`nso.load`, exports only keys and file names, and rejects conflicting
programs sharing one runtime key. It is a verification and diagnostics
tool, **not** a replacement for full shader translation.

## Translation and Prepare validation (2026-12-16)

Continued from `85d56dc9d1da` using the two supplied ZIPs. No new game
extraction, new shader reader, translator change or runtime override was needed.
The work used a temporary RomFS view containing **only the 71 supplied shaders**,
plus the supplied original ExeFS. It does not claim to scan all 7,899 RomFS files.

- Unmodified `shader_split.py`: **84 keys**, exactly equal to `shader_audit.py`'s
  audited set; 15 vertex + 69 pixel. Its five TSV outputs are committed unchanged.
  Both pair tables contain only their generated headers: no BNSH variation holds
  a vertex/pixel pair, so filename resemblance is not used to invent programs.
- Unmodified `vk_android_build.py --target vulkan`, with
  `DMSH_VK_REQUIRE_ALL=1`: **84/84 translated**, zero failures. Chain
  `077302b21a05`, Vulkan chain `05ab4fd9e776`; locked portable translator DLLs
  on Linux x64/.NET 10.0.0, SPIRV-Tools v2025.1.
- **86 SPIR-V modules** (84 base + 2 unsigned-output variants) passed
  `spirv-val --target-env vulkan1.3`, both during generation and when the saved
  library was read back using `vk_android_build.py --check`. Fifteen vertex
  shaders include the GL depth constant; no unsupported binding kinds or
  undecoded slots. The tool-generated `vk_delta.tsv` contains only entry hashes,
  84 successful entries and no `-` exclusions. No library or game bytes ship.
- Repeated translation through the production full-scan local-profile mechanism:
  **84/84**, local inputs `c8c48997afc0` (shipped survey inputs `aeaa8f24264a`).
  `pack_android.py` rewrote main/subsdk0/subsdk1/sdk for Android, assembled the
  pack and published `full-scan.tsv` with the actual local tables. No rewrite
  errors. This checks pack construction, not execution of the game.
- The production Vulkan reader/binding walker `t_android_shlib`, with
  ASan/UBSan and the real local library, accepted **84/84 entries**, rejected
  zero, and read all 84 base modules. Its observed descriptor maxima are
  vertex 3 and pixel 9; integer variants were separately validated above.
- 47 tests passed across full-scan Prepare/source identity/library publication,
  shader split progress, original touch layout and program launch HLE.
  Profile/API-31 suite: 29 passed, 2 SDK-dependent cases skipped (no Android SDK
  locally). `ReadinessJvmTest`: 37 checks passed. `check-profiles.sh`, profile
  header/runtime-profile generation and the publication guard also pass.
  The documentation suite passes 20 tests after adding the missing KOF-only
  index row found by its profile inventory test.

## Tested on

Desktop tests: Linux x64, original Yanu-merged **1.0.3** modules and shaders.

**Owner validation (Moto G100 / Android 12):** on 2026-12-16 the owner
reported the Experimental build as "completamente funcional" and granted
conditional merge authorization. This is an owner report, not an independently
verified play log: specific driver, FPS, duration and save/load checkpoints
have not been supplied, so no timings or smoke.tsv are invented.

## Builds

The branch-only `android-kof13-experimental.yml` build includes only this title,
uses Android minSdk 31, the permanent signing certificate check and package
`dev.nxnative.android.peanutsexperimental`, independently of the main APK.
It uses the existing packer, generic host, original controls and graphical/compute
asynchronous defaults. It publishes no game files or prebuilt shader library.
The workflow runs only when its own file is deliberately changed on this branch.

## Device checklist and remaining evidence

Use the same Yanu-merged 1.0.3 package. The `v0` profile row identifies that merged
container by all four full Build IDs; it does not register the original base v0
or an independently installed update. Prepare scans the full installed RomFS,
so additional programs, if found there, are translated locally without being
restricted to this 84-key survey or its manifest.

1. Finish Prepare and retain its build log; confirm shader translation completes.
2. Start the game and check opening screens, movies, audio and menus.
3. Enter **Training**, test both fighters, movement and effects, then exit normally.
4. Enter **Versus offline**, complete a round and check input, graphics and sound.
5. Restart and verify saved settings/progress; report driver/version, full log,
   missing-shader warnings, FPS and any crash or visual defect.

`pr_ready.py --base upstream/main` previously reported the absent device-derived
`smoke.tsv` and its rule requiring a separate PR for a workflow mixed with a
profile. The workflow here is deliberately scoped to the owner-requested single
Experimental build on this existing branch; no host, renderer or shader-chain
code changed. These remain documented evidence/process limitations, not tests that
passed. No smoke timings or gate-baseline validation were invented.

Heap sizing, actual shader pairing/coverage during play, movies, audio, input,
frame pacing and save/load have not been independently checked from a log.
No speculative FPS/graphics patches, online investigation or build
monitoring are included.
