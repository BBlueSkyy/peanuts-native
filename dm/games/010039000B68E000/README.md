<!-- PEANUTS: Android game support. -->
# MY HERO ONE'S JUSTICE

## Status

Playable on Android with TurnipZ 0.3.0.
Native 60 fps and experimental engine-controlled 30 fps
have been tested.

The 30 fps mode depends on shared-base Unreal console
variable detection for t.MaxFPS (PR #1009).

- 7,846 shaders translated successfully.
- 14,814 SPIR-V modules validated.

## Tested on

- POCO Pad X1.
- Snapdragon 7+ Gen 3, 8 GB RAM.
- Android 16.
- TurnipZ 0.3.0.

### Runtime validation

| Metric | 30 fps mode | 60 fps mode |
| --- | ---: | ---: |
| Runtime duration | 3m 53s | 3m 26s |
| Median sampled FPS | 30.0 | 53.15 |
| Measured game speed | 96% | 91% |
| Samples below 90% game speed | Not reported | 12/39 |
| Interval median frame time | 33.05-33.82 ms | 16.52-18.63 ms |
| Slowest recorded frame | 2003.31 ms | 2069.45 ms |
| Recorded frames | 6,421 | 10,503 |
| Pipeline keys | 242 | 254 |

Runtime logs and pipeline keys were collected for both modes.
The 30 fps mode was more stable on the tested device.
The 30 fps mode is the recommended default.
The optional 60 fps mode does not consistently maintain full game speed on the tested device.
Sustained 60 fps is not claimed.

### Targeted shader split

Tested on POCO Pad X1 using native Termux, with two workers.

| Split | Time |
| --- | ---: |
| Full | 44.313 s |
| Targeted | 46.774 s |

Only 2 of 23 RomFS files contain the profile's shaders.
All four shader tables match byte for byte.
The targeted split completed without fallback.
No speed improvement was observed in this measurement.

## Builds

- Title ID: `010039000B68E000`.
- Switch update: 1.0.3 (v196608).
- Engine: Unreal Engine 4.
- Main build ID: `e6c20e29986a8b4d0c60b6c711986652`.
- Android experimental validation build: `b778b921ec31`.

## Open

- Runtime validation with the final implementation of PR #1009
  remains pending.
- Qualcomm system Vulkan driver was previously playable but
  crashed in the latest test.
- Occasional frame-rate drops remain.
- Full story completion, DLC, iOS and dual-screen companions
  have not been tested.

## Fork integration

Imported from [codetz7's PR #1010](https://github.com/igawa6/peanuts-native/pull/1010), preserving the eight original table blobs, and adapted [PR #1009](https://github.com/igawa6/peanuts-native/pull/1009). The shared-base CVar fallback is enabled only by an explicit profile row matching the main build ID; it exports the selected CVar only when the detector returns the reviewed address (0x60b7bf0) inside writable data/BSS. Other profiles retain the original detector. The original author's tests were on Android 16, not Android 12. This fork has not yet validated Prepare, rewriting the actual NSO, DLCs or gameplay. The base version is not registered. The experimental APK includes this title only on its feature branch.
