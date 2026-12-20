# Darksiders Warmastered Edition

## Status

Experimental profile scaffold for the first Darksiders, base v0 / display version
1.0.0. **Not boot-tested; shader preparation is blocked on the missing cache.**
No APK build was dispatched for this scaffold. No gameplay, frame rate, rendering,
pipeline compatibility or save compatibility has been observed.

## Tested on

Static inspection on Linux only, using the owner's supplied extraction. Target:
Moto G100, Android 12, Snapdragon 870 / Adreno 650, Turnip. No driver version has
been tested. The existing renderer, asynchronous graphics/compute compilation,
touch controls, save paths and permanent signing are unchanged.

## Builds

Only this base is registered; no update or alternate build is inferred.

| Module | NSO Build ID used by the profile |
|---|---|
| main | `a4cc4c44c07aec14a9ea9d1a3e02aab7` |
| subsdk0 | `2ab2a250f6cfa2dcba87502b81a2f7438` |
| sdk | `d32250c35c0ed7a04f560320b32d9c41c` |

The NSO headers contain these 16-byte IDs followed by 16 zero bytes. `rtld` is
present but replaced by the host. All four NSOs pass the existing loader's segment
decompression, length and SHA-256 checks. NACP reports the game name and 1.0.0;
NPDM confirms ARM64, Title ID `0100E1400BA96000`, 39-bit addressing and zero system
resource. SDK strings identify Nintendo SDK / NVN 5.6.0. `main` imports
`nvnBootstrapLoader`; `subsdk0` identifies itself as the SDK movie module.

### Available shader evidence

The supplied inventory has 686 files and 14,086,189,995 logical bytes. Its only
shader candidate is **RomFS `/darksiders.shadercache`, 125,091,200 bytes**. The ZIP
contains ExeFS, Control and inventories, but no RomFS shader data.

The existing production splitter, run against the supplied `main` with an empty
RomFS, yields zero shaders and zero pairs. There are no BNSH, BAHS or GLSLC-output
containers in the supplied modules. The 45 control-magic byte matches in `main`
produce no validated raw shader records; signature counts are not shader counts.
`main` also contains the cache filename and `gfc::KGShaderCache` type symbols.
The cache bytes are necessary to identify its framing/compression and recover
the graphics programs; its extension alone establishes no binary format.

No profile for this Title ID or Darksiders-specific reader was found in the
owner's current main (`4c573f5`) or the main trees of
[seedds/nxnative](https://github.com/seedds/nxnative) and
[hnpeng/nxnative](https://github.com/hnpeng/nxnative), inspected on 2026-12-20.
The existing NVN splitter, translator and Vulkan backend remain the first path
to reuse once the cache is available. BioShock's `shadercache.nx` reader cannot
be selected merely because both filenames contain "shadercache".

### Experimental APK integration

The manual `Android consolidated APK` workflow has an opt-in
`darksiders_experimental` input. It appends this Title ID to `nxGames`, which
generates the Android catalogue entry, `assets/profiles/0100E1400BA96000.profile.bin`
and the profile's files inside `assets/pack/tools.zip` through the existing Gradle
tasks. It selects `dev.nxnative.android.peanutsexperimental`, label
`Peanuts Experimental`, minSdk 31 and the existing permanent signing key. The
workflow checks the profile and tools entries in the signed APK before upload.
Ordinary consolidated builds do not include this unvalidated profile.

Do not dispatch it yet: the experimental path requires a nonempty audited shader
map, which this scaffold intentionally does not have. No workflow was dispatched.

## Open

- Extract only `/darksiders.shadercache` from the existing base NSP. Reuse the
  original Termux helper's `Nx`, `RomReader` and already compiled importer:
  probe base CNMT v0, open `nsp:<base path>`, enumerate names, then save exactly
  `reader.save('darksiders.shadercache', <output file>)`. No new ExeFS, Control,
  complete RomFS, NUP or NSP transfer is needed.
- Inspect that file's real header and record boundaries. Reuse existing readers
  if they match; add a bounded format reader only if the bytes justify one.
- Generate and audit shader map/facts/pairs and actual shader-source inventory.
  `shader_files.tsv` is deliberately absent: the inventory is a candidate list,
  not evidence of a successful shader split. Validate NVN-to-SPIR-V output and
  any required Vulkan features, then compare full and targeted Prepare results.
- Only after that, dispatch one Android 12 Experimental build and test boot,
  movies, menus and gameplay on the Moto G100 with the exact driver recorded.
- Measure memory use and heap sizing. Memory rows marked `guess` are provisional;
  they are not performance tuning. No FPS overrides or graphics fixes are added.
- Record a real device route before adding `smoke.tsv`; no frame/time evidence
  is invented for an unbooted game.
