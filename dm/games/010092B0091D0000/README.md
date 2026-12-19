# Team Sonic Racing (`010092B0091D0000`)

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. The upstream profile
> and its 4,516 shader keys are preserved. Earlier platform-specific evidence
> below is historical; no new device run was performed during consolidation.

Update 1.0.3 (v131072), SDK 5.6.0, on NVN (API 53.313; 4,516 shaders in Sumo's own containers). Modules `main`, `subsdk0` (the SDK's movie decoder) and `sdk`. Sumo Digital's own engine, with Wwise for sound (straight to `AudioOut`, six channels) and NEX / Pia for online play. Apart from the Android profile exception below, this build uses the standard host and rewriter, with no shader overrides or rewriter cuts. The profile retains the provisional settings, with the Android storage-buffer exception below ([What it needs](#what-it-needs)). Its shaders became readable with the Sumo container reader ([Found on this game](#found-on-this-game)). Only this update is registered in the profile.

On the Mac (2026-10-29): the Sumo Digital and Wwise logos with their movies, the autosave notice, the title, the main menu, then Local Play → Team Grand Prix (Normal, Grand Prix 1) → Sonic → Wisp Circuit: the race briefing, the team screen, the countdown, then about a lap of driving (accelerating, steering, coins, the slingshot behind a teammate) with the full HUD and minimap; in another run, the opening of Team Adventure (its dialogue over the 3D scene). No `[RED]` line, no crash. Menus and the garage run at 60 fps; the game sets present interval 2 when the race starts, so races run at 30 fps, as on the Switch (frame time p50 33.33 ms, GPU p50 3–7 ms at 1080p on an Apple M6). The game wrote its save at its first start, and a second boot read it (the autosave notice was not shown again). The unsigned IPA is built but not tested on an iPhone.

## Android performance exception

The owner validated Team Sonic Racing 1.0.3 (`AD75285A65EB6FFDDFB7DF4EC09732CF`) on Moto G100 / Android 12 / Adreno 650, Turnip 26.3.0-R1. Commits `8dfb10ee` (0.1.11) and `d5a7e13c` held the reported stable 30 fps. The regression persists with a clean install and fresh Prepare after `1cd74665` (0.2.0); the already-completed investigation isolated upstream `4aef5ae195fd6eaa0688a575305e9d6d1a792edd` (#2442). Setting `DM_VK_SB_UNBOUNDED=0` restored stable 30 fps (`teste 5.zip`).

That upstream change exposes the whole placed storage-buffer run, needed by other games' legitimate accesses beyond their declared size. In Sonic it also greatly expands conservative GPU-write tracking and texture invalidation. The fingerprint attempt did not restore performance. The later SPIR-V analysis improved it only partly: the owner still reports dips to 26.8 fps, at least 262,144 accumulated reuploads and 32.36 MB transferred per frame. Those experimental implementations have been removed.

At the owner's explicit request, `sb_unbounded off` in this game's profile now selects the validated `DM_VK_SB_UNBOUNDED=0` behavior automatically. No environment command is needed. ARK already selects the same bounded behavior independently; all remaining profiles keep the official unbounded default. An explicit environment override still wins, including `DM_VK_SB_UNBOUNDED=1` for comparison.

This is an intentional compatibility/performance workaround, not a generic renderer fix: it can restrict this game's accesses beyond declared buffer sizes. Retire it only after a core solution preserves legitimate unbounded accesses while matching the bounded path's measured frame times on the Moto G100 and broader regression checks. No more complex generic optimization is included in PR #24. Async compilation, shaders, controls, Android 12 and permanent signing are preserved. The automatic profile packaging still needs APK/device validation; the stable-FPS evidence above is from the equivalent manual override. Other drivers, game builds and modes remain unverified.

## Experimental 60 FPS investigation (2026-12-19)

**Status:** investigation only; no 60 FPS mode or APK is implemented by this change. The existing race behavior and `sb_unbounded off` stay intact. PR #24 (`fix/sonic-performance-regression`) was merged as `e6a653a00440761454e4c15acc2737d2039b59ba`; this investigation starts from main `4c573f5f91c6c9374a7bb8d2693aa27dc9a5f1c3` on `feat/sonic-60fps`.

**Builds:** only the registered US 1.0.3 / v131072, main `ad75285a65eb6ffddfb7df4ec09732cf`. Do not carry any patch address to another build.

### Evidence and its limits

- The historical Mac run above records the game changing its NVN present interval to 2 for races while menus run at 60 FPS. This establishes a presentation restriction, not the absence of another limiter or fixed-step logic.
- [masagrator's original 1.0.3 release](https://gbatemp.net/threads/team-sonic-racing-60-fps-mod.547730/) explicitly describes blocking the change to the half-rate present interval. The author did not test docked mode or split-screen. This is evidence of an existing unlock for the matching version, not validation of physics, timers or this Android host.
- The author's [IPS patch](https://github.com/masagrator/NXGraphicsPatches/blob/master/Team%20Sonic%20Racing/exefs_patches/TeamSonic-60FPS/AD75285A65EB6FFDDFB7DF4EC09732CF.ips), Git blob `0e8a0a7985cd706ed821c9ddaee9285db7878972`, is 17 bytes with one four-byte record at IPS offset `0x4fa3b8`. Its replacement decodes as AArch64 `b.eq` with displacement `+0x28` (word `0x54000140`). It is a conditional branch, not a NOP or an instruction that directly selects 60. IPS contains no expected original word. Mapping this file offset to the loaded image, explaining the flags and both branch paths, and checking the original instruction require the matching original executable; a presumed NSO-header subtraction is not sufficient evidence.
- Neither the existing profile nor its shader inventory contains that executable. The available workspace and saved-file search did not locate Sonic's ExeFS or a previous ARM64 timing analysis. The retained KOF files belong to another game and were not used.

### Host path checked

[`hle_nvn.c`](../../gfx/nvn/hle_nvn.c) stores the game's interval in `nvnWindowSetPresentInterval`; `present_itv` follows it in the default game mode. `fps_present_cap` deliberately refuses a target override when there is neither a verified engine limiter nor a frame-step implementation. Merely selecting `DM_FPS_TARGET=60` therefore does not unlock this profile. Ignoring interval 2 with display pacing would be a new behavioral change whose timing still needs verification.

The existing Android `fps_present_lock` mechanism can force NVN interval 1 and expose numeric 30/60 limits; its in-game panel changes the host limiter live. It does not prove that Sonic advances physics correctly, and its current opt-in configuration defaults to 60. Do not copy GRID's rows into Sonic: the requested default is 30, and a host-limited 30 with interval readback 1 must first be compared with Sonic's original interval-2 mode. Switching back to original game-owned semantics currently requires restart.

**Tested on:** no new device run, CPU/GPU profile or original-game disassembly in this investigation. Previous 30 FPS evidence is listed above. Sustained 60 requires completed game frames within 16.67 ms; stable 30 alone establishes no such CPU or GPU margin. No reduction of resolution or quality, clock spoofing, frame generation, synchronization bypass or global renderer change is proposed.

### Open before implementation and an Experimental APK

1. Inspect the existing extracted 1.0.3 main module and its build identity. Resolve the public patch's original branch, its flags, the interval setter/readback and callers. Trace elapsed-time acquisition, timestep selection, physics/animation updates, movie timestamps and GPU fence waits. Establish whether simulation is time-based, fixed-step with an accumulator, or counted once per rendered frame; presently this is unknown.
2. Choose the smallest build-gated mechanism supported by that trace. Keep 30 as the default, label 60 experimental, and make 60-to-30 recovery live. If a fixed 1/30 simulation step is coupled to each render, changing presentation alone is insufficient: decouple simulation or verify all affected timing consumers before unlocking.
3. Validate the same race/save at both rates against wall time: countdown, race clock, travel, physics, animation, audio and movies, including low-FPS periods and both switch directions. Count distinct newly rendered game frames with frame generation disabled; display refresh and present-call counts alone do not establish 60 unique game frames. Measure CPU/GPU frame times on Moto G100 / Android 12 / Adreno 650 without changing graphics settings.

No build is triggered until there is an implementation supported by those findings. Preserve the already validated storage-buffer setting, both asynchronous compilation paths, original controls, permanent signing and saves.

## What it needs

| Setting | Where | Why |
|---|---|---|
| 3.25 GB layout: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | the provisional layout, which holds: `main` sets a heap of at most the pool − 64 MB (3.14 GB) |
| `sys_resource 0x0` | `game.tsv` | the NPDM declares 0 MB of system resource: `IsVirtualAddressMemoryEnabled` is false, as on Horizon |
| `modules main subsdk0 sdk` | `game.tsv` | `main` imports from the movie module (`subsdk0`) and `sdk` |
| `shader_groups /data/=data` | `game.tsv` | the provisional guess, kept: every file is under `data/` |
| `pad_layout` (default) | | the full pad: ZR accelerates, the left stick steers, A confirms, B goes back |

## Files

- RomFS: 1,161 files, 6.55 GB: `data/levels` (3.11 GB), `data/sound` (eight Wwise `.pck` banks, 1.78 GB), `data/ui` (615 `.stz`, 1.14 GB), `data/localcharacters`, `data/characters`, `data/gamedata`, `data/gamemodes`, `data/movie` (two `.mp4`), `data/shaders` (two `.nvnbin`), `data/vfx`. Models, levels and effects are `.sp4` resources.
- Movies: the logo movies are H.264 (baseline and high profile) with AAC sound, through the SDK's movie module (VideoToolbox on the host).
- The save is one file, `tsr_save.bin` (2.9 MB).

## Shaders

- **Current:** 4,516 distinct shaders (2,116 vertex, 2,399 pixel, one compute): 28,258 `Ninty_NX` descriptors in 337 `.sp4` resources (zlib-packed `MuxFDMR` streams), 586 in `main` and four stages in the two `.nvnbin` files. All 4,516 translate and compile for the Mac.
- **Open:** the prewarm list (`pso_manifest.tsv`) is empty. The pipeline prebuild of the 4,232 shader pairs covers most pipelines; on a first run, single 50–70 ms frames came from pipelines built on first use in the race (two bases and four shader libraries each).

## Memory

- Resident about 2.4 GB in the race, GPU allocated about 2.7 GB; steady over a few minutes of menus and racing.

## On the Mac

- After the NSP script's `--platform mac` build, its printed command runs the game; with the window covered add `DM_PRESENT_LINK=0` so `DM_CTL` screenshots still come.
- The autosave notice (first start) or the title is up about 25 s after start. From the autosave notice: A, A (Press Start), then in the main menu Right and A (Local Play), A (Grand Prix), A (Team Grand Prix, Normal), A (Grand Prix 1), A, A (Sonic, Ready), about 18 s of loading, then A, A through the briefing and the team screen. Hold ZR to drive.
- Single frames of 55–65 ms came right after `DM_CTL` screenshots (the PNG write).

## Found on this game

- Resolved: the shader split found no shaders: Sumo keeps them in container-relative `Ninty_NX` descriptors, loose `NVNsh` records and zlib-compressed `MuxFDMR` resources → [Sumo Ninty_NX shaders and MuxFDMR streams](../../../peanuts-docs/reference/shaders.md#sumo-ninty_nx-shaders-and-muxfdmr-streams) ([seedds/nxnative#549](https://github.com/seedds/nxnative/pull/549)).
- Resolved: an iPhone build after a `--platform mac` build removed the Mac shader libraries the Mac run command loads → [An iOS build after a Mac-only build kept no Mac libraries](../../../peanuts-docs/reference/shaders.md#an-ios-build-after-a-mac-only-build-kept-no-mac-libraries).

Otherwise it runs on mechanisms found on other games, including SDK 5's NVN and services and the six-channel `AudioOut` downmix: with sound on, 0 underruns, and no silent 5 ms block in 34 s of menu music (`DM_AUDIO_DUMP`).

## Open

- iPhone: the IPA is built but not tested.
- The empty prewarm list ([Shaders](#shaders)).
- Only the first lap of one race and the opening of Team Adventure were played: whole races and their results, a full Grand Prix, the rest of Team Adventure, other tracks, the garage, local split-screen, and other languages are untested. Online play is not supported.
