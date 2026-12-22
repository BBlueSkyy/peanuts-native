# Kao the Kangaroo
<!-- games table row: sdk=12.3.11 | engine=Unreal Engine 4, FMOD -->

## Status

On AYN Thor with Turnip 27.0.0-R2, 1.5 reaches Walt's Dojo. The 60 fps run crossed the broken bridge and opened the chest off the side path. The level timer showed 30:03 and 113 coins. Later levels and the add-on costumes remain untested.

## Builds

Update 1.5 (v327680) uses Unreal Engine 4, FMOD and NVN. The NPDM declares a 39-bit address space and 80 MiB of system resource memory. The game requests 62 GiB near the start of the alias region, so the profile gives it 64 GiB.

## Add-ons

The base and update contain 19,389 unique shaders. Summer Drip shares all 163 of its keys with the game. VIP and Yooka X Kao each add 22 optional keys. Android Prepare found 19,433 shaders with all three installed and the add-on reader from #2966. None failed or went missing.

## Picture and frame rate

With asynchronous pipelines the title menu showed a near-white background on a cold start. With synchronous pipelines the village and windmill rendered at both 30 and 60 fps. Compiling pipelines on demand can stall the first visit to a scene.

The game runs at 30 fps by default. The optional 60 fps mode uses the host's Unreal sync interval control on both the game and render threads. The level timer advanced from 15:52 to 19:40 in about 228 seconds of unpaused play.

## Language

With DM_LANG=pl the menus, tutorial signs and subtitles appeared in Polish. The game's language list omits Polish, so the launcher's automatic choice may fall back to English.

## Tested on

AYN Thor, Snapdragon 8 Gen 2, Adreno 740, Android 13, 12 GB, Turnip 27.0.0-R2. The 30 fps smoke averaged 29.57 fps from seconds 82 to 114. At 60 fps the display averaged 58.83 fps from first control to the final pause. Peak PSS was 3,372,163 KiB.

## Open

Three display gaps exceeded a second in the first four minutes. The longest was 8.05 seconds. The two audio outputs logged 135 and 229 ms of padding including startup. The system driver remains untested.


## Fork port: Android 12 experimental

Ported from igawa6/peanuts-native PR #3150 (`2e60f8d25d7238ae9bd0ae3187158a1721ad395f`) onto fork main `6d6319c1b26b9ad1d08eadb901c65442ae861039`, containing the exact v0.2.2-1 integration through PR #32 and the validated Spyro merge. The official root `games/` and `packer/` paths are adapted to this fork's `dm/games/` and `dm/gfx/tools/`. No newer upstream release or broad architecture change is imported. The original 1.5 shader tables remain byte-identical under `versions/v327680/` (optional keys and smoke evidence remain at the profile root). No game extraction or shader translation is repeated.

Updates 1.3/v196608 and 1.5/v327680 are registered. `require_base_update v196608 v327680` requires the base plus the selected exact update; it accepts neither base-only nor an update without its base/effective RomFS. The existing single-update policy is unchanged for other profiles. Package/recommended build remains v327680; owning 1.5 is not required to prepare 1.3. DLCs remain optional. The 1.5 inventory retains its 19,389 mandatory and 44 optional keys (22 VIP, 22 Yooka X Kao); Summer Drip adds no unique key.

The `recommend any pso_async=off` row selects synchronous graphics pipelines for Kao, preserving the official cold-start rendering fix. Other profiles keep their own defaults and asynchronous pipelines remain available globally. Existing user overrides remain possible, as upstream; turning background pipelines back on can reproduce the white scenery. `fps_target 30` and `fps_modes 30,60` retain the existing Unreal limiter/sync-interval implementation, which writes both game/render values. No speed or graphics hack is added. The additional OpenGL PR #3147 mentioned in the author's test setup is unrelated to this NVN profile and is not imported.

PR #2966 (`c2b6c3ff9ebf5d9ab2a0e00725a4231a145411b9`) is adapted selectively: build-only `ue_dlc_shaders on` enables decoding supplied Unreal add-on roots with the selected executable. It is set only for Kao. Decoded records retain their add-on index; duplicate base keys retain their main-game source. Source-identified caches include root, sizes and nanosecond mtimes of pak/utoc/ucas files. These stronger stamps are enabled only for this opt-in; legacy cache identity and the behavior of other games are retained. A DLC with no live archive, including a deletion-only patch, contributes no shaders; main-game archive failures and genuine decoding errors stay strict. The fork already discovers independent DLC roots in direct inputs, folders and NUPs, so discovery is reused rather than duplicated. Its disk-backed split and completed-scan recovery remain intact.

The build is Peanuts Kao Experimental (`dev.nxnative.android.peanutsexperimental`), minSdk 31, version 0.2.2, signed with the existing permanent key. Main's consolidated identity, saves, configurations and original virtual controls are preserved. Kao is added to this build's game list only when the Experimental lane is selected. The signed APK check requires the actual runtime profile, source policy, dependency code and complete optional-shader tables.

AYN Thor evidence above is upstream evidence, not a Moto G100 result. Moto G100 / Android 12 / Adreno 650 / Turnip validation remains pending: base + update without DLC, optional DLC subsets, cold-cache menu/scenery, opening gameplay, saves/controls, and optional 60 fps timing. Synchronous compiles can stall first visits; no FPS improvement or driver coverage on this phone is inferred.


## Update 1.3 inventory

The user's already extracted 1.3 files identify main `f5b7b4175e432e46f25ccd6c2b8bcb37`, subsdk0 `cb21178ea9cc4990e78d0dcf1881f1eb` and sdk `8ccebca02b2d89f3250b33e19a8ea803`. These fingerprints are reused from the earlier extraction, without requesting another ExeFS or full PAK dump. FPS control continues to discover Unreal variables during rewriting; no hardcoded 1.5 code offset is copied to 1.3.

The two supplied plaintext shader archives contain 1,691 global and 17,776 Kao records. Their 19,467 LZ4 records were decoded and structurally validated, giving 19,321 unique keys: 748 compute, 56 geometry, 15,066 pixel and 3,451 vertex. The report hashes for the global and main archives were checked before reading. This is archive decompression and inventory comparison, not shader translation.

There are 19,211 keys shared with 1.5. Only 110 keys are new to 1.3 (108 pixel, two vertex); 178 mandatory keys belong only to 1.5. The 44 optional DLC keys are retained from the official 1.5 inventory. The combined map therefore holds 19,543 unique keys. Compute facts are unchanged. Sources tagged `/v196608/` or `/v327680/` identify the update-exclusive mandatory keys; the existing version-absence handling requires shared/active-build keys while permitting keys exclusive to another registered build to be absent. Per-build source tables live under `versions/`, preventing targeted scans from borrowing another update's archive offsets.

`ue_shader_duplicates last` is a Kao-only opt-in matching the official archive source policy. All copies are still checked, then the last verified UE archive occurrence is retained. Two shared keys occur in both the global and Kao libraries; this keeps their package groups consistent across the registered versions. Other games keep their existing duplicate handling and main-source fixes.

The Experimental workflow checks both registered fingerprints/policies, the 19,321-key 1.3 snapshot, the 19,433-key 1.5 snapshot and their exact 19,543-key union inside the signed APK. Host validation does not establish gameplay: 1.3 remains pending Moto G100 / Android 12 / Adreno 650 / Turnip tests, including cold-cache scenery, saves/controls, optional 60 FPS timing and any installed DLCs. No 1.3 DLC extraction was supplied, so the original 1.5 DLC evidence must not be treated as a 1.3 costume test.


## Android required-update selection fix

The first multi-update APK serialized `v196608 v327680` correctly, but GameSheet still compared it as one update string and DumpLayout accepted only one numeric version. This blocked Build even though the library showed 1.3 as supported. Both Android consumers now use the same exact-token parser; the requirement is base plus either registered update, and malformed policies stay blocked.

Prepare, resumed jobs and Play preserve the selected registered update when both are installed. Each strict update's executable IDs must match that same build row; a renamed update, missing base, missing update data, wrong main/SDK or a stale job cannot bypass the policy through Try anyway. Folder, raw NUP and direct-input fixtures cover these cases while retaining the previous single-update behavior. The packer also carries the selected update into its module-ID validation; CLI tests for both Kao updates and Spyro catch a missing-local failure from the earlier extraction of this policy into a helper. The actual Build-page validation method is also exercised on the JVM with the policy from the reported screen. Shader tables, pipeline defaults, FPS settings, original controls, saves and signing are unchanged by this fix. Device confirmation of Build/Prepare is still pending.
