# Stable launcher extraction validation

## Independent touch controls

Restores the final generic touch-control changes from the compatibility branch
(original commits 58f64866, 8ff9ebe7, e189fb51 and c6bfb978), without its game
profiles, memory changes or diagnostics. Each control can be moved and resized;
legacy group transforms remain a baseline and settings remain per screen shape.

`python3 -m unittest dm.tools.tests.test_android_touch_layout -v`: 7 tests passed.
The JVM harness executes the production geometry, persistence, editor and input
methods with Android I/O stubs. It checks independent movement and restart
persistence, legacy transforms, rotation profiles, button and pinch bounds,
pointer IDs/cancellation, reversing a drag at the edge, malformed saved values,
visibility modes, and guest-input suppression during editing.

No physical-device run was available in this session. Rendering, haptics,
physical multi-touch, system/Turnip driver runs and Moto G100 ergonomics remain
unverified; these source-level tests do not establish a game's playability.

## Single, multiple and folder DLC selection

Restores d6e54bf0's generic picker functionality, adapted to the current launcher
and all four already supported formats (.nsp, .nsz, .xci and .xcz). This chooses
inputs for the existing build/import pipeline; it does not introduce a second
importer transaction. Official 0.1.11 library rescan, beta and firmware feedback
changes remain present.

The new JVM cases execute the actual DLC branch of `LibrarySettings.result` and
`GameSheet.pickDlcs`, including its worker thread and late UI callback. They
cover single-file and ClipData routing, immediate folder children, all supported
extensions, duplicate/scanned files, foreign or mixed title records, unreadable
and empty packages, missing files, cancellation, inaccessible providers, and a
probe completing after its sheet closes. Probe records and document-provider
access are mocked; encrypted package import and Android picker rendering are
not tested here.

Combined directed command:

```
python3 -m unittest peanuts.tests.test_dlc_picker peanuts.tests.test_dlc_inputs dm.tools.tests.test_android_touch_layout dm.tools.tests.test_android_screenfit -v
```

Result: 30 tests passed, zero skips. No shader-library rebuild is required by
these launcher changes. Device-level import, update/DLC gameplay compatibility,
rendering and touchscreen feel remain unverified.

## Preserved experimental standalone DLC candidate

The complete extracted candidate (DlcStore, DlcContainers, DlcInstall, mount
wiring and Manage DLC UI) remains in local branch
`candidate/standalone-dlc-20261203`, commit `255a2d2e`. It is deliberately absent
from the stable extraction. This preserves source for future work rather than
losing it. The commit is a checkpoint, not an approved merge unit.

`DlcInstall.install` checks `BuildPipeline.busy()` only on entry and does not
reserve the build/import pipeline. A build started while its worker runs can
use the same process-wide importer key/error/cancellation state. Its own
`synchronized` method serializes other DlcInstall calls only. Before promoting
standalone installation, coordinate all build, resume and legacy Prepare entry
points with one importer reservation, test cancellation and competing starts,
and exercise immutable-container/index rollback and mounts on-device. Its
content-only import also cannot provide missing DLC shaders; the existing UI
warning must remain. None of those claims is established by the picker tests.

## Default local account image

Restores def9a094's independent profile-image fallback, retaining the current
upstream `HLE_FORCE_BIG` user-creator entry (an important adjacent stack fix).
The selected image is copied only when the entire image fits; failures report
zero bytes and leave the destination untouched. Unknown users still fail.

The historical commit did not include its original image generator, so its
historical byte provenance is unproved. The new `neutral_jpeg()` regression
independently derives all 548 embedded bytes from explicit baseline JPEG
parameters: 256x256, zero DCT coefficients, one quantization table and DC0/EOB
Huffman codes. Pillow independently decodes it to uniform RGB(128,128,128).
This provides a reproducible synthetic asset without a bitmap or game input.

`python3 -m unittest peanuts.tests.test_account_image -v`: 2 passed, zero skips.
`dm/host/tests/t_account_image.c` executes the actual HLE implementation, with
only its ARM64 entry trampoline replaced for direct host calls. Normal and
ASan+UBSan runs passed (leak detection disabled in this environment). Cases
include null output arguments, unknown/null user, zero/short/exact capacity,
buffer canaries, missing custom image, selected-image short-buffer failure,
valid selected image, exactly 128 KiB, over-limit and malformed image fallback.
The test uses generated JPEG COM padding and leaves no image in the repository.
These test the HLE response; an end-to-end guest account call remains untested.

Additional launcher validation: `peanuts/scripts/check-launcher-java.py` with the
real Android 36 platform jar compiled all 533 Java sources, including on-device
PackService, successfully (Java 17/deprecation warnings only). The targeted new
Python tests pass ruff. Pyright was unavailable in this environment.
