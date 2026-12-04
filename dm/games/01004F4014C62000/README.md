# Stranded Deep (01004F4014C62000)

> Current consolidation decision (2026-12-03): the owner reports Moto G100
> validation and approves inclusion in the unified APK. Earlier investigation
> status and observations below remain historical evidence. No fresh device run
> was performed while adapting to upstream 0.1.11. Known graphics limitations
> remain accepted; this integration does not assert full-game coverage.

Provisional Android profile for update 1.03 (v196608), Unity 2019.4.28f1 IL2CPP, Nintendo SDK 11.4.3, NVN and FMOD. Build IDs and the 16 MiB system resource are taken from the update ExeFS and NPDM. The SDK and movie subsdk match the registered Brilliant Diamond 1.3.0 modules. Initial memory layout follows the virtual-address profile rule; actual memory requests have not been measured.

The RomFS lists Unity serialized assets under Data/. Shader extraction and translation have not been verified; no reference shader tables or PSO capture are claimed yet. Included only in the experimental Android build. No game assets or keys are included.

First on-device validation: import base v0 and update v196608 together. The update RomFS includes `Data/Managed/Metadata/global-metadata.dat`, `Data/globalgamemanagers.assets`, `Data/resources.assets`, and `Data/sharedassets0.assets` through `Data/sharedassets5.assets`. Record the actual split results (`shader_map.tsv`, `shader_facts.tsv`, `shader_pairs.tsv`, `pso_pairs.tsv`) before accepting a reference map. Keep the existing strict comparison for registered profiles; do not substitute an empty reference map. Record the selected Vulkan driver and the first runtime log after a successful pack.
