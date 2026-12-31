# Development

Building, testing and changing the app, its games and its kits. How a change gets in: [CONTRIBUTING.md](../../CONTRIBUTING.md).

| Page | Covers |
|---|---|
| [NEW-GAME.md](NEW-GAME.md) | A Switch 1 game with no profile yet: from the survey to a profile that builds and plays |
| [FPS-METHODS.md](FPS-METHODS.md) | The methods games with FPS support use, and which profile rows each takes |
| [BUILD-KITS.md](BUILD-KITS.md) | Build kits and mod kits: what a kit holds, its versions, signing, and making and checking kits |
| [BUILDER.md](BUILDER.md) | Building a game on a computer: Peanuts Native Builder on Windows, the script on macOS and Linux |
| [INCREMENTAL-BUILD.md](INCREMENTAL-BUILD.md) | A build that takes what it can from earlier builds of the same game |
| [NSP-DIRECT.md](NSP-DIRECT.md) | Building and playing straight from NSP or XCI dumps |
| [PACK-UPGRADE.md](PACK-UPGRADE.md) | What happens to a built game when the app's tools change |
| [UPDATES.md](UPDATES.md) | How the app finds, downloads and installs its own newer version |
| [CONTROL.md](CONTROL.md) | Driving the app from a computer over adb, for tests and scripts |
| [SESSION-REPORT.md](SESSION-REPORT.md) | The session report: a game session's numbers, from the quick menu or with adb, as a test build's evidence |
| [HOME.md](HOME.md) | How Home looks, moves and answers |
| [DESIGN-library.md](DESIGN-library.md) | The library flow: first run, the game folder, the library |
| [development.md](development.md) | The engine's developer guide: building, the packing script's options, running games on the Mac, the regression harness, default gates |
| [android/README.md](../../android/README.md) | The Android part: the launcher, the host, building the APK, GPU drivers |
| [android/ANDROID11.md](android/ANDROID11.md) | Experimental API 30 support, automated checks and Snapdragon 855 device validation |
| [android/TESTING.md](android/TESTING.md) | Testing on a device: installing, logs, switches, saves |
| [android/SHADERS.md](android/SHADERS.md) | The game's shaders as SPIR-V on Vulkan: translation, versions, the library |
| [android/NUP.md](android/NUP.md) | Playing and building straight from one `.nup` file |
| [android/PORTING.md](android/PORTING.md) | The host's Android port: what is Apple-bound and what replaces it |
| [android/FRONTENDS.md](android/FRONTENDS.md) | Starting a game from an emulator frontend |

## Fork validation records

- [bioshock-remastered-2026-12-10](audits/bioshock-remastered-2026-12-10.md)
- [catalog-metadata-validation](audits/catalog-metadata-validation.md)
- [command-memory-validation](audits/command-memory-validation.md)
- [fork-consolidation](audits/fork-consolidation.md)
- [GRID Autosport audit and follow-ups](audits/grid-autosport-2026-12-10.md)
- [memory-audit-20261129](audits/memory-audit-20261129.md)
- [stable-launcher-validation](audits/stable-launcher-validation.md)
- [xenoverse2-bringup](audits/xenoverse2-bringup.md)

- [Shader split memory](SHADER-SPLIT-MEMORY.md)

- [Selective upstream 0.2.0 integration](audits/upstream-0.2.0-integration.md)
