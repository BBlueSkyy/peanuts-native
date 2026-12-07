# BioShock Remastered (0100AD10102B2000) — experimental Android Prepare

Source profile: [nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100AD10102B2000/), update v65536 (1.0.2), SDK 9, NVN, Unreal Engine 3. The upstream Mac tests reach the opening ocean. This is not evidence of Android gameplay.

## Scope

* Port the registered build IDs and memory survey unchanged; memory is not yet measured on Android.
* Keep stock game pacing, normally 30 FPS. No executable patches or 60 FPS override.
* Recognize the v13 shadercache.nx file with bounded, strict zlib decoding. Records can straddle block boundaries. The original profile reports 5,557 blocks, 182,079,141 decoded bytes, 20,419 distinct cache shader keys and eight main shaders (20,427 total).
* Full scan: no generated shader table or shader binary is published here. Prepare must derive them from the user's installed 1.0.2. The expected count is a diagnostic target, not a claim of local verification.
* Do not import Mac-specific pipeline manifests or modify the existing heap, Vulkan or Android compatibility code.

## Known blockers and validation

The source profile uses a real HTML applet for two first-run legal pages. Its JavaScript window.close() returns exit reason 4; the game writes its own FirstRun.nx afterward. Peanuts' dm/host/hle_offline.c currently returns RES_FAIL from ShowOfflineHtmlPage. This port does not fake acceptance or alter save files. A real local HTML applet (including HtmlDocument extraction and correct return ABI), or a user's legitimately created existing save, must be investigated before claiming first-run gameplay.

The Android shader count, SPIR-V translation, memory behavior, applet and gameplay are unverified. The base v0 is not registered. Synthetic tests cover the cache format without game files. If actual Prepare differs, collect the split/Prepare log and the update's shadercache.nx and ExeFS (main/sdk) if needed, not the entire RomFS.

## Moto G100 Prepare report (2026-12-06)

APK fd46f57f1255 rewrote main and sdk successfully and a full scan of 665 files found exactly 20,427 distinct shaders. The strict full-scan guard then failed on 366 legacy UE package summaries (versions 139, 141, 142), including core.u, maps and audio packages. No SPIR-V translation started. The registered 1.0.2 main build now uses the upstream-documented inventory (root shadercache.nx and main), requiring exactly 20,419 cache and eight main keys before publishing. Other titles, builds and DLC retain their existing scan behavior. The original full-source integrity validation and unreadable shader-source guard remain in place. No change to applet or gameplay status.

## Offline HTML applet bring-up (Android)

Moto G100 launch after the shader-inventory fix reaches nnMain, Vulkan and audio, then loops at ShowOfflineHtmlPage. The experimental Android bridge implements the synchronous applet ABI from nxnative (TLV 6, exit reason and empty last-URL fields), with input held during the page. For direct NSP/XCI, the launcher extracts the requested local HtmlDocument from the selected base/update CNMT into a private temporary directory, checking its section and bounds. It serves only that directory through a synthetic local WebView origin; external navigation/requests are blocked, file/content access disabled, and no JavaScript-to-native object is exposed. The actual document calls window.close() after user interaction to return reason 4. No save is manufactured. The older asynchronous OfflineWebSession API, callback URL exit reason 3, compressed/patched HtmlDocument and .nup HTML storage are not implemented by this change. Existing extracted HTML folders can also be used. Shader Prepare outputs are unchanged; no manual extraction required for the tested direct NSP layout if the HtmlDocument is readable. Android WebView rendering and the real HTML/SDK ABI remain to be tested on device.

### HtmlDocument extraction follow-up

The device reached the offline applet but reported invalid or unsupported HtmlDocument b41d76b8170568c244037ac478bb7888. The earlier error collapsed content type, size, encryption and integrity failures. As in nxnative's nx_extract --html, use the matching CNMT HtmlDocument (type 4, index zero) for BKTR updates, not a LegalInformation NCA, and verify the patched section. Report the specific failure without overwriting the reader's diagnostic. Multiple index-zero HTML records are rejected as ambiguous. The actual NCA encryption/section layout has not been inspected; BKTR is a hypothesis until device validation. No shader or save changes.

### Local embedded legal text

Moto G100 log 2026-12-06 20:05 confirms HtmlDocument b41d76b8170568c244037ac478bb7888.nca, update v65536, section 0, encryption 4 (BKTR), hash 3. The verified extraction now opens legalterms.htdocs/termsofservice.html. Chromium reports that the page's embedded legalterms.htdocs/lang/eula_termsofservice/eula_termsofservice_en.html is blocked by object-src 'none'. Allow same-origin object/frame loads only, retaining the local file containment, request interception, and external navigation denial. Enable wide viewport/overview and zoom to fit the original layout. No automatic consent or save changes. Rendering the complete text and closing both pages remain device validation tasks.

### Offline applet input follow-up

The 22-second device recording shows readable EULA text scrolling, but no successful applet exit. The dialog clipped the page's lower region and the Android implementation lacked keyboard event dispatch for custom HTML controls. Behavioral references: Yuzu's desktop web input dispatch, Eden's Qt web applet, nxnative's documented reason 4 and browser input behavior. Implemented independently in the existing Android frontend: a dedicated full-screen dialog with explicit D-pad/A/B controls, DOM keyboard events with legacy key codes, focus traversal, touch handling for custom controls, optional local button font, and close/input diagnostics. Native A triggers the document's handlers, not acceptance or a forced exit. No external emulator code copied in this change; earlier implementation history unchanged. The actual legal HTML source and device log for this recording were not supplied, so the input diagnosis is provisional. Test both pages and verify the game's own save and gameplay before merge.

### Browser Gamepad API follow-up

User reports that the full-screen applet's virtual A still does not close the terms page. The current bridge has keyboard and DOM click delivery but no navigator.getGamepads implementation. The nxnative profile documents BUTTON_CONFIRM_INDEX = 1 in the legal pages, which suggests standard Gamepad polling, though the actual page source and fresh device log are not yet available. Add an independent virtual standard-mapped Gamepad with a stable connected object and 240 ms button pulses, route polled pages through that interface instead of duplicate keyboard/click events, retain the existing fallback for non-polling pages, keep WebView focus when native controls are tapped, and log polling and close navigation. Never force a close or consent. Device validation required.

### Gameplay: missing/intermittent geometry, counter investigation

Device log 0100AD10102B2000-20261206-210921 has 23 occlusion-stat windows with zero samples-passed resets, zero queries begun, and 53.5–263.6 reports/frame all returning constant 1, despite precise Vulkan query support. User reports disabling asynchronous PSOs and conservative barrier settings did not fix flickering. The profile does not enable render_cond; no conditional-rendering warning is present in that log. The old Vulkan implementation started counting only at ResetCounter. The upstream nxnative Metal documentation describes the same no-reset cumulative report pattern in Red Dead Redemption, and upstream commit 6c97e16fa63315534a28ccbfd42008b3d4f9b228 documents a separate timestamp-publication race in an Unreal game. Implemented independently: start counting at the first samples-passed report (zero baseline; all subsequent reports accumulate, resets still zero), and publish the counter before timestamp via release ordering. Existing no-GPU fallback, conditional evaluation and query-ring behavior retained. Exact pre-first-report count is not reconstructed; per-report delta semantics are the target. No profile-only override, shader rebuild, or external code copied. Actual BioShock CPU consumption and visual cause are still unconfirmed; validate query statistics and gameplay with a new log.

### Selectable Android 30/60 FPS (experimental)

Moto G100 user confirmed the prior cumulative-occlusion fixes, stock gameplay with no extra environment, and saving. The new Android timing profile keeps 30 FPS as its profile default and offers Game owned, 30, and 60. MasaGratoR's [FPSLocker Warehouse v4 configuration](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100AD10102B2000/D89FFAA2062E373D.yaml) identifies the dynamic-resolution FPS target as a float at the pointer stored at MAIN+0x29B4BA0 (offset zero). Use the existing typed, exact-build memory-row evaluator and the existing Android FPSLocker interval override, rather than applying unverified IPS instruction replacements or modifying the game clock. Game owned bypasses those writes and interval override after restart. The original NSO was not available for independent inspection; offset is from the matching published configuration, and 60 FPS/game speed/movie behavior remain to be tested on device. No shader changes.
