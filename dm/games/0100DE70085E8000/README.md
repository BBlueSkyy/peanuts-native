<!-- PEANUTS: static survey only; this directory intentionally has no runnable game.tsv. -->
# Outlast 2

## Status

Static survey of Switch base v0, display version 1.0.0. Generic package and
shader readers are implemented; initialization, translation and gameplay are
unverified. No runnable profile, APK, game patch or prewarm seed is added.

This work branches from the personal fork's Bulletstorm support at `5e194cad`.
Its decoder EOS fix, Android 12 path and existing profiles are preserved.

## Confirmed formats

- Every supplied UE3 package has version **882**, licensee **200**, after
  decompression. Bulletstorm's package version is 888: its profile values and
  offsets cannot be copied as evidence for this title.
- Startup, Engine and OLGame use whole-file **LZ4 blocks of 512 KiB**,
  respectively 34, 13 and 165 blocks. The existing detector recognized only
  128 KiB. The fix retains its checked block totals, disk spool and padding rules.
- OLFrontEnd has a package summary and 12 LZ4 blocks, already supported by the
  existing chunk reader. GlobalPersistentCookerData is an uncompressed package.
- GlobalShaderCache starts with `BMSG`. The sample has **no LSLG records**.
  Shader arrays have a Switch target, a stored-array length, four u16 fields
  (code length, control length, auxiliary data, table count), a table of u16s,
  and raw LZ4 encoding code followed by control. The auxiliary field is not
  assumed zero. The control is `0x848` bytes and its `+0x704` agrees with code size.
- Original main `f18acda7a11cb2875beda73d69d915a1`: vertex constructor
  `+0xf480cc` and pixel constructor `+0xf48aec` skip `8 + 2 * count` bytes and
  decode exactly the sum of the first two u16s. The call reaches
  `appUncompressMemoryLZ4` at `+0xc74fc`. These addresses document the audit;
  no runtime address patch or per-title dispatch is introduced.
- The global cache's 1,985 entry boundaries and absolute skip offsets are
  checked, including headerless compute shaders. Stage 6 in this sample is
  checked against a vertex SPH. Geometry and compute also reuse existing paths.
- PersistentCookerShaderData contains 79 named shader-type SHA-1s followed by
  34 named vertex-factory SHA-1s, consuming all 7,270 bytes. It is metadata.
  Startup's size sidecar agrees with the decoded **17,539,158 bytes**.

## Production-reader result

| Supplied source | Shader records | Unique local keys |
|---|---:|---:|
| GlobalShaderCache-Switch.bin | 1,985 | 712 |
| Startup.xxx | 198 | 141 |
| Engine.xxx | 306 | 216 |
| OLGame.xxx | 2,820 | 1,764 |
| Other four supplied files | 0 | 0 |

The union is **2,732 keys**: 768 vertex, 1,920 pixel, 40 geometry and 4 compute.
The real spooled reader accepts all eight inputs. Keys, translator, NVN runtime,
shader chain and Bulletstorm's LSLG reader are reused without changes to their
semantics. These are sample counts, not full-game shader coverage. No shader
binary, game data or generated library is committed.

## Remaining work, in priority order

1. Audit the missing registered physics modules. The supplied index names
   `APEX_Clothing`, `ApexFramework`, `NxCharacter`, `PhysXCooking`, `PhysXCore`,
   `PhysXExtensions`, and `PhysXLoader`. Only **these seven root `.nro` files
   and their matching `.nrr/<name>.nrr` files** are additionally needed now.
   Main imports `nn::ro::LoadModule` and registration, and names all seven
   components. Reuse `nro_collect.py` and `hle_ro.c`; the NRRs provide the
   registration hashes required by that existing collection path. Whether
   every module is loaded on every route is unverified.
2. Complete their import, relocation and instruction audit before choosing a
   runnable profile. The ZIP already supplies main, rtld, sdk, subsdk0, NPDM,
   NACP and the RomFS index. SDK and movie middleware identify **4.4.1**, not
   Bulletstorm's 6.4.2. Keep subsdk0; absence of these NRO bytes prevents a
   complete dependency conclusion.
3. Translate and validate the sample, then scan the user's complete RomFS when
   preparing a runnable profile. The index lists 12,348 files and 641 `.xxx`
   packages. No further map, movie, texture archive, NSP or update is requested
   for the current static investigation. Runtime and driver validation follow
   only after a runnable profile exists.

## Validation and mechanisms

Three new 512 KiB tests and seven new inline-record tests pass. The six existing
Bulletstorm UE3 tests and five existing cache tests also pass after the reader
changes. Checks cover malformed lengths, global entry bounds, raw compute,
stage/control agreement, metadata tables, a block-crossing record, incremental
deduplication and resume invalidation. No Android build, shader translation or
device run was performed.

- [UE3 512 KiB packages and inline LZ4 shader arrays](../../../docs/reference/shaders.md#ue3-512-kib-packages-and-inline-lz4-shader-arrays).
