# BioShock Remastered (0100AD10102B2000)

## Current status

Android support covers update 1.0.2 (v65536), main build `d89ffaa2062e373d914d04bb73ca6c6f` and SDK build `ad3fdfbd62a5f4b082d385ffe420d440`. Base v0 is not registered. The owner reported that first-run legal pages, gameplay, corrected geometry and saving work on Moto G100. Those reports are retained as device evidence; they are not new device tests from the review.

The profile defaults to 30 FPS and offers Game owned and experimental 60 FPS. Gameplay speed, physics and cutscenes at 60 FPS still need device validation. The [technical review](../../../peanuts-docs/development/audits/bioshock-remastered-2026-12-10.md) records the inspected revisions, tests and remaining limits.

## Prepare and shaders

The profile comes from [nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100AD10102B2000/). Its v13 `shadercache.nx` contains 5,557 zlib blocks and 182,079,141 decoded bytes. NVN graphics records can cross blocks. The parser bounds every block, rejects incomplete streams and trailing bytes, and checks the NVN control/code pair. It retains the existing shader-key and duplicate validation.

**Resolved:** the original Moto G100 full scan found 20,427 unique shaders but failed on 366 legacy UE3 package summaries (versions 139, 141 and 142). The registered main build without DLC now scans the verified root cache and main, requiring exactly 20,419 cache keys plus eight main keys. Other builds, titles and DLC keep the existing scanner behavior. No unreadable-source guard was removed. Do not replace this with an unrestricted UE package scan.

The recovered Android log from 2026-12-06 loaded 20,427 shaders and 22,243 SPIR-V modules from a 64.0 MB library. The review had no original shadercache, ExeFS or library bytes to rebuild or independently run `spirv-val` on every module. No generated tables or shader binaries are committed here. Prepare derives them from the installed update.

## Offline HTML applet

**Resolved on the reported device path:** the first launch needs two legal pages. `ShowOfflineHtmlPage` previously returned failure. The Android implementation reads the argument's document-path TLV (type 6), waits for the real local page and returns the SDK's reason/URL ABI. A page calling `window.close()` returns reason 4. The game writes its own `FirstRun.nx`; the host does not create a consent save.

Direct NSP/XCI input selects HtmlDocument by CNMT type 4 and program index zero, validates its content type/size, and uses the checked BKTR reader with the matching base. The recovered device log confirms update HtmlDocument encryption 4 (BKTR), section zero and hash type 3. The WebView serves a synthetic local HTTPS origin, checks path containment, denies external requests and holds guest input while open. Same-origin embedded legal documents are allowed. Controller/Gamepad polling, keyboard fallback and touch support preserve the page's own handlers.

**Open:** `.nup` does not carry HtmlDocument storage, asynchronous `OfflineWebSession` and callback-URL reason 3 are not implemented, and not every browser applet behavior is supported. Existing extracted HTML folders and the tested direct-input path are available. A failed page does not count as acceptance. The existing 250 ms failure retry throttle is a workaround for the guest's retry loop; it is outside normal gameplay.

## Occlusion and popping

**Resolved by owner report:** the earlier gameplay investigation recorded zero samples-passed resets, no Vulkan queries and 53.5-263.6 reports/frame returning constant 1. Changing PSO and barrier switches did not resolve disappearing geometry. BioShock does not enable the profile's `render_cond` path.

Commit `37728880` starts cumulative counting at the first samples-passed report when no explicit reset was recorded. Subsequent reports accumulate; an explicit reset still establishes a new zero. Query results land after the submission fence, and the counter is published before its completion timestamp with release ordering. Commit `2d6ad710` added synthetic regression coverage. The review additionally checks ring wrap, unavailable results and driver errors without changing the replay implementation.

The first observed report defines a baseline; samples before it are not reconstructed. A missing GPU/query capability retains the existing conservative fallback. Conditional rendering behavior, ring capacity and query precision selection are preserved. This is a shared NVN/Vulkan semantic fix, not a BioShock visibility override. The original gameplay log cited by the investigation was not recoverable during this review; the recorded measurements above are historical, not a fresh trace.

## Memory and frame rate

Keep the upstream memory survey: 4 GiB reservation, 256 MiB alias region, 256 MiB stack region, app pool `0xCD500000`, no system-resource reservation. The recovered Android log reports a 3.14 GB heap and 3.25 GB heap region. Reserved/mapped bytes are not measured process RSS or a leak. No game-specific texture, buffer, heap or barrier override is justified by the available evidence.

Commit `83bcb891` adds the exact-build float target at the pointer stored at `MAIN+0x29B4BA0`, offset zero, matching [FPSLocker Warehouse v4](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100AD10102B2000/D89FFAA2062E373D.yaml). It uses the existing presentation interval override and host limiter. It does not patch the game clock. Game owned bypasses these writes and interval override after restart; 30 FPS remains the default.

Current nxnative uses shared display pacing and reports a matched opening sample of 270 versus 540 displayed frames in nine seconds at 30/60, with similar progress to the ocean (commit `7177eaf6`). That is evidence for its Mac opening sequence, not a complete Android logic validation or an instruction to change the fork's validated default.

## Catalogue integration

**Resolved in review:** adding this source-built profile to the default release-kit catalogue failed the release list, shader-map and kit-history checks. Keep the stable `nxGames` list intact and append BioShock to APKs whenever its source profile is present. This preserves BioShock in the signed test APK without inventing generated shader tables or a release-kit digest. The FPS patch index is regenerated from the profile. Shader inputs and both shader-chain versions are unchanged by the review.
