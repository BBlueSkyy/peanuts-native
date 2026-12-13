"""Production SPIR-V store proofs, all-variant caching and the actual descriptor-to-hazard handoff."""
from pathlib import Path
import ctypes
import random
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VKA = REPO / 'dm/gfx/vk_android'


def function(source, head):
    start = re.search(r'^' + re.escape(head) + r'[^;\n]*\{', source, re.M).start()
    return source[start:source.index('\n}\n', start) + 3]


def ins(op, *args):
    return [(len(args) + 1) << 16 | op, *args]


def module(index=0, operation=62, extra=(), source_id=None, pointer_extra=(), local=(64, 1, 1)):
    # Synthetic compute shader; no game-derived shader data. Set 0, binding 7: struct { uint data[]; }.
    w = [0x07230203, 0x10300, 0, 256, 0]
    w += ins(17, 1) + ins(11, 60, 0x4c534c47, 0x6474732e, 0x3035342e, 0) + ins(14, 0, 1) + ins(15, 5, 10, 0x6e69616d, 0, 32)
    w += ins(16, 10, 17, *local)
    w += ins(71, 4, 6, 4) + ins(71, 5, 2) + ins(72, 5, 0, 35, 0)
    w += ins(71, 8, 34, 0) + ins(71, 8, 33, 7)
    w += ins(71, 32, 11, 28)  # GlobalInvocationId
    w += ins(19, 1) + ins(33, 2, 1) + ins(21, 3, 32, 0)
    w += ins(29, 4, 3) + ins(30, 5, 4) + ins(32, 6, 12, 5) + ins(32, 7, 12, 3)
    w += ins(59, 6, 8, 12) + ins(43, 3, 9, 0) + ins(43, 3, 11, index)
    w += ins(23, 30, 3, 3) + ins(32, 31, 1, 30) + ins(59, 31, 32, 1)
    w += ins(32, 40, 7, 3)
    body = []; i = 0
    while i < len(extra):
        n, op = extra[i] >> 16, extra[i] & 65535
        if 19 <= op <= 52:
            w += extra[i:i + n]
        else:
            body += extra[i:i + n]
        i += n
    w += ins(54, 1, 10, 0, 2) + ins(248, 12) + body
    w += ins(65, 7, 13, 8, 9, source_id or 11)
    w += list(pointer_extra)
    if operation == 62:
        w += ins(62, 13, 9)
    elif operation == 228:
        w += ins(228, 13, 9, 9, 9)
    elif operation:
        w += ins(operation, 3, 14, 13, 9, 9, 9)
    w += ins(253) + ins(56)
    return w


class Range(ctypes.Structure):
    _fields_ = [('lo', ctypes.c_uint64), ('hi', ctypes.c_uint64), ('known', ctypes.c_int)]


PRELUDE = r'''
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdatomic.h>
#include <string.h>
#include <stdlib.h>
#include <vulkan/vulkan_core.h>
#include "vka_ssbo_range.h"
#include "vka_tbuf.h"
#include "../nvn/dmsh_abi_vk.h"
#define VLOG(...) ((void)0)
#define VKA_ENV(k,d) (d)
typedef struct { const dmsh_vk_module *mod; } vka_shlib;
typedef struct { uint64_t key; const dmsh_vk_entry *e; const dmsh_vk_bind *b; const vka_shlib *lib; unsigned memu, inst_bind; struct vka_ssbo_cache *ssbo; } vka_shader;
typedef struct { unsigned binding; uint64_t addr, size; } vka_res;
static const uint32_t *words[2]; static size_t sizes[2]; static unsigned decodes;
static uint32_t *vka_shlib_spirv(const vka_shlib *l, const dmsh_vk_module *m, size_t *n, char *e, size_t en) {
    (void)l; (void)e; (void)en; decodes++; *n = sizes[m->variant] * 4;
    uint32_t *out = malloc(*n); if (out) memcpy(out, words[m->variant], *n); return out;
}
static uint64_t hazard_a, hazard_n; static int hazard_tb;
static void vka_tex_gw_tbuf(uint64_t a, uint64_t n) { hazard_a = a; hazard_n = n; hazard_tb = 1; }
static void vka_tex_gw_opaque(uint64_t a, uint64_t n) { hazard_a = a; hazard_n = n; hazard_tb = 0; }
'''
WRAPPERS = r'''
int scan(const uint32_t *w, size_t n, const uint32_t *groups, vksw_range *r) { return vksw_scan(w, n, 0, 7, groups, r); }
int handoff(const uint32_t *a, size_t an, const uint32_t *b, size_t bn, uint64_t declared, uint64_t bound, const uint32_t *groups, uint64_t *out) {
    words[0] = a; sizes[0] = an; words[1] = b; sizes[1] = bn; decodes = 0;
    dmsh_vk_module mods[2] = {{.variant = 0}, {.variant = 1}};
    dmsh_vk_entry e = {.mod_count = bn ? 2 : 1, .bind_count = 1};
    dmsh_vk_bind binding = {.desc = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .binding = 7, .flags = DMSH_VK_BF_RW, .count = 1};
    vka_shlib lib = {.mod = mods}; vka_shader sh = {.e = &e, .b = &binding, .lib = &lib};
    vka_res r = {.binding = 7, .addr = 0x100000, .size = declared};
    VkDescriptorBufferInfo bi = {.buffer = (VkBuffer)(uintptr_t)0x88, .offset = 64, .range = bound}, before = bi;
    hazard_a = hazard_n = 0; hazard_tb = 0;
    ssbo_track(&sh, &r, &bi, groups);
    unsigned first = decodes;
    ssbo_track(&sh, &r, &bi, groups);
    out[0] = hazard_a; out[1] = hazard_n; out[2] = hazard_tb; out[3] = decodes;
    uint32_t other[3] = {2, 1, 1}; uint64_t lo, hi;
    vka_shader_ssbo_range(&sh, 7, other, &lo, &hi); out[4] = decodes;
    free(sh.ssbo);
    return memcmp(&bi, &before, sizeof bi) == 0 && first == (bn ? 2u : 1u) && out[3] == first;
}
'''


class StorageWriteTracking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            raise unittest.SkipTest('C compiler unavailable')
        cls.tmp = tempfile.TemporaryDirectory()
        source = (VKA / 'vka_shader.c').read_text()
        cache = re.search(r'struct vka_ssbo_cache \{.*?\n\};', source, re.S).group()
        code = PRELUDE + cache + function(source, 'int vka_shader_ssbo_range(')
        code += function((VKA / 'vka_draw.c').read_text(), 'static void ssbo_track(') + WRAPPERS
        c, lib = Path(cls.tmp.name) / 'proof.c', Path(cls.tmp.name) / 'proof.so'
        c.write_text(code)
        subprocess.run([cc, '-std=c11', '-O2', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(VKA),
                        '-I', str(REPO / 'dm/third_party/vulkan-headers/include'), str(c), '-o', str(lib)], check=True)
        cls.lib = ctypes.CDLL(str(lib))
        pointer = ctypes.POINTER(ctypes.c_uint32)
        cls.lib.scan.argtypes = [pointer, ctypes.c_size_t, pointer, ctypes.POINTER(Range)]
        cls.lib.handoff.argtypes = [pointer, ctypes.c_size_t, pointer, ctypes.c_size_t, ctypes.c_uint64, ctypes.c_uint64, pointer, ctypes.POINTER(ctypes.c_uint64)]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def scan(self, w, groups=None):
        array = (ctypes.c_uint32 * len(w))(*w)
        dims = (ctypes.c_uint32 * 3)(*groups) if groups else None
        r = Range()
        ok = self.lib.scan(array, len(w), dims, ctypes.byref(r))
        return ok, r.lo, r.hi

    def test_constant_and_out_of_declaration_stores(self):
        for index in (0, 1, 63, 4095, 65535):
            self.assertEqual(self.scan(module(index)), (1, index * 4, index * 4 + 4))
        self.assertEqual(self.scan(module(operation=0)), (1, 0, 0))
        for atomic in (228, 229, 230, 234, 242):
            self.assertEqual(self.scan(module(63, operation=atomic)), (1, 252, 256))

    def test_bounded_dynamic_arithmetic(self):
        # Unknown uniform/driver word, masked before indexing. No bound comes from the game's declared size.
        extra = ins(45, 3, 20) + ins(43, 3, 21, 63) + ins(199, 3, 22, 20, 21)
        self.assertEqual(self.scan(module(extra=extra, source_id=22)), (1, 0, 256))
        extra += ins(43, 3, 23, 16) + ins(128, 3, 24, 22, 23)
        self.assertEqual(self.scan(module(extra=extra, source_id=24)), (1, 64, 320))
        # Same-block local stores dominate loads; escaped locals are never used for a range proof.
        extra += ins(59, 40, 41, 7) + ins(62, 41, 24) + ins(61, 3, 42, 41)
        self.assertEqual(self.scan(module(extra=extra, source_id=42)), (1, 64, 320))

    def test_glsl_unsigned_clamps_and_masks(self):
        extra = ins(45, 3, 20) + ins(43, 3, 21, 63) + ins(12, 3, 22, 60, 38, 20, 21)
        self.assertEqual(self.scan(module(extra=extra, source_id=22)), (1, 0, 256))
        extra = ins(45, 3, 20) + ins(43, 3, 21, 63) + ins(12, 3, 22, 60, 44, 20, 9, 21)
        self.assertEqual(self.scan(module(extra=extra, source_id=22)), (1, 0, 256))

    def test_direct_and_indirect_dispatches(self):
        extra = ins(61, 30, 33, 32) + ins(81, 3, 34, 33, 0)
        w = module(extra=extra, source_id=34)
        self.assertEqual(self.scan(w, (4, 1, 1)), (1, 0, 1024))
        self.assertEqual(self.scan(w, (2, 1, 1)), (1, 0, 512))
        self.assertEqual(self.scan(w)[2], 1 << 34)  # indirect/unknown: no CPU guess of the GPU's group counts

    def test_unknown_and_overflow_keep_conservative_coverage(self):
        extra = ins(45, 3, 20)
        self.assertEqual(self.scan(module(extra=extra, source_id=20))[2], 1 << 34)
        extra = ins(43, 3, 20, 0xffffffff) + ins(43, 3, 21, 1) + ins(128, 3, 22, 20, 21)
        self.assertEqual(self.scan(module(extra=extra, source_id=22))[2], 1 << 34)
        # Pointer escapes through a call, and bulk memory writes, cannot be narrowed.
        self.assertEqual(self.scan(module(pointer_extra=ins(57, 1, 50, 51, 13)))[0], 0)
        self.assertEqual(self.scan(module(pointer_extra=ins(63, 13, 13)))[0], 0)
        self.assertEqual(self.scan(module(pointer_extra=ins(245, 7, 50, 13, 12)))[0], 0)

    def test_specialization_negative_indices_and_deep_pointers(self):
        self.assertEqual(self.scan(module(extra=ins(50, 3, 20, 63), source_id=20))[2], 1 << 34)
        w = module(0xffffffff)
        at = w.index(ins(21, 3, 32, 0)[0]); w[at + 3] = 1
        self.assertEqual(self.scan(w)[0], 0)
        # Exceeding the pointer analysis budget cannot turn a real writer into an apparently read-only binding.
        chains = []
        for i in range(50, 90):
            chains += ins(83, 7, i, 13 if i == 50 else i - 1)
        chains += ins(62, 89, 9)
        self.assertEqual(self.scan(module(operation=0, pointer_extra=chains))[0], 0)

    def test_arithmetic_bounds_cover_evaluated_writes(self):
        rng = random.Random(650)
        for _ in range(50):
            mask, scale, bias, shift = rng.randrange(1024), rng.randrange(1, 32), rng.randrange(256), rng.randrange(5)
            code = ins(45, 3, 20) + ins(43, 3, 21, mask) + ins(199, 3, 22, 20, 21)
            code += ins(43, 3, 23, scale) + ins(132, 3, 24, 22, 23)
            code += ins(43, 3, 25, bias) + ins(128, 3, 26, 24, 25)
            code += ins(43, 3, 27, shift) + ins(194, 3, 28, 26, 27)
            known, lo, hi = self.scan(module(extra=code, source_id=28))
            self.assertTrue(known)
            for x in [0, 0xffffffff, *[rng.getrandbits(32) for _ in range(30)]]:
                byte = (((x & mask) * scale + bias) >> shift) * 4
                self.assertLessEqual(lo, byte)
                self.assertGreaterEqual(hi, byte + 4)

    def test_all_variants_cache_and_full_descriptor_semantics(self):
        for a, b, expected in ((module(4), module(63), (16, 240)),
                               (module(63), [], (252, 4)),
                               (module(operation=0), [], (0, 0)),
                               (module(pointer_extra=ins(63, 13, 13)), [], (0, 128 << 20)),
                               (module(63), module(pointer_extra=ins(63, 13, 13)), (0, 128 << 20))):
            aa = (ctypes.c_uint32 * len(a))(*a); bb = (ctypes.c_uint32 * len(b))(*b)
            out = (ctypes.c_uint64 * 5)()
            self.assertEqual(self.lib.handoff(aa, len(a), bb, len(b), 4, 128 << 20, None, out), 1)
            offset, size = expected
            self.assertEqual((out[0], out[1]), (0x100000 + offset if size else 0, size))
            self.assertEqual(out[4], out[3] * 2)  # changed dimensions re-evaluate; repeated dimensions do not decompress again

    def test_bounds_outside_the_placed_descriptor_remain_conservative(self):
        a = module(65535)
        aa = (ctypes.c_uint32 * len(a))(*a); out = (ctypes.c_uint64 * 5)()
        self.assertEqual(self.lib.handoff(aa, len(a), None, 0, 4, 8192, None, out), 1)
        self.assertEqual((out[0], out[1]), (0x100000, 8192))

    def test_truncated_and_bounded_random_inputs(self):
        w = module(63)
        for length in range(len(w)):
            self.assertEqual(self.scan(w[:length])[0], 0)
        rng = random.Random(2442)
        for _ in range(100):
            words = [rng.getrandbits(32) for _ in range(rng.randrange(5, 150))]
            words[:5] = [0x07230203, 0x10300, 0, 256, 0]
            self.assertEqual(self.scan(words)[0], 0)

    def test_descriptor_writer_call_signatures_including_inc_files(self):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            self.skipTest('C compiler unavailable')
        draw = (VKA / 'vka_draw.c').read_text()
        prelude = r"""
#include <stdint.h>
#include <stddef.h>
#define VKA_NSTAGE 8
#define VK_PIPELINE_BIND_POINT_GRAPHICS 0
#define VK_PIPELINE_BIND_POINT_COMPUTE 1
typedef int VkPipelineBindPoint;
typedef struct { int unused; } vka_shader;
typedef struct { int unused; } vka_res;
typedef struct { int unused; } vka_layout;
typedef struct { int unused; } c0_at;
typedef struct { struct { uint32_t dispatch[3]; } b; } vka_dstate;
typedef struct { uint64_t ind; } p_dispatch;
static struct { vka_res *r[8]; int pool[8]; } g_wk;
"""
        definitions, probes, seen = [], [], set()
        for name in ('stage_writes', 'bind_sets'):
            signature = re.search(r'^static int ' + name + r'\([^{}]+\) \{', draw, re.M).group()
            definitions.append(signature + ' return 0; }')
            calls = []
            for path in sorted(VKA.iterdir()):
                if path.suffix not in ('.c', '.h', '.inc'):
                    continue
                text = path.read_text()
                for match in re.finditer(r'\b' + name + r'\s*\(', text):
                    prefix = text[text.rfind('\n', 0, match.start()) + 1:match.start()]
                    if re.search(r'\bstatic int\s+$', prefix):
                        continue
                    start = text.index('(', match.start()); end = start + 1; depth = 1
                    while depth:
                        depth += (text[end] == '(') - (text[end] == ')'); end += 1
                    calls.append('(void)' + text[match.start():end] + ';')
                    seen.add(path.name)
            self.assertGreaterEqual(len(calls), 2)
            c0 = 'c0_at *c0 = NULL;' if name == 'stage_writes' else 'c0_at c0 = {0};'
            probes.append('void probe_' + name + '(void) { vka_dstate *d = NULL; '
                          'vka_shader *s = NULL, *cs = NULL, *sh[8] = {0}; vka_res *r = NULL; '
                          'vka_layout lay = {0}; p_dispatch *dp = NULL; int st = 0, n = 0, pool = 0; '
                          'const uint32_t *groups = NULL; ' + c0 + '\n' + '\n'.join(calls) + '\n}')
        self.assertIn('vka_memu_draw.inc', seen)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'callers.c'
            path.write_text(prelude + '\n'.join(definitions + probes))
            result = subprocess.run([cc, '-std=c11', '-Wall', '-Wextra', '-Werror',
                                     '-Wno-unused-parameter', '-Wno-unused-variable',
                                     '-fsyntax-only', str(path)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_native_image_layout_assertion(self):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc:
            self.skipTest('C compiler unavailable')
        header = (VKA / 'vka.h').read_text()
        declarations = [re.search(pattern, header, re.S).group() for pattern in (
            r'typedef struct \{\n    VkFormat vk;.*?\} vka_fmt;',
            r'typedef struct \{ VkDeviceMemory dm;.*?\} vka_imem;',
            r'typedef struct vka_img \{.*?\} vka_img;',
            r'_Static_assert\([^;]+"vka_imem / vka_img layout"\);',
        )]
        code = '\n'.join((
            '#include <stddef.h>', '#include <stdint.h>',
            '#include <vulkan/vulkan_core.h>', '#include "nvn_tex.h"',
            '#include "vka_fmtlist.h"', *declarations,
        ))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'layout.c'
            source.write_text(code)
            result = subprocess.run([
                cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-fsyntax-only',
                '-I', str(REPO / 'dm/third_party/vulkan-headers/include'),
                '-I', str(REPO / 'dm/gfx/nvn'), '-I', str(VKA), str(source),
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
