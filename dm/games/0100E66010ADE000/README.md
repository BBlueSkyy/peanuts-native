# Crysis Remastered (0100E66010ADE000)

Experimental profile for update 1.6.0 (v393216). Build IDs are from the update NSOs. Memory layout is the initial virtual-address profile rule and is not a measured requirement.

The CPCK v10 reader handles CryEngine NX .fxcb members in ZIP archives, including LZSS flags 0x0c and 0x8c; it skips metadata (0x20) and validates the decoded binary span, NVN control and code sizes. The supplied startup archive decoded 41 records (40 unique keys: 29 pixel, 11 vertex). Only the startup archive has been tested locally, with equivalent shader-header and record checks. The full update RomFS, other CPCK formats, compute shaders, translation and gameplay remain untested.

First on-device split must use the complete base plus update 1.6.0; collect the four reference TSVs before translation. A missing reference table is expected on the first attempt. Do not disable strict validation. No proprietary game assets or keys are included.

## Memory audit

Current device reports reach the menu, but campaign loading remains unresolved. The 2026-11-29 audit compares Atmosphere, public Strato, the Ryujinx lineage and Eden, where the user reports that update 1.6.0 loads the campaign. Four generic memory SVC defects are reproduced and repaired; none is established as the campaign's cause. The 12 MiB command-record overflow is confirmed separately and its experimental host lending remains diagnostic.

## Found on this game

- [Heap reuse and partial stack unmaps](../../../docs/reference/memory.md#heap-reuse-and-partial-stack-unmaps), found with synthetic dispatcher tests during this investigation. See the [evidence, comparison, tests and limitations](../../../docs/memory-audit-20261129.md).
