# Upstream 0.1.10 integration

Target: `7fa6ddbf4ac60422320c04c3a48672d3fb11f92c`, 1,237 commits after
`dbbdb852e5fed02aeec6bdaba458f96e6b9c4db1`. Main is the exact official commit.
Experimental changes remain on their branches; merges preserve both parents.

## Android 12 and Vulkan audit

The final state of `fix/android12-vulkan-compat`, including its revert
`862d84f0`, is the baseline. The older intermediate experiments are not replayed.

| Mechanism | Official 0.1.10 | Integration decision |
|---|---|---|
| Loader 1.1/1.2 with physical-device API 1.3 | Still refuses loaders below 1.3 | Keep `4907fe31`: request application 1.3, require device 1.3 and actual features |
| Required promoted device commands | Core names loaded through `vkGetDeviceProcAddr` | Keep legacy-loader null-dispatch validation; core promotion is legal for the requested application/device API |
| Readiness | Requires loader 1.3 and Android 13 for games | Keep matching loader 1.1 / application 1.3 and Android 12 checks |
| Old physical-device Vulkan 1.1 classic-rendering fallback, static-state workarounds, conservative barriers and scaled depth transfer experiments | Not the fork's final state | Keep the revert; no recreation from intermediate commits |
| Current upstream memory, synchronization, texel-buffer, descriptor and texture fixes | Newer implementations | Keep upstream, except for explicitly retained fork additions |
| ZIP local-path separator correction | Upstream now validates local ZIP metadata before accepting separators | Use its general reader; retain the fork entry point as a delegate |
| Unreal version 1 shader archive | Upstream added the same format | Keep one reader and the fork's strict decoded-size, expansion, record and trailing-data checks |
| Unreal allocator slot 17 | Upstream calls the shared layout UE4.20 | Use one layout, with UE4.24 as an alias; keep all registered build gates |

This does not enable extensions merely because an alias name is available: a genuine
Vulkan 1.1 physical device remains unsupported by the final fork state. The reverted
classic-rendering path is not an equivalent of a 1.1 loader with a 1.3 custom driver.
No driver-name gate or unverified device-feature override is introduced.

Metroid Dread and Super Mario Odyssey are the requested device regression cases.
The integration has no connected phone or game dumps for those runs. Initialization
and dispatch fixtures test loader versions, device rejection and every required
missing entry point; they do not establish correct presentation or gameplay on
Adreno. The previously reported black-screen fix is preserved, not newly confirmed.

## FighterZ

See [the profile note](../dm/games/0100A250097F0000/README.md#fork-version-0150-and-integration).
Both original table sets remain separate under `versions/`. The active index uses
the existing version-tag, absent-key and optional-pair mechanisms. Source metadata
checks recover exactly 10,679 base keys and 12,545 update keys, and reject a missing
same-version key. Both original main Build IDs remain registered. Real Prepare,
native library loading and gameplay of these two dumps remain untested here.

## Shader libraries

The official update moves `DMSH_VK_CHAIN` from `c1eff1d2d8c1` to `67daf7a35f16`;
`DMSH_VK_ABI` remains `288a138fa7d1`, and the translator's `DMSH_CHAIN` is unchanged.
Official compatible-ABI fallback can keep an existing library playable while its
normal shader update runs. No compatibility row is invented and no hash/version
is forced. A chain update is not proof that every game's full extraction must run.

FighterZ needs Prepare because its profile inputs now describe both versions with
version provenance and current package grouping. Other unchanged experimental
profile inputs retain their existing compatibility gates; scanner changes alone
do not invalidate already validated local libraries. A new library may require
translation under the official chain without requiring a complete RomFS rescan.

## Validation limits

Relevant parser, multiversion, documentation, API31 source/JVM and Vulkan dispatch
checks run locally. Broad Python-suite failures are compared with the unmodified
official tree. Platform-only host/Metal tests cannot establish Android behavior.
Android lint, NDK/prebuilt symbol auditing and actual APK compilation require the
SDK/stage or the branch's Android 12 workflow. No phone frame times, memory peaks,
system-driver/Turnip gameplay parity, or Black Flag shadow correction are claimed.

## Full Android launcher compile

The real Android SDK 36 platform jar type-checks all 531 main/on-device/vendor Java
sources on the Android 12 base. The generated resource IDs and BuildConfig values
are compile-only stand-ins; this is not an APK/resource-link or device test.
This found the standalone DLC import call that predates the upstream FileChoice
argument. It now passes FileChoice.ALL after validating the selected DLC-only
inputs, and the branch workflow runs the full launcher compile before its APK task.
The initial Android 12/Crysis runs predate this correction and are superseded by
one explicitly authorized replacement build of each final branch.
