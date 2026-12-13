# DOOM diagnostic extraction in Termux

First import your own base + update 1.4.1 in **Peanuts Experimental**. Locate the resulting `.nup` in your selected Experimental game/import folder. The following reads that file directly: no second full game extraction and no keys in the diagnostic archive. Replace only `DOOM` with its actual path. Use a new output folder.

```sh
pkg install python git zip
python -m pip install lz4 zstandard
TOOLS="$HOME/doom-peanuts-tools"
git clone --depth 1 --filter=blob:none --sparse --branch feat/doom-2016-support https://github.com/BBlueSkyy/peanuts-native.git "$TOOLS"
git -C "$TOOLS" sparse-checkout set dm/games dm/gfx/tools dm/tools dm/peanuts scripts peanuts/scripts
DOOM="/sdcard/Download/Peanuts-Experimental/DOOM.nup"
OUT="/sdcard/Download/DOOM_2016_diagnostico"
python "$TOOLS/dm/tools/doom_res_extract.py" "$DOOM" "$OUT"
(cd "$OUT" && zip -qr ../DOOM_2016_diagnostico.zip .)
```

The output has base/update ExeFS separately, each version's RomFS inventory and RES indexes, plus the update's extracted shader packages, shader map/facts/pairs/file list and `split.log`. Send `DOOM_2016_diagnostico.zip` privately for shader/rewrite validation and the app's Prepare/runtime logs. Do not add `prod.keys`, NSP/XCI/NUP files or full `.resources`/`.patch` archives. The base's inventory/NSOs allow separate evaluation; the helper does not label its shaders or runtime supported.

If only NSP files are available, import them in Experimental first. An existing decrypted dump can also be used: give the helper its folder with `base/{exefs,romfs}` and `updates/327680/{exefs,romfs}`. The update RomFS must be the complete patched tree (base + BKTR applied), not an unmerged patch. `program/0` dump layouts are also accepted. Keep existing saves and prepared folders in place.
