# Resident Evil 5 (010018100CD46000)

## Status

Experimental bring-up for 1.0.0 (v0) and 1.0.3 (v196608), not on the release list. Neither Prepare nor gameplay has been verified. Preserve original frame pacing; no per-build executable cuts or shared translator changes.

## Builds

Both NPDMs identify the same program, ARM64, zero system resource. NCA SDK add-on version is 6.6.0. The original NSO headers identify both mains and the shared sdk and subsdk0 (see game.tsv). The shared rtld is not loaded, following the normal host module convention. Imports and rewritten module extents still need verification.

## Memory

Initial non-VA application pool and reservation follow the normal Switch 1 heap layout (4 GiB reserve, 256 MiB alias and stack, hardware application pool). These are provisional, not measured. The original main, subsdk0 and sdk memory extents total about 59 MiB before rewriting. Do not assume the RE6 80 MiB used-memory correction applies: calculate mem_used from both rewritten builds using profile_guess.mem_used, then verify SetHeapSize on device.

## Shaders

Four ARC v7 files under nativeNXx64/sa/NX_64/ were supplied in both versions. Each pair is identical by SHA-256. An independent ARC/SPK inspection using the existing key algorithm reported:

| Archive | Stage records |
| --- | ---: |
| Demo.arc | 1002 |
| Game.arc | 686 |
| root.arc | 1829 |
| stage.arc | 17670 |
| Total | 21187 |

19730 unique keys (9865 vertex and 9865 pixel), 1457 duplicate records, no key conflicts in the supplied archives. The MFX metadata file is also identical across builds. This is an archive-only survey, not a complete RomFS split. No proprietary code, shader binaries, keys, or game resources are included.

## Prepare

Use the existing shader_scan full mode, as for Constance, to derive all four tables from the installed game and require complete local shader-library coverage. No partial survey map is shipped as an authoritative table. The current MT Framework ARC/SPK reader is the candidate; no shared shader-chain edits are necessary at this stage.

## Open

- Run the official splitter over both complete installed dumps, compare tables and validate all translated SPIR-V.
- Rewrite both original executable sets, measure used memory and verify startup.
- Test Prepare, boot, audio, rendering, gameplay and performance on Android 12 / Adreno 650 with Turnip and Qualcomm.
- Keep the profile out of the stable release list until validated.
