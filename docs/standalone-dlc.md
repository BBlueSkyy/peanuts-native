# Independent DLC management

The game page's Build area has **Manage installed DLC**. **Add / Choose** keeps the
existing multiple-file and folder selection. **Install selected DLC** imports only
new selected add-ons. The installed list distinguishes separate imports, content
in the prepared game, pending processing, missing files and removed content. Choose
an installed title to remove it individually. Restart the game to apply changes.

Installing content is independent of importing or preparing the base game. A DLC
added before the first Prepare can be checked on the first launch after Prepare.
The existing DLC-during-Prepare route remains available. NSP/XCI direct games,
folder dumps and NUP games share the same separately installed-content index.

## Cause and recovered work

The consolidated launcher saved selected DLC file paths for a future Prepare.
Selection after Prepare did not publish new AOC mounts. A visible selected file
therefore did not mean that the game had received its content.

The earlier implementation is commit `9b5e0546`, adapted by `3564bed9`. Its atomic
index and immutable containers were useful, but its entry-only `BuildPipeline.busy`
check did not reserve anything. A build could begin immediately afterwards and
share the importer's cancellation/key state. It also offered management only for
ready NUP bases. This branch recovers those classes and replaces the busy check.
The existing multi-file picker from `63850f72` is retained.

## Transactions and concurrency

- `ContentLock` reserves content operations in the process and with an OS file
  lock across processes. BuildService, Prepare, pack import, install, removal and
  refresh participate. Nested Prepare calls on the build's thread are reentrant.
  Launch takes a nonblocking reservation for its snapshot and mount creation.
- Importer JNI methods share their Java class monitor. Cancellation stays outside
  that monitor so Stop can interrupt a writer; BuildService sends it only while
  its worker owns the content reservation. It cannot cancel a DLC transaction
  that is ahead of it in the lock queue. The packer's tool reservation separately
  serializes DLC shader work with Prepare, upgrades and mod processing.
- Each import gets an immutable unique NUP. Full application/title IDs, kinds,
  RomFS presence and the exact imported ID set are checked. The existing native
  integrity verification remains in force. Already installed IDs are excluded
  even when input packages overlap. A missing or unreadable installed container
  can be repaired from the original DLC dump.
- The NUP is synced before an atomic `installed.tsv` rename publishes it. A failed
  writer or shader tool never replaces this manifest. Process death leaves either
  the previous snapshot or a complete published one; partial/unreferenced outputs
  are not mounts. An invalid manifest is reported rather than replaced silently.
- Removal records a tombstone, including for embedded/prepared add-ons. Immutable
  files are retained because a running game may still be reading its previous
  snapshot. Unreferenced files/generations are currently retained; storage cleanup
  is a limitation, not permission to delete live content.

## Additional processing

Each new container is scanned with the existing shader splitter. Only keys absent
from the game's playable library are requested from the existing translator; its
strict requirements and SPIR-V validation remain enabled. Supplemental libraries
use the existing host library mechanism. The base pack, rewritten executables and
shader library are not overwritten.

Results are written into a unique asset generation. An atomic receipt publishes
only a completed library or a completed scan with no new shaders. Receipts depend
on the prepared pack, base-library identity, shader chain and DLC/scanner source
fingerprints. A stale receipt triggers only DLC processing before the next normal
launch. A launch bypassing that check fails safely if it needs pending assets.

This path explicitly refuses DLC runtime modules requiring the NRR/NRO rewriter,
and shader pairs requiring an existing base vertex module to be rebuilt. These
cases must currently use Prepare with the DLC originals. It does not declare such
content usable without the required processing. No shipped shader profile, build
ID, memory setting or translation-chain header is changed.

AOC uses one validated link per active ID. Tombstones suppress every mount form
for the removed index. Its first enumeration now uses `pthread_once`, so concurrent
Count/List calls observe a complete sorted list rather than a partial scan.

## Validation and device checks

The regression tests use synthetic dumps and real NUP readers, manifests and mount
resolution. Android binding and the JNI writer are separate test boundaries;
independent native tests exercise the actual importer, hash verification, direct
NSP/XCI readers, duplicate inputs and DLC-only incremental filtering.

The recovered FighterZ corpus supplied one real compute shader for an additional
end-to-end check: NUP scan, selective translation and Vulkan 1.3 `spirv-val` passed.
With the prepared corpus library supplied, the same shader required no translation.
No game bytes or generated libraries are included in this change.

Automated results do not establish Moto G100 compatibility. Still required on the
Moto G100 / Android 12 / Adreno 650, on the system driver and Turnip:

1. Install this APK over the permanently signed app and retain the existing
   FighterZ 1.50 Prepare. Install multiple selected DLCs and confirm the AOC log and
   the game agree about the contents.
2. Add another DLC, remove only one, restart the app and check persistence. Repeat
   with FighterZ 1.0.0 and a direct NSP/XCI and NUP base.
3. Queue Prepare/Rebuild during a DLC operation, stop a waiting build, and interrupt
   an installation. Confirm earlier contents and the prepared game remain usable.
4. Test a DLC with additional shaders. Runtime-module and incompatible-pair DLCs
   remain explicitly unsupported by the standalone processing route above.

See the PR description for the exact automated suite counts and platform limits.

### Automated results for this branch

| Check | Result |
|---|---|
| Focused regressions, including docs, picker, transactions, AOC, processing, pack import and cancellation wiring | 75 tests passed |
| Complete launcher Java, including on-device PackService | 546 sources compiled against Android 16 classes; Gradle/resource linking and APK packaging are left to the single Android build |
| Native importer | 13 CTest targets passed; the expanded DLC-only take test passed all 13 checks |
| AOC first-query concurrency | 24 simultaneous queries; duplicate, invalid and unusable mount cases passed with warnings treated as errors |
| Recovered real FighterZ shader | One compute shader translated and validated for Vulkan 1.3; zero translations when the existing library already contains it |
| Complete tools suite | 2,064 tests on both this branch and untouched `f470ce74`: the same 24 failures, 74 errors and 121 skips, with identical failure/error identities |
| Complete Peanuts suite | 1,491 tests during development: three baseline failures and two baseline errors, plus one pack-import test harness missing the new lock dependency. That harness was fixed, and the affected tests passed in the focused rerun. The complete suite was not rerun after the final harness fix and additional cross-DLC pair validation |
| Python lint | Whole-tree findings match untouched main exactly; explicit Ruff checks of changed Python sources passed |
| Full host tests and C lint | Blocked here by the Darwin/Mach-O host dependencies; the production AOC enumerator was separately compiled and executed on POSIX |

The five pre-existing Peanuts failure/error identities are
`test_atomic_save_failures`, `test_advertised_but_broken_maps`,
`test_pictures_strictly_opt_in`, `test_virtual_tag` and `test_jvm` in
`test_app_update`. These results are not a claim that the full repository is green.
Shader-pair validation also checks the first actual provider across the base and
earlier installed DLC libraries, including new pairings of already present keys.
