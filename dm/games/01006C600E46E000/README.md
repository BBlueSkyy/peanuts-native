# Samurai Jack: Battle Through Time

## Status

Experimental Android profile for base 1.0.0 and update 1.0.3. The owner reports that the game is substantially functional on Moto G100. This report does not identify which version or driver was used; per-version logs and measurements remain open. The supplied official-splitter union has 45,468 unique keys: 40,340 pixel, 4,142 vertex, 914 compute and 72 geometry shaders. All five supplied shader tables are preserved byte for byte, including 4,142 vertex/pixel cover pairs and the header-only supplemental pair table. No game code, shader payload, library or pack is committed.

## Tested on

Host checks and owner-reported gameplay on Moto G100 (Snapdragon 870, 12 GB, Android 12). No exact tested game version, GPU driver, frame time or memory peak was supplied with that report. Android API 31, permanent signing and the fork's original virtual controls are retained. The Android test APK workflow includes this profile and accepts pushes on `feat/samurai-jack-support`.

## Builds

| Version | Package version | main build ID | SDK |
|---|---|---|---|
| 1.0.0 | v0 | `387ddc1179cd3f0d7aceaf191f69b8e9` | 7.3.0 |
| 1.0.3 | v196608 | `6d5db3434ccf63f2bc0531e5a35c38ca` | 8.3.3 |

The two original ExeFS sets confirm all four build IDs in each supplied build row. Load main, subsdk0 (NintendoSDK_movie) and sdk; rtld identifies the dump but is not a loaded module. The package build is the highest listed version, v196608. Neither version requires the other version's executable modules.

## Prepare

Use `shader_scan full` for both installed versions. The attachment contains a union and one unversioned PAK source list, without independent full/targeted comparisons or exact per-version membership. A first source occurrence does not prove exclusivity. Do not add absence filters, discard keys or infer version membership from that column. Prepare derives its map, facts and pairs from the complete installed resource view and translates that view with the existing full-scan publication checks. The bundled union remains evidence and does not require all union keys to exist in either individual version.

The shared PAK reader recognizes V8A by its four compression names, footer magic 0xac bytes from the end and one-byte entry method. Standard V8 retains its five names and four-byte entry method. The speculative Oodle table detector rejects impossible known-codec quantum framing before calling a decoder; Selkie and special quantum forms still require decoder proof. Synthetic regressions cover both V8 variants, other supported PAK layouts, multiple Zlib blocks, bad extents and false Oodle candidates followed by real candidates. The attachment's PAK/hash validation report is supplied evidence, not a replay against complete PAKs on this host.

## Memory

Both original NPDMs declare 64 MiB of system resource and a 39-bit address space. The profile follows `profile_guess.py`'s Unreal virtual layout: 64 GiB alias address space, 256 MiB module/front area, 256 MiB stacks and 128 MiB initial heap. Only virtual address space is reserved; the mapped application pool remains the Switch's 3,285 MiB. The layout is provisional until a device heap check.

All three loaded modules were rewritten successfully for each version with the current rewriter sources verified by SHA-256. The resulting main/subsdk0/sdk file sizes are 118,491,504 / 8,026,748 / 14,006,080 bytes for v0 and 103,858,944 / 7,941,220 / 14,199,160 bytes for v196608. These are file extents, not a measurement of the complete runtime charge or device memory peak. The source module segments alone exceed the old 64 MiB used-memory default in both versions. The existing generic host `module_charge()` uses the greater of the configured floor plus large BSS and the actual loaded image size; GetInfo, SetHeapSize and physical maps share that charge. Leave `mem_used` unset and let the shared host account for the actual loaded images, including their runtime allocation layout. No allocator offsets, frame-rate patches or renderer switches are guessed for this title.

## Host verification

The generic allocator detector retains an allocation factory when it allocates and returns the object instead of constructing an incoming object. Cutting that factory would discard both the allocation and returned pointer. Constructor detection, including exclusion of the virtual destructors, remains covered by synthetic regressions. The v0 rewriter log confirms that the native allocation factory was retained; both versions complete rewriting without the earlier blocker.

The available extracted shader subset translated successfully with the unchanged shader chain `077302b21a05` and Vulkan chain `05ab4fd9e776`:

| Source subset | Unique shaders translated | Valid Vulkan 1.3 SPIR-V modules |
|---|---:|---:|
| Base v0 | 1,336 | 1,695 |
| Update v196608 | 22,735 | 46,058 |

Every generated module passed `spirv-val --target-env vulkan1.3`. These subset counts do not establish complete per-version coverage of the 45,468-key union. No shader-chain or translator file was changed.

The full Python tools suite ran 2,197 tests, compared with 2,184 at merge-base `1cd74665`: both have the same one failure, six errors and 336 skips, with no new failing test. The shared pre-existing issues concern the host NSP helper, macOS-only regression imports, SPIRV-Cross metadata, a Vulkan AST test's missing `Any`, the historical Vulkan upgrade path and the Xcode check. The resumed focused run passes 87 tests with one skipped, covering the changed PAK/Oodle and allocator code, table integrity, multiversion Prepare, JVM profile installation and original-controls preservation. Memory SVC and dirty-tracking checks also pass. All 269 profiles and generated runtime profiles validate. A resumed sanitizer run is blocked by LeakSanitizer under this sandbox's ptrace restrictions, reproduced on the untouched merge-base too; no sanitizer was disabled. The mechanical PR-readiness check still reports the combined shared-tool/profile scope and the missing measured smoke route; neither is concealed or waived by a fake route.

The final integration incorporates main `2ee03b1d`, including the merged GRID Autosport fixes. Only workflow and profile-key documentation conflicts required resolution; shared runtime and launcher files retain main's exact contents. No temporary Samurai Jack instrumentation was found; the allocator diagnostic explains the retained allocation factory and remains intentional. Prior rewrite and SPIR-V evidence is reused; no extraction or translation was repeated. Essential integration checks pass: 32 focused tests, including full-scan Prepare, captured inputs, shader pairs, profile tables, allocator/PAK readers and control/signing preservation; both game profiles and all 270 generated runtime profiles validate.

## Open

- Document the owner-reported gameplay with exact version, driver and logs; validate the final integrated build independently for base and update, including saves, memory peak and frame times.
- Record a real input route before adding smoke.tsv; no scripted route or device measurements are invented.
- Translate and validate every shader in each complete installed dump. The earlier extracted global cache/archive subset does not include all inline material shaders from the complete PAKs.
- Confirm the rewritten modules' runtime memory charge and the native allocator behavior on each installed version.
- Prove per-version full/targeted table equivalence before enabling targeted scanning.
- The shared reader patches are included with the profile at the owner's explicit request. The repository's standard separate-engine-PR rule and the missing measured smoke route remain draft-readiness limitations.
