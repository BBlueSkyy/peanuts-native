# Darksiders Warmastered Edition

## Status

Experimental **base v0 / 1.0.0** candidate for its first Moto G100 run. All
13,196 supplied cache shaders translate successfully and all 17,801 resulting
SPIR-V modules validate for Vulkan 1.3. The three Android code rewrites and local
pack assembly pass. This is not evidence of a successful boot or gameplay.

## Tested on

Static inspection, shader translation/validation and pack assembly on Linux.
Target: Moto G100, Android 12, Snapdragon 870 / Adreno 650, Turnip. No phone,
driver version, game speed, frame rate, movies or save round-trip has been tested.
The renderer, shader chain, asynchronous graphics/compute compilation, original
touch controls and save handling are unchanged.

## Builds

Only the original base is registered; no update or alternate build is inferred.

| Module | NSO Build ID used by the profile |
|---|---|
| main | `a4cc4c44c07aec14a9ea9d1a3e02aab7` |
| subsdk0 | `2ab2a250f6cfa2dcba87502b81a2f743` |
| sdk | `d32250c35c0ed7a04f560320b32d9c41` |

IDs come from exactly NSO header bytes 0x40..0x4f, as the Android packer reads
them. The initial scaffold mistakenly included one extra hexadecimal digit in
the latter two IDs; the rewrite's version check caught this and both are fixed.
A regression test checks synthetic headers carrying the original full IDs with
the production packer. No module is reported as an unregistered build now.

All supplied original NSOs pass segment decompression, length and SHA-256
checks. `rtld` is replaced by the host. NACP reports 1.0.0; NPDM confirms ARM64,
Title ID `0100E1400BA96000`, 39-bit addressing and zero system resource. SDK/NVN
strings identify 5.6.0. `main` imports `nvnBootstrapLoader`; `subsdk0` is the SDK
movie module. The rewritten images fit the standard 64 MiB used-memory allowance
(`profile_guess.mem_used` returns no override). Heap/layout sizing is still a
guess until measured on the phone.

## Shader evidence and preparation

The original inventory has 686 files and 14,086,189,995 logical bytes. The second
upload supplies its root **`/darksiders.shadercache`, 125,091,200 bytes**, with
SHA-256 `180e71fbfadf1f9b2a33da2b2180998f8a9151ad791fb909b581cd9dd2631708`.

The outer header starts with `DSL` and byte 2. Its u32 at offset 12 is 13,196,
equal to the number of embedded BNSH containers. Every container has one stage;
all declared sizes and stage records were checked within that container's own
bounds, with no overlaps. The current generic BNSH reader already reads them:
**7,945 vertex and 5,251 pixel shaders, all distinct keys**. No new loader,
decompression routine, translator change or graphics fix is needed for this data.
The rest of the outer wrapper is not needed by that reader and is not inferred.

The production splitter generated the committed map/facts/pairs/source tables.
No compute shaders or explicit vertex/pixel pairs were found. Pair tables remain
as generated, without invented combinations or a device prewarm seed. Actual
pipelines will be created by the existing asynchronous backend when the game
binds its stage combinations; their visual result still needs device validation.

Full scanning of the **supplied cache plus main** took 3.966 s; targeted/direct
scanning took 3.905 s and reproduced all four tables byte for byte. This is not a
full scan of all 686 files: the other RomFS assets were not supplied. The cache's
own shader count matches every recovered record. `shader_files.tsv` and map
sources direct Prepare to the cache, avoiding a full 13 GiB asset scan.

The locked translator source digest is `d8620367e2650772`; chain
`077302b21a05`, Vulkan chain `05ab4fd9e776`, inputs `2cd4d862f675` are unchanged.
There are zero failed translations, unknown binding kinds or undecoded binding
slots. Modules require Shader, ImageBuffer, SampledBuffer, ImageQuery,
ImageGatherExtended and, for vertex shaders, DrawParameters; no SPIR-V extension,
geometry/tessellation stage or FP64 requirement was found. Maximum set-0 binding
counts are 19 for pixel and 4 for vertex, below the backend's per-stage range 64.

The 62.2 MB library was read back and every compressed module revalidated with
`spirv-val --target-env vulkan1.3`. Only its generated hash manifest
`vk_delta.tsv` is committed. No shaders, libraries, rewritten code or game assets
are published. Counts, table digests and scan scope are in `shader_audit.json`.

No existing Darksiders profile was found in the previously inspected main trees
of [seedds/nxnative](https://github.com/seedds/nxnative) or
[hnpeng/nxnative](https://github.com/hnpeng/nxnative); the existing Peanuts BNSH and
Vulkan infrastructure is sufficient for this first test candidate.

## Experimental APK

A push on `feat/darksiders-warmastered-support`, or the manual workflow's
`darksiders_experimental` input, selects this title in `nxGames`. Existing Gradle
tasks generate its Android catalogue entry, runtime profile and bundled tables.
The package is `dev.nxnative.android.peanutsexperimental`, label
`Peanuts Experimental`, minSdk 31, using the existing permanent signer.
Ordinary main builds keep their existing package and catalogue.

Before upload, the signed APK is checked for that package/minSdk, the runtime
profile, all three base module IDs, all six shader tables and 13,196 map entries.
The source profile remains `bring-up`; APK success alone does not make it playable.
The workflow outcome is not monitored as part of this work.

## Open

- Install the Experimental APK and Prepare the existing original base NSP, then
  test the first launch, movies, menus, gameplay, visuals and saving on Moto G100.
- Record the exact Turnip version, the run log, missing-shader/draw diagnostics,
  frame times and memory/heap use. The rest of RomFS has not been scanned here.
- Record a real smoke route and assess the current default-gate baseline after
  the first run. No FPS override, smoke timing or on-device evidence is invented.
