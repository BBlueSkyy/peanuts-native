# MK11 validation record

Date: 2026-12-04. Base branch: fork main `f470ce74992ba5b8f650f553a6bdd2345c1ff123`
(consolidated 0.1.11, Android 12, permanent APK signature preserved).

## Real base inputs

- All five supplied ZIP archives passed CRC validation. All ExeFS SHA-256 values
  matched the supplied report; all 393 shader package names and sizes matched
  the supplied TSV. No duplicate archive members were accepted.
- All 393 packages decoded with the original base's own Oodle decoder,
  including LZB16 and stored envelopes. Every file contributed shader records.
- 174,906 records deduplicated to 33,218 keys. Main's scan found zero additional
  shaders. No file was dropped because of an unrecognized record or decode
  failure.
- Android ARM64 rewriting completed for main, subsdk0 and sdk. No game-specific
  cut was added. NPDM system resource is zero; SDK strings identify 6.5.0.
- Full base Vulkan translation: 33,218/33,218 shaders, 48,750/48,750 modules
  passing SPIRV-Tools validation for Vulkan 1.3. Stages: 702 compute, 106 domain,
  116 hull, 26,082 pixel, 6,212 vertex. No unknown binding kinds, undecoded binding
  slots or remaining FP64 shader types. Uint and mixed outputs are included.
- The local source-built translator was checked against its own DLL fingerprint
  manifest; the source-only APK builds the Android translator from this tree.
  The repository's bundled desktop binaries and their lock were not published
  as part of this change.
- Shader impact sample against the pinned pre-change translator: 335 base
  library entries (254 pixel, 70 vertex, eight compute, two domain, one hull),
  with zero changed per-entry hashes. The base sample does not exercise the
  absolute high-bit LDC case; the synthetic regression does. The update's
  affected programs cannot be rebuilt without its bytecode.

## Automated regressions

- 29 UE3 parser tests passed, including new wide directory/block bounds,
  small-window zlib, control-first graphics/tessellation records, corrupt and
  unknown records, and legacy/stored Oodle routing. Existing Bulletstorm,
  Outlast 2, raw BulkData and inline LZ4 fixtures are included.
- The focused MK11 version tests check the exact historical table digests,
  per-stage counts, union/shared membership, Build IDs, relocated targeted
  sources, exact facts/pairs/locations, and rejection of missing own-version
  shaders. Synthetic LDC tests validate absolute high-bit addresses and signed
  register-relative displacements through the real translator and spirv-val.
- 103 existing Prepare/profile/rewriter/UE3 regressions passed (one skipped),
  including FighterZ multiversion, targeted split, resume and packer tests.
- Final combined Prepare/profile/docs/catalog run: 122 tests passed (one
  skipped). Ruff and Pyright reported no new findings versus unchanged main
  for the modified Python files and new tests. Existing findings remain.
- `t_nv` passed ASan/UBSan for allocator forwarding, absent original setter,
  callback preservation and both SDK memory-info layouts. Leak detection is
  disabled because this execution environment traces processes.
- The production movie queue fixture passed ASan/UBSan, including native texture
  capacities zero/eight, null/invalid object rejection, repeated AAC reset,
  stale input/EOS/seek/held slots and synthetic VP8/VP9 pictures. It does not
  emulate MediaCodec's PCM output.
- Native memory-budget regressions passed UBSan with 4 KiB and 16 KiB pages and
  the existing large-module/Xenoverse cases. All 229 runtime profile schemas
  were accepted; MK11's generic runtime profile generated successfully.
  All 229 compile-time and runtime profile values also matched field by field.

The exploratory complete tool suite ran 2,068 tests. It was not green: its
initial run had 29 failures, 74 errors and 94 skips, including missing Apple
libraries, existing stale source expectations, missing Clang, leak detection
under process tracing, and the temporary local Linux translator build.
After restoring the bundled desktop binaries and supplying the available
native tools, the failing groups were compared on a detached checkout of the
unchanged main. The same 101 failure/error reports were reproduced there.
The new missing validation-document link was corrected separately; no clean
full-suite or cross-game gameplay result is claimed.

The publication risk scan flagged the APK workflow and three parser lines.
The workflow change only selects this branch and includes MK11 in the existing
Android 12 permanently signed build. The parser findings are false positives
for the local `nc` control-length variable, not network or process operations.
No game payload, shader library, compiled translator or key is committed.

## Historical update limitations

The 76,865-key update profile and all its original shader tables, observed Mac
prewarm manifest and selected-key list are retained under `versions/v1703936`.
They are metadata, not original executable or shader payloads. Its module Build
IDs, memory configuration and depth mode are attributed to upstream evidence.
The 2,216 shared keys have matching stages and all shared compute facts agree;
their bytecode cannot be compared directly with the absent update payloads.
Update decoding, rewriter success, full SPIR-V translation and Android behavior
remain unverified. Do not require the owner to download the update for this work.

## Required Moto G100 validation

1. Install the signed Android 12 APK over the existing app. Keep saves.
2. Prepare the base. Confirm the selected main Build ID and 33,218 shaders;
   record Prepare peak RAM, elapsed time and storage. Verify there are no
   unreadable files or shaders missing from this version.
3. Boot with the system driver and an existing Turnip driver. Reach the title,
   license prompt, fighter selection and an offline fight. Check portraits,
   effects, depth, shadows, tessellated geometry and stability.
4. Play an opening/story movie, skip it, return to gameplay and repeat to check
   AAC, texture output, allocator use and decoder history.
5. Only when the owner's already-installed update is available, Prepare it and
   confirm 76,865 shaders with its historical Build ID. Keep its status
   experimental until that version is actually tested.

No Moto G100, Adreno compiler or driver was available in the execution
environment. SPIR-V validity is not proof of rendering correctness, physical
RAM sufficiency, performance or successful device initialization.
