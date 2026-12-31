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
calling the platform change validated. Neither gameplay nor this acceptance
checklist has been performed on a real phone for this PR.
