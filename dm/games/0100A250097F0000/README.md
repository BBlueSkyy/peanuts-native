<!-- PEANUTS begin: Android bring-up profile. -->

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.
# DRAGON BALL FIGHTERZ

## Status

On the release list from 0.1.10 (`peanuts/release-titles.txt`, so in the default APK), with no readiness row. <!-- PEANUTS: on the 0.1.10 release list -->

Playable offline on Android via the title screen's **Play offline** option. Title, opening movie, Offline Lobby, Training, and 1v1 Local Battle run at 60 FPS with no missing shaders or failed pipelines on Xiaomi POCO F7 (Snapdragon 8s Gen 4 / Adreno 825) with Mainline Turnip v32. Story Mode currently stalls on its "Now Loading" screen after the initial loading transition.

## Build and content

- Title `0100A250097F0000`, base version `1.0.0` (`v0`) only; later title updates are not yet profiled.
- Main `af996c8a822d1e8b902d91ed4019852d`, `subsdk0` (`NintendoSDK_movie`) `303578054faefc2198114b62e408c498`, `sdk` `e01ad5381c948c4ec3b0bb210b08d5c8`, Nintendo SDK 4, Unreal Engine 4.18 (Arc System Works RED) on NVN.
- `sys_resource = 0x0` and `mem_used = 0x8000000` accommodate the ~78 MB rewritten module and `.bss` footprint on a `0xCD500000` app pool. `tex_flush_upload` and `tex_dirty_upload` are enabled for UE4 CPU-written textures.
- `shader_split.py` extracts 10,679 shaders (7,858 pixel, 2,546 vertex, 272 compute, 3 geometry) and 2,546 vertex/pixel variation pairs from `RED/Content/Paks/pakchunk0-Switch.pak`.

## Device and drivers tested

- **Xiaomi POCO F7 (Snapdragon 8s Gen 4 / Adreno 825, 12 GB RAM) — Mainline Turnip v32 (`Mesa 26.3.0-devel`, `git-9c7e022677`):** Boots through the opening movie (`2,154` video frames decoded), Offline Lobby, and full 1v1 Local Battle / Training matches through KO and the victory results screen (`172` graphics + `6` compute pipelines built, `0` failed, `2,546` profile variation pairs prepared).
- **System driver:** Not tested.

## Network and offline behaviour

- **Offline play works without network connectivity:** The title menu offers a dedicated **Play offline** choice alongside **Play online** (an earlier draft noted offline mode as broken by mistake). Selecting **Play offline** enters the Offline Lobby directly without requiring Wi-Fi or online sign-in, giving access to Local Battle and Training.
- **Play online** requires Nintendo network services and is unsupported.

## Frame rate behaviour

- Runs at **59.9–60.1 FPS** (`16.6–16.7 ms` frame time, `6.1–7.3 ms` GPU busy) in menus, Offline Lobby, and 1v1 matches at the 60 FPS cap on POCO F7 with Mainline Turnip v32.

<!-- PEANUTS end -->

## Fork version 01.50 and integration

The fork also registers 01.50 (`v1703936`), main `39adb54619956c8e93d3a37777f32ece`,
with the same SDK and movie module IDs. Its original 12,545-key table and all original
metadata are preserved byte-for-byte in `versions/v1703936/`; the official base tables
are preserved in `versions/v0/`. These are source metadata, not shader libraries.

The active profile uses the existing multiversion mechanism: a joint index with
exclusive keys tagged by their source version, and version-specific optional pairs.
It selects 10,679 keys for v0 and 12,545 for v1703936. Only keys belonging exclusively
to the other version may be absent. Package names use the current `/RED/=red` grouping;
the translator keys and payload hashes are unchanged. Each Prepare still reads the
selected dump and produces its own input stamp and local library. Re-Prepare this
profile after upgrading: the merged inputs and official Vulkan chain differ.

Both builds keep the 4 GiB reservation, 256 MiB alias/stack regions, 0xCD500000 app
pool, zero system resource, and CPU-written texture flush/dirty uploads. The official
128 MiB module footprint allowance is retained. The snapshots record the prior values.

The upstream device results above apply to v0 only. Integration checks of table
selection, Build IDs, absent-key integrity, and pair filtering use source metadata;
neither dump has been prepared or played on a device in this integration session.

### Checking the preserved version metadata

Run `sh scripts/check_dbfz_metadata.sh` from a local source checkout with the
shader tools' Python dependencies installed. It checks both original snapshot
hashes, the exact Build IDs, version-specific key membership, pair selection
and rejection of a missing required shader. A failed check exits nonzero;
it never repairs tables by copying one version over the active merged index.
The old `publicar_dbfz.sh` path now forwards to this local check for existing
users. Its embedded 01.50-only payload and GitHub authentication, commit and
push operations have been retired. Neither entry point rewrites or publishes
metadata. No shader library is compiled or game dump read by this check.

### Earlier fork investigation

# DRAGON BALL FighterZ (`0100A250097F0000`)

Update 1.50 (v1703936) over the base game, SDK 4.5.0. Bandai Namco / Arc System Works on Unreal Engine
(pak version 11: the shaders are kept compressed in shader code archives, decoded by booting the game on
the Mac), NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The profile began as the NSP
script's provisional profile (the game has no hand-made one) and is kept here, with one class of work done
by hand: the character and UI textures draw black or in the wrong colours without `tex_flush_upload` /
`tex_dirty_upload` on (GitHub issue #1432). Everything else in the profile is still the survey's guess; the
memory values below were exercised on the Mac but not reasoned out against the game. SDK 4.5.0 is far older
than the SDK 16 the host's object and service sizes come from (D2R's SDK 12 converted to 16), so NVN/API
sizes are the SDK-4 shapes the survey found; nothing in this game has needed a host change keyed to it.

Status: plays on the Mac — the game boots, runs the menus, story mode and a versus battle at 60 fps with no
`[RED]` line, and the textures render correctly after the fix below. Not brought up on the iPhone: the two
texture keys act on the host the iOS app also builds from, so an IPA from this profile should carry the same
fix, but no iPhone has run it.

## What it needs

No `patches.py`: the modules run as built, with no cut.

| Setting | Where | Why |
|---|---|---|
| `tex_flush_upload on`, `tex_dirty_upload on` | [`game.tsv`](game.tsv) | the character and UI textures (DXT: `0x41` RGB_DXT1, `0x44` RGBA_DXT5, `0x45` DXT1_SRGB, `0x48` DXT5_SRGB; and 2D) are written by the CPU into **CPU_UNCACHED** pools (flags `0xe2`) after creation, with no `WriteTexels` and no flush; without both keys every such texture is GPU-only and reads stale (black blocks, wrong portraits, black story-mode cutscenes); see [Rendering](#rendering) |
| 4 GB guest block: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | the survey's Switch-1 4 GB layout, `main` setting a heap of at most the pool − 64 MB; the game runs with it on the Mac; see [Memory](#memory) |

## Memory

`main` declares 0 MB of system resource (`sys_resource 0x0`): `IsVirtualAddressMemoryEnabled` is false, as
on Horizon, and the game takes its heap from the 3.25 GB heap region. The provisional profile's 4 GB block
(the Switch-1 layout) served through a full play session on the Mac; the values were not checked against
`main`'s own `SetHeapSize`, so a hand-passed layout is still open.

## Rendering

The story-mode cutscenes and parts of the lobby and versus screens came out black or miscoloured, while the
game ran at a steady 60 fps with no `[RED]` line — a stale-texture problem, not a decode or pipeline one. A
DM_NVN_FZDIAG pass (a temporary per-texture print after `tex_from_storage` in `nvn_mtl.m`, since removed)
showed all 2,784 textures in pools with flags `0xe2` (CPU_UNCACHED | GPU_CACHED | SHADER_CODE | COMPRESSIBLE),
and every one `pkg=0` — none taken from its storage. Many of them, including the DXT character/UI textures and
a 1920×1080 R8 and a 960×540 RG8, held data in their storage (`nz=1`) yet were never uploaded: the game
writes them through the CPU into the uncached pool and never flushes, so the host filled each once
(`tex_init_fill`) or not at all and read it as a GPU texture.

`tex_flush_upload on` makes the host upload a texture from its pool storage at first use, and
`tex_dirty_upload on` re-uploads one whose pages the CPU wrote after creation. Both are the pair Final
Fantasy Tactics ([010038B015560000](../010038B015560000/README.md)), Tears of the Kingdom and ten other
profiles already set, for the same CPU-written-into-uncached-pool mechanism. Measured on the Mac after the
change: `packaged textures: first uploads` 0 → 2,590, `CPU-written textures alive` 0 → 941, `missed` 0; the
black and miscoloured scenes render correctly for a full play session.

## Files and shaders

- RomFS marked by `RED/Content/Paks/pakchunk0-Switch.pak`; `zip_store .mp4:.pak:.metallib`. The shaders are
  compressed inside the pak v11 shader code archives (2 paks) and decoded by booting the game on the Mac.
- Shaders: 12,545, split in 0:33. The Mac build compiles all 12,545 (about 4 minutes cold) and packs the app
  in about 10 minutes total.

## Build

`--platform mac-app`, `-l zh-Hans`, `--gpu g16s,g16g` (Apple M4). App 10.2 GB, 34 add-on contents embedded
(31 in the folder plus 3 licence-only from `DLC-UNLOCKER/`, whose title IDs do not overlap). DMG 9.2 GB,
`hdiutil verify` VALID.


## Peanuts Android experimental integration

Imported from EltonGu/nxnative PR seedds/nxnative#3396 (51a1240), MIT. Android shader extraction and gameplay are unverified. No host changes in this integration.

## Prepare regression, December 2026

The December 4 report reproduces the failure at global-cache offset `0x316` on
Android 12. Its current APK summary names `ab310bb09902`; the earlier successful
NUP extraction ran `c9b4cafb7477`. The latest report contains two attempts, with
10,436 keys in the targeted scan and 11,569 after the full scan. It stops before
translation, rather than crashing in the translator or exhausting memory.

Resolved in source: [headerless compute code in LSLG records](../../../peanuts-docs/reference/shaders.md#headerless-compute-code-in-lslg-records).
This was introduced by the consolidation's `674b5197` reader checks. The real
shader at `#UE316`, key `7b1787d81399d59b`, is headerless compute; the old check
rejects all 272 compute records in the recovered 1.50 corpus. Stopping that
member also loses later graphics shaders. The full-scan deficit is 976 keys:
272 compute, 3 geometry, 628 pixel and 73 vertex.

The targeted warnings are independent. Of the 10,626 keys common to both builds,
2,928 change their recorded location; 1,133 are first found in `pakchunk1-Switch.pak`
in 1.50. The joint map records their base location in `pakchunk0-Switch.pak`.
Prepare now takes file and member locations from the existing snapshot selected
by the main Build ID. Both original snapshots, the joint key set, grouping and
all integrity tables remain byte-identical. No incomplete extraction is accepted.

The existing scanner stamp resets split, translation and packaging when the reader
changes, preserving identification, rewritten modules and imported/direct game
files. Scan results produced by the old reader are invalidated; interruption with
the corrected reader can resume normally. Install the corrected APK over the
existing installation and Retry Prepare; reimporting is unnecessary for this fix.

The recovered real `split.zip` contains every 1.50 code/control pair and its
original tables. All 12,545 records revalidate with their exact original key,
stage, package index, source offset, compute facts and 2,837 pairs. Reconstructed
LSLG/zlib envelopes exercise the parser without changing those bytes. Full strict
translation produced 16,352 SPIR-V modules, all valid for Vulkan 1.3. These are
offline results: the original PAK/NSP bytes, all 53 base-only payloads and a fresh
Moto G100 Prepare/gameplay run were unavailable. The PAK index is needed to name
each of the 199 reported missing members; the preserved maps establish the
location-selection defect without assuming damaged storage or a bad update.

Validation commands and the unchanged baseline failures are recorded in
[Prepare validation](prepare-validation.md).

## Picture shapes

Game settings › Aspect ratio offers 21:9, 4:3, 10:9, 1:1 and Screen shape (`aspect` rows; [Aspect ratio without a variant](../README.md#aspect-ratio-without-a-variant)). The game renders at the chosen shape itself; nothing is stretched. `dm/host/android/dbfz_aspect.c`, [`patches.tsv`](patches.tsv), two observation gates on main 1.33:

- **Window** (`OBS_DBFZ_RES` at main+0x1e63a34, right after Unreal's `r.SetRes` sink parsed `<w>x<h>`): the width becomes the shape times the height. Docked at a taller shape the height is 1440 (1920x1440 at 4:3, downsampled to the screen, GPU 7-8 ms; `DM_DBFZ_HEIGHT=1080` keeps the game's); wider keeps 1080 (2520x1080 at 21:9, GPU about 7.3 ms). The render targets and the UMG anchors follow.
- **Cameras** (`OBS_DBFZ_RES | 1 << 8` at main+0x18c87e0, in `FMinimalViewInfo::CalculateProjectionMatrixGivenView` before it reads `bConstrainAspectRatio`): the letterbox is turned off.
  - **Taller:** MaintainXFOV, so the fighters keep their horizontal reach and the view shows more above and below.
  - **Wider:** the horizontal field of view widens by the shape's factor, so the fight keeps its 16:9 framing and more of the stage shows at the sides. Walls, stage limits and the camera's limits are the game's own.
  - **The view info:** it is a fresh copy for each projection; `DM_DBFZ_CAM_LOG` shows the game's own values every frame.
- **Character select:** its backdrop is a flat 16:9 card far behind the fighters, seen by a fixed camera (location 0 800 0, yaw -90, FOV 54).
  - **Without help:** another shape sees black past the card.
  - **The fix:** the camera dollies. It backs off along its axis (`FSceneViewProjectionData::ViewOrigin`, x3) and narrows its field of view by the same factor at the fighters' depth (680). The fighters then keep their size and place, while the card (depth 3650, measured from its width at three dolly distances) grows until it covers.
  - **Taller:** the fighters keep a 1.15 zoom against 16:9 (the team's third fighter just inside the window). What is still uncovered at the bottom is closed by the view info's off-centre projection offset (+0x550).
  - **Wider:** the fighters keep their 16:9 framing.
- **UI:** every screen is laid out on a fixed 3840x2160 frame in the middle of the window (a canvas slot anchored at the centre with that size), so another shape showed it as a 16:9 band: corner pieces away from the corners, dims and fades ending at the band, the dialogue box floating. Inside the frame the game's anchors are real (the Zeni counter top right, the help bar at the bottom), so the layout says where a piece belongs.
  - **The overlay:** the pack step re-anchors the game's own widget packages (`dm/tools/ue_ui_aspect.py`, game.tsv `ue_ui_layout`) into a patch pak, `zzBNUiShape_P.pak`, a RomFS overlay (`ue_ui/` in the pack) the launcher passes at any picture shape but 16:9. Unreal mounts every pak of the folder and a `_P` pak wins. 151 widget packages, about 1,600 slots; about 26 MB, 16 s on a PC.
  - **The rules:** frames are stretched over the window's height; each piece is anchored to the edge it touches at 16:9 (within a tenth), else to the near quarter's edge when it stays in that half, else to the middle. Pieces that belong together share one decision: lists and lines, grids and clusters of a size, pieces lying on a panel (a window's title). A frame-sized box set off from its frame (a slide's start, the title's bars) moves as one piece. 16:9 itself is unchanged.
  - **Both trees:** each class's own widget tree and its `WidgetArchetype`'s, the template the game instances at run time (editing only the first changed nothing).
  - **Scripts:** a script that places pieces by their slot positions keeps those pieces as they are (the functions that call a position call name them). The character select puts its cursors on the roster's icons from their positions in other widgets: it moves only whole frames, the cursors' frame with the icons' (`ue_ui_rigid`, `ue_ui_link`); re-anchoring the icons alone put the cursor beside them and nothing could be picked.
  - **Animations:** slides that animate a re-anchored slot's offsets get their keys mapped too, in the section and in the animation's precompiled evaluation template, which keeps its own copy of each curve.
  - **Pictures:** a frame-sized Image with a texture (the title's art, menu backgrounds) keeps its 16:9 size; the host's vertex hook (`vka_draw.c` `vka_vertex_hook`, Slate's 40-byte vertices) scales it about the window's centre until it covers (up to 1.1 times 16:9 tall and 1.35 times as wide: the Arcade map's field and grid). The game's own 2D layer (not Slate: the help bar, the loading icon it draws while a screen loads; 48-byte vertices) is laid out on 16:9 and drawn stretched to the window; the hook scales its draws back to 16:9 proportions. Its space is the window over 10 (192x144 at 1920x1440); taken from the widest draw seen, it grew for good once a piece slid in past the right edge in a long session, and from then on fades squeezed into partial black, the pause menu stayed stretched and help bars sat over the rows above them. Taller: draws whose boxes touch form a group (made from the previous frame: a menu stands still), and a group is scaled as one picture about its own centre, so a menu keeps its layout in its place (the battle's pause menu is a panel, its list's text, the highlight bar and the cursor's orb; scaled each about its own centre the bar left its row, and the list's text, one draw in one frame and pieces in the next, was stretched in one frame and scaled in the next: it trembled). The help bar (the band across the window behind the help line, its text, the button icons) is scaled about the 0.855 line the widgets above it are anchored on (`ue_ui_bottom_line`), so it keeps its 16:9 distances to them: the band left as drawn stood 4/3 as tall and lay over the character select roster's last row, and the results' Next sat on the dialogue line. A help line without a band (the battle's Attention dialog; the pause menu's text for the few frames its band has faded first) is taken by its place: centred, in the help bar's rows. A single draw over 0.3 of the height, a group over 0.7, a fade and a full-window quad are left as drawn, and so are thin strips across the window stacked against one another (a wipe). v64 anchored the layer's pieces at edges, which split lists and squeezed fades that then left gaps. Wider: each draw's width about the window's centre (the layer keeps its 16:9 band like the menus). The draw's vertices are not rewritten (the game writes its next frame's buffer before the GPU has read this one: rewritten button icons showed stretched every other frame and trembled); the hook asks `vka_draw.c` for that draw's viewport squeezed about the draw's centre (`vka_vp_adjust`).
  - **Only the vertical axis:** a wider window keeps the game's horizontal layout (menus in the middle 16:9, as the other wide games here; the battle HUD's own anchors reach the sides).
  - **Exceptions in the profile:** the help bar is drawn at 0.855 of the window's height at any shape, so pieces ending above it at 16:9 (the character select's roster) are anchored on that line (`ue_ui_bottom_line`); the Arcade course select's script puts its cursor on the list from top-left offsets, so its frame keeps its 16:9 layout against the window's top (`ue_ui_top`). The title's logo, its ink splash and the PRESS ANY BUTTON band with the copyright are placed by `ue_ui_zone` rows: the logo against the top so the game's Play online / offline menu (its own 2D layer, at the window's middle) clears it, the band and copyright on the help line so they keep their 16:9 place against the menu's help bar. Lists keep together: entries of one widget class and size under each other (the team list's rows, a bracket's names) are one group, a list of strips over the whole height keeps each strip's share, and copies of a frame set off a little (the battle's stacked info messages) move with the frame. A group spreading over most of the height around a piece at the frame's middle (READY / FIGHT) stays in the middle. The results' total score is a zero-sized point whose content sits in a frame-sized panel: the rules see only its point in the middle, so it is set at the top with the rest of the score column (`ue_ui_zone`). The loading icon (Now Loading) is a widget outside the UI folder, laid out by the rules as well (`ue_ui_also`): its centre is set at 1904 / 2160 of the height (`ue_ui_zone`), where the game draws its other loading icon, so both show in one place. Mode titles (Arcade Mode, Story Mode) are laid out from the centre of a whole frame and are given the whole window wherever they are set.
  - **Stale overlays:** `ue_ui_aspect.tsv` holds a stamp of the tool and the profile's `ue_ui` rows; the launcher's pack check asks for a Prepare when it differs (`PackCheck.uiStamp`).
- **Switches:** `DM_DBFZ_ASPECT=<w>:<h>` forces a shape; `DM_DBFZ_AXIS` picks another axis constraint; `DM_DBFZ_UI=0` (live) leaves the 16:9 pictures as they are; `DM_DBFZ_UI_LOG=<n>` logs element boxes; `DM_DBFZ_COVER`, `DM_DBFZ_CS_D1`, `DM_DBFZ_CS_D2`, `DM_DBFZ_CS_BACK` and `DM_DBFZ_CS_SHIFT` tune the character select's camera ([env_switches.tsv](../../../peanuts-docs/reference/env_switches.tsv)).

### Frame rate

60 fps in battle on Turnip V39 (59.9 presented, GPU 7-8 ms at 1920x1440).
- **Battle:** with the two memory keys above, about 3 frames drop in two minutes of battle. They fall on a super's start, a KO's next fighter and the round's end, never in neutral play (matched frame by frame against a screen recording). They come from the game making about 19 effect render targets at once, 20-45 ms on the replay thread.
- **Menus and loads:** longer pauses there, while the game loads data.
- **Tried, no change:** a larger texture streaming pool (`r.Streaming.PoolSize` through a RomFS overlay of `UE4CommandLine.txt`).

### Found on this game

- **A fixed 16:9 design frame is data, not code.** Unreal lays UMG out by its anchors; a game that sets its screens on a fixed 3840x2160 canvas gets any shape from its own packages re-anchored, with no guessing per drawn element. Edit the `WidgetArchetype` tree too, and leave alone what a script places by position.
- **Unreal's character select backdrop is a 3D card, not UI.** Widening it needs the camera, not the UI hook. A dolly with a matching field of view keeps the foreground and grows the background.
- **Unreal 4.19's `r.SetRes` sink** is a reliable place to make the whole game render at another shape. Window, targets and UMG anchors all come from `GSystemResolution`.

### Open

- **The stock Qualcomm driver:** the GPU hang at the lobby's warp is not traced.
- **Not checked:** online modes, story mode, arcade.
