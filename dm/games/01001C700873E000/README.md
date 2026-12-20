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

## Next actions

1. Obtain the three PKH index files and a bounded sample/report from the updated archive contents using random access, without redumping ExeFS.
2. Identify actual NVN shader containers and integrate a format reader with the existing `shader_split.py`, avoiding giant PK extraction.
3. Generate authentic `shader_map.tsv`, facts/pairs/source manifests; translate and validate SPIR-V, with no guessed pairs.
4. Only then build **one Experimental APK** for Android 12 (minSdk 31) with the original virtual controls, permanent certificate, independent package/saves and default async graphics/compute, and test on Moto G100.

No APK built, no background monitoring, no merge. Do not change other game profiles or global graphics code without evidence.
