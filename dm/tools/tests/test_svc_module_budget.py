"""PEANUTS: production memory dispatcher on POSIX, including the module budget regression.

Only the platform boundary is substituted on Linux. The dispatcher and module-budget fixture run unchanged with real mmap/mprotect.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
HOST = REPO / 'dm/host'
STUB = r'''
#pragma once
#include <sys/mman.h>
#include <sys/uio.h>
#include <unistd.h>
#include <pthread.h>
#define PLAT_TABLE(name) __attribute__((used, section(#name)))
static void *plat_mem_reserve(size_t n) {
    size_t align = 0x200000;
    void *p = mmap(NULL, n + align, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (p == MAP_FAILED) return NULL;
    uintptr_t base = ((uintptr_t)p + align - 1) & ~(uintptr_t)(align - 1);
    size_t head = base - (uintptr_t)p, tail = align - head;
    if (head) munmap(p, head);
    if (tail) munmap((void *)(base + n), tail);
    return (void *)base;
}
static void plat_mem_name_guest(void *p, size_t n) { (void)p; (void)n; }
static int plat_maps_count(int *max) { *max = 0; return -1; }
static int plat_mem_read(uint64_t a, void *p, size_t n) {
    struct iovec local = {p, n}, remote = {(void *)(uintptr_t)a, n};
    return process_vm_readv(getpid(), &local, 1, &remote, 1, 0) == (ssize_t)n ? 0 : -1;
}
static void plat_thread_stack(uint64_t *top, uint64_t *size) {
    pthread_attr_t attr; void *base; size_t n;
    pthread_getattr_np(pthread_self(), &attr); pthread_attr_getstack(&attr, &base, &n); pthread_attr_destroy(&attr);
    *top = (uintptr_t)base + n; *size = n;
}
'''


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('cc'), 'POSIX C compiler required')
class ModuleBudget(unittest.TestCase):
    def test_real_dispatcher_with_sanitizers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); host = root / 'host'; (host / 'tests').mkdir(parents=True); (host / 'plat').mkdir()
            for name in ('dm.h', 'hle.h', 'hle_svc.c', 'hle_guestthread.c', 'hle_hooks.c'):
                shutil.copyfile(HOST / name, host / name)
            # Use the Android memfd/view implementation for the hook code this
            # branch also compiles, changing only its page-size boundary.
            platform = (HOST / 'plat/plat_android.c').read_text()
            shared = platform.split('static int g_shared_fd =', 1)[1].split('size_t plat_page_size(void)', 1)[0]
            shared = 'static int g_shared_fd =' + shared
            shared = shared[:shared.index('void *plat_mem_alias(')] + shared[shared.index('int plat_mem_alias_at('):]
            (host / 'plat/plat.h').write_text(STUB + shared.replace('plat_page_size()', 'getpagesize()'))
            shutil.copyfile(HOST / 'plat/plat_guestmap.h', host / 'plat/plat_guestmap.h')
            shutil.copyfile(HOST / 'tests/t_svc_memory.c', host / 'tests/t_svc_memory.c')
            shutil.copyfile(HOST / 'tests/memory_profile/game_profile.h', host / 'game_profile.h')
            for flags in ([], ['-DDM_GAME_MEM_MAP_LIMIT=0'], ['-DTEST_PAGE_16K'], ['-DTEST_PAGE_16K', '-DDM_GAME_MEM_MAP_LIMIT=0']):
                binary = root / 'memory'
                build = subprocess.run(['cc', '-D_GNU_SOURCE', '-DMINCORE_INCORE=1', '-O1', '-g', '-Wall', '-Werror', '-Wno-format', '-Wno-pointer-sign', '-Wno-unused-function',
                                        '-fsanitize=undefined', *flags, '-I' + str(host), str(host / 'tests/t_svc_memory.c'), '-lpthread', '-o', str(binary)], capture_output=True, text=True)
                self.assertEqual(build.returncode, 0, build.stderr)
                run = subprocess.run([str(binary), '--module-budget'], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotIn('runtime error:', run.stderr)
                self.assertIn('module budget passed', run.stdout)
                print(run.stdout.strip())
            # Use the real Xenoverse profile, including its zero system resource.
            profile = subprocess.run([sys.executable, str(REPO / 'dm/games/game.py'), 'header', '010078D000F88000', str(host / 'game_profile.h')],
                                     capture_output=True, text=True)
            self.assertEqual(profile.returncode, 0, profile.stderr)
            build = subprocess.run(['cc', '-D_GNU_SOURCE', '-DMINCORE_INCORE=1', '-O1', '-g', '-Wno-format', '-Wno-pointer-sign', '-fsanitize=undefined',
                                    '-I' + str(host), str(host / 'tests/t_svc_memory.c'), '-lpthread', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            for scenario in ('--large-module-budget', '--xenoverse-module-budget'):
                run = subprocess.run([str(binary), scenario], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotIn('runtime error:', run.stderr)
                print(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
