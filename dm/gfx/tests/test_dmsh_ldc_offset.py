"""Synthetic Maxwell LDC addresses through the real SPIR-V translator."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

SCHED = 0x001f8000fc0007e0
NOP = 0x50b0000000070f00
EXIT = 0xe30000000007000f
LDC_U16 = 0xef9200e84487ff31
LDC_64_NEG = 0xef95006ffc073b04


def code(*instructions):
    return b''.join(struct.pack('<4Q', SCHED, *(tuple(instructions[k:k + 3]) + (NOP, NOP))[:3])
                    for k in range(0, len(instructions), 3))


def store(reg, offset):
    return 0xef58000000000000 | 4 << 48 | 255 << 8 | 7 << 16 | offset << 20 | reg


@unittest.skipUnless(os.environ.get('DMSH_TEST_XLATE'), 'set DMSH_TEST_XLATE to the translator')
class LdcOffset(unittest.TestCase):
    def translate(self, instructions):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name); (root / 'code.bin').write_bytes(code(*instructions, EXIT))
            job = dict(key='ldc', stage='cs', code=str(root / 'code.bin'), tex={}, img={}, attr={}, fout={},
                       local=[32, 1, 1], shared=0x1000, debug=True)
            (root / 'jobs.json').write_text(json.dumps([job]))
            result = subprocess.run([os.environ['DMSH_TEST_XLATE'], str(root / 'jobs.json'), name], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((root / 'ldc.spv').exists(), result.stdout + result.stderr)
            report = json.loads((root / 'ldc.res.json').read_text())
            validator = os.environ.get('SPIRV_VAL')
            if validator:
                result = subprocess.run([validator, '--target-env', 'vulkan1.3', str(root / 'ldc.spv')], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            return {c['slot']: c['fixed'] for c in report['cbufs']}

    def test_absolute_offsets_keep_the_unsigned_high_bit(self):
        for immediate in (0x120, 0x7ffc, 0x8000, 0x8448, 0xfffc):
            with self.subTest(immediate=hex(immediate)):
                ldc = LDC_U16 & ~(0xffff << 20) | immediate << 20
                fixed = self.translate([ldc, store(49, 0)])
                self.assertEqual(fixed.get(14), immediate + 4)
                self.assertNotIn(15, fixed)

    def test_register_relative_offsets_keep_the_signed_displacement(self):
        # MOV32I R59, 0x100; LDC.64 R4, c6[R59 - 0x40].
        mov = 0x0100000000000000 | 0x100 << 20 | 7 << 16 | 15 << 12 | 59
        fixed = self.translate([mov, LDC_64_NEG, store(4, 0), store(5, 4)])
        self.assertEqual(fixed.get(6), 0xc8)


if __name__ == '__main__':
    unittest.main()
