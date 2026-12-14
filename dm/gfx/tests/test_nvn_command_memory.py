"""Compile production NVN recording/allocation on POSIX without a GPU or game dump.

The complete command-memory section and real object/record/arena headers run
unchanged. Only external guest mapping preparation, SDK version query and global
descriptor lookup are stubs. Set NVN_CMDMEM_SANITIZE=1 for ASan+UBSan execution.
This does not execute the Metal/Vulkan replay or an ARM64 guest callback.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
NVN = REPO / 'dm/gfx/nvn'


def function(source, start):
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


PRELUDE = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
typedef struct { uint64_t pc, lr; } ucontext_t; // guest signal registers for this POSIX fixture
#define PLAT_UC_PC(uc) ((uc)->pc)
#define PLAT_UC_LR(uc) ((uc)->lr)
static int plat_mem_read(uint64_t addr, void *dst, size_t n) { memcpy(dst, (void *)(uintptr_t)addr, n); return 0; }
static void dm_fault_hook_register(int (*fn)(void *, int, void *)) { (void)fn; }
typedef struct { const char *name; uint8_t *base; } module_t;
static module_t *module_of(void *p) { (void)p; return NULL; }
#include "nvn_obj.h"
#include "nvn_cmdarena.h"
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
#define NVN_NOPROTO NVN
#define B(x) ((x) & 0xff)
#define LOG(...) do { fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } while (0)
#define die(...) do { LOG(__VA_ARGS__); abort(); } while (0)
uint64_t dm_nvn_frame_count(void) { return 1; }
static int dm_ue_malloc_ue4_20(void) { return 0; }
static void dm_guest_write_prepare(void *p, size_t n) { (void)p; (void)n; }
static int dm_sdk_major(void);
static int g_tpt, g_spt;
static int dpool_base(const int *kind, const void *p) { (void)p; return kind == &g_tpt ? 11 : 22; }
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class CommandMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        source = (NVN / 'hle_nvn.c').read_text()
        end_start = source.index('NVN(nvnCommandBufferIsRecording,')
        end = end_start + len(function(source, end_start))
        commands = source[source.index('#define CB(c)'):end]
        rec_start = source.index('static void *rec(')
        selected = [function(source, rec_start), '#define REC(c, OP, T) ((T *)rec((c), (OP), sizeof(T)))']
        names = ('nvnCommandBufferSetScissor', 'nvnCommandBufferSetTexturePool', 'nvnCommandBufferSetSamplerPool', 'nvnCommandBufferGetCommandMemoryUsed', 'nvnCommandBufferSetCommandMemoryCallbackEnabled')
        for name in names:
            token = ('NVN_NOPROTO(' if name.endswith('CallbackEnabled') else 'NVN(') + name + ','
            selected.append(function(source, source.index(token)))
        fixture = (Path(__file__).with_name('cmdmem_fixture.c')).read_text()
        program = PRELUDE + commands + '\n' + '\n'.join(selected) + '\n' + fixture + '\nstatic int dm_sdk_major(void) { return sdk_major; }\n'
        path = cls.root / 'recording.c'
        path.write_text(program)
        cls.binary = cls.root / 'recording'
        flags = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer'] if os.environ.get('NVN_CMDMEM_SANITIZE') == '1' else []
        result = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-Wno-misleading-indentation', *flags, '-I', str(NVN), '-I', str(NVN / 'include'), str(path), '-pthread', '-o', str(cls.binary)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, name):
        result = subprocess.run([str(self.binary), name], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), 'ok ' + name)

    def test_callback_default_enabled(self): self.run_case('default')
    def test_callback_explicitly_enabled(self): self.run_case('enabled')
    def test_callback_disabled_uses_host(self): self.run_case('disabled')
    def test_callback_fails_twice_then_host(self): self.run_case('fallback')
    def test_disabled_overflow_preserves_guest_jump_chain(self): self.run_case('disabled-chain')
    def test_sdk4_pool_prefix_before_first_command(self): self.run_case('pair')
    def test_sdk4_reverse_pool_prefix_before_first_command(self): self.run_case('reverse-pair')
    def test_end_recording_flushes_pool_only_prefix(self): self.run_case('end-only')
    def test_defer_condition_boundaries(self): self.run_case('gating')
    def test_sdk5_does_not_defer_and_finalize_does_not_allocate(self): self.run_case('sdk5-finalize')


if __name__ == '__main__':
    unittest.main()
