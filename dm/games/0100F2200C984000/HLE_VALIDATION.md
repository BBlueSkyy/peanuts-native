# MK11 offline update-data initialization

Recorded 2026-12-05 on `feat/mk11-support`, preserving `2448a65e`.
The owner reports working base 1.0.0 gameplay; update 1.0.26 with 31 add-ons
remains at "Updating Game Data...". These findings do not claim that the new APK
has passed that screen on a phone.

## Inputs

The three cumulative HLE captures (`MK11_HLE`, `MK11_HLE_LATE`,
`MK11_HLE_FINAL`), the 13:33 runtime report, and the original update ExeFS were
examined. The NSO loader verified segment sizes and hashes. Update module IDs:

| Module | Build ID (profile identity) |
|---|---|
| main | `4f7ab1a3eefc7eb20413936e8e37c2e9` |
| subsdk0 | `5a7ada8dd7447c10aa244944f64d0aff` |
| sdk | `d145f1048fc57e03685da0441d823ce4` |

No original executable, disassembly, shader payload or raw player report is
included in this change.

## What the counters establish

| Call | At 240 s | At 480 s |
|---|---:|---:|
| NetworkSystemClock::GetCurrentTime | 10,347 | 27,138 |
| ToCalendarTimeInUtc | 10,272 | 27,063 |
| SubmitNetworkRequestAndWait | 24 | 64 |
| IsNetworkAvailable | 24 | 64 |
| GetFriendInvitationNotificationEvent | 7,292 | 21,682 |
| EnsureNetworkServiceAccountAvailable | 1 | 1 |
| WriteFile | 4 | 4 |
| CountAddOnContent / ListAddOnContent | 3 / 3 | 3 / 3 |

No BSD Connect was counted. Account token AsyncContext operations and invitation
pop operations were also absent. These counters rule out an observed BSD
connection attempt; they do not prove a particular endpoint state, the contents
of a timestamp buffer, or the PC of a waiting worker. About 60 invitation-event
queries and 70 clock reads per second are consistent with normal frame work
plus a worker polling at 10 Hz; this is a correlation, not a sampled backtrace.

## Confirmed clock defect and the startup deadline

- `main+0x1d1b73c`, `NRSDate::DateTime::PlatformGetNetworkUTC`, calls
  `GetCurrentTime` at `+0x1d1b758` with a stack output, ignores its Result, and
  passes the same output to `ToCalendarTimeInUtc` at `+0x1d1b760`. The output is
  not initialized before the read. The host previously returned RES_FAIL without
  writing it. Other callers include `appNetworkTime` at `+0x1109308` and the
  UTC-offset initialization at `+0x1d1a898` / `+0x1d1a8ac`.
- `CurrentUTCTime` at `+0x1d1b738` delegates to that getter. In
  `TweakvarDownloadJob::GetVersionHashFromServer` (`+0x1911964`), the read at
  `+0x19119b0` starts a five-second deadline. While the endpoint state at offset
  `0x144` is zero, the loop at `+0x19119e4` reads UTC again at `+0x19119f8`,
  computes elapsed time and compares it to 5,000 ms. It sleeps 100 ms before
  retrying. The timeout branch is `+0x1911a5c`. A stale constant UTC never takes
  this branch, independently of how long the host has run.
- `GetLatestVersionFromServer` calls that operation at `+0x19118d4` before
  proceeding with the version/download work. `Tweakvars::WaitForJobToComplete`
  checks the job at `+0x1914010`, and `GetTweakvars` at `+0x2521e54`. This gives
  the clock defect a concrete startup dependency. Whether that worker is the
  active blocker in the player's exact run remains a device-validation item.

The correction is a general host-time approximation for the readable cached
network clock, using the same anchored RTC infrastructure as existing clocks.
It advances through deep sleep, does not jump when the phone corrects its wall
clock during a run, and is independent of `DM_TIME`, `DM_TIME_OFFSET` and
`DM_FIXED_TIME`. It neither asserts a fresh network calibration nor enables
internet access. The `IsAccuracySufficient` symbol is not a PLT import of this
main, and no evidence here warrants changing its false answer. Existing
calibrated-network snapshot fields and the fresh-calibration task are retained.

## NIFM, account and events

- `NX64Networking::CheckNetworkAvailableThread` (`+0x1d3e7b8`) cancels the
  previous request at `+0x1d3e8b4`, submits/waits at `+0x1d3e8b8`, then reads
  availability and publishes false in the offline case. Its worker sleeps
  500 ms. The 64 blocking submissions are not evidence of an uncompleted NIFM
  request. The nonblocking request had only one submit and two hold queries,
  matching the existing pending-then-settled implementation. No NIFM change is
  made on this evidence; existing Pikmin 4 / Hades ordering is preserved.
- `OnlineNX64UserData::LoadData` handles failure of EnsureNetworkServiceAccount
  at `+0x1a55058` by publishing the initialized/local state at `+0x1a5506c`,
  clearing network fields and returning. `LoadNSAData` also returns false on
  failure. The counter stays at one and no token task starts. No fabricated
  account ID, token or online authorization is needed.
- The invitation event is queried in `ProcessSystemMessages` at `+0x125b8b4`.
  Its quiet event and zero pop calls are consistent with no invitations. The
  count alone does not justify signalling it or creating a synthetic event.

## Comparison with the owner's Strato

Read at `master` commit `1f0d6b1eea4c04f4d74eee060caf0f29e3fa6aae`:

- [Time core](https://github.com/BBlueSkyy/My-fork-Strato/blob/1f0d6b1eea4c04f4d74eee060caf0f29e3fa6aae/app/src/main/cpp/skyline/services/timesrv/core.cpp)
  seeds the network clock from the local clock context and supplies readable
  time independently of a live NIFM connection. Accuracy is a separate test
  using the context age, source and initialization. The Peanuts correction
  keeps that distinction; it does not copy Strato's IPC architecture or claim
  an NTP calibration.
- [NIFM request](https://github.com/BBlueSkyy/My-fork-Strato/blob/1f0d6b1eea4c04f4d74eee060caf0f29e3fa6aae/app/src/main/cpp/skyline/services/nifm/IRequest.cpp)
  moves a submitted request through OnHold to Accepted or Free, signalling its
  state event. With internet disabled, Free supplies the offline error. A
  completed offline rejection is not an endless pending request. Peanuts uses
  SDK-level hooks rather than these service IPC objects; the game's blocking
  caller already receives an immediate offline answer here.

## Validation

- Nine new process-isolated production-clock cases passed: output guards and
  UTC calendar, 480 seconds of deadline reads, backward/forward host corrections,
  deep sleep, user offset, user date, fixed user time, concurrent first reads,
  and availability independent of accuracy.
- The existing 35 sleep/restart/custom-time/snapshot checks passed before and
  after the change. Both clock targets also passed with UBSan.
- Five multiversion profile tests and two account/local-presence tests passed,
  including ASan/UBSan checks of local users, concurrent presence and offline
  failures. The existing 25 socket/eventfd checks passed, including offline
  socket failure and notification readiness. All 11 documentation checks passed.
- A private ARM64 replay executed the extracted deadline block, including its
  original elapsed-time arithmetic, with the endpoint held uninitialized and
  the DateTime reader supplied by the corrected production C clock. With an
  unchanged zero output representing one possible stale buffer under the old
  failure, 4,800 sleeps (480 simulated seconds) did not expire the deadline.
  The corrected reader took the original timeout branch after 60 sleeps
  (six seconds, because POSIX time has whole-second resolution and the test
  compares strictly greater than five seconds). Endpoints and external calls
  were controlled; this is not a full game or phone run.

The device test is to install over the current signed app and retry the same
1.0.26 configuration with its existing Prepare and 31 add-ons. The new code has
no game-ID gate, shader change, deadline override or forced network success.
If the screen persists, the confirmed clock defect remains fixed, but another
startup dependency will need runtime evidence. No merge or continuous build
monitoring is authorized for this change.
