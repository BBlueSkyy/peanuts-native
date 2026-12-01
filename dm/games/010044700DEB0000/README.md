# Assassin's Creed: The Rebel Collection (`010044700DEB0000`)

Experimental Black Flag base v0 (1.0.0), NintendoSDK 8.2.0, Anvil/Scimitar, NVN. The archive scanner, full local preparation path and index-zero relaunch are implemented. Android boot, relaunch and gameplay have not been tested. This is not release-supported.

## Program and build identity

The first supplied ExeFS belongs to program index 0, `010044700DEB0000`, whose RomFS index lists 120 files and 28 Forge archives, including `DataNX.forge` and `videos/ac4bf_logo.bik`. Its main build starts `85f5d5ab6187f60289071e09d41163e2`; the SDK starts `3ae34e689d7a35f13cbf42bfd672af8b`. These are the exact 16-byte identifiers used by the profile, not truncated strings from the survey report.

The second supplied ExeFS belongs to index 1, `010044700DEB0001`, with main `3def0e36aa8c659218c86f040cba74e0`. Its RomFS index has 11 files, including `videos/acr_logo.bik`, and no Forge archives. It is not another Black Flag build. The importer now selects the index-zero Program, Control and Data records by CNMT content ID offset, independently of record order. It refuses truncated tables and duplicate primary records. Rogue and general multiprogram packaging remain outside this change.

Both NPDMs specify ARM64 and zero system resource. The virtual address reservation and application pool follow the existing non-VAM profile rule. These are not measurements of runtime RAM. Main and SDK rewriting for Android completed locally; main had zero profile cuts. The ExecuteProgram-following UDF was not removed.

## Verified partial shader survey

Only `main`, `DataNX_Intro.forge` and `DataNX_TitleScreen.forge` were supplied. `DataNX.forge` and the other archives were not available. The committed tables document these inputs only.

| Input | Entries | Blocks | Chunks | Compressed chunks verified | Unique shader keys |
|---|---:|---:|---:|---:|---:|
| TitleScreen | 2 | 2 | 37 | 35 | 0 |
| Intro | 5,643 | 11,284 | 27,475 | 18,841 | 5,843 |
| Main executable | — | — | — | — | 326 |

Intro decodes to 555,697,907 bytes. Its shaders are 3,972 vertex and 1,871 pixel keys. Main adds 76 vertex and 250 pixel keys: the real scanner produced 6,169 unique keys in total, 4,048 vertex and 2,121 pixel. Every compressed chunk in both supplied archives matched the independent lzokay decoder byte for byte. The earlier liblzo2 comparison remains historical evidence; this session's independent decoder was lzokay.

The largest observed decoded block is 93,359,156 bytes. The final reader streams chunks into an unlinked temporary file and scans its mapping, closing both after each block. It does not raise the existing 128 MiB per-allocation decoding bound. Dependency byte extents, linked index tables, entry overlap, block boundaries, both chunk widths and decoded lengths are checked before use. Real samples use version-1 block headers; version 2 is verified synthetically, including sizes above 65,535 bytes. A sparse archive above 1 GiB and a block larger than the bytes-iterator budget passed the incremental-reader tests.

A serial cold scan of the supplied executable and both archives took 26.37 seconds and peaked at 437,132 KiB RSS (about 427 MiB), including extraction and table generation. This measures the local partial scanner, not complete Android Prepare, shader translation, or gameplay memory.

## Full Android Prepare

`shader_scan full` makes this experimental profile scan every file in the user's selected dump. It disables targeted scanning from the partial survey. Any unreadable file stops this mode. Completed file results remain resumable under the existing source/input digest, so reader changes invalidate old results.

The shaders step builds a private local profile from all four generated tables, with no selected set, optional exclusions or shipped delta manifest. It requires every scanned key to translate successfully. Library result caching and full reuse checks use that generated profile, including its new fragment-input cover. The pack step validates the library against the local profile. The generated tables and libraries stay on the user's device; no game binaries or shader payloads are published.

The single-stage coverage produces 3,972 vertex/fragment pairs. Its selected fragment reads generic locations 0 through 8, including location 3. Genuine multi-stage variations retain their own pairs. Deduplication also preserves independent-stage use when the same vertex appears in a genuine pair elsewhere. This covers the interface-padding prerequisite reported in [nxnative #1378](https://github.com/seedds/nxnative/issues/1378); successful SPIR-V and Adreno pipeline creation still require validation.

## Program relaunch and display

`nn::oe::ExecuteProgram(0, parameter, size)` transfers the binary parameter to a broker in the launcher's process, then requests the existing graceful shutdown. The broker acknowledges before shutdown and waits for the old process's Binder lifetime to end before launching a new game process. It clears the dead activity record, retaining the launch intent's paths and user identity, and passes the previous index as zero. Existing committed saves use their normal paths and are neither deleted nor overwritten by the handoff. The call never returns into guest code. Unsupported program indices fail explicitly instead of continuing through the caller's trap.

`TryPopLaunchParameter` supplies the binary payload once, with bounded copying; `GetPreviousProgramIndex` returns zero after a relaunch and -1 on a fresh HOME start. `nn::vi::OpenDisplay("Default")` returns the same object as `OpenDefaultDisplay`, clearing the output and failing for invalid names. Android process handoff and save continuity remain untested on a device.

## Validation and open limits

- 57 focused reader/scanner/resume tests passed; 180 cache, reuse and packaging tests passed with one skipped; two additional full-local-profile integration tests passed with a synthetic translator.
- The importer's nine native tests passed under ASan/UBSan (LeakSanitizer disabled because the executor uses ptrace). The standalone binary launch-parameter ABI passed ASan/UBSan.
- Main and SDK Android rewrites completed. Host OE and VI sources compiled to LLVM IR using the test platform declarations; this is not a linked Android host build.
- The broad tool suite ran 1,792 tests: 17 failures, 71 errors and 242 skips. An isolated unmodified checkout ran 1,783 tests with exactly the same failure/error signatures and counts. The revised checkout adds nine passing tool tests. The pinned lint run also had identical diagnostics to that checkout. These comparisons do not make the overall suite green.
- **Shaders translated in this session: 0. SPIR-V modules validated: 0.** The desktop translator cannot run without .NET 10, and the Vulkan builder stops because `spirv-val` is unavailable. Translator failures cannot be investigated without running it. No successful full shader library is claimed.
- No complete dump scan, real version-2 archive, full Android Prepare memory measurement, system-driver run, Turnip run or opening combat test was possible. The APK remains an experiment for the Moto G100; later missions, Rogue and the full campaign remain unverified.

## Found on this game

- [Bounded Forge extraction and complete local shader profiles](../../../docs/reference/shaders.md#bounded-forge-extraction-and-complete-local-shader-profiles).
- [Non-returning index-zero program relaunch](../../../docs/reference/services.md#non-returning-index-zero-program-relaunch).

References: [nxnative #1248](https://github.com/seedds/nxnative/issues/1248), [#1378](https://github.com/seedds/nxnative/issues/1378), [v27 reader commit](https://github.com/seedds/nxnative/commit/5e907fb80).
