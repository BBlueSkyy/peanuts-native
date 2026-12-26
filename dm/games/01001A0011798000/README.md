# WRC 9 FIA World Rally Championship

Title ID: `01001A0011798000` (Switch 1). Engine: KT Engine.

## Status

Investigation only; **not a runnable profile**. No `game.tsv`, shader tables,
catalog entry or executable patches have been added. This directory is ignored
by `game.py`'s profile enumeration until a verified `game.tsv` exists.

The owner fork was inspected at `6d6319c1b26b9ad1d08eadb901c65442ae861039`.
No WRC 9 profile was present there, in NxNative main at
`97ea6e6f089d9c9e216e3662a8f06bddd2818af6`, or in official Peanuts main/dev at
`075173975b2d06fda1cf72c465c8d3d70d5a3538` /
`15348bac7b25225cb87d0514541c5ac2606242d1`. Public branch listings contained
no WRC-named branch; PR searches for WRC across these three repositories returned
no matches on 2026-12-26. Unpublished work and branches with unrelated names
are not ruled out.

## Tested on

No device run, shader translation or game build yet. Target: Moto G100,
Android 12, Snapdragon 870 / Adreno 650, Turnip (exact version pending).
Gameplay, graphics and performance are unverified; 30 FPS is a target.

## Builds

| Candidate | NSO Build IDs | API / SDK | Shader format | Compatibility |
| --- | --- | --- | --- | --- |
| Base v0 / 1.0.0 | Verified below | NVN / 10.6.0 | PFX references; payload absent | Unverified |
| Update v131072 / 1.2.0 | Verified below | NVN / 10.6.0 | PFX references; payload absent | Unverified |

No version is enabled. The supplied extraction manifest identifies v131072 as
the effective base-plus-update filesystem; its NACP reports 1.2.0 and the base
NACP reports 1.0.0. The manifest reports the expected base title and update
`01001A0011798800`. The original CNMT containers are not in this attachment.

### Evidence from the supplied metadata

The supplied `WRC9_Base_e_Update_Metadados.zip` contains both ExeFS sets, NPDMs,
control metadata, settings and RomFS inventories. All eight NSOs decompressed
to their declared segment lengths and passed their enabled segment SHA-256
checks. Full 32-byte NSO header Build IDs (including zero padding):

| Module | Base v0 | Effective v131072 |
| --- | --- | --- |
| main | `d07802e022207509ccbe727bd978af2ddd4e2217000000000000000000000000` | `66b2dea98b5cdf656f03486cf8021c29045e072f000000000000000000000000` |
| rtld | `c1ed34fd7d1962277a4555d9ec7146571218ed5d000000000000000000000000` | Same |
| sdk | `bbc88b74cd99a89dda01ee7be469161200bcc28b000000000000000000000000` | Same |
| subsdk0 | `c68642470498a189e65f3f745db5b502b9269f79000000000000000000000000` | Same |

The three shared modules are byte-identical, checked by file SHA-256, not just
Build ID. SDK middleware strings identify NintendoSDK_NVN/nnSdk 10.6.0 and
NintendoSDK_movie 10.6.0; `main` references NVN entry points and FMOD. Both
NPDMs have the AArch64 flag set and declare 16 MiB of system resource. Process
heap, alias requirements, NVN depth/origin conventions and exact API version
still require investigation; no Generations memory values are justified.

The inventories contain 21,531 / 21,535 files and 40 / 58 `.PKG` archives for
base / effective update. The update adds 18 `CHUNK_*_PATCH*.PKG` paths; all 40
base archive paths retain their listed sizes (their content hashes are absent).
`Switch/PKG/CHUNK_0/CHUNK_0.PKG` is 2,736,412,153 bytes. The attachment contains
no PKG headers, indexes or PFX payloads. Therefore PPKG version, codec, stage
layout and complete shader count remain unverified.

Both executables reference `DATA:/ENGINE/EFFECTS/*.PFX`, including deferred
lighting, cascaded shadows, dynamic sky and post effects. These string
references establish candidate resource names, not extracted shaders.
`SETTINGS.CFG` keeps Switch `VSyncInterval = 2` with its 30 FPS comment and
1920 x 1080 initial dimensions in both builds; actual runtime/dynamic
resolution is unmeasured. Its Switch static-shadow settings change Diameter
8000 / Size 8192 to Diameter 2000 / Size 4096 in the update. These are original
game changes, not host optimizations. The Generations-specific VSyncMode
override must not be used for this different settings layout.

## KT Engine reference

[WRC Generations](https://github.com/seedds/nxnative/tree/97ea6e6f089d9c9e216e3662a8f06bddd2818af6/dm/games/0100041018810000)
1.2.2 uses NVN, Nintendo SDK 13.3.0 and `main`, `subsdk0`, `sdk`.
NxNative's `dm/gfx/tools/shader_split.py` at that revision reads PPKG v2:
variable-length member names, a bounded index starting at 0x30, `PKGB` payload
markers, codec 0 (stored) or 2 (LZ4 frame), and only `.PFX` members. Its PFX
reader checks `UNDEFINDENDI` and NVN stage code preceding its control section.
The owner's fork at the inspected revision has neither reader.

These are reference facts about Generations. WRC 9 has the older 10.6.0 SDK,
and its archive version, codecs, effect layout, stage set and depth convention
must be compared with actual payloads before adapting the reader.
The Generations Metal cubemap/copy fixes do not establish a Vulkan defect.
Its 8 GiB address reservation, alias layout and staged 60 FPS setting are not
WRC 9 defaults. Its 1,218 libraries are not a WRC 9 shader count.

## Open

- Next collect bounded headers/indexes from the effective v131072 `.PKG`
  archives and, only where a validated index names them, stored `.PFX` members.
  The effective filesystem includes base chunks and update chunks, avoiding a
  duplicate base pass. A format mismatch must produce an evidence report,
  not trigger a whole-archive or whole-RomFS fallback.
- Keep base v0 investigated but disabled; prioritize one exact update 1.2.0
  profile. Shared modules do not establish cross-version shader compatibility.
- If the PPKG/PFX layouts match, adapt the reader in a separate prerequisite
  change, with stored/compressed and malformed-input tests. If they differ,
  implement the observed format rather than forcing the Generations reader.
- Generate shader tables from the verified candidate and compare targeted/full
  results before enabling fast Prepare. Validate SPIR-V and stage coverage.
- Add catalog recognition and an isolated Android 12 Experimental build only
  once exact build gates and usable shader inputs exist. Preserve permanent
  signing, saves, controls, other profiles and asynchronous compilation.
- Validate startup through gameplay on the named driver, including lighting,
  shadows, reflections, vegetation and weather; then measure CPU, GPU, replay,
  transfers, memory and pipeline stutter before selecting optimizations.

No APK build was dispatched for this documentation-only checkpoint. The single
Experimental build remains pending implementation; no merge or monitoring.
