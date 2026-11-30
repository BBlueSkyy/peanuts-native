# Bounded movie-stop capture

This is diagnostic instrumentation, not a movie, scheduler or decoder fix. The
root cause of the campaign stall remains unconfirmed. No buffer is released,
frame skipped, synchronization result changed or shader rebuilt by these options.

The existing `DM_PROBE` showed guest calls, but suppressed hits were lost and
the guest thread dump omitted native frames. `DM_WATCH_DETAIL` now retains mixed
native/guest frames and the outer native-wait entry chain. `DM_WATCH_READ` reads
bounded, pointer-relative regions. `DM_PROBE_INTERVAL_MS` limits printing, while
`DM_PROBE_RING` retains four recent hits per site in memory, including suppressed
hits. Its records contain timestamp, thread, frame, SP, FP, LR, x0–x3, x19 and x20.
No recording path waits for a ring slot; contention is reported as dropped records.

## Capture on the device

Use the diagnostic APK built from this revision, with the existing prepared pack
and shader library. The old `03c7ff20` APK does not implement the new options.
No Prepare or shader rebuild is required.

Copy the lines from [bulletstorm-movie.env](../diagnostics/bulletstorm-movie.env)
into **Bulletstorm's own environment settings**. Alternatively, append them to
`env-01003DD00D658000.txt` in the app's existing files directory. Preserve unrelated
settings and saves. Do not put these lines in the global environment file.

Start the game and reproduce the campaign black screen within two minutes of
launch. `DM_WATCH=120` takes the final dump and intentionally ends the process
at approximately 120 seconds. Export that run's complete log through the existing
launcher. Remove these diagnostic lines afterward. No extra gameplay run or
additional APK is needed for this capture plan.

The build guard expects the runtime's 32-character NSO build ID:
`main:32fc35df1c50e1f139b180e1c938db97`. On mismatch the configured probes and
memory regions are refused. The full 32-byte NSO ID has trailing zero bytes;
those bytes are not part of the runtime's ID string. All addresses below are
module-relative or read through live pointers; no previous-run heap address is
reused.

## Reading the result

`PROBE` lines retain their timestamp, frame and guest thread ID. Each site prints
at most once per two seconds, up to 80 times. The final `probe count` lines show
total hits, including suppressed ones. `probe recent` records are the last four
retained hits per site, ordered by their `seq` when analysing them. Sequence
numbers are **per site**, not a shared entry/return ID. Pair records using thread,
object, timestamp and normalized SP. A function-entry SP equals its return-site
SP plus that function's stack allocation. The bounded ring may wrap; absence
from the ring alone is not proof that a call never occurred. Use counts and the
sampled history too.

| Main offset | Observation | Object / stack correlation |
|---|---|---|
| `0x6b4370` | Stop entered | x0=M; x1=wait; entry SP |
| `0x6d7280` | Playing predicate entered | x0=M; dump at M+0x70 includes P and M+0x78 |
| `0x62f150` / `0x62f1b8` | Player update entered / leaving | entry x0=P, return x19=P; SP delta 0x90; void return |
| `0x62f5e0` | Cached-format query returning | x0=bool result, x20=S; format dump at S+0x4a0 |
| `0x62e3a0` / `0x62e82c` | Image-resource preparation entered / leaving | entry x0=P, return x19=P; SP delta 0x80; void return |
| `0x62f5f0` / `0x62f764` | Frame consumer entered / leaving | entry x0=S, return x19=S; SP delta 0xb0; exit x0=bool result |
| `0x62f724` | GetOutputBuffer returned | w0=SDK result; x19=S |
| `0x62f73c` | ReleaseOutputBufferIndex returned | w0=SDK result; x19=S |
| `0x762a10` / `0x762a20` | Render command before / after Execute | x20=command; same SP; after w0=command byte count |
| `0x762e70` | Render fence entered | x0=command; dereferenced +8 is the completion counter |

All probe sites replace a non-PC-relative instruction, and their x16 scratch
register is dead at that site. `DM_PROBE` still incurs a trap on each hit, even
when a log line is suppressed. Avoid adding hot-loop sites or using print-every-
hit options. No on-device timing claim is made for this instrumentation.

M is read from `*(main+0x47bb530)`, P from `*(M+0x70)`, and S=P+0x340. The final
`watch memory` block contains:

| Region | Relevant fields |
|---|---|
| `movie` | M+0x18 delay, +0x1c flags, +0x38 playlist, +0x70 player, +0x78 playing |
| `player` / `active` | P+0x18 pause, +0x50 notification-related object, +0x68 video buffer; bytes +0xeb8/+0xebc |
| `queues` | Input indices at S+0x430, consumer mutex S+0x440, audio/video queues S+0x460/+0x470 |
| `format` | Format mutex S+0x480, cached dimensions/crop S+0x4a0 and output size S+0x4c0 |
| `end` | Presentation state S+0x500, EOS S+0x530 and P+0x875 predicate flag |
| `render` / `command` | Q at main+0x417cc58: published write +0x10, read +0x20, wake object +0x30; bytes at the current read pointer |
| `render_id` / `suspended` | Renderer SDK thread ID and main+0x20731b0 control word |
| Remaining regions | SDK job, decoder events and both MultiWait objects |

`fence_candidate` assumes the current command is the 0x20-byte movie-stop command
followed immediately by the fence. Interpret it **only after** checking both
vtables in `command`; it can otherwise be invalid or refer to another object.
The stop's vptr is main+0x1e7a190; the fence's is main+0x1eaa420. Memory reads are
sequential, not a globally atomic snapshot; begin/end timestamps expose the
window, and thread/probe timestamps must agree before concluding a dependency.

The detailed thread dump associates guest handle, SDK thread ID and native TID.
It prints PC/SP/FP/LR, registers and bounded readable resource candidates. Native
return addresses are normalized for Android PAC as in the existing host-thread
dump. The outer-wait chain is explicitly an **entry** snapshot, distinguished
from active frames; its age belongs to that outer wait. Raw resource candidates
are not asserted to be mutex owners. Existing SVC wait-object and handoff/history
output is preserved. Frame-pointer unwinding can still stop at code without a
frame pointer: do not reinterpret unrelated stack words as an active chain.

The workflow retains unstripped host symbols beside the APK artifacts for exact
symbolication of native offsets. These are host symbols, not game code.
The added symbolization and output occur after resuming the inspected thread;
registers, frames and resource bytes are copied while it is stopped. A completed
wait's entry snapshot is cleared, so a later service handoff cannot inherit it.

## Questions this capture answers

1. Does the renderer remain in the stop Execute, an earlier command, or queue wait?
2. Does Tick reach the player update and consumer, or return on suspension,
   pause, missing format or missing buffer? Which observed field proves that gate?
3. If a consumer enters without returning, which active native/guest call and
   synchronization resource hold it? If it returns, what result and queue state?
4. Are the acquired decoder indices still in S+0x470 while EOF cannot complete?
5. Does the pending CPU fence remain behind the stop? Only a demonstrated
   producer/owner dependency closes a circular-wait argument.

Validation is limited to the new diagnostic parser, sampling, ring concurrency,
frame capture and capture-plan checks. Previously passed decoder/synchronization
tests are not rerun. Device capture, timing and root-cause confirmation remain
pending the exported log.

The general environment-table check also finds three pre-existing undocumented
switches (`DM_LOCAL_UDP`, `DM_SPLIT_MAX_PENDING`, `DM_SPLIT_STREAM`); their rows
are already absent at `03c7ff20`. This diagnostic revision documents its five
new options and leaves that separate documentation gap unchanged.
