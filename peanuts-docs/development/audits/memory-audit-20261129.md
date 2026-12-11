# Memory audit, 2026-11-29

Scope: `diag/crysis-campaign-20261129`, starting at `7392d53f13f57a24c61597e9010dec400eb910b8`. No merge. Four generic dispatcher defects are reproduced and repaired. **The campaign failure's root cause remains unproven; successful campaign loading is not claimed.**

## Inputs and reference snapshots

Inputs: nine original device logs, one filesystem-read TSV, screenshots, and original update 1.6.0 executables/metadata. No full RomFS, Eden save or connected Android device was available. No game assets or extracted code are committed.

| Reference | Revision | Source inspected |
|---|---|---|
| Atmosphere | `3e8915011e1de89f595462d929c1cc3294470896` | [KPageTableBase](https://github.com/Atmosphere-NX/Atmosphere/blob/3e8915011e1de89f595462d929c1cc3294470896/libraries/libmesosphere/source/kern_k_page_table_base.cpp), `kern_k_memory_block_manager.cpp`, `kern_k_memory_block.hpp`, SVC memory/physical-memory handlers |
| Public Strato | `ae1566a48285816a87e81d4aeb40bd2f4e56e60b` | [memory.cpp](https://github.com/strato-emu/strato/blob/ae1566a48285816a87e81d4aeb40bd2f4e56e60b/app/src/main/cpp/skyline/kernel/memory.cpp), `memory.h`, `svc.cpp` |
| Ryujinx lineage, Stella mirror | `7de2b673e1295ba3de017afab965f79cc6b9bb66` | [KMemoryBlockManager](https://github.com/Stella-sea/ryujinx-admin/blob/7de2b673e1295ba3de017afab965f79cc6b9bb66/src/Ryujinx.HLE/HOS/Kernel/Memory/KMemoryBlockManager.cs), `KPageTableBase.cs`, `SupervisorCall/Syscall.cs` |
| Eden mirror | `1cd2ecd562c5679c3220129259b64d3f38b862cf` | [KPageTableBase](https://github.com/eden-emulator/mirror/blob/1cd2ecd562c5679c3220129259b64d3f38b862cf/src/core/hle/kernel/k_page_table_base.cpp), `k_memory_block_manager.cpp`, `k_memory_block.h`, `k_process.cpp`, SVC memory/info handlers, `video_core/memory_manager.cpp`, `video_core/gpu.cpp` |

The working Eden campaign is the user's device observation, not a run performed here. Its exact Eden version/settings are unknown. The Strato developer's unpublished rewrite was unavailable. The Ryujinx reference is an identified derivative, not a claim about all Ryujinx versions.

## Comparison and architectural boundaries

| Area | Reference behavior | Peanuts at the starting commit |
|---|---|---|
| Division/coalescence | Atmosphere/Eden split ordered blocks at update endpoints and merge only matching properties with permitted merge boundaries. Ryujinx uses ordered blocks and equal-state neighbor merging. Strato uses chunks and a compatibility predicate including permission/state/attributes and a merge restriction | Alias commits use a 4 KiB bitmap; stack aliases use up to 4096 source/destination records; heap is a contiguous prefix. There is no general guest block tree |
| Backing and reuse | Atmosphere/Eden use explicit page groups. Ryujinx tracks physical page lists. Strato manages backing under native mappings | Anonymous native memory plus Vulkan placement, with separate logical-page bookkeeping |
| Partial UnmapMemory | Atmosphere/Eden verify the requested source/destination page group, without requiring an original SVC extent. Ryujinx/Strato also operate on ranges | Required exact destination/source/size from one original MapMemory call |
| Heap | Atmosphere/Eden separate shrinking from delta reservation and initialize new backing. Ryujinx separates growth/shrink and fills new backing. Strato checks 2 MiB heap alignment and returns backing with MADV_REMOVE | Unchecked alignment; protection-only release could retain old bytes; releases rechecked allocation budgets |
| QueryMemory | Block/chunk metadata supplies state, permission, attributes and boundaries. Atmosphere/Eden retain lock/device/IPC merge restrictions | Synthesizes bitmap runs, borrowed sources, module layout and native stack; unknown native addresses usually become one free page |
| Accounting | Eden counts normal physical memory plus code/main stack, and distinguishes system/secure resource usage. Atmosphere has corresponding kernel accounting; Ryujinx uses resources/page accounting | Profile mem_used, a large-BSS adjustment, heap and alias bitmap count; several totals are approximations |
| GPU coherence | Eden keeps the game's NVN implementation, submits Tegra command lists and maintains GPU virtual mappings plus rasterizer unmap/flush/invalidation. Strato/Ryujinx have hardware-emulation GPU caches | Replaces NVN calls with host records; Vulkan memory can be placed at native guest addresses, with holes, dirty tracking and asynchronous replay |

Equal visible state is not sufficient for unconditional merging in Atmosphere/Eden. Copying a physical allocator into Peanuts, merging every adjacent range, or increasing virtual address space would not be justified by those references.

## Four reproduced defects

All four audit cases failed against the original production `hle_svc.c` compiled into the same POSIX fixture with ASan/UBSan. They pass with the repairs.

1. **Heap alignment:** SetHeapSize(4 KiB) succeeded and changed backing. It now returns InvalidSize (`0xCA01`) before modifying memory; Horizon's heap alignment is 2 MiB.
2. **Stale reopened heap:** allocate/fill 4 MiB, inject fixed-remap failure while shrinking to 2 MiB, allow the existing protection-only fallback, then grow again. The tail retained its old bytes. A retained-tail marker now bounds clearing on reopening. Fresh anonymous backing stays lazy. Growth invokes guest-write preparation before initialization to stamp/unprotect GPU-tracked storage.
3. **Release rejected by a budget check:** after heap creation, an increased synthetic image charge made a shrink fail with LimitReached. Allocation-budget checks now apply only to growth. Shrink still rejects borrowed source pages. This tests dispatcher semantics; it does not demonstrate a changing ordinary-module charge in Crysis.
4. **Valid partial unmap rejected:** map six pages, modify the destination, unmap the middle two, reuse that hole and unmap across three records. The old exact-record check rejected the first unmap. The repair preflights complete source/destination identity and metadata capacity, then cuts/splits records under the existing lock and copies back only the requested bytes. A full-table case verifies that a split needing another slot fails atomically, then succeeds after one record is released.

The existing copy-based stack model remains: source access restrictions are logical, and freed destination pages are not physically revoked because a native page can contain an adjacent live logical mapping. This is not a new true-physical-alias implementation.

## Fragmentation, mapping and GPU review

An independent 160-page model exercises 1000 overlapping commits/decommits and checks every page's QueryMemory run and marker: 160,000 queries per fixture configuration. Word boundaries, holes, recommits and rejoining runs are covered. Accounting counts changed bits rather than requested bytes, so repeated operations do not double-charge or go negative in these tests. No further bitmap run/coalescence defect was found in the exercised cases.

Existing fixtures cover concurrent map/unmap and heap operations, overlapping borrowers, 4096 mapping records and reuse, zeroed recommits, module seals, NRO borrowers and injected host failures. New tests check middle-hole queries, both remaining locked source runs, copyback isolation and metadata exhaustion.

Vulkan coalescence has different ownership rules: segment joins must preserve buffer offsets and holes where guest pages were returned. Inspected paths include `vka_mem_release`, `dm_gfx_guest_open`, `compact`, `unplace` and lookup generations. CPU tests of holes, placement, overlaps, global-memory lookup and real Linux mapping churn passed. These validate helpers/models and native mappings, not the actual Vulkan driver or all device GPU coherence.

## Crysis evidence

- The supplied update build IDs match the profile. Original `nninitStartup` at `main+0x274e40` derives its heap from QueryMemoryInfo total minus used, subtracts a fixed reserve and rounds down to 2 MiB. Existing reports explain the observed `0xa6400000` request. The alignment repair does not alter this valid startup request.
- In `122656.log`, frame 373, a 12 MiB command grant reaches `used=12582880`, `remaining=32`, `need=40`, followed by experimental host segments. This proves exhaustion of the host recording budget; it does not prove a failing Horizon allocation.
- The `120659.log` abort return address `main+0x2846a10` follows the command-memory callback at `main+0x28469e0`. Original-code inspection confirms an abort for command/control-memory exhaustion. Its diagnostic `used in this segment -31` actually computes distance from the end (`cur - (end - 1)`), consistent with 32 bytes remaining. The negative number alone is not pointer-corruption evidence.
- At frame 600 of `122656.log`, the process has 3392 maps out of 65530, about 5%. This capture does not support VMA exhaustion at that point. Resident footprint and guest logical usage are different measurements.
- Neither overflow capture establishes a failing memory SVC; detailed DM_SVC tracing was absent. Both end with the user stopping the run. The filesystem TSV is an independent capture, not a trace of those later runs.
- Eden's working campaign narrows the comparison but does not identify the failing subsystem: it executes the game's NVN driver, whereas Peanuts writes different host records into command storage. A permanent callback bypass or a larger guest pool is not warranted by that observation.

Existing command-overflow diagnostics, experimental switch and Android 12 changes are preserved. No game-specific bypass, larger pool or forced-success result was added.

## Remaining semantic gaps

These are inspected limitations, not established campaign causes:

- Permission/attribute SVCs 2/3 still largely acknowledge changes without general per-range properties. PermissionLocked/Uncached and QueryMemory need a coherent implementation including native-page sharing and dirty tracking; changing only returned attributes would be insufficient.
- GetInfo does not validate all handles/sub-IDs. Profile-based code/system-resource charges and some equal system/non-system totals differ from Atmosphere/Eden. A replacement must distinguish original code/main-stack/system-resource ownership from host rewrite areas and avoid charging NRO copies twice.
- QueryMemory over unknown native addresses, actual host stacks and rewritten module seals is a compatibility policy, not a complete Horizon address-space tree. General device/IPC reference counts and merge-disable counters are absent.
- Vulkan holes can retain surrounding allocations until teardown/compaction; exported aliases have known re-placement limits. Driver-backed campaign captures are needed to assess those paths.
- The existing process_vm_readv failure fallback copies without fault protection. This environment denies the syscall, so the inaccessible-page race fixture explicitly skips that scenario. It is not counted as a pass.

## Validation and limits

Passed with ASan/UBSan: memory fixtures with pool enforcement on/off, 4 KiB and simulated 16 KiB pages; four audit cases; metadata-exhaustion atomicity; the real dirty tracker with concurrent protection/copyback on 4 KiB Linux; profile-probe diagnostics; heap growth/shrink/failure tests. Six CPU graphics tests passed: holes, placement, Linux guest-map churn, global-memory lookup, overlapping views and command arenas. No sanitizer finding occurred in these completed runs.

LeakSanitizer was disabled because this environment cannot enumerate threads for its exit check. Real 16 KiB kernels, Android gameplay on system/Turnip drivers, full Vulkan validation, TSan and pinned LLVM 23 clang-tidy remain unverified. The Linux adapter supplies only platform services; production SVC code, mmap/mprotect and copies run directly. Initial Linux-only fixture issues in the read-protection setup and simulated-page mincore vector sizing were corrected.

The full Python tools suite ran 1771 tests at both revisions. Both produced the same named failures: 22 failures, 82 errors, 272 skips; no new failing names. Existing failures include Apple functions/Xcode, missing Python zstd support, documentation links and LeakSanitizer restrictions. The full suite is **not green**, and unrelated failures were not patched to manufacture a pass.

Only after the relevant memory regressions pass should the existing Android workflow build a device-test candidate, preserving API 31 minimum and permanent signing. Build success cannot establish that the campaign loads. The next device capture should enable DM_SVC alongside the existing command-memory diagnostics and distinguish ordinary startup from experimental overflow, without overwriting saves.
