# Command callback control and initial SDK 4 pool records

The focused POSIX regression runs the production command-memory implementation
from `hle_nvn.c`, with the actual `nvn_obj.h` and `nvn_cmdarena.h` definitions.
It includes the complete segment allocator/ownership and recording section, plus
the production pool setters, scissor command, callback switch and usage getter.
The guest write-preparation, SDK query and descriptor-table lookup are external
boundaries supplied by the fixture. No Metal/Vulkan replay or ARM64 guest
callback execution is claimed.

Validated on the combined production commit `cdc690036`:

```
python3 -m unittest dm.gfx.tests.test_nvn_command_memory -v
NVN_CMDMEM_SANITIZE=1 ASAN_OPTIONS=detect_leaks=0 python3 -m unittest dm.gfx.tests.test_nvn_command_memory -v
```

Each command passed 10 tests with zero skips. The second compiles and executes
with AddressSanitizer and UndefinedBehaviorSanitizer; leak detection was disabled
for this environment. The fixture can compile with the system POSIX C compiler;
there are no game files, GPU libraries or profile-specific addresses.

Cases cover callback enablement by default and explicitly, disabled callbacks
using a host segment without calling the guest, two unsuccessful callbacks then
host fallback, and changing to disabled after a guest segment fills. The latter
checks the real JUMP chain, no write beyond the guest grant, and accumulated
usage including the JUMP. Recorded handles remain readable after Finalize.

SDK 4 cases cover texture/sampler prefix order in both directions, its flush
before the first real command, EndRecording with only the pending state prefix,
and exact recorded opcodes, pointers, sizes and callback counts. Negative gates
cover other SDKs, no recording, no control grant, no callback, disabled callback,
a repeated pool kind, a third pending record and existing command memory.
SDK 5's actual setter records eagerly. Finalize of a pending prefix does not
call the allocator; Initialize clears pending state and restores default callback
enablement. These tests add no experimental host-overflow switch or behavior.

No device session or complete macOS graphics suite was run for this fixture.
