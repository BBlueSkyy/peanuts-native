# Shader split memory investigation

Experimental fork revision based on `fa2582bad9bb2bd97affb0bf6531b468f5dca59f`,
on the existing `feat/bulletstorm-support` branch and Draft PR #2. This preserves
the existing Android 12, Bulletstorm, Crysis, Stranded Deep and Batman changes.
No merge or upstream publication is part of this revision.

## Evidence and cause

The supplied rewrite logs 6–9 are identical: main, subsdk0 and sdk finish. Split
logs 7–9 are identical complete copies; log 6 contains the earlier portion. They
show J=4, a `MemoryError` at `unspill` / `ResultUnpickler(f).load()` after about
864 files, then another failure after indexing 896 of 1,941 files. The retry
fails after 28 seconds. The memory-plan line reports total/free system memory,
not process RSS; the logs cannot establish a device RSS peak.

The old `pooled` submitted every task and retained completed futures and their
results; its `kept` dictionary and the eager `ScanCache.have` retained complete
per-file payloads until `split_tables` finally deduplicated globally. Plain-file
tasks were batches of 16. `scan_batch_spilled` built the entire result list and
another serialized bytes object; `unspill` materialized the whole batch again.
On resume, `ScanCache` unpickled all cached results up front. `split_reuse.fill`
also eagerly collected reusable payloads. Thus duplicated shader bytes grew
with scanned files even when the number of unique shaders stopped growing.
The synthetic workload below reproduces allocation failure on that path.

With resume serialization disabled in an additional legacy four-worker run,
the same synthetic input fails specifically at `unspill` /
`ResultUnpickler(f).load()`, matching the device traceback. Parent RSS reaches
about 1,150 MiB before failure. This isolates completed-result retention and
batch deserialization from the separate `ScanCache.flush` allocation failures
seen in the cached synthetic runs below.

## Implementation

- `dm/peanuts/reuse/split_stream.py` owns the bounded path, used by default on
  both host and Android. Each worker handles one input and writes independent
  shader frames with `pickle.dump`; pipe futures contain only a small file
  reference. The parent consumes one frame at a time with `ResultUnpickler`'s
  existing class allow-list. No complete-batch `pickle.dumps` copy is needed.
- Full control/code bytes are stored in SHA-256 addressed disk blobs. Identical
  payloads across files share a blob. The resume index contains paths only;
  metadata is loaded per file. The global deduplication table keeps signatures,
  labels and analysis prefixes: code 0x80, control 0x80 (0x760 for compute).
  Mesh/task analysis and package output expand the full original payload on
  demand. These are the existing table-analysis requirements, not universal
  assumptions about UE3 offsets. No shader is skipped or newly deselected.
- Admission is bounded to twice the worker count, including active tasks;
  completed futures are removed. Below 512 MiB `MemAvailable`, admission drops
  to one until pressure eases. `BuildMemory` still chooses initial workers;
  Python split allocation failure now persists a lower plan for Retry too.
  `split_pool.py` remains shared with translation and is unchanged; the split
  caller bounds its submissions instead of changing other pool clients.
- Each completed input is atomically committed and fsynced independently.
  A failed input is never committed as a successful incomplete result. Resume
  verifies payload lengths and hashes in bounded chunks, once per distinct
  blob. Missing/corrupt entries rescan; an unpickling `MemoryError` preserves
  valid cache files. Cancel/failure closes workers before deleting transports;
  restart removes transports and partial writes left by a killed process.
- Persistent per-file reuse loads, checks and stores one input at a time.
  Sampled reuse checks retain keys, not original graphs. Its existing capacity
  policy remains. UE3 spool readers now append directly to `Shaders`, avoiding
  an additional list of all local records before deduplication.
- A shared formatter preserves original scan order, first-source and DLC
  precedence, runtime keys, collision detection, selected-set behavior,
  separable pairs, PSO pairs and facts. `DM_SPLIT_STREAM=0` retains the legacy
  orchestration for comparisons; it is not the production default or a memory
  recovery fallback.

Resume data has a versioned subdirectory. Legacy cache files remain intact,
but are not automatically trusted across a changed source digest/cache format.
The app deletes the job's intermediate data after a successful split, as before.
The memory bound is payload-independent of **file count**, not constant memory:
readers still need one input's local results/mapped pages per active worker,
plus metadata and pairs for unique shaders and small per-file indexes. A single
exceptionally large reader input can still exceed a device's memory. No result
establishes a universal RSS ceiling for all formats or unique-shader counts.

## Measurement method

Linux x86-64, CPython 3.14.10, python-lz4 4.4.5, psutil 7.2.2. These are local
measurements, not Moto G100 timings. Both versions use the real scan and output
writer, with the same inputs, profile, interpreter, hash seed and pipe-worker
path used by Android. J=1 has no child process. Resume/reuse are cold for each
benchmark; persistent per-build reuse is disabled for the timed runs.

`peanuts/scripts/bench-shader-split.py` samples parent and descendant RSS about
every 10 ms, and intermediate disk usage about every 200 ms. Worker RSS is the
maximum concurrent sum, **not** the sum of individual lifetime peaks. Total RSS
is the maximum concurrent parent+worker sum. Summed RSS double-counts shared
pages and includes mapped input pages. Sampling can miss short spikes; the
stream's own `VmHWM` is additionally logged. Disk includes named metadata,
payloads, transport and still-open unlinked `TemporaryFile` spools; output
packages are excluded. Counts are logical file bytes, not filesystem block
allocation. GC counts are sampled parent **GC-tracked Python objects**, not all
allocations or shader bytes. Values below are single observed runs.

The supplied ZIPs yield six RomFS files (four packages, global cache, and
PersistentCookerShaderData). The shader-bearing sample reproduces 12,884
records / 11,305 unique keys: 995 vertex and 10,310 pixel. This is not the
complete RomFS.

The synthetic workload has 128 entirely generated, fully compressed LZ4 UE3
packages, each decoding to 21,332,008 bytes: 2,000 unique shaders per package,
8 KiB code each, identical across packages. Total 256,000 records and 2,000
global unique shaders. Each benchmark process has a 1,536 MiB **virtual address
space** limit (`RLIMIT_AS`, inherited by workers); this is neither an RSS cap
nor an Android LMK model. Old failure timings are partial runs, not comparable
completion times.


### Sample measurements

| Version | Workers | Parent RSS MiB | Workers RSS MiB | Concurrent total MiB | Seconds | Disk peak MiB | Pending futures | GC objects peak | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| fa2582ba | 1 | 578.4 | 0.0 | 578.4 | 3.572 | 262.0 | 0 | 39,793 | Complete |
| fa2582ba | 2 | 377.7 | 587.0 | 672.5 | 2.562 | 262.0 | 1 | 42,608 | Complete |
| fa2582ba | 4 | 369.8 | 669.3 | 754.9 | 1.876 | 262.0 | 1 | 44,143 | Complete |
| Stream | 1 | 550.1 | 0.0 | 550.1 | 6.650 | 288.2 | 0 | 51,220 | Complete |
| Stream | 2 | 114.1 | 560.1 | 648.4 | 8.275 | 290.3 | 4 | 40,508 | Complete |
| Stream | 4 | 104.7 | 643.1 | 730.7 | 7.591 | 296.5 | 6 | 37,225 | Complete |

### Synthetic measurements

| Version | Workers | Parent RSS MiB | Workers RSS MiB | Concurrent total MiB | Seconds | Disk peak MiB | Pending futures | GC objects peak | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| fa2582ba | 1 | 1360.3 | 0.0 | 1360.3 | 4.455 | 20.3 | 0 | 38,088 | MemoryError |
| fa2582ba | 2 | 1243.0 | 1340.1 | 2052.7 | 7.474 | 1002.8 | 8 | 86,759 | MemoryError |
| fa2582ba | 4 | 1119.2 | 2269.1 | 2354.8 | 8.118 | 1330.2 | 8 | 67,641 | MemoryError |
| Stream | 1 | 68.3 | 0.0 | 68.3 | 13.370 | 142.6 | 0 | 27,875 | Complete |
| Stream | 2 | 32.5 | 109.0 | 139.3 | 10.548 | 165.5 | 4 | 32,945 | Complete |
| Stream | 4 | 33.0 | 194.6 | 222.7 | 10.382 | 184.9 | 8 | 28,471 | Complete |

In the sample the original 16-file batching produces just one active batch;
extra workers mostly contribute interpreter overhead. Four-worker parent RSS
falls from 369.8 to 104.7 MiB; total RSS falls much less because the input-reader
mapping peak still dominates. The new path is slower on this small sample.
The stream's parent VmHWM reaches about 116 MiB with separate workers and about
550 MiB in-process; this includes short peaks external sampling can miss.
The largest sampled worker peaks are about 546 MiB before / 516 MiB after.

The synthetic four-worker parent falls from about 1,119 MiB before failure to
33 MiB at successful completion. Pending tasks are at most 8 regardless of file
count. The old parent retains up to 48 complete cached results in this failing
run; the new cache reaches 128 path entries and zero retained full-payload
results. A successful 32-package control with four workers takes 5.530 s /
1,587.0 MiB concurrent RSS before versus 3.586 s / 221.8 MiB after (earlier
control run; disk totals there excluded unlinked spools and are not compared).
This completion-time control is separate from the 128-package failing runs.


## Equivalence and recovery checks

- All four TSVs and both shader packages from the sample match the baseline
  byte for byte for J=1, 2 and 4. Counts, source labels, keys, stage counts,
  1,990 separable pairs and record ordering remain unchanged.
- A successful 32-package legacy control versus the same 32-package streamed
  input: identical tables and packages. Repeating to 128 packages in the new
  path adds no unique shader and retains identical map/facts/pairs/packages.
  The file-coverage list correctly continues to include every scanned package;
  it is not claimed identical for different input lists.
- A raw `.nup` of the supplied sample through `partial_profile.py`, with J=4
  pipe workers, persistent per-file reuse enabled and the app's targeted/selected
  environment: all six output files match the folder/legacy reference byte for
  byte. The adapter correctly forces full coverage for the partial profile.
- Deterministic tests cover pending limits (4 tasks for J=2, 1 under simulated
  low memory), corruption, missing payloads, truncated metadata/transport,
  interrupted atomic writes, KeyboardInterrupt, worker/parent MemoryError,
  resume, selected shaders, hash conflicts, DLC precedence, mesh/task and
  compute facts, pairs and PSO pairs.
- Real SIGKILL of a four-worker synthetic split: five committed inputs kept
  byte-identical, four orphan transport files cleaned on restart, resumed
  tables/packages identical to the legacy control.

## Regression checks

The complete Peanuts Python suites and all `dm/tools/tests/test_split_*.py`
suites were run, plus shader/pair regressions, docs, Android game/catalog/font
checks, API 31 checks, UE3 legacy and LZ4 tests, and the Java memory-plan test.
Some suites require the repository on `PYTHONPATH`, an explicit `DM_GAME`, and
pipe workers because this environment forbids multiprocessing's AF_UNIX
forkserver. With those normal prerequisites their checks pass. Two unrelated
C tests pass under ASan with `detect_leaks=0`; LeakSanitizer cannot inspect
threads in this execution environment. No production source was changed for
these environment restrictions.

All 180 profiles pass both `gen_runtime_profile.py check-all` and
`check-profiles.sh`. Profiles and shader-chain files are unchanged. Existing
Batman's BMSG/Oodle reader tests pass alongside new LZ4/stored/multichunk tests.
There were no additional Crysis or Stranded Deep game dumps for runtime testing.

`check-launcher-java.py` compiles all 359 production launcher Java sources,
including the actual `PackService.java`, against the Android 36 platform jar
with JDK 17. Only Gradle-generated BuildConfig and resource IDs are stubs. It
does not replace resource linking, lint, native compilation or an APK build.
The new JVM test checks the logged device's 4→2→1 retry plan and pending limits.
The source/API 31 and JVM compatibility checks pass. SDK-dependent Android lint
and staged-native API checks are not claimed; no complete local SDK/NDK stage
was installed. The workflow now repeats the split regressions and full Java
compile before its normal APK task.

## Remaining limits

- The full 1,941-file RomFS was not supplied. Complete extraction and actual
  memory use on the Moto G100 still need the next device test. No boot, graphics,
  video or gameplay result is claimed, on either system or Turnip drivers.
- This revision changes extraction/storage, not translation. The 11,618 prior
  validated SPIR-V modules were not rebuilt/revalidated here; byte-identical
  translation inputs are demonstrated. No new translation success/failure
  count is inferred for shaders outside the sample.
- Per-input decode/mapping peaks remain; disk writes/fsync make the small
  sample slower. Many unique shaders/pairs still require metadata RAM, and
  intermediate metadata on disk grows with scanned results. Storage capacity
  errors stop safely rather than discarding shaders. No fixed RomFS limit or
  title-ID special case was introduced.
- Application ID, minimum Android version and permanent signing route stay
  unchanged. The existing Gradle/native-stage cache configuration is retained.
  One Android workflow is triggered by publishing this branch; its completion
  and APK availability are deliberately not monitored.

## Reproduction

Keep inputs and outputs outside the checkout. Install `lz4` and `psutil` in the
benchmark interpreter, plus the normal packer dependencies. Use fresh output
folders to measure cold extraction; repeating a folder measures resume instead.

```sh
python3 peanuts/scripts/split-memory-fixture.py '<work dir>/synthetic' --packages 128
python3 peanuts/scripts/bench-shader-split.py --repo '<checkout>' \
  --romfs '<work dir>/synthetic/romfs' --main '<work dir>/synthetic/main' \
  --output '<work dir>/bench-j4' --workers 4 --limit-mb 1536
python3 peanuts/tests/test_split_disk_stream.py
python3 peanuts/tests/test_split_memory_java.py
python3 peanuts/tests/test_split_reuse.py
python3 peanuts/scripts/check-launcher-java.py --android-jar '<SDK>/platforms/android-36/android.jar'
```
