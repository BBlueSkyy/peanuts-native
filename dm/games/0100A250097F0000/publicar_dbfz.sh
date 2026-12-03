#!/bin/sh
# Compatibility entry point for the retired metadata publisher.
# Validate the current multiversion profile; never rewrite, commit or publish it.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
exec sh "$root/scripts/check_dbfz_metadata.sh" "$@"
