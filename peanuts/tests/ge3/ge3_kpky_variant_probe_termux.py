#!/usr/bin/env python3
"""GOD EATER 3: classify unresolved KPKy layouts using tiny PK entry prefixes.

Uses existing GOD_EATER_3_Shader_Probe.zip (PKH indices) and
GOD_EATER_3_Shader_Manifest.zip (unresolved entry numbers), reads the
base+update RomFS via the already-installed direct BKTR importer.

Does NOT re-extract ExeFS, whole PK files, or complete game resources.
Outputs metadata and up to six 4-KiB *prefixes* from each archive for
offline investigation. This probe does NOT translate any shaders.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import zipfile
import zlib

TITLE = "01001C700873E000"
ROOT = "resource/target/nx/pack/mount/retail/"
ARCHIVES = ("archive_patch10", "archive00", "archive01")
BNSH = b"BNSH\0\0\0\0"
CONTROL = struct.pack("<I", 0x98761234)
PREFIX_BYTES = 4096
READ_BYTES = 16384


def row_at(index_bytes, entry_number, pk_length):
    if len(index_bytes) < 8:
        raise ValueError("Short PKH")
    n = struct.unpack_from(">I", index_bytes, 4)[0]
    if len(index_bytes) != 8 + 24 * n or not 0 <= entry_number < n:
        raise ValueError("PKH count or entry index invalid")
    h, reserved, off, size, csize = struct.unpack_from(">IIQII", index_bytes, 8 + 24 * entry_number)
    raw_size = csize or size
    if off > pk_length or raw_size > pk_length - off:
        raise ValueError(f"PKH[{entry_number}] outside PK file")
    return h, reserved, off, size, raw_size


def prefix(reader, pk, row):
    _, _, off, size, raw_size = row
    if not size or not raw_size:
        return b""
    raw = reader.read_file(pk, off, min(raw_size, READ_BYTES))
    if raw_size == size:
        return raw[:PREFIX_BYTES]
    try:
        return zlib.decompressobj().decompress(raw, PREFIX_BYTES)
    except zlib.error:
        return b""


def classification(data):
    """No assumptions about a six-shader layout, only bounded prefix evidence."""
    out = {"prefix_length": len(data), "magic": data[:4].hex()}
    if len(data) < 16:
        out["class"] = "short_or_unreadable"
        return out
    count = struct.unpack_from("<I", data, 4)[0]
    flags = struct.unpack_from("<I", data, 8)[0]
    out["word4"] = count
    out["word8"] = flags
    positions = []
    if count <= 32 and len(data) >= 12 + 4 * count:
        positions = list(struct.unpack_from("<" + "I" * count, data, 12))
    else:
        positions = list(struct.unpack_from("<" + "I" * 8, data, 12)) if len(data) >= 44 else []
    out["first_offsets"] = positions[:8]
    out["bnsh_prefix_offsets"] = [p for p in range(len(data)) if data.startswith(BNSH, p)][:20]
    out["nvn_control_prefix_offsets"] = [p for p in range(len(data)) if data.startswith(CONTROL, p)][:20]
    if data[:4] != b"KPKy":
        kind = "not_kpky_or_unreadable"
    elif out["bnsh_prefix_offsets"]:
        kind = "bnsh_in_prefix"
    else:
        kind = "kpky_no_bnsh_in_prefix"
    out["class"] = kind
    return out


def inspect(reader, probe_zip, manifest_zip, samples_per_archive):
    with zipfile.ZipFile(probe_zip) as z:
        original = json.loads(z.read("RELATORIO.json"))
        if original.get("title_id") != TITLE or original.get("version") != 720896:
            raise ValueError("Original probe is not GOD EATER 3 v720896")
        indices = {a: z.read(f"indices/{a}.pkh") for a in ARCHIVES}
    with zipfile.ZipFile(manifest_zip) as z:
        previous = json.loads(z.read("MANIFEST.json"))
    if previous.get("title_id") != TITLE or previous.get("update_version") != 720896:
        raise ValueError("Manifest is not GOD EATER 3 v720896")
    report = {"title_id": TITLE, "update_version": 720896, "archives": {},
              "disclaimer": "Unrecognized KPKy layout is not proof of a missing shader. Prefix-only classification."}
    samples = []
    for archive in ARCHIVES:
        pk = ROOT + archive + ".pk"
        if pk not in reader.files:
            raise ValueError(f"Missing archive from mounted RomFS: {pk}")
        index_bytes = indices[archive]
        original_sha = original["archives"][archive]["pkh_sha256"]
        if hashlib.sha256(index_bytes).hexdigest() != original_sha:
            raise ValueError(f"{archive}: original index checksum mismatch")
        unresolved = [e for e in previous["archives"][archive]["entries"] if "error" in e]
        count = Counter()
        selected_signatures = set()
        entries = []
        for k, e in enumerate(unresolved):
            row = row_at(index_bytes, e["entry"], reader.files[pk][1])
            if f"{row[0]:08x}" != e["hash"]:
                raise ValueError(f"{archive}: entry hash changed at {e['entry']}")
            data = prefix(reader, pk, row)
            clue = classification(data)
            count[clue["class"]] += 1
            count[f'word4={clue.get("word4", "short")}'] += 1
            if clue["bnsh_prefix_offsets"]:
                count["bnsh_magic_found_within_4096"] += 1
            if clue["nvn_control_prefix_offsets"]:
                count["nvn_control_found_within_4096"] += 1
            entry = {"index": e["entry"], "hash": e["hash"], "logical_size": row[3],
                     "packed_size": row[4], **clue}
            entries.append(entry)
            size_band = row[3].bit_length() // 3
            sig = (clue["class"], clue.get("word4"), bool(clue["bnsh_prefix_offsets"]), size_band)
            if sig not in selected_signatures and sum(x[0].startswith(f"prefixes/{archive}_") for x in samples) < samples_per_archive:
                selected_signatures.add(sig)
                samples.append((f"prefixes/{archive}_{e['entry']}_{e['hash']}.bin", data))
            if k and k % 500 == 0:
                print(f"{archive}: {k}/{len(unresolved)} unresolved KPKy classified", flush=True)
        report["archives"][archive] = {
            "unresolved_entries_examined": len(entries),
            "class_counts": dict(count),
            "entries": entries,
        }
        print(f'{archive}: {len(entries)} unresolved; {count["bnsh_magic_found_within_4096"]} contain BNSH in first 4 KiB', flush=True)
    return report, samples


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default="/sdcard/Download/extrair_god_eater_3_termux.py")
    ap.add_argument("--probe-zip", default="/sdcard/Download/GOD_EATER_3_Shader_Probe.zip")
    ap.add_argument("--manifest-zip", default="/sdcard/Download/GOD_EATER_3_Shader_Manifest.zip")
    ap.add_argument("--out", default="/sdcard/Download/GOD_EATER_3_KPKy_Variants.zip")
    ap.add_argument("--base")
    ap.add_argument("--update")
    ap.add_argument("--samples-per-archive", type=int, default=6)
    args = ap.parse_args()
    if not 0 <= args.samples_per_archive <= 12:
        ap.error("samples-per-archive must be between 0 and 12")
    out = Path(args.out)
    if out.exists():
        ap.error("Existing output: refusing to overwrite")
    if not Path(args.source).is_file():
        ap.error("Original Termux extractor is missing")
    src = runpy.run_path(args.source)
    paths = src["list_inputs"](args.base, args.update)
    if not paths or not paths[1]:
        ap.error("Base and update NSPs are both required")
    base, update = paths
    nx = src["Nx"](src["compiled_lib"](), src["keys_file"]())
    version, _, _ = src["cnmt_versions"](nx, base, update)
    if version != 720896:
        ap.error(f"Unexpected game update v{version}")
    with src["RomReader"](nx, "nsp:" + str(base) + "|" + str(update)) as reader:
        list(reader.walk())
        report, samples = inspect(reader, args.probe_zip, args.manifest_zip, args.samples_per_archive)
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_name(out.name + ".partial")
    if partial.exists():
        ap.error("Partial output exists")
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr("VARIANTS.json", json.dumps(report, indent=2) + "\n")
            for path, data in samples:
                z.writestr(path, data)
        with zipfile.ZipFile(partial) as z:
            bad = z.testzip()
            if bad:
                raise ValueError(f"Corrupt output: {bad}")
        partial.replace(out)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    print(f"Saved {out}: metadata plus {len(samples)} bounded prefixes; no full PK copies")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(2)
