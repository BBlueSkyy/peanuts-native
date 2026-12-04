#!/bin/sh
# Check both FighterZ versions and their current merged shader metadata locally.
set -eu
if [ "$#" -ne 0 ]; then
    echo 'Usage: check_dbfz_metadata.sh (validation only; no arguments)' >&2
    exit 2
fi
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
echo 'Checking FighterZ 1.0.0 and 01.50 metadata; no files will be published.'
exec env PYTHONDONTWRITEBYTECODE=1 DM_GAME=0100A250097F0000 DM_GAMES_DIR= DM_GAMES_FIRST= \
    python3 "$root/dm/tools/tests/test_dbfz_multiversion.py"
