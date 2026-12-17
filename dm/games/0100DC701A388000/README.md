# THE KING OF FIGHTERS XIII GLOBAL MATCH (Nintendo Switch)

## Status: experimental full-scan profile, no on-device validation

A candidate `game.tsv` is now registered for the **exact Yanu-merged v0
container** with NACP display version 1.0.3. Its original NSO modules,
Build IDs, SDK, NPDM and RomFS *inventory* have been inspected and validated.
The original unmerged base v0 and the standalone update package have
**not** been inspected. The original full RomFS has not been supplied, but all
71 standalone shader binaries have now been inspected in a second ZIP.
This is NOT yet a demonstrated playable game. Full shader scan
is selected so the user's own installed files determine the shader library.

| Item | Evidence |
|---|---|
| Name | THE KING OF FIGHTERS XIII GLOBAL MATCH |
| Title ID | `0100DC701A388000` (public Switch release catalogues; must be verified against the user's dump) |
| Switch release | 2023-11-16, SNK |
| Version from provided NACP | **1.0.3** (Yanu-merged NSP container reports CNMT v0) |
| Graphics API | **NVN**, `main` imports `nvnBootstrapLoader` and GLSLC functions |
| Shader sources | 19 valid BNSH records in `main` (17 unique keys); 71 confirmed BNSH shaders from RomFS |
| Runtime status | Not built, not tested on Moto G100 |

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
python3 dm/games/0100DC701A388000/survey.py \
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
   The remaining checkpoint is executing the actual full split, SPIR-V
   translator and Vulkan reflection against the game's own installed files.
   Do not invent shader pairs or suppress translation errors.
3. The exact merged-build `game.tsv` is registered with
   `shader_scan full`. The shader inputs have now been recovered. Validate
   translated coverage and full Prepare before a testing build; do not
   mistake a standalone BNSH audit for complete SPIR-V translation.
4. Test on Moto G100 / Android 12 in this order: Prepare, boot, menus,
   offline Training, local Versus, graphics, input, audio and saves.
   Online rollback is out of scope until separately proven.
5. Preserve permanent APK signature, the fork's original virtual controls,
   graphical/compute asynchronous compilation and existing game profiles.
   No global HLE changes, no speculative FPS patches and no main merge.

A single Experimental Android 12 build is appropriate **only after a
complete candidate profile and meaningful static checks exist**. This
PR remains Draft until the user verifies it on the device.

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
python3 dm/games/0100DC701A388000/shader_audit.py \\
  --exefs-zip "/path/to/KOF_XIII_Global_Match_Yanu_Extracao.zip" \\
  --shader-zip "/path/to/KOF_XIII_Global_Match_shader_v1.0.3_Yanu.zip" \\
  --expect-yanu-103 --output "/path/to/kof13-shaders.json"
```

The audit rechecks the original `main` via the repository's own
`nso.load`, exports only keys and file names, and rejects conflicting
programs sharing one runtime key. It is a verification and diagnostics
tool, **not** a replacement for full shader translation.

### Remaining validation before any Android build

- Run the real splitter's full BNSH scan on the existing provided
  shader payloads plus the original `main` and compare the **84 keys**.
  The small ZIP alone is not the game's full RomFS; that limitation must
  be stated if using a temporary scan view.
- Run the unmodified translator, reflection and `spirv-val` against
  the resulting 84 programs; document any failures before targeted changes.
- Only with a validated, complete on-device Prepare path, trigger a
  **single Experimental Android 12 build** of this Draft PR. Test
  offline Training and Versus, input, movies/audio and save/load on
  Moto G100, preserving async compilation, controls and signature.

No extra ExeFS or shader extraction is necessary. The full RomFS is
needed only on the user's device for Prepare. No merge, build or
monitoring was performed in this audit.
