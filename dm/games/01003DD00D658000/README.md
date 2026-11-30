<!-- PEANUTS: experimental profile; on-device preparation reported, boot/play remain unverified. -->
# Bulletstorm: Duke of Switch Edition

## Status

Experimental Android preparation target (`status bring-up`), **not verified to boot or play**.
The target device is a Moto G100 (Snapdragon 870, Adreno 650, Android 12).
The user reports full on-device preparation without MemoryError after `df5281c8`, followed by the partial-profile library validation failure described below. <!-- PEANUTS: reported preparation is not a boot/gameplay result -->
Neither the system driver nor Turnip has been tested with this profile.
There is no companion or recorded prewarm seed.

## Builds

Base game `v0`, display version `1.0.0`, ARM64, Nintendo SDK `6.4.2`, UE3
package version 888, NVN. The survey and the Android rewriter read all modules:

| Module | Build ID | Dynamic imports | Exports |
|---|---|---:|---:|
| main | `32fc35df1c50e1f139b180e1c938db97` | 353 | 13 |
| subsdk0 | `16577266bb9797abf6029f85025f6d35` | 648 | 10,873 |
| sdk | `184751379007f9c50fc96ba4d26a5dca` | 13 | 24,741 |

`rtld` (`09aa0f157b8cf44df373510612a0452a`) is surveyed but replaced by the
host, as for other profiles. The load order is `main subsdk0 sdk`; subsdk0
contains `NintendoSDK_movie`, and must not be omitted. Movie playback and NVN
initialization still need a real boot. No preventive HLE or GPU patch is added.

The dynamic relocation types are ABS64 (257), GLOB_DAT (1025), JUMP_SLOT
(1026), RELATIVE (1027); every table and target lies within the module image
and BSS. Counts for main/subsdk0/sdk respectively: RELATIVE
391,891/1,679/9,048, GLOB_DAT 10/1,026/1,106, ABS64 689/12,695/13,627,
JUMP_SLOT 339/3,778/7,534. There are no RELR tables or STT_TLS symbols.
TLS register accesses are handled by the normal Android rewrite. Static
initializer counts are 115/44/105. All strong imports have a definition in
the supplied modules or a host hook; remaining unresolved symbols are weak.
This is a static audit, not evidence that every service path works.

## Memory

The profile retains the survey's provisional values: 4 GiB guest reservation,
256 MiB alias region, 256 MiB stack region, app pool `0xCD500000`, no NPDM
system-resource reservation. The survey finds main's heap setup. Actual heap
use and initialization are unmeasured; Batman's allocator cuts, larger alias
region and shader-key mask are not copied without evidence.

## Shaders

The supplied files are a sample of a RomFS whose index lists 1,941 files and
1,795 `.xxx` packages. SHA-256 values in both sample manifests were checked.

| Sample | Records | Unique local keys |
|---|---:|---:|
| Startup.xxx | 6,732 | 6,470 |
| Engine.xxx | 885 | 737 |
| StormGame.xxx | 2,799 | 2,593 |
| BSStart.xxx | 2,120 | 1,984 |
| GlobalShaderCache-Switch.bin | 348 | 325 |

The real splitter reproduces **12,884 records, 11,305 keys** (995 vertex,
10,310 pixel), no conflicting duplicates. The four packages contain 4,077
compressed blocks. Startup/Engine/StormGame are whole-package compressed;
BSStart has a summary and multiple chunks. Each decoded block is checked
against its table, decoded with LZ4 and spooled to a temporary file. Zero
alignment padding is accepted, nonzero trailing data is rejected. A shared
file lock serializes UE3 package scans in Android's pipe workers; no full
RomFS or collection of decoded packages is retained in memory.

LSLG records use the existing `uepak.lslg` reader. Its serialized code/control
lengths, NVN control magic and code-size field, graphics magic and SPH stage
are checked together; the offset `0x704` is the established Maxwell NVN
control layout, not a rule for arbitrary byte sequences or NVN2 controls.
Keys use the runtime's control-prefix plus code hash. No `shader_key_skip`
is set. Duplicate records were compared through the real splitter.

The generated `shader_pairs.tsv` has 1,990 **input-cover pairs** from the
existing single-stage pairing algorithm (two pixel input covers for each
vertex shader). These are for vertex output padding, not observed draw or
PSO associations. `pso_pairs.tsv`, compute facts and prewarm seeds are empty;
no pipeline associations were inferred from neighboring records.

Full sample translation: **11,305/11,305**, zero failures. The library has
11,618 SPIR-V modules (11,305 base, 311 uint, 2 uint_mixed); every module also
passes the library read-back `spirv-val --target-env vulkan1.3` check. Resource
reflection reports zero undecoded slots, zero unknown binding kinds, no
unfillable driver-bank reads and no remaining FP64 or vendor extension.
Maximum set-0 bindings: 19 pixel, 5 vertex. Translation uses the current
locked translator; neither shader-chain version nor translator source moved.

## Preparation in the app

`shader_coverage partial` makes the shipped map a required minimum. Prepare
scans **every file of the user's RomFS**, not just these five shader sources.
`partial_profile.py` makes a private profile with the actual full scan's map,
facts and pairs, verifies that every sample key and stage is still present,
and uses it for translation and final packing. Its library is stamped with
those real inputs. Original APK assets are never rewritten; incomplete scans
fail rather than passing an empty library. A later larger split invalidates
translation results through its changed input stamp.

Host split and the on-device entry path produced byte-identical tables,
package records and shader-library bytes on the supplied sample. A one-key
reference plus an extra package discovered, translated and validated both
keys; a malformed extra package failed the full scan. All three
modules rewrote successfully with the app's in-process path and the local
pack completed (147.4 MiB). This checks the software path on Linux; execution
of the embedded Android tools and the complete RomFS are still untested.
The same sample in a raw NUP also produced byte-identical tables and package
records through bounded mappings, without extracting its RomFS first.
Partial profiles use a full Prepare after a shader-chain update; automatic
delta upgrades based on the shipped sample's input stamp do not cover the
private full profile.

## Found on this game

- [Empty video end-of-stream timestamp](../../../docs/reference/movies.md#empty-video-end-of-stream-timestamp). The campaign stall is traced to the preceding movie's EOS time; a generic decoder correction is host-tested, with post-fix device validation pending. <!-- PEANUTS: correlated capture and SDK 6.4.2 evidence -->
- [Full-scan library rejected by a partial profile](../../../docs/reference/shaders.md#full-scan-shader-library-rejected-by-a-partial-profile). <!-- PEANUTS: generated versus sampled input stamps; device launch after the fix remains untested -->
- [Aggregate shader split memory exhaustion and bounded storage](../../../docs/reference/memory.md#shader-split-runs-out-of-memory-while-unspilling-completed-files). <!-- PEANUTS: device log finding; full-RomFS/device fix validation remains open -->
- [UE3 fully compressed LZ4 packages and LSLG caches](../../../docs/reference/shaders.md#ue3-fully-compressed-lz4-packages-and-lslg-caches).

## Open

- Complete-RomFS shader count and translation results, including additional
  levels and movies; the 11,305 keys are not full-game coverage.
- Validate the corrected launcher acceptance on the Moto G100, then boot,
  movie playback, services, memory peak, runtime key lookup, graphics and
  gameplay on both system and Turnip drivers. <!-- PEANUTS: full Prepare is now user-reported; no successful launch is claimed -->
- Save/load and performance. Keep this title off the release list until
  device evidence supports it.
