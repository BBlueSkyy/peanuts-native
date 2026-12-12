# Consolidated catalog metadata

Adds the missing BBlueSkyy contributor row for the consolidated game catalog and
regenerates the README credit sections and contributor document with
`peanuts/scripts/credits.py`. Existing contributors and feature rows remain.

`peanuts/scripts/kits.py next --date 2026-12-03 --only <title ID>` generated the
first kit version notes for the ten added release titles and a 1.1.0 kit version
for Dragon Ball FighterZ's added 1.50 support. Its earlier 1.0.0 kit note and digest
remain unchanged. The generated sentences were completed with the catalog's
public contributor; Team Sonic Racing retains the upstream author too.

The production runtime-profile generator made temporary profile/seed data for
all eleven titles. The production `kits.py` rules and `kit_tsv` described their
actual source tables and generated data; `kits.py stamp` wrote all eleven newest
version digests. Each temporary payload passed `check_kit` and the version
`stale` check. Release seed hashes, when listed, are normalized by `kit_digest`
as the tool specifies. No Gradle, native, Android or shader-library build ran;
no generated profile, seed or ZIP is committed. Only text metadata is changed.

Validation:

```
python3 peanuts/scripts/credits.py --check
python3 -m unittest peanuts.tests.test_credits peanuts.tests.test_kits_tools.ReleaseProfiles -v
```

Eight tests passed with zero skips. Metadata completeness and hashes do not add
a new device or gameplay validation claim.
