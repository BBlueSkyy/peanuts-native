<!-- PEANUTS begin: experimental profile; preparation validated on Linux, device testing pending. -->

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.
# Outlast 2

## Status

Experimental profile for Switch base v0, display version 1.0.0. The provided
sample's shaders translate and validate; preparation through the app's
in-process packer succeeds on Linux. Initialization and gameplay on Android
remain unverified. No game patch or prewarm seed is added.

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
The real splitter, including main and the seven registered NROs, reproduces
that count. Its 1,536 pairs are input-cover pairs, not observed draw pairs.
The generated map, facts and pairs are committed unchanged. These remain sample
counts, not full-game shader coverage. No binary or game data is committed.

## Registered physics modules

The additional archive supplies all seven NRO/NRR pairs. `nro_collect.py`
finds all seven by their registered SHA-256, including through the in-process
NUP path used by Prepare. Each module is an ordinary, page-aligned ARM64 NRO.

| Module | Imports | Exports | Build ID |
|---|---:|---:|---|
| APEX_Clothing | 96 | 4,178 | `759deda843cae82e7db81400605bfb9d` |
| ApexFramework | 96 | 6,555 | `96a8962a37eecbdd2e03975fcc55f7ea` |
| NxCharacter | 17 | 161 | `00853c6fa002f59b0ca1fac32fb2b8cb` |
| PhysXCooking | 71 | 3,386 | `ade8fce08f3d07252be93a89b2a322a4` |
| PhysXCore | 73 | 8,972 | `c55825edb08e3f80803a11e9a305f137` |
| PhysXExtensions | 29 | 310 | `5484a5c2e3fc4f4e61f7b6bb80097a50` |
| PhysXLoader | 75 | 2,756 | `3ae25ab9013b14f31d4d071358fdb25f` |

All strong imports resolve across main, SDK, the NROs and host hooks. Four
unresolved linker-boundary symbols per module are weak. PhysXLoader needs
PhysXCore/PhysXCooking definitions; NxCharacter needs PhysXLoader's
`NxGetUtilLib`. Actual load order and initialization are still device-unverified.
There are 36,839 checked relocation targets: ABS64 24,952; GLOB_DAT 2,034;
JUMP_SLOT 7,394; RELATIVE 2,459. All lie within the image plus BSS. No RELR or
STT_TLS is present. Existing Android rewriting succeeds for all seven NROs
and all three NSOs. No changes to `nro_collect.py` or `hle_ro.c` were needed.

## Profile and Prepare

The ExeFS row is gated to main `f18acda7a11cb2875beda73d69d915a1`, movie
`d367871ea581edfb44fe7f9b934487de` and sdk `9f834fc45b7849a9472b28f7167698f1`.
SDK and movie middleware identify **4.4.1**. Keep subsdk0; rtld is replaced by
the host. Physics modules remain registered NROs, not fake ExeFS module rows.

The NPDM declares 16 MiB of system resource, and main does not import
SetHeapSize. The initial survey partition was 5 GiB with 4.375 GiB alias. The first device
boot exposed an SDK 4.4.1 alignment constraint (see below). The revised profile
reserves 5.625 GiB of virtual space, including a 5 GiB alias region and unchanged
256 MiB stack and 128 MiB heap regions. The pool remains `0xCD500000`.
Real peak memory remains device-unverified; no Bulletstorm memory or FPS patch
is copied.

`shader_coverage partial` makes Prepare scan the complete user's RomFS and
retain its actual map/facts/pairs in a private profile. The supplied sample
was packed into a raw NUP for validation; its in-process preparation collected
and rewrote all modules, reused the validated shader library and published
the private profile beside it. The resulting local pack is 115.5 MiB. No
Termux dependency, absolute development path or external tool is added to the
app. The existing payload glob includes both new Python helpers.

## Shader translation and generic correction

The locked translator initially passed 2,694 keys and failed 38 geometry
shaders: they use ViewportIndex without declaring a capability that permits
it. The vendored geometry generator declares Geometry, while its viewport
index/layer capability condition excludes geometry. The postprocessor now
adds only the missing core MultiViewport declaration to such geometry modules,
including member decorations. Existing alternative capabilities remain intact.
No vendored source, executable patch or shader-key mask is changed.

All **2,732 keys / 3,062 modules** now translate and pass Vulkan 1.3 validation,
including independent library read-back. All serialized module payloads for
the previously valid 2,694 keys remain byte-identical; the 38 recovered keys
are geometry. Reflection reports zero undecoded slots or unknown binding kinds,
no FP64 and no vendor extensions. Device support for required features and
actual rendering remain unverified.

Vulkan chain changes from `c1eff1d2d8c1` to `5c760b59209e`; ABI stays
`288a138fa7d1`. The generated header is current. No same-version compatibility
row is claimed, because the library gains 38 keys. The locked translator and
Apple chain remain unchanged. Existing prepared libraries retain the same ABI;
sample profiles use full Prepare after a chain change, as before.

## Remaining work

The device log of `67afcb14` confirms the enlarged alias region fixed the
SDK allocator abort: `nnMain`, RomFS mount and NVN device initialization
are reached. The new fault is in command recording, not shader translation.
In the matching original main, `FSwitchNVNRHI` calls
`nvnCommandBufferSetTexturePool` at `+0xf3b10c` and SetSamplerPool at
`+0xf3b128`, after beginning a recording with only control memory. Its
command-memory callback at `+0xf3a468` reads the backing buffer pointer at
RHI + 0x72a0 for thread zero, then calls BufferGetAddress at `+0xf3a570`.
The actual constructor only stores that pointer at `+0xf3b1e8` and
initializes the NVN buffer at `+0xf3b284`. The recorded fault register
`x0=0x65007300200055` is not a valid buffer address. The host had requested
command memory for the initial texture-pool record before that allocation.

The SDK 4 control-only initial recording now retains up to two distinct
descriptor-pool bindings in their original order, flushing the prefix
before the next ordinary record (or EndRecording). Existing command memory,
other SDKs, and ordinary allocation callbacks keep their previous paths.
This is a narrow host-recording adaptation to the observed initialization
order, not a change to the guest executable or a claim about all native
NVN driver internals. A new null-device test covers the callback timing,
recorded pointers, ordering and byte accounting. It has not yet been run
on the full host; corrected Android boot remains to be validated.


The Moto G100 run of `26247978` passed Prepare, loaded 10,066 shader keys
and 11,467 modules, mapped seven registered NROs and initialized Vulkan.
It aborted in `nninitStartup`, before `nnMain`, at SDK `+0xb15d4` (SVC Break).
The matching original NSOs identify the caller as
`nn::mem::StandardAllocator::Initialize` (`sdk+0x89d14`), called from
`nn::init::InitializeAllocator` (`main+0x12098cc`). `main+0xf544bc` queries
memory information, rounds total minus used down to 2 MiB and requests a
null-base allocator. SDK `+0x93dfc` reserves the first 1 GiB of alias for nodes;
`+0x93fe0` selects 1 GiB alignment for allocations of at least 1 GiB, and
`+0x94038` leaves a 4 KiB guard. With the logged alias base `0x4010000000`,
the first eligible large range starts at `0x4080000000`. The old alias end
`0x4128000000` leaves less than 2688 MiB, below the expected pool-minus-used
request (at most 3220 MiB with the default 64 MiB accounting). The new alias
end `0x4150000000` leaves just under 3328 MiB, exceeding even the full 3285 MiB
application pool. The reserve grows by the same 640 MiB, leaving the stack,
heap and physical memory budget unchanged. The original assertion, VAM
implementation and shader chain are untouched. This is a static bounds
check against the observed layout; the exact failed allocator return value
was not logged and the corrected boot remains untested.

The first reported Moto G100 full Prepare processed 12,348 files and found
10,066 keys before failing on `OLUIChapters.xxx`; this is a reported count
from an incomplete scan, not a validated full-game shader total.

The supplied chapter package has version 882/licensee 200, zero package
compression chunks and 39 exports. Its 37 textures own separately compressed
BulkData; the first container ends at `0x9c6c`, the next starts at `0x9e26`,
with 442 bytes of ordinary serialized data between them. Looking for the first
compression magic incorrectly treated this as a package-wide chunk stream.

The reader now selects package compression from the summary's chunk table.
Raw export ranges are checked and copied byte-identically in bounded slices;
texture BulkData is not decompressed or removed by the shader extractor. The
real chapter file passes with 39 valid ranges and no shader keys. Its SHA-256
is `3307f8962f4b1685c513903dff6e0dbc96b77b0caa99a84a26cadf4892f68011`.
All eight earlier sample inputs keep the same decoded bytes and key counts.
Declared partial-package chunks retain their physical summary prefix, so their
existing shader source labels and sampled profile inputs do not change.

New synthetic checks cover the 442-byte inter-BulkData gap, raw export bounds,
overlaps, counts, table offsets, 32/64-bit package chunk tables, malformed
chunks and truncation. Existing stored/zlib/LZ4/Oodle, LSLG, 128/512 KiB and
spooled-reader tests pass. No decoder error is swallowed, no magic search is
used to locate chunks, and no shader-chain or Android configuration changes.
Repeat full Prepare on the device with this reader before testing gameplay.

Run Prepare against the complete RomFS on Android 12, then validate boot,
physics-module initialization, movies, save/load and gameplay on the Moto G100
with system and Turnip drivers. The index lists 12,348 files and 641 `.xxx`
packages: full-game shader count is unknown. No additional game files are
requested before that device test.

## Validation and mechanisms

The earlier reader checks remain valid. New checks reproduce the missing
capability with spirv-val, accept the repaired module, preserve existing valid
declarations and cover member decorations, non-geometry stages and idempotence.
The app's in-process preparation path and actual library readers are checked
on Linux; this is not an execution of Android or the game. The experimental
Android 12 workflow includes this profile, keeping minSdk 31 and Bulletstorm's
configuration and decoder fixes.

The real launcher Java validator accepts the prepared library and retained
profile. The runtime C reader opens it and finds every key under ASan/UBSan
(leak detection disabled in the traced Linux environment). Android profile
checks pass (35 tests, 3 unavailable checks skipped); Vulkan ABI checks pass
(13 tests, 6 optional checks skipped), and all 181 profiles serialize with the
current schema. Device testing is still required.

- [UE3 512 KiB packages and inline LZ4 shader arrays](../../../peanuts-docs/reference/shaders.md#ue3-512-kib-packages-and-inline-lz4-shader-arrays).
- [Geometry ViewportIndex without its required capability](../../../peanuts-docs/reference/shaders.md#geometry-viewportindex-without-its-required-capability).
- [UE3 texture BulkData mistaken for package compression](../../../peanuts-docs/reference/shaders.md#ue3-texture-bulkdata-mistaken-for-package-compression).
<!-- PEANUTS end -->

## Upstream 0.1.10 integration

The official native SPIR-V post-passes remain enabled. A geometry module missing
its ViewportIndex capability asks the existing per-module Python fallback to
repeat that shader with the retained MultiViewport declaration fix. Unaffected
native modules are not rewritten by this helper. The helper is a chain input;
the generated Vulkan chain is now `5c4bfb43cb8d`, with ABI `288a138fa7d1` unchanged.
No unverified compatibility row was added.

The merged tree passes the UE3/BulkData and native/Python pass regressions, including
real translated reference modules and a real SPIR-V validator. The previously
supplied OLUIChapters file retains all 1,671,168 bytes and SHA-256
`3307f8962f4b1685c513903dff6e0dbc96b77b0caa99a84a26cadf4892f68011`;
its opaque texture BulkData is not mistaken for package compression or shaders.
The complete launcher compiles against the Android SDK 36. Full game preparation,
translation/byte comparison of a complete new library, and phone gameplay remain
unavailable in this integration session. Run Prepare again for this profile after
installing its updated APK; the earlier failed device Prepare was not a completed
library validation.
