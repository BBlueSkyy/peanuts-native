# THE KING OF FIGHTERS XIII GLOBAL MATCH (Nintendo Switch)

## Status: experimental full-scan profile, no on-device validation

A candidate `game.tsv` is now registered for the **exact Yanu-merged v0
container** with NACP display version 1.0.3. Its original NSO modules,
Build IDs, SDK, NPDM and RomFS *inventory* have been inspected and validated.
The original unmerged base v0 and the standalone update package have
**not** been inspected, and no full RomFS or standalone shader binaries were
provided. This is NOT yet a demonstrated playable game. Full shader scan
is selected so the user's own installed files determine the shader library.

| Item | Evidence |
|---|---|
| Name | THE KING OF FIGHTERS XIII GLOBAL MATCH |
| Title ID | `0100DC701A388000` (public Switch release catalogues; must be verified against the user's dump) |
| Switch release | 2023-11-16, SNK |
| Version from provided NACP | **1.0.3** (Yanu-merged NSP container reports CNMT v0) |
| Graphics API | **NVN**, `main` imports `nvnBootstrapLoader` and GLSLC functions |
| Shader sources | 19 valid BNSH records in `main` (17 unique keys); 71 candidate RomFS files, their contents NOT supplied |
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
2. The renderer is NVN. Run the existing BNSH/GLSLC splitter and Android
   Vulkan translation path against the user's *real* files. Record the
   actual .pso/.vso formats, key counts and split failures before applying
   a targeted compatibility fix. Do not invent shader pairs.
3. The exact merged-build `game.tsv` is registered with
   `shader_scan full`. Supply the missing original shader payloads,
   validate translated coverage and full Prepare before an Android build.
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
- The 71 shader files were **only listed**, not included in the ZIP.
  Neither their binary formats nor the game's complete shader coverage
  can be certified. The existing shader splitter has generic BNSH,
  standalone GLSLC and stage-object readers, but actual payload checks
  are required to establish which path takes these files.

### Smallest missing input

Provide **only the contents of the `shader/` directory** from that
same Yanu-merged 1.0.3 RomFS, as a ZIP preserving filenames. Those 71
files total only ~595 KiB before ZIP compression. Do **not** send
the 2.9 GiB RomFS or repeat the original ExeFS extraction.

After that, compare the actual .pso/.vso bytes with the existing
`shader_split.py` and establish the translated shader map before
triggering a single Experimental Android 12 build.

**No build, merge or monitoring** occurred while recording this survey.
