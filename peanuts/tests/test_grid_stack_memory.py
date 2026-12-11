"""GRID v0's captured live-stack layout through the production memory dispatcher.

Only the POSIX platform boundary is substituted. QueryMemory must expose the
fragmentation of the old profile and space for another guarded 8 MiB stack in
the current profile, without shrinking the heap or changing the app pool.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
HOST = REPO / 'dm/host'
TITLE = '0100DC800A602000'

NATIVE = r'''
#define main memory_fixture_main
#include "t_svc_memory.c"
#undef main

// Relative stack-region offsets, not device addresses, from the 34 live maps
// at Break#1 in 0100DC800A602000-20261210-121618.log.
static const struct { size_t offset, size; } live[] = {
    {0x3f6000, 0x800000}, {0xc91000, 0x800000},
    {0x15e1000, 0x800000}, {0x1ded000, 0x400000},
    {0x2200000, 0x800000}, {0x2b61000, 0x800000},
    {0x3782000, 0x800000}, {0x42fb000, 0x14000},
    {0x497f000, 0x800000}, {0x54df000, 0x800000},
    {0x5e5a000, 0x800000}, {0x6673000, 0x800000},
    {0x6f09000, 0x14000}, {0x7065000, 0x800000},
    {0x78eb000, 0x14000}, {0x7e2d000, 0x800000},
    {0x886f000, 0x4000}, {0x8e9e000, 0x14000},
    {0x8fc3000, 0x800000}, {0x99e8000, 0x800000},
    {0xa216000, 0x800000}, {0xb19f000, 0x14000},
    {0xb36e000, 0x800000}, {0xbc10000, 0x14000},
    {0xbff0000, 0x14000}, {0xc151000, 0x14000},
    {0xc1be000, 0x14000}, {0xc45e000, 0x800000},
    {0xcd97000, 0x800000}, {0xd766000, 0x800000},
    {0xe557000, 0x800000}, {0xee5b000, 0x800000},
    {0xf683000, 0x14000}, {0xfa98000, 0x14000},
};

int main(int argc, char **argv) {
    assert(argc == 2);
    int expected = atoi(argv[1]);
    mem_init();
    assert(info(I_HeapSize) == 0xd0000000ull);
    assert(info(I_AliasSize) == 0x10000000ull);
    assert(info(I_TotalMem) == 0xcd500000ull);
    assert(info(I_StackSize) == g_stack_cap);
    uintptr_t sb = info(I_StackAddr), hb = info(I_HeapAddr);
    assert(hb == sb + g_stack_cap);
    assert(resize(0x10000000) == 0);
    size_t used = 0;
    for (size_t i = 0; i < sizeof live / sizeof *live; ++i) {
        assert(map(sb + live[i].offset, hb + used, live[i].size) == 0);
        used += live[i].size;
    }
    assert(used == 181272576);
    size_t largest = 0;
    uintptr_t candidate = 0, end = sb + g_stack_cap;
    const size_t requested = 0x800000, guard = 0x4000;
    // This asks the production QueryMemory path, as the SDK allocator does.
    for (uintptr_t at = sb; at < end;) {
        memory_info m = query(at);
        uintptr_t next = m.base + m.size;
        if (next > end) next = end;
        assert(next > at);
        if (m.state == 0) {
            size_t free_size = next - at;
            if (free_size > largest) largest = free_size;
            if (!candidate && free_size >= requested + 2 * guard)
                candidate = at + guard;
        }
        at = next;
    }
    if (!expected) assert(largest == 0x789000);
    if (!!candidate != expected) {
        fprintf(stderr, "guarded 8 MiB stack: fit=%d expected=%d, largest=%#zx\n",
                !!candidate, expected, largest);
        return 1;
    }
    if (candidate) {
        assert(map(candidate, hb + used, requested) == 0);
        assert(query(candidate).state == 0xb);   // Horizon MemoryState_Stack.
        assert(unmap(candidate, hb + used, requested) == 0);
    }
    puts("GRID stack layout: heap/pool preserved; captured mappings checked");
    return 0;
}
'''


@unittest.skipUnless(sys.platform == 'linux', 'production POSIX memory fixture requires Linux')
class GridStackMemory(unittest.TestCase):
    def test_captured_layout_and_next_thread(self):
        compiler = shutil.which('clang') or shutil.which('cc')
        if compiler is None:
            self.skipTest('C compiler unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host = root / 'host'
            (host / 'tests').mkdir(parents=True)
            (host / 'plat').mkdir()
            for name in ('dm.h', 'hle.h', 'hle_svc.c', 'hle_guestthread.c', 'hle_hooks.c',
                         'guest_layout.h', 'map_limit.h',
                         'plat/plat.h', 'plat/plat_guestmap.h', 'tests/memory_posix.h',
                         'tests/t_svc_memory.c'):
                shutil.copyfile(HOST / name, host / name)
            source = host / 'tests/grid_stack.c'
            source.write_text(NATIVE)
            header = host / 'game_profile.h'
            subprocess.run([sys.executable, str(REPO / 'dm/games/game.py'),
                            'header', TITLE, str(header)], check=True, capture_output=True)
            current = header.read_text()
            old = current
            for key, value in (('MEM_RESERVE', '0x100000000ull'), ('MEM_STACK', '0x10000000ull')):
                old, count = re.subn(r'(?m)^#define DM_GAME_' + key + r' .*$',
                                    '#define DM_GAME_' + key + ' ' + value, old)
                self.assertEqual(count, 1)
            for name, text, expected in (('old', old, 0), ('current', current, 1)):
                with self.subTest(profile=name):
                    header.write_text(text)
                    binary = root / name
                    build = subprocess.run([compiler, '-D_GNU_SOURCE', '-O1', '-g',
                                            '-fsanitize=undefined', '-Wno-format',
                                            '-I' + str(host), str(source), '-pthread',
                                            '-o', str(binary)], capture_output=True, text=True)
                    self.assertEqual(build.returncode, 0, build.stderr)
                    run = subprocess.run([str(binary), str(expected)], capture_output=True,
                                         text=True, env={**os.environ, 'UBSAN_OPTIONS': 'halt_on_error=1'})
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                    self.assertNotIn('runtime error:', run.stderr)


if __name__ == '__main__':
    unittest.main()
