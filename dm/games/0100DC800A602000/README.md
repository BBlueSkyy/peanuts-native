# GRID Autosport (0100DC800A602000)

Experimental Android bring-up; not device validated. Source reference: [NXNative profile](https://github.com/seedds/nxnative/tree/main/dm/games/0100DC800A602000). Both supplied ExeFS and NPDMs were inspected by `profile_guess.py`.

| Build | SDK | Offline shader keys | Variation pairs |
|---|---|---:|---:|
| 1.4RC9 (v0) | 8.2.0 | 819 | 628 |
| 1.10.1_70328 (v655360) | 15.3.2 | 822 | 630 |
| Union | — | 1641 | 1258 |

The official `shader_split.py` generated all four tables from the provided cache and specifications files and main NSOs. The union has disjoint keys; the later build is source-tagged. These are survey tables, not full-ROMFS coverage. `shader_scan full` builds a private profile from the installed version and all available RomFS files, without restricting the Vulkan library to the survey. Both builds declare zero system resource, and the profile guess agrees with the upstream 4 GiB reservation, 256 MiB alias and stack regions and 3285 MiB application pool. Actual heap allocation on Android remains unverified.

## Remaining validation

- Both main modules contain complete GLSL sources and import glslcCompile. The static split reports no captured runtime GLSLC outputs. NXNative records 828 stages with additional captures on the update. The existing Android automatic capture detector needs known `/glslc_capture/` keys, which are not available here. Do not fabricate keys or assume runtime coverage. A device capture/rebuild path must be validated if new shaders are requested. Initial onboarding and inline keyboard behavior also require testing.
- The game already has native graphics/performance settings; the supplied specifications default to 30 FPS. No XML or executable patch is added. Test 30 FPS Graphics and the native Performance preset independently.
- SPIR-V translation/validation and Android 12 gameplay are not yet tested. No DLC support claim is made.
- The test workflow packages the title only on `feat/grid-autosport-support`; it is not added to the public release catalogue before gameplay validation.
