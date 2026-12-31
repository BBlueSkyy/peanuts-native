# Experimental Android 11 support

The launcher defaults to `minSdk 30` (ARM64). `-PnxMinSdk=30`, `31`, `32` and
`33` are supported; compile SDK 36 and target SDK 35 are unchanged. Android 11
is experimental: successful static checks are not evidence of gameplay on a phone.

The intended first device is Snapdragon 855 / Adreno 640 with an Android 11
compatible Turnip build. No particular Turnip version or vendor kernel has been
validated by this change. Install the driver through Settings, then inspect the
GPU readiness report for the selected driver, including any per-game override.
The system driver can still be selected. A custom driver failing to load is not
proof that the system driver satisfies the requirements.

## Platform paths

- Rumble and UI haptics use the legacy phone and InputDevice vibrator on API 30.
  API 31+ retains VibratorManager routing. Controller motion and battery reporting
  require API 31; API 30 retains phone motion and controller buttons/sticks.
- The launcher uses its existing Frost drawing on API 30. Window blur and
  RenderEffect remain available on API 31+, and AGSL on API 33+.
- Mixed audio follows AudioManager mode changes via a listener on API 31+ and
  a 250 ms mode sample on API 30, without phone-state permissions. The watch is
  removed when the game activity closes. API 30 retains display-cutout insets;
  rounded-corner radii and display-product/SoC details use guarded newer APIs.
- Prepare uses the API 30 notification behavior, and exact alarms need no
  Alarms & reminders permission below API 31. Blur style attributes are in
  values-v31, so the base theme remains usable on API 30.
- PackageInstaller requests explicit user action on API 31+. API 30 uses its
  normal confirmation flow and mutable PendingIntent, without the newer setter.
- Java library desugaring supplies Java 11 helpers such as String.isBlank and
  String.repeat used by imports, saves and release notes on older Android.
- Existing scoped-storage/SAF permissions, private driver installation, signature
  permission for internal broadcasts, stream helpers and app-private saves stay
  in use. No new broad storage permission or save migration is introduced.

The vendored libadrenotools and linker namespace loader are preserved. Their
existing minimum check is API 28; they and libhook_impl compile for API 30. The
optional ADPF functions already use dlsym, and window frame-rate selection already
has a dynamic lookup. No API 31 shim or replacement Vulkan loader is added.

## GPU requirements

The existing Vulkan 1.1 loader / Vulkan 1.3 driver implementation in vka_dev.c
and vka_readiness.c is unchanged. Readiness still requires a graphics+compute
queue, timeline semaphores, dynamic rendering, swapchain, descriptor features and
usable guest-address memory. The previously tested exported-memory alias is the
existing alternative to placed maps; Android 11 adds no capability override.

BC/ASTC format support, sparse residency, memory limits and other profile needs
are read from the selected driver. No extensions, texture formats, memory budgets
or pipeline features are assumed from the Adreno 640 name. Preparation, pipeline
creation, drawing and presentation still need a real device test.

## Android 11 custom-driver startup crash (fd5a0b8d0f55)

A Redmi K20 Pro (Android 11 / API 30, Snapdragon 855 / Adreno 640) completed
Super Mario Bros. Wonder's Prepare (12,817 shaders, 16m54s). Both subsequent
launches stopped in nxreadiness with SIGSEGV/SEGV_ACCERR and PC equal to the
fault address, before guest execution. The tested APK was recovered from
Actions run 52994512186, artifact 18341064949, and libnxhost.so's Build ID
d9ff2b59ed25de742bd2655c37ea3593fcf1d906 matches the log. Its
nxhost_vk_readiness+556 (0x4fab20) is the indirect vkCreateInstance call
(`blr x19`), not the guest executable or texture/shader code.

The faulting loader PLT used x17 as its target. Frame #00 (APK mapping
offset 0xd16000, PC +0x170) resolves to APK offset 0xd16170. The APK's
libhook_impl.so starts at 0xcd4000; the offset within that ELF is 0x42170.
Its last writable PT_LOAD maps file offset 0x420d8 at virtual 0x4e0d8:
the target is virtual 0x4e170, exactly the exported eight-byte OBJECT
`android_get_exported_namespace` in .bss (not a FUNC or executable mapping).
This accounts for the instruction-fetch permission fault and independently
matches [the Android 11 loader symbol collision reported in BOTWRecompAndroid #790](https://github.com/mamcjr/BOTWRecompAndroid/issues/790).

The hook was global to supply Qualcomm's Binder annotation symbol, but the
static namespace helper library had default C++ visibility. It exported
function-pointer data with the same names as platform functions. The
correction hides that static archive's symbols in both libhook_impl.so and
libnxadreno.so. It preserves DF_1_GLOBAL and the public Binder annotation,
init and hook functions, with no new mmap/mprotect behavior, no driver
replacement, no version requirement relaxation and no change to libvulkan's
memfd transport. The existing PR #2263 equivalent loader/device version
gates are already present and address a different failure mode.

The signed API 30 APK workflow now audits the actual dynamic symbols in the
three packaged libraries with android/host/check_driver_exports.py. The
original tested APK fails this audit; rebuilt ARM64 hooks for API 30, 31 and
35 pass it. The output symbol audit and host compatibility tests are not a
new Android device run. Retest by updating the Experimental package over the
existing install using the same driver and game: the Prepare chain, pack
format, game profile and saved files have not been changed.

## Automated validation

Run `python3 -m unittest dm.tools.tests.test_android_api30
 dm.tools.tests.test_android_readiness dm.tools.tests.test_vulkan_loader_compat`
(on one command line). The API suite runs Android lint for minSdk 30/31/32/33
when ANDROID_HOME and a JDK are available, requiring zero NewApi/InlinedApi
findings. It exercises vibrator routing with JVM platform fakes, receiver
isolation, stream helpers and synthetic readiness facts. Missing mandatory GPU
features fail on every supported API. These tests do not emulate an Adreno GPU.

With PN_STAGE pointing to the actual packer stage and the NDK installed under
ANDROID_HOME, the suite audits its ELF imports, including Python extension
modules, against API 30 system libraries. The APK workflow requires this audit
after restoring/building the real stage. The normal build links the host, JNI,
importer and driver hooks for the APK's minSdk. Local validation also cross-built
all 527 native targets/objects for API 30 and audited the resulting libraries;
the pinned CPython 3.14.6 Android distribution passed the API 30 import audit.
The full NativeAOT/SPIRV-Tools stage is validated by CI, not by that CPython check.

## Experimental APK and device acceptance

Download the APK from the Android consolidated APK run for `feat/android11-api30`,
under Artifacts > `peanuts-android11-experimental-api30`. A branch update or open
Draft PR alone does not confirm that an Actions run has started.

The dedicated branch's existing APK workflow selects minSdk 30, label
`Peanuts Android 11 Experimental`, and package
`dev.nxnative.android.peanutsexperimental`. It keeps the permanent signing key
and certificate verification. It installs beside the consolidated
`dev.nxnative.android.peanutsapi31` app; it updates an existing Experimental app
with the same package and signer. Each package retains its own data directory.

On Snapdragon 855 / Android 11, record the exact APK commit and Turnip version,
then test cold launch, driver import/selection, readiness report, base/update
import, Prepare, Vulkan graphics self-test, gameplay, touch/gamepad input,
rumble, audio, pause/resume and save/reload after process restart. Collect the
run and preparation logs. Repeat a known working game on Android 12+ before
calling the platform change validated. Gameplay and the full acceptance checklist remain unvalidated after the
Vulkan hook correction; the original API 30 candidate did complete Prepare.
