#!/usr/bin/env python3
"""Compile all launcher Java sources, including on-device PackService, without a native APK build.

Uses the real Android platform jar; only Gradle-generated BuildConfig and resource
IDs are represented by stubs. This checks Java types and duplicate declarations,
not Android lint, resource linking, signing or native compilation.
"""
import argparse
import collections
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--android-jar', required=True, type=Path)
    p.add_argument('--javac', default='javac')
    a = p.parse_args()
    app = ROOT / 'android/app'
    sources = sorted(f for kind in ('main', 'ondevice') for f in (app / 'src' / kind / 'java').rglob('*.java'))
    sources += sorted((ROOT / 'dm/third_party/mistel/java').rglob('*.java'))
    gradle = (app / 'build.gradle').read_text()
    # BuildConfig's types, not values, are relevant to this compile.
    fields = {name: typ for typ, name in re.findall(r"buildConfigField '(\w+)', '(\w+)'", gradle)}
    fields.update(APPLICATION_ID='String', VERSION_NAME='String', VERSION_CODE='int', DEBUG='boolean')
    resources = collections.defaultdict(set)
    for f in sources:
        for kind, name in re.findall(r'(?<!android\.)\bR\.(\w+)\.(\w+)', f.read_text()): resources[kind].add(name)
    with tempfile.TemporaryDirectory(prefix='launcher-java-') as tmp:
        tmp = Path(tmp); generated = tmp / 'dev/nxnative/android'; generated.mkdir(parents=True)
        values = {'String': '""', 'boolean': 'false', 'int': '1'}
        (generated / 'BuildConfig.java').write_text('package dev.nxnative.android; public final class BuildConfig {\n'
            + ''.join(f'public static final {typ} {name} = {values[typ]};\n' for name, typ in sorted(fields.items())) + '}\n')
        serial = 0; body = ''
        for kind, names in sorted(resources.items()):
            body += f'public static final class {kind} {{\n'
            for name in sorted(names):
                serial += 1; body += f'public static final int {name} = {serial};\n'
            body += '}\n'
        (generated / 'R.java').write_text('package dev.nxnative.android; public final class R {\n' + body + '}\n')
        result = subprocess.run([a.javac, '-encoding', 'UTF-8', '-source', '17', '-target', '17', '-classpath', str(a.android_jar),
                                 '-d', str(tmp / 'classes'), *map(str, sources), *map(str, generated.glob('*.java'))])
        if result.returncode: raise SystemExit(result.returncode)
    print(f'Launcher Java compiled: {len(sources)} sources, including PackService')


if __name__ == '__main__': main()
