# Approved fork consolidation

Base: official Peanuts Native 0.1.11, commit `663e598b3c9381410eae6ba66be1afe7dbf587ce`.
This is a source candidate for review, not a new APK release.

## Included changes

| Component | Scope | Evidence |
| --- | --- | --- |
| Android 12 Vulkan initialization | Loader 1.1/1.2 with a physical device supporting Vulkan 1.3; required dispatch checks and matching API31 readiness | Production-block UBSan dispatch fixture and JVM readiness checks |
| Compact cube views | Convert explicit cube ranges to bounded face ranges; support one-cube arrays, preserving 2D face registrations | Production-view UBSan tests; existing offscreen fixture retained |
| Video EOS timestamp | Empty video EOS retains the last decoded picture time; audio and codec reset semantics preserved | Production queue/worker ASan/UBSan regression with synthetic pictures |
| Permanent signing | Preserve the existing app suffix and signing secrets, verify the signed APK | Prior certificate continuity established in existing successful fork workflows |
| Manual Android workflow | Official game selection only; directed checks before the native packer; no push trigger | Workflow inspected and parsed; no execution requested |

The EOS sanitizer fixture runs explicitly on Linux; Apple decoder tests remain in the existing `t_movie_avc` suite. The optional cube baseline comparison names the official ancestor rather than discarded experimental history.

The two `DM_TEST_MEMORY_POSIX` guards in the platform header are a compile-only dependency of the portable decoder fixture. They do not enable a new production host platform. The decoder fixture uses an existing official profile and does not require the experimental Bulletstorm profile.

## Deliberately separate work

RPF6 strict decoding and FighterZ metadata protection are on `audit-fixes/rpf6-dbfz`. Black Flag source provenance and its DLC test fixture are on `audit-fixes/black-flag-prepare`. The decoder CI dependency is also prepared on `audit-fixes/bulletstorm-ci` and `audit-fixes/milk-ci`.

Those lines preserve their existing experimental implementations. Their correction does not automatically approve their game support or import their inherited profiles, full-scan protocol, relaunch path or runtime experiments here. In particular, this branch contains no new game profile, partial/full-local scan acceptance path, command overflow, local UDP backend, temporary graphics diagnostics, geometry-capability change, or unvalidated 60 FPS mode. Existing official profiles and source features remain the base.

Heap/partial-unmap and module-accounting candidates still require their shared dispatcher changes to be reconciled and tested together. Touch layout and standalone DLC functionality still require their identified end-to-end validation. They are not silently replaced by older versions.

## Validation and release gates

The historical directed run on the 0.1.10 source executed 26 tests: 25 passed and one existing offscreen Vulkan case was skipped because SPIRV-Tools was unavailable. These results are retained from the earlier execution record, not presented as new 0.1.11 runs. It covers loader dispatch, readiness, production cube views, video EOS under ASan/UBSan, documentation, the guest Vulkan route and the touched Android12 API guards. A skipped test is not a pass. There has been no Android APK build, complete Android Java/NDK compile, new phone test, shader library rebuild or remote mutation in this preparation step.

Before release, run the retained offscreen test in its provisioned environment, compile the real Android app and native sources, and validate initialization/presentation and representative gameplay on the target phone. Preserve the permanent certificate and package identity. The workflow is manual only; it must remain untriggered until the owner authorizes a build.

No shader translator, profile input, chain header, ABI or official game selection changed. These isolated runtime changes do not themselves require rebuilding all shader libraries. No compatibility stamp is invented to bypass normal checks.

## Base update to 0.1.11

The update adds 67 official commits over the previous official base. All five own patches replay unchanged: `git range-diff` reports equality for each patch. The only directly overlapping path is the generated symptom index, where the 12 official additions and the three fork entries are both retained. The other 21 owned files are byte-identical immediately after rebase. Only this note is subsequently updated to describe the new base.

The new default version-code calculation in `android/app/build.gradle` is retained. The explicit `nxVersionCode` property used by the private manual workflow remains supported, and the generated BuildConfig field types are unchanged. Official CRT/presentation, launcher, importer, scanner and profile changes remain intact; no old whole-file copy replaces them. No chain, ABI, vendor or profile change was introduced by this adaptation.

Update-specific verification: 14 documentation and Android12 API-guard tests pass. Workflow parsing confirms a manual-only trigger, pinned actions, API31, the permanent package identity and the official game selection. Previous runtime/parser/Prepare results remain historical; the audit and completed fixes were not repeated. Android APK/NDK compilation, device runs and the previously skipped offscreen test still require their separate release validation.
