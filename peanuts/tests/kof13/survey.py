#!/usr/bin/env python3
"""Local, metadata-only ExeFS/RomFS survey for KOF XIII Global Match.

Run on personally extracted files; the JSON contains no executable code,
shader bytes, save data or original game assets. This is NOT a game profile.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "dm" / "tools"))
import nso
import nso_syms

MODULE_NAME = re.compile(r"^(main|sdk|rtld|subsdk[0-9]+)$")
SDK_VERSION = re.compile(rb"(?i)NintendoSDK_nnSdk-(?:[A-Za-z]+_)?([0-9][0-9_]*)")
SHADER_EXTS = {
    ".bnsh", ".bnsha", ".sharcb", ".sharc", ".nvn", ".glslc",
    ".pak", ".ushaderbytecode", ".ushadercode", ".xnb", ".mgfx",
}


def module_report(path):
    raw = path.read_bytes()
    if raw[:4] != b"NSO0":
        raise ValueError(f"{path.name}: expected original NSO0 module")
    mod = nso.load(raw, path.name)  # validates segments and stored hashes
    img = bytes(mod.image)
    try:
        symbols = nso_syms.dynsyms(img)
        imported = [name for name, defined, _bind in symbols if not defined]
        symbol_status = "ok"
    except (AssertionError, KeyError, IndexError, struct.error, ValueError) as e:
        imported = []
        symbol_status = f"unavailable: {type(e).__name__}"
    nv = any(n.startswith("nvn") for n in imported)
    vk = any(n.startswith("vk") for n in imported)
    gl = any(n.startswith(("gl", "egl")) for n in imported)
    api_imports = [name for name, present in
                   (("NVN", nv), ("Vulkan", vk), ("OpenGL/EGL", gl)) if present]
    sdk_versions = sorted({v.decode("ascii") for v in SDK_VERSION.findall(img)})
    return {
        "build_id_full_16_bytes": mod.build_id[:16].hex(),
        "build_id_header_32_bytes": mod.build_id.hex(),
        "nso_file_bytes": len(raw),
        "memory_image_bytes": len(img),
        "bss_bytes": mod.bss,
        "import_count": len(imported) if symbol_status == "ok" else None,
        "import_scan": symbol_status,
        "graphics_imports": api_imports,
        "sdk_markers": sdk_versions,
        "nintendo_movie_imports": sum("movie" in s.lower() for s in imported),
        "glslc_imports": sum("glslc" in s.lower() for s in imported),
    }


def scan_exefs(folder):
    if not folder.is_dir():
        raise ValueError(f"ExeFS folder not found: {folder}")
    modules = {
        p.name: module_report(p) for p in sorted(folder.iterdir())
        if p.is_file() and MODULE_NAME.fullmatch(p.name)
    }
    if "main" not in modules:
        raise ValueError(f"Missing original ExeFS/main in {folder}")
    result = {"modules": modules}
    npdm = folder / "main.npdm"
    if npdm.is_file():
        data = npdm.read_bytes()
        if len(data) >= 0x18 and data[:4] == b"META":
            result["npdm"] = {
                "sys_resource": struct.unpack_from("<I", data, 0x14)[0],
                "address_space_type": (data[0xc] >> 1) & 7,
                "is_64_bit": bool(data[0xc] & 1),
            }
        else:
            result["npdm"] = "present but invalid META header"
    else:
        result["npdm"] = "not supplied"
    return result


def scan_romfs(folder):
    if not folder.is_dir():
        raise ValueError(f"RomFS folder not found: {folder}")
    counts = Counter()
    candidates = []
    largest = []
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(folder).as_posix()
        size = path.stat().st_size
        counts[path.suffix.lower() or "(none)"] += 1
        if path.suffix.lower() in SHADER_EXTS:
            candidates.append({"path": rel, "bytes": size})
        largest.append((size, rel))
    largest.sort(reverse=True)
    return {
        "file_count": sum(counts.values()),
        "extensions": dict(counts.most_common(40)),
        "shader_or_container_candidates": sorted(candidates, key=lambda r: -r["bytes"])[:80],
        "candidate_count": len(candidates),
        "largest_files": [{"path": rel, "bytes": size} for size, rel in largest[:30]],
        "note": "File extensions are leads, not evidence of decoded shaders.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-exefs", type=Path, required=True)
    ap.add_argument("--update-exefs", type=Path)
    ap.add_argument("--romfs", type=Path, help="Optional extracted RomFS folder; no asset bytes are copied")
    ap.add_argument("--output", type=Path, required=True, help="JSON metadata report")
    a = ap.parse_args()
    result = {
        "title_id": "0100DC701A388000",
        "profile_status": "survey only; cannot Prepare or Play yet",
        "base": scan_exefs(a.base_exefs),
    }
    if a.update_exefs:
        result["update"] = scan_exefs(a.update_exefs)
    if a.romfs:
        result["romfs"] = scan_romfs(a.romfs)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Metadata saved: {a.output}")
    print("No original game binaries or assets have been included in the report.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, nso.Error) as e:
        sys.exit(f"[RED] {e}")
