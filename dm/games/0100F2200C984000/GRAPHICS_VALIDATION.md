# MK11 Android graphics validation

Recorded 2026-12-05, continuing `feat/mk11-support` at `90a018ca`.
No merge, changes to other experimental branches, or game payload publication.

## Confirmed defects and scope

The base-game video reaches an offline fight but shows large black arena regions.
The runtime log is from Moto G100, Android 12, Adreno 650, Turnip 25.3.0-R8
(Vulkan 1.3.325). Correcting the bugs below does not by itself establish that all
of those visual defects are resolved. No phone or Adreno execution was available.

### Partial SSBO stores

Ryujinx's vendored `GlobalToStorage.GenerateAtomicCasLoop` already lowers small
stores to 32-bit bit insertion and CAS. This differs from the original Yuzu bug:
Peanuts does not select narrow SSBO stores from arithmetic support. Its initial
read was ordinary, however, and its Android CAS accesses had no descriptor bounds.
The final Android pass now supplies guarded atomic load/CAS helpers. No native
8/16-bit storage capability, variable-pointer capability, retry cap or global
robustness setting is added. Signed stores preserve the same low bits; existing
sign-extending read lowering is unchanged.

The base library has these nine affected compute keys:

| Key | Partial-store sites |
|---|---:|
| `020142398bba7c02` | 3 |
| `0be647efff4a1c69` | 3 |
| `22e75bf87ab3f2e5` | 1 |
| `327672c55625d5c3` | 1 |
| `76f0aa2ea9e802e6` | 3 |
| `a7edaea12fd4ef4e` | 1 |
| `ad00129a0b0a9475` | 1 |
| `b0fc4f779801b46a` | 2 |
| `f1dcf63c837a0237` | 1 |

There are 12 byte-store and four half-word-store sites. The submitted log's
per-frame dispatch summaries include `0be647efff4a1c69`, `a7edaea12fd4ef4e` and
`ad00129a0b0a9475`. The base and one shuffle variant change: ten modules total.
This establishes execution-path relevance, not the cause of each black region.

### Storage images

Shader `54c07df66c259ee6` writes a formatless floating-point 2D storage image.
It has no partial SSBO store. The log names texture 778 / serial 530, 1920x1080,
NVN format `0x25` (RGBA8), DISPLAY/COMPRESSIBLE flags `0x9`, usage `0x17`.
Usage lacks STORAGE. The present ring retains displayed images across frames;
late promotion refuses to replace handles while those holders may read them.
Supported storage use is now requested before presentation can retain them.
Ordinary promotions also gain the missing source-write-to-transfer-read dependency.

The backend queries `VkPhysicalDeviceFeatures2` and enables its available core
features, including `shaderStorageImageExtendedFormats` and Vulkan 1.1/1.2 small
storage bits. These are separate from per-format storage support. The existing
format, shape, mutable-view, EXTENDED_USAGE and view-usage checks remain active.
A new log line records the enabled arithmetic/storage/image features separately.
No evidence required changing their enablement or reinterpreting MK11's formats.

## Original references

- Yuzu PR #12652 was verified from merge commit
  `c6c6bb4041d020c6ee068985add81daf4f7cf9b2`, whose second parent is
  `2a0d707ce1d4880dfcbd34c4d6572917a501f675`. Git object SHA-1s were verified
  against the archived pack index. The original changes in
  `spirv_emit_context.cpp` and `emit_spirv_memory.cpp` introduce U32 CAS fallback
  for U8/S8/U16/S16 stores, Device/Relaxed semantics and bit insertion. They still
  use an ordinary initial load and do not contain this descriptor-range guard.
  [Original commit](https://ni.4a.si/anonymous/yuzu/commit/src?id=2a0d707ce1d4880dfcbd34c4d6572917a501f675).
- [Strato #465](https://github.com/BBlueSkyy/My-fork-Strato/pull/465) separates
  arithmetic support from enabled SSBO/UBO storage features and integrates the
  bounded CAS compiler path. [Shader compiler #16](https://github.com/BBlueSkyy/shader-compiler/pull/16)
  supplies atomic initial reads, guards and unbounded retries. Their concepts
  apply; their C++ emitter and feature-selection code were not copied into the
  Ryujinx-based translator or used to change Peanuts' device feature policy.
- The Ryujinx baseline is the vendored 1.3.2-derived translator with the existing
  local changes documented in `dm/third_party/ryujinx/README.md`. Its SSBO,
  physical global-memory and shared-memory paths were examined separately.

## Completed validation

- **352 real Vulkan compute dispatches**, llvmpipe / LLVM 19.1.7, application
  API 1.3, Khronos validation layer 1.4.309 with synchronization validation:
  **zero validation errors**. No narrow integer/storage feature was enabled;
  `robustBufferAccess` and `robustBufferAccess2` were disabled. Only
  `nullDescriptor` from robustness2 was enabled for the null tests.
- U8/S8/U16/S16, 256 contending lanes, adjacent byte/half-word fields, descriptor
  offsets at device alignment, 1/2/3-byte ranges, complete and partial-word tails,
  nonzero base indices, high/negative indices, unsigned wrap and null descriptors.
  Every allocation word, including sentinels outside the descriptor, was checked.
  This does not define invalid misaligned guest half-word stores.
- Both Uniform/BufferBlock and StorageBuffer/Block fixtures, loop-header phis,
  native/Python byte equality, valid Vulkan 1.3 SPIR-V and idempotency passed.
  The upgrader uses the same pass and refuses unsupported changed variants.
- Actual 1920x1080 RGBA8 storage views and sRGB/R32_UINT views with EXTENDED_USAGE
  passed creation, content-preserving copy/readback and synchronization validation.
  The production usage/promotion test also passed with retained display holds,
  all-level/layer copy planning, source-before-copy ordering, binding invalidation
  and old-image retention.
- **Full base rebuild: 33,218/33,218 shaders, 48,750 SPIR-V modules**, every module
  valid for Vulkan 1.3; no unresolved binding kind or slot. The same ABI is retained.
- Selective upgrade rewrote nine entries, regenerating the shuffle variant from
  its corrected base in full-build order. Its entire library is **byte-identical**
  to that fresh full build: 510,547,426 bytes, SHA-256
  `13879292198d1af90d65022089ffa1f0f7cf16a2b229203cec88c545f3c929c6`.
  Unchanged compressed modules, reflection, bindings and prepared inputs are kept.
- Vulkan-focused Python graphics regressions: 29 tests, four skips (optional
  runtimes/environment); no failures. The separate real-Vulkan run above covers
  the optional partial-store runner. Launcher upgrade/BuiltWith tests: 29 passed,
  including JVM execution after adding the new hop.
- Broader backend comparison: candidate 99 tests versus unchanged branch 98;
  both have the same seven failure and four error identities and eight skips.
  These include old disconnected upgrade-hop fixtures, a stale source-shape
  assertion, missing platform/compiler tooling and an existing extraction-test
  annotation error. No new failure/error identity was introduced. The new
  production image test is the additional passing test. Full Apple host/Metal
  tests are unavailable on Linux; no clean whole-repository result is claimed.

- Final documentation and multiversion checks: 16 passed. Four CPU host image
  regressions (`fmtlist`, `imglife`, `texown`, `smap`) passed with leak detection
  disabled because LeakSanitizer cannot inspect processes under this environment's
  tracing. ASan/UBSan checks in those targets remain active. The new upgrade-pass
  test passed separately, including refusal without mutating an unsupported module.
- Full C lint/NDK syntax validation could not run locally: the host build used to
  make its compilation database requires platform tooling unavailable here. The
  signed APK workflow retains Android compilation and now requires the focused
  Vulkan, promotion, multiversion and launcher-upgrade checks before packaging.

## Prepared data and remaining device test

Chain `40ca6e35fdd2` and ABI `288a138fa7d1` stay unchanged; only the Vulkan chain
moves `ff83bf80b969` to `194f7a3d5172`. Existing matching libraries update before
launch through the launcher's checked upgrade transaction. They need enough
space for the new library and its existing safety margin; original prepared
libraries and saves are preserved. No full Prepare is needed for this path.
Other source versions, unchecked libraries or incompatible profile inputs use
the existing refusal/rebuild behavior rather than trusting an unsafe restamp.

Both base 1.0.0 and update 1.0.26 profiles, Build IDs, shader tables and memory
settings remain byte-identical to the branch baseline. Multiversion regressions
remain in the APK's required checks. The update's original shader/executable
payload is unavailable, so no complete update SPIR-V rebuild or update gameplay
result is claimed. The generic library hop applies to either game version when
its version/ABI/chain/inputs checks pass.

Install the signed APK over the current app and let its shader update complete.
Compare the same offline fight, fighter selection and arena changes with the
same Turnip driver, then with the system driver. Check the new enabled-features
line and the absence of the unbound storage-view warning. Remaining black
regions, effects, shadows, stability and performance require that comparison.

## Experimental BC alias submission-end drain

The MK11 1.0.26 device log of 2026-12-05 22:13 records compute shader
`db4c650ed89c46ac` binding a 1280x1080 source texture and a 320x270 UINT
storage image. It records seven selective BC3 copies and one deferred to the
next submission, with repeated pool finalization. The player confirms the
intermittent multicolor selection-screen corruption persisted with asynchronous
pipelines disabled, other Turnip drivers, and the storage alias, barrier,
replay, encoder and dispatch-order diagnostics. The logs do not establish that
a pending copy was actually canceled at the visible fault.

This reversible experiment adds `DM_VK_BC_SYNC_COMMIT=1` (default off for all
games). Record any remaining BC copies after render-pass end, uniform updates
and dispatch settlement, before command-buffer submission. The original
selective copies, dirty rectangles, pool validity checks and retirement path
remain unchanged. A source already finalized before recording reaches this
hook, a destination not yet created, and a missed read earlier in the same
submission are outside this experiment. It may add GPU copy traffic. No
shader, content, HLE, version-table or Prepare changes are made.

The APK's existing image regression suite now also extracts the production
BC queue/drain code, exercises it with mocked Vulkan calls and UBSan, and
checks the submission ordering. This is not a device GPU test. The isolated
C fixture passed locally; Android compilation and gameplay remain unverified.
For the test APK use only `DM_VK_PSO_ASYNC=0` and
`DM_VK_BC_SYNC_COMMIT=1`; the log should show
`bc alias sync: experimental end-of-submission drain enabled` when the hook
first sees pending work. Revert this one commit if the experiment fails.
