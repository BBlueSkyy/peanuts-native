# Assassin's Creed: The Rebel Collection (`010044700DEB0000`)

Experimental Android bring-up for Black Flag, base v0 (1.0.0), NintendoSDK 8.2.0, Anvil/Scimitar, NVN. Registered profile only; not release-supported. No Android run or shader compilation has been performed.

## Verified base dump survey

The two programs have separate NPDM identities and control metadata associations. The first program is the Black Flag executable, index 0 (`010044700DEB0000`); its RomFS index lists 120 files including 28 Forge archives, `DataNX.forge` and `videos/ac4bf_logo.bik`. The second program, index 1 (`010044700DEB0001`), has a different main build and an index of 11 files including `videos/acr_logo.bik` but no Forge archive. Do not treat it as another version of program 0. The control metadata displays 1.0.0 and 1.0 respectively.

Both ExeFS layouts have main, rtld and sdk only. The first main's NSO build ID begins `85f5d5ab6187f60289071e09d41163e2`; the shared SDK begins `3ae34e689d7a35f13cbf42bfd672af8b`. The second main begins `3def0e36aa8c659218c86f040cba74e0`. Both NPDMs specify ARM64 and zero system resource. The first main imports SetMemoryHeapSize, ExecuteProgram, TryPopLaunchParameter, named OpenDisplay and nvnBootstrapLoader. The initial memory configuration uses the non-VAM heap rule from profile_guess.py, not a runtime measurement. The supplied RomFS index contains paths only, no archive payloads.

## Evidence and remaining work

- [nxnative #1248](https://github.com/seedds/nxnative/issues/1248): the collection launcher calls `nn::oe::ExecuteProgram` with index 0 and a launch parameter beginning `/launcher:off`. The operation must not return; the guest executes UDF if it does. Black Flag needs same-program relaunch with the parameter preserved, not a patch that skips the UDF. The current fork's Android host still logs and returns. Full multiprogram support and Rogue remain separate work.
- [nxnative #1378](https://github.com/seedds/nxnative/issues/1378): a local Mac/Metal candidate scanned 147,601 shader keys after bounded Scimitar v27 Forge/LZO1X extraction. Two observed vertex/fragment pairs required output padding at location 3. Opening ship combat was reached; the full campaign was not tested. The exact pair keys were not published in the report.
- [nxnative shared reader](https://github.com/seedds/nxnative/commit/5e907fb80): adapt the archive-aware scanner to Android Prepare, including bounded version-1 and version-2 chunk lengths, LZO decoding and deduplication. A real Forge sample is needed to verify this title's layout; no shader tables have been fabricated.
- Validate rewrite, shader extraction, SPIR-V, launcher transition and opening gameplay on Android 12 with the system and Turnip drivers. Keep the title off the release list until tested.

## Forge reader validation

The supplied `DataNX_TitleScreen.forge` (2,424,832 bytes) is Scimitar v27. Its index has two entries, GlobalMetaFile and TitleScreen. The latter has two version-1 type-0 blocks containing 37 chunks (35 LZO1X, two stored), producing 240 and 1,167,764 bytes. Every compressed chunk was compared byte-for-byte against liblzo2 on Linux; all matched. No BNSH signature or NVN control magic was found in these decoded blocks. The standalone reader also passed 64 synthetic compression round-trips against liblzo2 and malformed-input and synthetic index checks. The version-2 chunk width is covered synthetically only; its real layout has not been verified. The Python decoder avoids a new native Android dependency; the 64 MiB decoded-block bound is conservative and may require review on larger archives.

The scanner now routes v27 archives through the bounded reader and existing scan_blob; direct loose-container offsets are disabled for Forge files. No shader map or pair rows have been generated from this sample. Full scanner integration, other archives, Android packaging, performance, and runtime remain untested. Next inspect DataNX_Intro.forge or DataNX.forge, including actual shader containers and version-2 headers. Android ExecuteProgram remains unresolved.

## Intro archive validation

The supplied DataNX_Intro.forge is 266,600,448 bytes with 5,643 index entries, 11,284 version-1 blocks, and 27,475 chunks (18,841 compressed, 8,634 stored). The Python LZO1X decoder from the preceding commit produced byte-identical output to liblzo2 for every compressed chunk. The complete reader with the increased cap decoded 555,697,907 bytes without errors; its largest block was 93,359,156 bytes, exceeding the old 64 MiB budget. Increase the provisional bound to 128 MiB and serialize Forge archive scans when the worker pool supplies a lock. Larger archives and version-2 real samples remain unverified.

An independent bounded BNSH survey validated all 7,575 containers, with 5,262 vertex and 2,313 pixel occurrences (3,972 and 1,871 unique keys respectively, 5,843 total). Every observed variation has one stage only. The scanner now labels standalone Forge vertex variations for the existing pixel-input cover while preserving genuine multi-stage variation labels; the full scanner and translator have not yet been run. This is a partial archive survey, not a complete shader map or runtime result. No shader binaries or extracted files are committed. Android relaunch, full-game extraction and SPIR-V validation remain pending.
