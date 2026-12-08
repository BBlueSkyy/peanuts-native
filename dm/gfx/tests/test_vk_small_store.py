"""Execute the Vulkan partial-store lowering with contending lanes and bounded descriptors.

The fixture is the U32 read/bit-insert/CAS contract emitted by GlobalToStorage, not
an implementation of the rewrite. Optional real Vulkan execution uses
DM_VK_SMALL_STORE_RUNNER (t_vk_small_store.cpp) on a Vulkan 1.3 device.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import vk_android_spv as spv  # noqa: E402
import vk_android_spvn as native  # noqa: E402
import vk_android_upgrade as upgrade  # noqa: E402


def assembly(bits=8, signed=False, storage='Uniform', loop_phi=False):
    """Four lanes per word (bytes), or two (halves); high-bit-set values exercise signed stores too."""
    val = 0xffffff80 if signed and bits == 8 else 0xffff8000 if signed else 0x80 if bits == 8 else 0x8000
    deco = 'BufferBlock' if storage == 'Uniform' else 'Block'
    phi = '%unused = OpPhi %uint %zero %entry %one %body' if loop_phi else ''
    return f'''OpCapability Shader
OpMemoryModel Logical GLSL450
OpEntryPoint GLCompute %main "main" %gid
OpExecutionMode %main LocalSize 256 1 1
OpDecorate %gid BuiltIn GlobalInvocationId
OpDecorate %array ArrayStride 4
OpMemberDecorate %block 0 Offset 0
OpDecorate %block {deco}
OpDecorate %buffer DescriptorSet 0
OpDecorate %buffer Binding 0
OpMemberDecorate %pcblock 0 Offset 0
OpDecorate %pcblock Block
%void = OpTypeVoid
%fn = OpTypeFunction %void
%bool = OpTypeBool
%uint = OpTypeInt 32 0
%int = OpTypeInt 32 1
%v3u = OpTypeVector %uint 3
%pi = OpTypePointer Input %v3u
%gid = OpVariable %pi Input
%array = OpTypeRuntimeArray %uint
%block = OpTypeStruct %array
%pb = OpTypePointer {storage} %block
%pw = OpTypePointer {storage} %uint
%buffer = OpVariable %pb {storage}
%pcblock = OpTypeStruct %uint
%ppc = OpTypePointer PushConstant %pcblock
%ppw = OpTypePointer PushConstant %uint
%pc = OpVariable %ppc PushConstant
%zero = OpConstant %uint 0
%one = OpConstant %uint 1
%izero = OpConstant %int 0
%width = OpConstant %uint {bits}
%shift = OpConstant %uint {2 if bits == 8 else 1}
%mask = OpConstant %uint {3 if bits == 8 else 1}
%bitshift = OpConstant %uint {3 if bits == 8 else 4}
%val = OpConstant %uint {val}
%main = OpFunction %void None %fn
%entry = OpLabel
%g = OpLoad %v3u %gid
%lane = OpCompositeExtract %uint %g 0
%word0 = OpShiftRightLogical %uint %lane %shift
%pp = OpAccessChain %ppw %pc %izero
%base = OpLoad %uint %pp
%word = OpIAdd %uint %word0 %base
%index = OpBitcast %int %word
%field = OpBitwiseAnd %uint %lane %mask
%offset = OpShiftLeftLogical %uint %field %bitshift
%value = OpIAdd %uint %val %field
OpBranch %head
%head = OpLabel
{phi}
OpLoopMerge %done %cont None
OpBranch %body
%body = OpLabel
%p = OpAccessChain %pw %buffer %izero %index
%old = OpLoad %uint %p
%new = OpBitFieldInsert %uint %old %value %offset %width
%q = OpAccessChain %pw %buffer %izero %index
%cas = OpAtomicCompareExchange %uint %q %one %zero %zero %new %old
%again = OpINotEqual %bool %cas %old
OpBranch %cont
%cont = OpLabel
OpBranchConditional %again %head %done
%done = OpLabel
OpReturn
OpFunctionEnd
'''.replace('%one %body', '%one %cont')


def assemble(text, directory):
    p = Path(directory)
    (p / 'in.spvasm').write_text(text)
    subprocess.run(['spirv-as', '--target-env', 'spv1.3', str(p / 'in.spvasm'), '-o', str(p / 'in.spv')], check=True, capture_output=True)
    return (p / 'in.spv').read_bytes()


def validate(data, directory):
    p = Path(directory) / 'check.spv'
    p.write_bytes(data)
    r = subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', str(p)], capture_output=True, text=True)
    if r.returncode: raise AssertionError(r.stderr)


@unittest.skipUnless(shutil.which('spirv-as') and shutil.which('spirv-val'), 'needs SPIRV-Tools')
class SmallStores(unittest.TestCase):
    def test_types_classes_and_structured_loops(self):
        with tempfile.TemporaryDirectory() as directory:
            for bits in (8, 16):
                for signed in (False, True):
                    for storage in ('Uniform', 'StorageBuffer'):
                        for phi in (False, True):
                            with self.subTest(bits=bits, signed=signed, storage=storage, phi=phi):
                                data = assemble(assembly(bits, signed, storage, phi), directory)
                                validate(data, directory)
                                m = spv.Module(data)
                                self.assertEqual(spv.small_store_cas(m), 1)
                                validate(m.data(), directory)
                                self.assertEqual(sum(x[0] & 0xffff == 68 for x in m.ins), 2)
                                self.assertEqual(sum(x[0] & 0xffff == 227 for x in m.ins), 1)
                                before = m.data()
                                self.assertEqual(spv.small_store_cas(m), 0)
                                self.assertEqual(m.data(), before, 'idempotent')
                                if native.available:
                                    nm = native.Module(data)
                                    self.assertEqual(native.small_store_cas(nm), 1)
                                    self.assertEqual(nm.data(), m.data())

    def test_non_partial_atomic_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            data = assemble(assembly().replace('%width = OpConstant %uint 8', '%width = OpConstant %uint 32'), directory)
            m = spv.Module(data)
            self.assertEqual(spv.small_store_cas(m), 0)
            self.assertEqual(m.data(), data)

    def test_upgrade_uses_the_same_pass_and_preserves_other_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = assemble(assembly(), directory)
            ent = ['0123456789abcdef', bytearray(), b'', b'', [[0, len(raw), raw, upgrade.VK['CODEC_RAW']]]]
            rewritten = []
            self.assertEqual(upgrade.hop_small_store(ent, rewritten), {'small_store_cas'})
            expected = spv.Module(raw)
            self.assertEqual(spv.small_store_cas(expected), 1)
            self.assertEqual(upgrade.spirv_of(ent[4][0]), expected.data())
            self.assertEqual(len(rewritten), 1)
            self.assertEqual(upgrade.hop_small_store(ent, []), set())
            self.assertEqual(upgrade.spirv_of(ent[4][0]), expected.data())
            # Unknown variants require translation instead of a speculative rewrite.
            unsupported = ['0123456789abcdef', bytearray(), b'', b'', [[1, len(raw), raw, upgrade.VK['CODEC_RAW']]]]
            with self.assertRaises(upgrade.NoPath): upgrade.hop_small_store(unsupported, [])
            self.assertEqual(unsupported[4][0][2], raw)

    def test_real_vulkan_contention_and_bounds(self):
        runner = os.environ.get('DM_VK_SMALL_STORE_RUNNER')
        if not runner: self.skipTest('set DM_VK_SMALL_STORE_RUNNER for Vulkan execution')
        with tempfile.TemporaryDirectory() as directory:
            for bits in (8, 16):
                for signed in (False, True):
                    data = assemble(assembly(bits, signed, loop_phi=True), directory)
                    m = spv.Module(data)
                    self.assertEqual(spv.small_store_cas(m), 1)
                    validate(m.data(), directory)
                    (Path(directory) / f'{"s" if signed else "u"}{bits}.spv').write_bytes(m.data())
            subprocess.run([runner, directory], check=True, timeout=90)


if __name__ == '__main__': unittest.main()
