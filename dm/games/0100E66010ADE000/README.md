# Crysis Remastered (0100E66010ADE000)

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.

Experimental profile for update 1.6.0 (v393216). Build IDs are from the update NSOs. Memory layout is the initial virtual-address profile rule and is not a measured requirement.

The CPCK v10 reader handles CryEngine NX .fxcb members in ZIP archives, including LZSS flags 0x0c and 0x8c; it skips metadata (0x20) and validates the decoded binary span, NVN control and code sizes. The supplied startup archive decoded 41 records (40 unique keys: 29 pixel, 11 vertex). Only the startup archive has been tested locally, with equivalent shader-header and record checks. The full update RomFS, other CPCK formats, compute shaders, translation and gameplay remain untested.

First on-device split must use the complete base plus update 1.6.0; collect the four reference TSVs before translation. A missing reference table is expected on the first attempt. Do not disable strict validation. No proprietary game assets or keys are included.


### Memory audit

The historical [memory audit](../../../docs/memory-audit-20261129.md) records the generic heap and partial-unmap repairs. The consolidated dispatcher also reconciles module accounting. Investigation-only filesystem/NVN probes and host-overflow controls remain outside production. The owner reports this game functional on Moto G100 with known graphical limitations; this consolidation does not investigate those graphics.
