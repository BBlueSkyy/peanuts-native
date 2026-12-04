"""Run the production AOC enumerator on POSIX, including simultaneous first queries.

The filesystem mount validator is the boundary (covered by the native importer
and host FS suites). There is no Darwin/ARM host dependency in this enumerator.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class Enumeration(unittest.TestCase):
    def test_first_queries_duplicates_and_unusable_mount(self):
        source = (ROOT / 'dm/host/hle_misc.c').read_text()
        begin = source.index('static int g_aoc[')
        end = source.index('// under aoc_load', begin)
        end = source.rfind('//', begin, end)
        enumerator = source[begin:end]
        # Stop at the scan wrapper, excluding HLE declarations and their comments.
        enumerator = enumerator[:enumerator.index('static void aoc_load(void)')]
        enumerator += 'static void aoc_load(void) { pthread_once(&g_aoc_once, aoc_scan); }\n'
        prelude = r'''
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <dirent.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
#define LOG(...) fprintf(stderr, __VA_ARGS__)
static _Atomic int checks;
int dm_aoc_usable(int index) {
    atomic_fetch_add(&checks, 1);
    struct timespec delay = {0, 1000000}; nanosleep(&delay, NULL);
    return index != 2;
}
'''
        main = r'''
static void *query(void *unused) {
    (void)unused; aoc_load();
    if (g_naoc != 3 || g_aoc[0] != 1 || g_aoc[1] != 3 || g_aoc[2] != 17) return (void *)1;
    return NULL;
}
int main(void) {
    pthread_t workers[24];
    for (int i=0;i<24;i++) if(pthread_create(&workers[i],NULL,query,NULL))return 2;
    for (int i=0;i<24;i++){void *result;pthread_join(workers[i],&result);if(result)return 3;}
    return atomic_load(&checks) == 4 ? 0 : 4;
}
'''
        with tempfile.TemporaryDirectory(prefix='aoc-concurrent-') as temporary:
            root = Path(temporary)
            mounts = root / 'mounts'
            mounts.mkdir()
            for name in ('1.nup', '1.nsp', '2.nup', '3.img', '17.nsp', 'notes.txt', '0.nup', '2001.nup'):
                (mounts / name).touch()
            cfile = root / 'test.c'
            cfile.write_text(prelude + enumerator + main)
            exe = root / 'test'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pthread', str(cfile), '-o', str(exe)], check=True, capture_output=True)
            import os
            subprocess.run([str(exe)], env={**os.environ, 'DM_AOC_DIR': str(mounts)}, check=True, capture_output=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
