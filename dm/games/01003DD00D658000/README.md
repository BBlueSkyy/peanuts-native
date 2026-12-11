<!-- PEANUTS: experimental profile; user-reported 30 FPS gameplay, optional 60 FPS awaiting device validation. -->

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.
# Bulletstorm: Duke of Switch Edition

## Status

Experimental Android target (`status bring-up`). After the decoder EOS correction
in `db5efe04`, the user reports correct graphics and stable 30 FPS gameplay on
the Moto G100. The new optional 60 FPS mode has not yet been tested on a device.
The target device is a Moto G100 (Snapdragon 870, Adreno 650, Android 12).
Full on-device preparation and the subsequent partial-profile acceptance fix
preceded that successful launch. The successful run's exact driver was not
specified; this does not establish coverage of both system and Turnip drivers.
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
contains `NintendoSDK_movie`, and must not be omitted. The user-reported campaign
entry validates the corrected movie transition and NVN initialization on that run.
No preventive GPU patch is added. <!-- PEANUTS: distinguish reported device success from host tests -->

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

## Optional 30 and 60 FPS

<!-- PEANUTS begin: reviewed native interval plan, exact original main only. -->
Game settings and the in-game panel use the existing **Frame rate** control:
**30 FPS by default**, or **60 FPS**. The existing **Game owned** choice remains
available and requires a restart when entering or leaving it. Switching between
30 and 60 uses the existing live presentation limiter. No generated frames are
involved; 60 is a ceiling for real game frames, not a performance guarantee.

Only main build `32fc35df1c50e1f139b180e1c938db97` is accepted. The source is
[Kirby567fan's Bulletstorm 60 FPS mod](https://gbatemp.net/threads/bulletstorm-duke-of-switch-edition-60-fps-mod.548895/),
attachment `Bulletstorm60FPS.zip` (SHA-256
`b6ec1b26dae42d452dad577efda81cc8bc136e17a6a48f8877dedb81295b4c87`).
Its single IPS32 entry is offset `0x10265cc`, including the uncompressed NSO's
`0x100`-byte header, hence **main+`0x10264cc`**. The original word is
`e8031f32` (`MOV W8, #2`); its replacement is `e8030032` (`MOV W8, #1`).
The following conditional select retains interval 0 when vsync is disabled.
The getter at `+0x10264e8` and setter at `+0x1026508` operate on the NVN window
at `[X20+0x40]`: interval 2 at a 60 Hz tick accounts for the native 30 FPS cap.
This is an interval request, not a simulation step or a timer-frequency change.

The [FPSLocker Warehouse](https://github.com/masagrator/FPSLocker-Warehouse/blob/d5c738dd393e9a8ef788781cf7849d07270f743f/README.md)
lists this title and build prefix `32FC35DF1C50E1F1` as **no patch needed** (`◯`)
for FPSLocker's presentation control; it supplies no Bulletstorm YAML memory
rows. No unrelated engine variables or timing patches are imported from it.
Credit for the original interval patch belongs to Kirby567fan; the Warehouse
by masagrator provides the independent build/presentation reference.

UE3's time update is main+`0x101bbe0`. Its rate query at `+0x101bd34` calls the
engine's `GetMaxTickRate` slot (`+0x2a0`, implementation `+0x9a0b50`), which can
return the engine's `+0x70c` maximum. A positive limit enters the native wait;
the clock is sampled again after waiting. The normal path stores **current
time minus previous time**, as a double, at `+0x101bd90`. Fixed-time/benchmark
and maximum-delta paths remain the game's own. The plan changes none of these
branches, values or clocks, nor the delta passed to gameplay. It does not
force a 1/30 or 1/60 step, change the tick frequency, or scale game speed.

The existing `fps_plan` loader checks the complete main build and original
instruction before changing that one word in the anonymous module mapping,
before RX permissions. A mismatched word fails the transaction before writes;
an unsupported build starts Game owned. The existing FPSLocker NVN getter and
setter policy consistently reports interval 1 during capped operation, and
`fps_limit` paces at 30 or 60. Game owned skips the patch and interval override.
The plan is active at both numeric caps so 30/60 can change live without any
write to executable memory after sealing.

**Reuse the existing prepared pack.** There is no `patches.py`, module rewrite,
shader translation, shader-input/chain change, RomFS override, Android API
change, decoder edit, or audio clock edit in this implementation. The original
ExeFS and pack files are unchanged. The EOS timestamp fix in `db5efe04` remains
in place. Video frames retain their own timestamps and decoded cadence; this
mode does not request 60 FPS video decoding.

Validation:

- The actual pre-seal loader applied the profile row to the supplied original
  main image: exactly one byte changed in that one instruction. Wrong builds,
  changed words, truncated images and Game owned produced no writes.
- The original ARM64 time-update routine, including its native max-rate query,
  ran in Unicorn with a controlled 19.2 MHz clock. 60 updates at 30 FPS and 120
  at 60 FPS each accumulated 2.000000000 seconds. 45 and 20 FPS slow-frame
  schedules also accumulated the same elapsed time. Native limiter tests with
  4 ms of work and 30/60 FPS maxima accumulated 1.000000052 seconds per second.
  Clock, sleep and return boundaries were controlled; this is not a full game
  run or proof of every gameplay subsystem.
- The original interval branch produced 2/0 for vsync on/off, the reviewed
  word 1/0. The production Java profile/policy offers only Game owned, 60 and
  30 on 60/90/120 Hz panels, retains the profile's 30 default, permits numeric
  live changes and rejects an unsupported main build.
- The existing ASan/UBSan decoder EOS test passed unchanged, including decoder
  transitions, retained output buffers, reset, VP8/VP9 and audio EOS.

The new mode still needs a Moto G100 comparison of the same gameplay route at
30/60, slow GPU frames, movement/physics/animation, audio sync, consecutive and
skipped movies, and save/load. Actual sustained 60 FPS, broad physics behavior
and system/Turnip coverage are unverified. The source mod was tested by its
author in handheld mode only; docked behavior remains unverified here too.
<!-- PEANUTS end -->

## Found on this game

- [Empty video end-of-stream timestamp](../../../peanuts-docs/reference/movies.md#empty-video-end-of-stream-timestamp). The generic correction is host-tested; the user reports successful campaign entry and 30 FPS gameplay after it. <!-- PEANUTS: correlated capture, SDK evidence and subsequent device report -->
- [Reviewed community FPS timing plans](../../../peanuts-docs/reference/frame-rate.md#reviewed-community-fps-timing-plans-on-android). One checked interval instruction, measured UE3 delta retained. <!-- PEANUTS -->
- [Full-scan library rejected by a partial profile](../../../peanuts-docs/reference/shaders.md#full-scan-shader-library-rejected-by-a-partial-profile). <!-- PEANUTS: generated versus sampled input stamps; device launch after the fix remains untested -->
- [Aggregate shader split memory exhaustion and bounded storage](../../../peanuts-docs/reference/memory.md#shader-split-runs-out-of-memory-while-unspilling-completed-files). <!-- PEANUTS: device log finding; full-RomFS/device fix validation remains open -->
- [UE3 fully compressed LZ4 packages and LSLG caches](../../../peanuts-docs/reference/shaders.md#ue3-fully-compressed-lz4-packages-and-lslg-caches).

## Open

- Complete-RomFS shader count and translation results, including additional
  levels and movies; the 11,305 keys are not full-game coverage.
- Validate the optional 60 FPS mode on the Moto G100, including real frame
  rate and game speed, memory peak and both system/Turnip driver coverage.
  The user also reports a crash when starting screen recording; its cause is
  unconfirmed and is outside this frame-rate change. <!-- PEANUTS -->
- Save/load and performance. Keep this title off the release list until
  device evidence supports it.
