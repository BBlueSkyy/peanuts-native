"""Missing geometry ViewportIndex capability; real SPIR-V validation when available."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'dm/gfx/tools'), str(ROOT / 'dm/peanuts/reuse')]
import vk_android_spv as spv
import spv_caps


def module(stage=3, builtin=10, cap=None, member=False):
    def ins(op, *args): return [(len(args) + 1) << 16 | op, *args]
    rows = [ins(17, 1), ins(17, 2)]
    if cap is not None: rows += [ins(17, cap)]
    rows += [ins(14, 0, 1), ins(15, stage, 1, *spv.lit_string('main'), 5)]
    rows += [ins(16, 1, 19), ins(16, 1, 27), ins(16, 1, 26, 1)]
    rows += [ins(72, 9, 0, 11, builtin) if member else ins(71, 5, 11, builtin)]
    rows += [ins(19, 2), ins(33, 3, 2), ins(21, 4, 32, 1), ins(32, 6, 3, 4),
             ins(43, 4, 7, 0), ins(59, 6, 5, 3), ins(54, 2, 1, 0, 3),
             ins(248, 8), ins(62, 5, 7), ins(253), ins(56)]
    words = [spv.MAGIC, 0x10300, 0, 10, 0] + [w for r in rows for w in r]
    return spv.Module(struct.pack('<' + 'I' * len(words), *words))


class GeometryViewport(unittest.TestCase):
    def test_native_backend_retries_only_the_missing_declaration(self):
        import vk_android_spvn as native
        if not native.available:
            self.skipTest('native post-pass library unavailable: ' + native.WHY)
        m = native.Module(module().data())
        before = m.data()
        with self.assertRaisesRegex(native.Fallback, 'geometry_viewport'):
            spv_caps.geometry_viewport(m, native)
        self.assertEqual(m.data(), before)
        for original in (module(cap=57), module(cap=70), module(cap=5254), module(builtin=9), module(stage=0)):
            m = native.Module(original.data()); before = m.data()
            self.assertEqual(spv_caps.geometry_viewport(m, native), [])
            self.assertEqual(m.data(), before)

    def test_declaration_only_and_idempotent(self):
        m = module(); before = m.data()
        self.assertEqual(spv_caps.geometry_viewport(m, spv), ['MultiViewport'])
        self.assertEqual([x for x in m.ins if x != [2 << 16 | 17, 57]], spv.Module(before).ins)
        after = m.data()
        self.assertEqual(spv_caps.geometry_viewport(m, spv), [])
        self.assertEqual(m.data(), after)

    def test_existing_alternative_capabilities_are_unchanged(self):
        for cap in (57, 70, 5254):
            m = module(cap=cap); before = m.data()
            self.assertEqual(spv_caps.geometry_viewport(m, spv), [])
            self.assertEqual(m.data(), before)

    def test_member_and_unaffected_modules(self):
        self.assertEqual(spv_caps.geometry_viewport(module(member=True), spv), ['MultiViewport'])
        for m in (module(stage=0), module(builtin=9), module(builtin=0)):
            before = m.data()
            self.assertEqual(spv_caps.geometry_viewport(m, spv), [])
            self.assertEqual(m.data(), before)

    def test_validator_reproduces_and_accepts_fix(self):
        validator = os.environ.get('SPIRV_VAL') or shutil.which('spirv-val')
        if not validator: self.skipTest('spirv-val unavailable')
        m = module()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'geometry.spv'; path.write_bytes(m.data())
            bad = subprocess.run([validator, '--target-env', 'vulkan1.3', str(path)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('MultiViewport', bad.stderr)
            spv_caps.geometry_viewport(m, spv); path.write_bytes(m.data())
            good = subprocess.run([validator, '--target-env', 'vulkan1.3', str(path)], capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)


if __name__ == '__main__':
    unittest.main()
