# THE KING OF FIGHTERS XIII GLOBAL MATCH (Nintendo Switch)

## Status: survey-only, not yet playable

This directory starts a **Draft PR** investigation, not a working game profile.
There is intentionally **no `game.tsv`**, because the original base/update
ExeFS, NPDM and RomFS have not been surveyed. In particular, the complete
16-byte Build IDs, Nintendo NCM update version, module dependency order,
memory partition, graphics API, engine and shader source formats are
**not verified**. Inventing any of them would create a misleading profile
and could cause a failed Prepare or a broken Android build.

| Item | Evidence |
|---|---|
| Name | THE KING OF FIGHTERS XIII GLOBAL MATCH |
| Title ID | `0100DC701A388000` (public Switch release catalogues; must be verified against the user's dump) |
| Switch release | 2023-11-16, SNK |
| Latest patch identified | 1.0.3, announced by SNK on 2024-03-26 |
| Graphics API | **Unknown** pending ExeFS imports |
| Engine and shader format | **Unknown** pending ExeFS/RomFS survey |
| Runtime status | Not built, not tested on Moto G100 |

Official patch source: https://www.snk-corp.co.jp/us/games/kof13gm/

Do **not** turn a community cheat's 8-byte BID prefix into a 16-byte
`game.tsv` Build ID. Do **not** infer that a game primarily rendered in 2D
uses OpenGL, Vulkan, NVN or any particular shader container.

## Metadata-only survey on existing extracted files

Use original ExeFS from the game base (and update 1.0.3, when available).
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

1. Confirm Title ID, program ID, NCM version numbers, complete Build IDs,
   SDK, 64-bit ARM program type, required subsdk modules and memory from
   the user's exact original packages. A report from a base game does
   **not** certify the update's modules.
2. Identify the *actual* renderer and shader sources. If NVN, use the
   existing splitter and Vulkan translation path, with real shader
   tables/manifest. If Vulkan or OpenGL, use the appropriate existing
   path. Record coverage and do not invent shader pairs.
3. Create `game.tsv` and validated shader tables only after that
   inspection; verify Prepare and pack locally before any Android build.
4. Test on Moto G100 / Android 12 in this order: Prepare, boot, menus,
   offline Training, local Versus, graphics, input, audio and saves.
   Online rollback is out of scope until separately proven.
5. Preserve permanent APK signature, the fork's original virtual controls,
   graphical/compute asynchronous compilation and existing game profiles.
   No global HLE changes, no speculative FPS patches and no main merge.

A single Experimental Android 12 build is appropriate **only after a
complete candidate profile and meaningful static checks exist**. This
PR remains Draft until the user verifies it on the device.
