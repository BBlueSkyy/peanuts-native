# Dragon Ball Xenoverse 2 Android bring-up (experimental)

Title ID: `010078D000F88000`. The [nxnative profile](https://github.com/seedds/nxnative/tree/9b4a502b38a5258d4d00e2a1087dee525c16568e/dm/games/010078D000F88000) registers update 1.26.01 (v2621440), main build d3b3f636a2bf3628ba644e9242991265, SDK 10.4.1, NVN. Mac gameplay was reported there, not Android.

This change ports the EMZ decoder from nxnative to the Peanuts CPK and loose-file scanning paths, preserving the existing BNSH reader and expansion checks. It does not register the title or ship a game profile yet: the source repository does not publish the four generated shader tables.

Next validation: use a locally owned base and matching update to regenerate the four tables; upstream reported 8,014 unique shaders (3,963 from main and 4,051 from CPK members). Compare actual counts and missing keys, check runtime profile, then test Prepare and gameplay at stock pacing on Android 12 / Adreno 650. No FPS patches or driver-specific workarounds are included.
