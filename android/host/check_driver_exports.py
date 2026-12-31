#!/usr/bin/env python3
"""Audit the public dynamic symbols of the isolated Vulkan driver hooks."""
from pathlib import Path
import argparse
import subprocess
import tempfile
import zipfile

PRIVATE = {
    "android_get_exported_namespace", "android_link_namespaces",
    "android_link_namespaces_all_libs", "android_create_namespace",
    "android_create_namespace_escape", "linkernsbypass_load_status",
    "linkernsbypass_link_namespace_to_default_all_libs",
    "linkernsbypass_namespace_dlopen", "linkernsbypass_namespace_dlopen_unique",
}
REQUIRED = {
    "libnxadreno.so": {"adrenotools_open_libvulkan"},
    "libhook_impl.so": {
        "init_hook_param", "init_gsl", "hook_android_dlopen_ext",
        "hook_android_load_sphal_library", "hook_fopen",
        "hook_gsl_memory_alloc_pure_64", "hook_gsl_memory_free_pure",
        "AIBinder_Class_setTransactionCodeToFunctionNameMap",
    },
    "libmain_hook.so": {
        "android_dlopen_ext", "android_load_sphal_library",
        "AIBinder_Class_setTransactionCodeToFunctionNameMap",
    },
}


def defined_exports(readelf, path):
    result = subprocess.run([readelf, "--dyn-syms", "--wide", str(path)],
                            check=True, text=True, capture_output=True)
    exports = {}
    for line in result.stdout.splitlines():
        fields = line.split()
        if (len(fields) >= 8 and fields[0].endswith(":") and fields[6] != "UND"
                and fields[4] in ("GLOBAL", "WEAK") and fields[5] in ("DEFAULT", "PROTECTED")):
            exports[fields[7].split("@")[0]] = fields[3]
    return exports


def audit(readelf, folder):
    errors = []
    for name, required in REQUIRED.items():
        path = folder / name
        exports = defined_exports(readelf, path)
        for symbol in sorted(PRIVATE & exports.keys()):
            errors.append(f"{name}: private namespace symbol exported: {symbol} ({exports[symbol]})")
        for symbol in sorted(required):
            if exports.get(symbol) != "FUNC":
                errors.append(f"{name}: missing public function: {symbol}")
        if name == "libhook_impl.so":
            dynamic = subprocess.check_output([readelf, "-dW", str(path)], text=True)
            if not any("FLAGS_1" in line and "GLOBAL" in line for line in dynamic.splitlines()):
                errors.append(f"{name}: missing DF_1_GLOBAL for driver Binder shim")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="APK or directory containing the three native libraries")
    ap.add_argument("--readelf", default="readelf")
    args = ap.parse_args()
    if args.input.is_dir():
        errors = audit(args.readelf, args.input)
    else:
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(args.input) as apk:
            root = Path(tmp)
            for name in REQUIRED:
                (root / name).write_bytes(apk.read(f"lib/arm64-v8a/{name}"))
            errors = audit(args.readelf, root)
    for error in errors:
        print(error)
    if errors:
        return 1
    print("Driver hook exports: private namespace helpers hidden; public hooks and Binder shim present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
