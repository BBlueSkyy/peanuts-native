# Constance (010030B01DC52000)

## Status

Experimental Android profile for base 1.0.3 (v0) and update 1.1.2.18259 (v131072). The supplied official-splitter tables are retained byte for byte. Their 18,243 keys match the independent Shader/ComputeShader and embedded-main audit. No device gameplay, frame-rate or SPIR-V validity claim is made.

## Tested on

Linux, Python 3.12.16: profile recognition, version coverage, Android executable rewriting and the relevant Prepare, Unity and memory regression tests. The source extraction report used four splitter workers. Planned device: Moto G100, Snapdragon 870, Adreno 650, 12 GB, Android 12 with Turnip. No device or driver run yet.

## Builds

Unity 6000.0.61f1 IL2CPP, Nintendo SDK 20.5.27, NVN, ARM64. Both original ExeFS archives and control files were checked. Build IDs use the first 16 bytes of the NSO header, as the tools do.

| Module | v0 | v131072 |
|---|---|---|
| main | e0bea52d485662c31475fc4870cc3b8a | 18c151eef21e659021e78c57c7316fee |
| subsdk0 | 6f60c52c0088abef05adc16d71cc1103 | 6f60c52c0088abef05adc16d71cc1103 |
| sdk | c3c9bfaa757a1a23dc892ea38ab032b5 | c3c9bfaa757a1a23dc892ea38ab032b5 |

The shared rtld is 45b2daeb98c5e0130e1a5ea85ff5c132. The shared sdk and movie subsdk are byte-identical between versions. Both mains, sdk and subsdk0 pass the Android rewriter. The update's larger main uses the existing FAR and back patch areas. Existing SDK function matching applies the two AddressRegionManager node-area cuts; no game-specific patch is added.

## Memory

Both NPDMs declare 16 MiB of system resource. Neither main imports SetMemoryHeapSize; both import AllocateAddressRegion, AllocateMemoryPages and QueryMemoryInfo. Independently surveying the originals gives a 5 GiB guest address reservation, 4.375 GiB alias region, 256 MiB stack region and hardware application pool. These are initial address-space settings, not measured resident memory or evidence that gameplay fits.

The official profile_guess.mem_used calculation on the rewritten modules reports 168,132,608 bytes for base and 211,992,576 bytes for update, including its safety allowance. The profile uses the larger value, 0xca2c000, for both builds instead of the default 64 MiB. Native memory accounting tests cover limited/unlimited mapping and 4 KiB/16 KiB pages. Peak device RAM and alias high-water mark remain unmeasured.

## Shaders

| Build | Vertex | Pixel | Compute | Geometry | Total |
|---|---:|---:|---:|---:|---:|
| v0 | 4421 | 4425 | 1438 | 1 | 10285 |
| v131072 | 7196 | 7200 | 1505 | 1 | 15902 |
| Union | 8348 | 8352 | 1542 | 1 | 18243 |

There are 7,944 shared, 2,341 base-only and 7,958 update-only keys, including 11 shared embedded-main shaders. These memberships are independently checked against the supplied audit, rather than inferred from the union map's chosen source paths. The generated map, facts, pairs, conflict rulings and file index are unchanged from the supplied profile. No shader code or original game resource is committed.

The extraction report covers all 312 selected base resources and 67 selected update resources. The complete RomFS indices list 487 and 86 paths respectively. The full resource trees and shader-code package are not available to repeat extraction or translation here. The existing Unity 6000.0 reader supports the Shader type hash; no reader or translator changes are made.

## Prepare

`shader_scan full` selects the existing complete local-scan path. Prepare scans the installed version, derives its own map/facts/pairs, and requires every shader in that scan to translate and validate before publishing the library. The union remains the bundled evidence; it does not limit the local library. The existing full-scan path removes shader_optional.tsv from the derived profile and clears absent-shader filtering during translation.

This is necessary for the supplied union's known targeted-scan failures: base's separable pixel-input cover differs by three pairs, and update renamed a shared shader's bundle. Also, the union's chosen source is in v131072 for 5,186 keys independently known to be shared. A chosen source tag is therefore not sufficient evidence of exclusive version membership. No shared key is dropped to make the union pass a targeted comparison. Re-enabling targeted scanning requires original per-version tables and file evidence; it must preserve all four full-split tables for each version.

Full scanning reads more files than a verified targeted scan. It avoids a failed targeted pass followed by a second complete scan, retains resumable/streaming extraction, rejects reader errors, and handles any additional shaders found in the complete installed dump. Base and update are not combined into a synthetic resource tree. The game's original frame-rate and pacing settings are retained.

## Open

- Run Prepare and gameplay on both versions on Moto G100; record driver version, logs, memory, sound and pacing.
- Validate the complete original resource views, including update extraction semantics and resources omitted by the source selection.
- Translate all installed-version NVN programs and run spirv-val. The attached profile contains keys and tables, not the code required for this check.
- Establish exact per-version pair/source evidence before enabling targeted scanning. No release-catalog or prewarm claim is made.
