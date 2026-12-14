<!-- PEANUTS: experimental collection profile; source-only metadata, no device validation. -->

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.
# Milk inside a bag of milk and Milk outside a bag of milk

## Status

Experimental Android bring-up for both games in the single Switch collection
`0100DBA0193F6000`. The user reports successful Android preparation, a 60 FPS menu and playable
Milk Inside on Moto G100 (Snapdragon 870, Adreno 650, Android 12). Milk Outside
initially crashed when starting a new game; the user confirmed that the 16 GiB
alias override resolves the crash. Full playthroughs, save/reload and system
driver coverage remain unverified; Turnip was used in the menu screenshot.
No companion or prewarm seed is supplied. The release catalogue is unchanged.

## Builds

The two supplied Controls identify base 1.0 (`v0`) and update 1.1 (`v65536`).
Both NPDMs declare ARM64, program ID `0100DBA0193F6000` and a 16 MiB system
resource. Update version 65536 is reported by the extraction manifest; the
original CNMT is not supplied for independent verification of that integer.
Every supplied NSO is SHA-256 identical between base and update:

| Module | Build ID |
|---|---|
| main | `d2ab2f660d7c99fe07c08cb8198cf73e` |
| subsdk0 | `c781dd63daf0ddcdb9975da50a198f93` |
| sdk | `2aef2cffb104ee7c9e212fd2f4c731e9` |
| rtld | `8e405c8a464734d8f71c2c1be2dac518` |

The player identifies Unity 2020.3.32f1, IL2CPP and NVN; the SDK identifies
14.3.0. IL2CPP metadata has magic `0xfab11baf` and version 27. The UnityFS
container header says 2020.3.33f1, its serialized nodes say 2020.3.32f1, and
`unity default resources` says 2020.3.22f1. These are distinct file headers,
not a reason to override the player version or the type hashes. The separately
provided assets have no base/update provenance, so a per-version shader union
cannot be claimed. The profile packages the update and keeps both code builds.
`rtld` is replaced by the host; the real module load order is `main subsdk0 sdk`.

## Memory

<!-- PEANUTS: device-reported alias sizing fix, without runtime changes. -->
The profile uses a 16.625 GiB guest reservation and 16 GiB alias region,
retaining the 256 MiB stack region, heap partition and `0xCD500000` application
pool. These are virtual layout and accounting values, not measured resident
memory. The provisional 4.375 GiB alias reached a high-water mark of 4.26 GiB
before a null-base Unity block-header write at `main+0x7219e8` (address
`0xffffe0`). The user confirmed that `DM_ALIAS_SIZE=0x400000000` resolves
this crash. The profile now matches that override, following the existing
[SPY×ANYA profile precedent](../010089B01AB44000/README.md#memory).
No increase in the physical application pool is made. The same SDK and movie
module occur in [Chained Echoes](../0100C510166F0000/README.md); its profile and
[Patrick's Parabox](../0100E44016C22000/README.md) were compared. No allocator,
frame-rate, rendering or decoder workaround was copied. Actual mapped-memory peaks and sustained gameplay still need measurement on the phone.

## Shaders

The official survey and splitter read the original NSOs and the three supplied
Unity files. All 62 Shader and 4 ComputeShader objects consume their exact
serialized byte ranges using existing hash-keyed layouts. No new shader layout
or translator rule is needed.

| Stage | Unique shaders |
|---|---:|
| Vertex | 657 |
| Pixel | 661 |
| Geometry | 1 |
| Compute | 56 |
| Total | 1,375 |

Sources: data 1,207, engine resources 157, main 11; 660 variation pairs and
56 compute-answer rows. Generated tables are unchanged splitter output.
`vk_android_build.py` translated all 1,375 keys to 1,520 SPIR-V modules
(1,375 base, 145 unsigned-output variants). Every module passes Vulkan 1.3
validation, including an independent readback of the resulting library.
The local library is 4.3 MB; no library or extracted shader bytes are published.

The initial full-bundle reader peaked at 3,591 MiB RSS. The selective serialized
node reader peaks at 480 MiB on the same inputs, with all generated TSVs and
all nine extracted packages byte-identical. These are single-process Linux
measurements, not Android measurements. Synthetic tests cover raw/LZMA/LZ4
blocks, format 6/7, index placement, padding, nodes crossing blocks, header-based
selection with misleading filenames, invalid ranges and bounded resource reads.

## Validation

The Android code-only packer successfully rewrites `main`, `subsdk0` and `sdk`.
The existing SDK-wide node-area and region-alignment function matches apply
without a new patch. Source extraction through the NUP reader, with the phone's
full-scan settings, reproduces the folder's four output tables and all nine
packages byte for byte. The actual derived shader profile and library also pass
the launcher's `PartialShaderLibrary` validation/retention and the native
`vka_shlib` reader under ASan/UBSan. Library contents pass independent SPIR-V
readback. The Peanuts suite reports 866 tests, 864 passed and 2 skipped. Documentation,
Android catalogue/font/API-31 checks, Unity layout checks, all 181 profile
versions and runtime-profile generation pass. Bulletstorm's original-NSO
30/60 transaction and decoder EOS sanitizer checks also pass. Leak detection
was disabled for the traced Linux environment; ASan/UBSan remain enabled.
These are host checks of the production preparation paths; a complete
Android Prepare run still requires the missing game files and a device.

## Android preparation

The experimental APK includes this profile, its partial-coverage baseline and
the same Python reader in `tools.zip`. Prepare imports the user's full game,
rewrites the three modules and scans its full RomFS; `shader_coverage partial`
requires every baseline key/stage to remain present while permitting additional
shaders. This is the existing checked partial-profile path. It does not waive
missing shaders, failed translation or library validation. Python LZ4 and LZMA
are already in the Android packer; no Termux step or external shader library is
required. The user reports successful preparation and launch on Android.

## Found on this game

- [UnityFS resource streams inflated during shader extraction](../../../peanuts-docs/reference/shaders.md#unityfs-resource-streams-inflated-during-shader-extraction).

## Open

- Sustained gameplay and save/reload of both selectable games, system-driver testing, and verification of the rebuilt default profile.
- Full versioned RomFS inputs, or provenance for the supplied asset set. The
  supplied ZIP holds indices rather than the other nine actual files:
  `Data/boot.config`, `Data/rawsettings`, `Data/RuntimeInitializeOnLoads.json`,
  `Data/ScriptingAssemblies.json`, `Data/Managed/Resources/mscorlib.dll-resources.dat`,
  `Data/resources.resource`, `Data/sharedassets2.resource`,
  `Data/sharedassets3.resource`, `Data/sharedassets4.resource`.
  These are required to prepare and run a complete game from the supplied dump;
  do not build a playable pack from the indices alone. For a verified base/update
  comparison, keep each version's files separate, including its three Unity inputs.
- GPU capabilities, fonts, video transitions, input and memory use are unverified.
