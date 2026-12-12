# Red Dead Redemption (01007820196A6000)

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.

Experimental Android profile adapted from [nxnative at 2caac44f](https://github.com/seedds/nxnative/tree/2caac44f409feff3d70c1db50dec7bb6921a5903/dm/games/01007820196A6000) (MIT). Base 1.0.0, updates 1.0.4 and 1.0.7; default package v458752 (1.0.7). The original Mac profile reported 3,628 shader keys across base/update, not an Android measurement.

The Android packer now reads RPF6, RGXD and Double Eleven packs from the player's own dump using its existing AES and Zstandard infrastructure. No extracted game assets or keys are included. Shader tables are included from a full on-device split of v458752 (1.0.7): 3,583 unique keys (2,134 vertex, 1,449 pixel), two observed vertex/pixel pairs, no extra translation facts or supplemental pairs. The other executable builds are registered but their shader sets remain unverified. Translation and gameplay still need testing. No Android PSO seed is claimed.

Default 30 fps for first testing; the display interval permits a higher cap. Gameplay, memory, sound, shader counts and Vulkan correctness remain unverified on Android.

## Found on this game

- **Resolved in the reader.** [RPF6 compressed members accepted without their complete frame](../../../peanuts-docs/reference/shaders.md#rpf6-compressed-members-accepted-without-their-complete-frame). Synthetic checks now require exact stream termination and bounded decoding. No game data, full split, shader rebuild or device gameplay was used to validate this correction; the experimental game status is unchanged.
