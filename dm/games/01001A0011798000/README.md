# WRC 9 FIA World Rally Championship

Title ID `01001A0011798000`, Switch 1, KT Engine, NVN, Nintendo SDK 10.6.0,
FMOD audio. Experimental Android profile for **update 1.2.0 (`v131072`) only**;
the original base and update are both required.

## Status

Offline shader preparation and Vulkan translation pass. **No phone boot or
gameplay has been validated.** Graphics, stability and frame rate remain
unverified. The source profile is experimental, not a release-list entry.

The supplied collection contains headers/indexes for all 58 effective-update
PKGs and all 204 PFX members named by those indexes, without extraction errors.
Stored payload hashes and decoded lengths were verified. PPKG v2 contains
`PKGB` members with stored/LZ4-frame payloads. PFX starts with `UNDEFINDENDI`;
NVN code precedes each control section. Unlike the strict Generations reader,
WRC 9 needs headerless compute recognized from the control's workgroup.

| Unique shaders | Count |
| --- | ---: |
| Vertex | 409 |
| Pixel | 659 |
| Compute | 69 |
| Hull | 4 |
| Domain | 9 |
| Geometry | 2 |
| Total | 1,152 |

The unchanged repository translator produced **1,424 SPIR-V modules**, all
accepted by `spirv-val --target-env vulkan1.3` (SPIRV-Tools 2023.1). All 1,152
shaders translated successfully; no undecoded binding slots or unknown binding
kinds were reported. The shader chain and its headers/lock are unchanged.
No library or game payload is published in this profile.

The scanner was exercised against sparse fixtures reconstructed exclusively
from the supplied archive headers, indexes and PFX records, at their original
offsets, plus the original update main NSO. The fixture scan visits all 58 PKGs;
the targeted scan visits six. Their four shader tables match byte for byte.
The scan found no additional shaders in main. No claim is made that the
unprovided non-PFX RomFS contents have been fully inspected.

`shader_files.tsv` includes every PKG with PFX shaders, including copies whose
keys first appear elsewhere. The 818 vertex/pixel cover pairs are conservative
vertex-output padding, not observed game pipelines or a prewarm seed. Real
pipeline keys must come from device runs.

## Tested on

Offline Linux preparation and synthetic reader tests only. Target device:
Moto G100, Android 12, Snapdragon 870 / Adreno 650, Turnip (exact version pending).
No device, driver, FPS or visual-quality result is claimed.

## Builds

| Candidate | Recognition | Shader evidence | Device status |
| --- | --- | --- | --- |
| Base v0 / 1.0.0 | Disabled | Base resources present in the effective filesystem; no independent base profile | Untested |
| Update v131072 / 1.2.0 | Exact-build profile | 204 PFX members; 1,152 unique shaders | Untested |

The extraction manifest identifies the effective base-plus-update filesystem;
its NACP reports 1.2.0 and the base NACP reports 1.0.0. All eight supplied NSOs
passed enabled segment SHA-256 checks after decompression. Full NSO header
Build IDs, including zero padding (the profile uses the first 16 bytes):

| Module | Base v0 | Effective v131072 |
| --- | --- | --- |
| main | `d07802e022207509ccbe727bd978af2ddd4e2217000000000000000000000000` | `66b2dea98b5cdf656f03486cf8021c29045e072f000000000000000000000000` |
| rtld | `c1ed34fd7d1962277a4555d9ec7146571218ed5d000000000000000000000000` | Same |
| sdk | `bbc88b74cd99a89dda01ee7be469161200bcc28b000000000000000000000000` | Same |
| subsdk0 | `c68642470498a189e65f3f745db5b502b9269f79000000000000000000000000` | Same |

The three shared modules are byte-identical, not just Build-ID matches.
`subsdk0` is NintendoSDK_movie 10.6.0. NPDM declares AArch64, 39-bit address
space and 16 MiB system resource. The profile loads main, subsdk0 and sdk.

## Memory and original settings

In update main, `nninitStartup` queries memory information, requests
`align_down(pool - used - 0x3000000, 2 MiB)` via SetMemoryHeapSize and allocates
that block. The provisional virtual layout reserves 8 GiB, including a
4.375 GiB alias and room for a 3.125 GiB heap. These are address reservations,
not an 8 GiB physical allocation. The alias requirement is **not measured**;
the profile retains its guess comment pending a device memory/region trace.

Stock Switch settings retain 30 FPS pacing (`VSyncInterval = 2`) and initial
1920 x 1080 dimensions; dynamic resolution and actual runtime resolution are
unmeasured. The update itself changes Switch static-shadow Diameter/Size from
8000/8192 to 2000/4096. The profile does not alter these settings, lower graphics
or disable asynchronous compilation. No FPS/performance recommendation is
shipped before a phone measurement.
The new profile starts with runtime default-gate epoch 3; no older baseline
has device evidence for WRC 9.

## KT Engine reference

[WRC Generations](https://github.com/seedds/nxnative/tree/97ea6e6f089d9c9e216e3662a8f06bddd2818af6/dm/games/0100041018810000)
uses SDK 13.3.0, whereas WRC 9 uses 10.6.0. Its archive format was a technical
reference, checked against the supplied WRC 9 data before implementation.
Generations' Metal lighting fixes and VSyncMode override are not applied.
No WRC 9-specific Vulkan defect has yet been observed on a device.

## Open

- Boot with base plus exact update 1.2.0; record the driver version and memory
  layout. Correct the provisional alias/heap sizes from evidence if necessary.
- Validate menus and first gameplay, then lighting, shadows, reflections,
  vegetation and weather. Capture missing-shader diagnostics if any appear;
  the archive audit is not a gameplay-completeness claim.
- Check sustained CPU/GPU/replay/transfer timings, pipeline stutter and memory
  before tuning for the 30 FPS target. Keep original visuals and async workers.
- Collect an actual smoke route, pipeline prewarm keys and longer-session logs.
  Base-only play, other updates, full stages and alternate drivers are untested.

One Android 12 Experimental build is configured on the WRC 9 branch, with the
existing permanent signing and separate Experimental application ID. No merge
or build monitoring is authorized.
