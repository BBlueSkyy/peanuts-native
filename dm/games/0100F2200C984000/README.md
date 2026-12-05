# Mortal Kombat 11

Experimental Android support for title `0100F2200C984000`: base 1.0.0 (`v0`,
SDK 6.5.0) and update 1.0.26 (`v1703936`, historical SDK 9.3.1 profile).
No Android gameplay, driver compilation, movie playback or performance pass is
claimed. Test Prepare and an offline match on the Moto G100 before promoting it.

## Verified base inputs

The supplied ExeFS and Control archive passed ZIP CRC validation. Every ExeFS
file's size and SHA-256 matched its supplied extraction report. The four shader
archives passed CRC validation: 393 distinct `_shaders.xxx` files, all matching
the supplied filename/size list, totaling 467,901,572 bytes. Every package
contains shader records. The complete RomFS index has 1,540 files; the remaining
assets, audio and movies were not supplied or decoded here. They remain
necessary to play. No extracted game bytes are included in this contribution.

The NSO headers give these 128-bit profile Build IDs:

| Module | Base Build ID |
|---|---|
| main | `b87694bcc4e7c77e317111e82edd8266` |
| subsdk0 | `305ef5b2e6cd40196faf6e42e21b222d` |
| sdk | `fe1fe692f483d980431794a2bc777727` |

The requested main identifier had an additional trailing zero. The actual
header, not that transcription, gates the profile. All three modules passed
the existing Android ARM64 rewriter, with no game-specific instruction cuts.
The NPDM declares zero system resource and the expected program ID.
`NintendoSDK_movie-6_5_0` is present in `subsdk0`.

## Shader results and version comparison

| Stage | Base | Historical update | Shared keys |
|---|---:|---:|---:|
| Vertex | 6,212 | 11,875 | 224 |
| Pixel | 26,082 | 63,739 | 1,631 |
| Compute | 702 | 972 | 361 |
| Domain | 106 | 152 | 0 |
| Hull | 116 | 127 | 0 |
| Total | 33,218 | 76,865 | 2,216 |

The production reader found 174,906 records across all 393 packages, yielding
33,218 unique keys; the original main's complete existing shader scan found
zero additional shaders. All compressed blocks were decoded using the base's
own `OodleLZ_Decompress`, found by its string references and unwind function
table and executed offline with an ARM64 interpreter. Its imports were resolved
from the original ELF tables, with ordinary libc memory intrinsics modeled.
This offline setup is evidence about file decoding, not an Android host run.

The union has 107,867 keys: 31,002 base-only and 74,649 update-only. Shared keys
have matching stages; all 361 shared compute facts agree. However, 2,215 of the
shared keys have different source locations. Both versions use the `asset`
group; their offsets, package indices, pair covers and facts remain separately
preserved under [versions/v0](versions/v0/game.tsv) and
[versions/v1703936](versions/v1703936/game.tsv). Matching content keys support
reuse; byte-for-byte comparison with the update's payloads is unavailable.

The historical update tables are byte-identical to
[NxNative e41e8a9](https://github.com/seedds/nxnative/tree/e41e8a9678056d587d96b227c7c6f9590daae654/dm/games/0100F2200C984000).
[historical-provenance.json](historical-provenance.json) records their SHA-256
digests. Its Build IDs are historical evidence, not independently checked NSO
headers. Update files, executable rewriting, shader decoding/translation and
device behavior cannot be validated without the original inputs. The update
remains experimental; its complete archive is not needed for this contribution.

## Prepare and memory

The existing multiversion union supplies reuse and missing-key membership.
`shader_version_tables exact` additionally compares the active Build ID's
targeted output against its own full map, facts and pairs. It checks locations
and indices as well as keys/stages, rather than accepting another version's
pair cover. Corrupt or missing required records are never declared optional.
Base targeting includes every one of the 393 files, including duplicate-only
contributors, and avoids scanning unrelated RomFS assets. Unknown builds
cannot take a snapshot's targeted shortcut. No selected-shader list is installed
at the root: the Mac's observed update subset is retained only as historical
metadata, not as a promise of complete Android coverage.

The existing disk spool and single-package scan lock bound decompression
memory; payload transport remains disk-backed. The base's Android rewrite
requires an offline allowance of `0xa120000` from `profile_guess.mem_used`.
The shared runtime profile conservatively retains the historical update floor
`0xcba4000`; the existing generic module-budget accounting additionally charges
the actually loaded rewritten modules. Reservation is 4 GiB, alias and stack
regions 256 MiB each, pool `0xcd500000`, system resource zero. This is virtual
address layout, not a claim that Android will have enough physical RAM.
`Asset/GlobalShaders_shaders.xxx` is a marker present in both source sets;
the update's historical movie marker is absent from the supplied base index.

## Dependencies and Android adaptation

The original [PR 2799](https://github.com/seedds/nxnative/pull/2799) was followed
by the integrated upstream profile. Its prerequisites were reviewed separately:

| Upstream PR | Peanuts result |
|---|---|
| 2798, movie contracts | Added SDK allocator forwarding, opaque native texture acceptance at zero capacity, and AAC/Vorbis history reset while holding the decode lock. Android AAC reopens from retained configuration; no AudioToolbox-only code was copied. |
| 2800, LDC | Incremental vendor update: unsigned immediate only for absolute Ra=RZ; signed register-relative displacements remain intact. This follows the integrated upstream correction, rather than blindly making every immediate unsigned. |
| 2801, wide pending-write index | Metal replay bookkeeping; Android uses separate Vulkan replay synchronization. No Metal pending-write array was imported. Runtime cross-game validation remains pending. |
| 2802, compressed aliases | Vulkan already tracks image writes and synchronizes integer/BC aliases (`vka_draw.c`, `vka_tex.c`). Fighter portraits still need device validation. |
| 2807, typed outputs | Existing Vulkan uint and mixed-output variants are retained and validated in the base library. SINT attachment variants remain an existing limitation; no Metal function constants were imported. |
| 2808, UE3 | Added validated named-section directory reads, 64-bit chunk fields, control-first records, full zlib headers and legacy/stored Oodle routing. Existing Bulletstorm and Outlast readers remain in use. |

Depth mode zero is retained from historical runtime observation. Vulkan already
switches its depth conversion at replay. Both tessellation stages compile, but
the phone's driver must advertise and correctly implement tessellationShader.
No device-name workaround, feature-disable switch, framerate cut or guessed
fixed address is introduced.

## Validation

The full base Vulkan build translated all 33,218 shaders and validated every
one of its 48,750 SPIR-V modules for `vulkan1.3`, including uint/mixed outputs,
compute and tessellation. This used .NET 10.0.114 and a local source build of
the translator, with a separate local DLL fingerprint manifest. No translator
binary or shader library is published. Library size at zstd level 3 was 510.5 MB
from 1,684.5 MB of SPIR-V. The root union is not a prebuilt library.

See [VALIDATION.md](VALIDATION.md) for automated checks and remaining device work.

## Android graphics corrections

The base reaches gameplay on Moto G100 / Android 12 / Adreno 650 with Turnip
25.3.0-R8, but the submitted video has large black regions in the arena. Generic
partial-store and image-usage defects are corrected; their effect on that picture
still needs a device test. See [GRAPHICS_VALIDATION.md](GRAPHICS_VALIDATION.md)
for the original references, shader keys, semantic checks and remaining limits.

The Vulkan chain advances from `ff83bf80b969` to `194f7a3d5172`, with the same
front-end chain and descriptor ABI. The launcher can update existing libraries
through the checked in-place upgrade path, preserving the split, executable
rewrites and saves. A full Prepare is unnecessary for a matching existing
library; other versions or incompatible inputs retain the normal fallback.
Both 1.0.0 and 1.0.26 profiles and shader tables are unchanged.

## Offline update data initialization

The owner reports working base 1.0.0 gameplay after `2448a65e`. Update 1.0.26
with 31 add-ons remains at "Updating Game Data..." in the submitted HLE captures.
The update ExeFS confirms an unchecked cached-network-clock read feeding a
five-second startup deadline. The generic host clock read is corrected without
changing the shader chain, profiles, executable rewrites or prepared inputs.
No new Prepare is required. See [HLE_VALIDATION.md](HLE_VALIDATION.md) for the
callers, comparison with Strato, isolated deadline replay and remaining device test.

## Found on this game

- [UE3 named sections and control-first shader records](../../../docs/reference/shaders.md#ue3-named-sections-and-control-first-shader-records).
- [Absolute Maxwell LDC addresses](../../../docs/reference/shaders.md#absolute-maxwell-ldc-addresses).
- [Movie allocator and output contracts](../../../docs/reference/movies.md#movie-allocator-and-output-contracts).
- [Partial SSBO stores without atomic reads or descriptor bounds](../../../docs/reference/shaders.md#partial-ssbo-stores-without-atomic-reads-or-descriptor-bounds).
- [Display images bound for storage after presentation](../../../docs/reference/rendering.md#display-images-bound-for-storage-after-presentation).
- [Cached network clock reads while offline](../../../docs/reference/services.md#cached-network-clock-reads-while-offline).
