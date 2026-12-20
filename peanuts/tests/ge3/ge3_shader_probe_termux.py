#!/usr/bin/env python3
"""GOD EATER 3: scan selective PK/PKH metadata using existing Termux importer.

Requires /sdcard/Download/extrair_god_eater_3_termux.py.
Reads base+v720896 RomFS through its BKTR-aware libnximport RomReader.
Does not copy entire PK archives or write keys/NSP/NUP.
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
NVN_MARKERS = (b"BNSH", struct.pack("<I", 0x98761234),
               struct.pack("<I", 0x12345678), struct.pack("<I", 0x12345679))
MAX_PKH = 8 * 1024 * 1024
MAX_ITEM = 8 * 1024 * 1024


def decode_pkh(data: bytes, pk_length: int):
    """Big-endian header (8 bytes) + count * 24-byte index entries."""
    if len(data) < 8 or len(data) > MAX_PKH:
        raise ValueError("PKH header size invalid")
    count = struct.unpack_from(">I", data, 4)[0]
    if not 0 < count < 300000 or 8 + 24 * count != len(data):
        raise ValueError("PKH count/table mismatch")
    result = []
    for i in range(count):
        hsh, reserved, offset, size, csize = struct.unpack_from(">IIQII", data, 8 + i * 24)
        raw_size = csize or size
        # Some PKH indexes have zero-byte/tombstone entries: valid, but not readable.
        if size == 0 and csize == 0:
            if offset > pk_length:
                raise ValueError(f"PKH[{i}] empty entry offset outside PK: {offset} > {pk_length}")
            result.append((hsh, reserved, offset, 0, 0))
            continue
        if size == 0:
            raise ValueError(f"PKH[{i}] invalid zero unpacked size with {csize} packed bytes")
        if offset > pk_length or raw_size > pk_length - offset:
            raise ValueError(f"PKH[{i}] outside PK: {offset}+{raw_size} > {pk_length}")
        result.append((hsh, reserved, offset, size, raw_size))
    return result


def inspect_header(head: bytes, packed: bool) -> bytes:
    if not packed:
        return head
    try:
        return zlib.decompressobj().decompress(head, 96)
    except zlib.error:
        return b""


def read_entry(reader, pk_name, entry):
    hsh, reserved, offset, size, raw_size = entry
    if max(size, raw_size) > MAX_ITEM:
        return None
    raw = reader.read_file(pk_name, offset, raw_size)
    if size == raw_size:
        return raw
    try:
        dec = zlib.decompressobj()
        data = dec.decompress(raw, size + 1)
        if not dec.eof or len(data) != size:
            return None
        return data
    except zlib.error:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base")
    ap.add_argument("--update")
    ap.add_argument("--source", default="/sdcard/Download/extrair_god_eater_3_termux.py")
    ap.add_argument("--out", default="/sdcard/Download/GOD_EATER_3_Shader_Probe.zip")
    ap.add_argument("--max-decode-mib", type=int, default=96)
    ap.add_argument("--max-output-mib", type=int, default=40)
    ap.add_argument("--max-samples", type=int, default=12)
    args = ap.parse_args()
    if not Path(args.source).is_file():
        ap.error("The original Termux extractor is missing")
    src = runpy.run_path(args.source)
    selected = src["list_inputs"](args.base, args.update)
    if not selected or not selected[1]:
        ap.error("Both original base and v720896 update NSPs are required")
    base, update = selected
    nx = src["Nx"](src["compiled_lib"](), src["keys_file"]())
    version, _, _ = src["cnmt_versions"](nx, base, update)
    if version != 720896:
        ap.error(f"Unexpected update v{version}")
    out = Path(args.out)
    if out.exists():
        ap.error("Output exists; refusing to overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    max_decode = max(0, args.max_decode_mib) << 20
    max_output = max(0, args.max_output_mib) << 20
    decoded = saved = 0
    indices = {}
    samples = []
    report = {"title_id": TITLE, "version": version,
              "note": "NVN markers only; not SPIR-V translation evidence",
              "archives": {}}
    with src["RomReader"](nx, "nsp:" + str(base) + "|" + str(update)) as reader:
        list(reader.walk())
        for archive in ARCHIVES:
            pkh_path = ROOT + archive + ".pkh"
            pk_path = ROOT + archive + ".pk"
            if pkh_path not in reader.files or pk_path not in reader.files:
                report["archives"][archive] = {"missing": True}
                continue
            n = reader.files[pkh_path][1]
            if n > MAX_PKH:
                raise ValueError(f"{archive}: PKH too large")
            pkh = reader.read_file(pkh_path, 0, n)
            entries = decode_pkh(pkh, reader.files[pk_path][1])
            indices[archive] = pkh
            counts = Counter()
            details = {"indexed_entries": len(entries),
                       "empty_entries": sum(sz == 0 and raw == 0 for _, _, _, sz, raw in entries),
                       "pkh_sha256": hashlib.sha256(pkh).hexdigest(),
                       "prefix_types": {}, "marker_hits": [], "decoded_bytes": 0}
            print(f"{archive}: {len(entries)} entries", flush=True)
            for i, entry in enumerate(entries):
                hsh, _, offset, size, raw_size = entry
                if size == 0 and raw_size == 0:
                    counts["empty_index_entry"] += 1
                    continue
                if i and i % 5000 == 0:
                    print(f"  {i}/{len(entries)}", flush=True)
                first = inspect_header(reader.read_file(pk_path, offset, min(raw_size, 256)),
                                       size != raw_size)
                kind = first[:4].hex() if first else "unreadable"
                counts[kind] += 1
                if not (first.startswith(b"KPKy") or first.startswith(b"BNSH")):
                    continue
                if max(size, raw_size) > MAX_ITEM or decoded + size > max_decode:
                    continue
                data = read_entry(reader, pk_path, entry)
                if data is None:
                    continue
                decoded += len(data)
                details["decoded_bytes"] += len(data)
                markers = [marker.hex() for marker in NVN_MARKERS if marker in data]
                if not markers:
                    continue
                details["marker_hits"].append({"entry": i, "hash": f"{hsh:08x}",
                                               "kind": kind, "size": len(data),
                                               "sha256": hashlib.sha256(data).hexdigest(),
                                               "markers": markers})
                if len(samples) < args.max_samples and saved + len(data) <= max_output:
                    samples.append((f"samples/{archive}_{hsh:08x}_{i}.bin", data))
                    saved += len(data)
            details["prefix_types"] = dict(counts.most_common(30))
            report["archives"][archive] = details
    report["summary"] = {"decoded_bytes": decoded, "sample_count": len(samples),
                         "sample_bytes": saved,
                         "scope": "BKTR random access; neither full PK files nor NSPs copied"}
    partial = out.with_suffix(out.suffix + ".partial")
    if partial.exists():
        ap.error("Partial file already exists")
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr("RELATORIO.json", json.dumps(report, indent=2) + "\n")
            for name, data in indices.items():
                z.writestr(f"indices/{name}.pkh", data)
            for name, data in samples:
                z.writestr(name, data)
        with zipfile.ZipFile(partial) as z:
            bad = z.testzip()
            if bad:
                raise ValueError("Invalid ZIP member: " + bad)
        partial.replace(out)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    print(f"Done: {out} ({len(samples)} bounded NVN marker samples)")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(2)
