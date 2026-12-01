# Assassin's Creed: The Rebel Collection (`010044700DEB0000`)

Experimental Android bring-up for Black Flag; not a registered or release-supported profile. `game.tsv.in` records the known identity only. Base v0 (1.0.0), SDK 8.2.0, Anvil/Scimitar, NVN. No Android run or shader compilation has been performed.

## Evidence

- [nxnative #1248](https://github.com/seedds/nxnative/issues/1248): the collection launcher calls `nn::oe::ExecuteProgram` with index 0 and a launch parameter beginning `/launcher:off`. The operation must not return; the guest executes UDF if it does. Black Flag needs same-program relaunch with the parameter preserved, not a patch that skips the UDF. Rogue remains outside this bring-up.
- [nxnative #1378](https://github.com/seedds/nxnative/issues/1378): a local Mac/Metal candidate scanned 147,601 shader keys after bounded Scimitar v27 Forge/LZO1X extraction. Two observed vertex/fragment pairs required output padding at location 3. Opening ship combat was reached; the full campaign was not tested. The local profile and exact pair keys were not published in the report.
- [nxnative shared archive reader and padding](https://github.com/seedds/nxnative/commit/5e907fb80): upstream subsequently added shared Scimitar handling. Its maintainer explicitly requested a separate Rebel Collection retest.

## Android prerequisites

1. Survey the user's base dump using `scripts/build_ipa_from_nsp.py --survey-only`: record actual module build IDs and imports, NPDM memory requirements, and RomFS paths. Complete the generated provisional profile using verified facts, then register it as `game.tsv` and add its row to the games table.
2. Audit and adapt the shared Forge reader to the Android preparation path, including bounded version-1 and version-2 chunk lengths, LZO decoding, and deduplication. Generate shader tables from the local dump; do not commit game assets or binaries.
3. Implement the non-returning index-0 relaunch with parameter and previous-program state in the Android lifecycle. The current fork's `hle_oe.c` logs and returns for ExecuteProgram; do not declare support until the launcher transition works.
4. Validate SPIR-V and test the launcher and opening ship fight on Android 12, using system and Turnip drivers. Capture missing keys or interface mismatches before adding per-game pair rows. Keep Rogue and full multiprogram support separate.

The seed is deliberately inactive: a guessed module list, memory configuration or build ID would override the existing survey-driven preparation with unverified values.
