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

The user's previous Termux extractor `/sdcard/Download/extrair_god_eater_3_termux.py` already reads the original NSPs with `libnximport_termux.so`. A **new focused scanner** can reuse it and read PKH indices plus individual PK entries through the existing BKTR-aware random-access functions, without copying the three multi-gigabyte PKs, the whole RomFS, NSPs or keys. Run the accompanying `ge3_shader_probe_termux.py` script for this next stage.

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

A second **small-prefix diagnostic** was added:
`peanuts/tests/ge3/ge3_kpky_variant_probe_termux.py`.
It consumes the existing Probe and Manifest ZIPs, and inspects **only
the first 4 KiB** of each unrecognized PK entry via BKTR (at most
16 KiB compressed input per entry). It records header words, possible
offset tables, BNSH/NVN magic positions and up to six prefix samples
per archive; no full PKs or extra ExeFS extraction. It avoids
re-scanning the 503 already recognized groups.

```sh
curl -fsSL https://raw.githubusercontent.com/BBlueSkyy/peanuts-native/feat/god-eater-3-support/peanuts/tests/ge3/ge3_kpky_variant_probe_termux.py -o /sdcard/Download/ge3_kpky_variant_probe_termux.py
python /sdcard/Download/ge3_kpky_variant_probe_termux.py
```

Expected output: `/sdcard/Download/GOD_EATER_3_KPKy_Variants.zip`.
Analyze the variant report before modifying `shader_split.py`; speculative
format assumptions would silently omit valid shaders. Until translated
shader coverage and Prepare are validated, no Experimental APK is justified.

## Next actions

1. Completed: all PKH indices, first probe, and six-slot KPKy manifest audit. Next: classify 2,242 unresolved KPKy layouts with the tiny-prefix variant probe; do not redo the ExeFS or first manifests.
2. Extend the existing `shader_split.py` with a selective KPKy/PKH reader, grounded in the observed BNSH layout, avoiding giant PK extraction.
3. Generate authentic `shader_map.tsv`, facts/pairs/source manifests; translate and validate SPIR-V, with no guessed pairs.
4. Only then build **one Experimental APK** for Android 12 (minSdk 31) with the original virtual controls, permanent certificate, independent package/saves and default async graphics/compute, and test on Moto G100.

No APK built, no background monitoring, no merge. Do not change other game profiles or global graphics code without evidence.

## On-device shader diagnostic (Prepare)

Build from the library as for any game: pick the base NSP/XCI and the 2.5.1 update. While the profile is `bring-up`, Prepare reads the game files directly (BKTR applied, nothing copied) and, instead of the shader split, runs `dev.peanuts.build.ShaderDiag` over every `.pkh` with its `.pk`: the index, a 256-byte peek per row, and only the KPKy entries, each at most 8 MiB and once; a layout the reader does not know is classified from its first 4 KiB. It writes `shader-diag.zip` (`report.json`, `entries.tsv`, `samples/` of at most 4 KiB each, a few per archive; under 4 MiB) into the game's work folder and ends the build with that said. **Game > Build log > Share** carries it as `shader-diag/shader-diag.zip`. It holds hashes, counts, errors and prefixes: no `.pk`, NSP, NUP or keys. Nothing is translated; BNSH digests are of the bytes, not NVN runtime keys, and an unrecognised KPKy layout is not a missing shader.

The reader reproduces the earlier Termux evidence (88,855 PKH rows with 2 empty; the six-stage groups' stages, sizes and digests). The Termux helpers in `peanuts/tests/ge3/` stay as the record of how that evidence was made. Test: `ShaderDiagJvmTest` (synthetic data only).

