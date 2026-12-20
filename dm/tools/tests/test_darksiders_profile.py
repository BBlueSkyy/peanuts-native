"""Prevent incorrect module IDs and incomplete shader coverage in the base candidate."""
from collections import Counter
from pathlib import Path
import os
import subprocess
import hashlib
import json
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/games'), str(REPO / 'scripts'), str(REPO / 'dm/gfx/tools')]
import game
import pack_android
import dmsh_chain
import vk_android_delta as delta

PROFILE = REPO / 'dm/games/0100E1400BA96000'


class DarksidersBase(unittest.TestCase):
    def test_workflow_accepts_current_aapt2_label_and_requires_api31(self):
        workflow = (REPO / '.github/workflows/android-apk.yml').read_text()
        command = next(line.strip() for line in workflow.splitlines()
                       if 'grep' in line and 'minSdkVersion|sdkVersion' in line)
        for badging, accepted in (
            ("minSdkVersion:'31'\ntargetSdkVersion:'35'", True),
            ("sdkVersion:'31'\ntargetSdkVersion:'35'", True),
            ("minSdkVersion:'33'\ntargetSdkVersion:'31'", False),
            ("targetSdkVersion:'31'", False),
        ):
            with self.subTest(badging=badging):
                result = subprocess.run(['bash', '-e', '-c', command],
                                        env={**os.environ, 'badging': badging}, capture_output=True)
                self.assertEqual(result.returncode == 0, accepted)

    def test_nso_header_ids_match_the_registered_base(self):
        # Synthetic headers retain the original 20-byte IDs: the packer registers
        # their first 16 bytes. The scaffold accidentally kept one extra nibble.
        original = {
            'main': 'a4cc4c44c07aec14a9ea9d1a3e02aab700000000',
            'subsdk0': '2ab2a250f6cfa2dcba87502b81a2f7438b8514c3',
            'sdk': 'd32250c35c0ed7a04f560320b32d9c41cb56d08b',
        }
        g = game.load(str(PROFILE))
        with tempfile.TemporaryDirectory() as directory:
            ids = {}
            for name, value in original.items():
                data = bytearray(0x60)
                data[:4] = b'NSO0'
                data[0x40:0x54] = bytes.fromhex(value)
                path = Path(directory) / name
                path.write_bytes(data)
                ids[name] = pack_android.nso_build_id(path)
        self.assertEqual(pack_android.unregistered(g, ids), {})
        self.assertEqual(g.builds(), {'v0': {'display': '1.0.0', **ids}})
        self.assertEqual(g.words('modules'), list(original))

    def test_every_cache_shader_has_a_validated_manifest_entry(self):
        g = game.load(str(PROFILE))
        rows = [line.split('\t') for line in g.table('shader_map.tsv').read_text().splitlines()
                if line.startswith(('vs_', 'ps_'))]
        stages = {r[3]: r[2] for r in rows}
        self.assertEqual(len(rows), len(stages))
        self.assertEqual(Counter(stages.values()), {'vertex': 7963, 'pixel': 5297})
        cache = [r for r in rows if r[4].startswith('/darksiders.shadercache#BNSH@')]
        self.assertEqual(Counter(r[2] for r in cache), {'vertex': 7945, 'pixel': 5251})
        embedded = [r for r in rows if r[4].startswith('main#KPKL@')]
        self.assertEqual(Counter(r[2] for r in embedded), {'vertex': 18, 'pixel': 46})
        evidence = [line.split('\t') for line in g.table('embedded_shaders.tsv').read_text().splitlines()
                    if line and not line.startswith('#')]
        self.assertEqual({r[0] for r in evidence}, {r[3] for r in embedded})
        missing = [r for r in evidence if r[2] == 'yes']
        self.assertEqual(Counter(r[1] for r in missing), {'vertex': 7, 'pixel': 13})
        self.assertTrue(all(stages[r[0]] == r[1] for r in missing))
        text = g.table('vk_delta.tsv').read_text()
        self.assertEqual(delta.manifest_problems(text), [])
        manifest = delta.parse_manifest(text)
        self.assertEqual(manifest['game'], g.id)
        self.assertEqual(manifest['inputs'], dmsh_chain.inputs(g))
        self.assertEqual(set(manifest['hashes']), set(stages))
        self.assertNotIn('-', manifest['hashes'].values())
        audit = json.loads(g.table('shader_audit.json').read_text())
        retained = {r[3] for r in cache}
        retained_hashes = ''.join(f'{k}\t{manifest["hashes"][k]}\n' for k in sorted(retained))
        self.assertEqual(hashlib.sha256(retained_hashes.encode()).hexdigest(), audit['legacy_entry_hashes_sha256'])
        retained_rows = ''.join('\t'.join(r) + '\n' for r in cache)
        self.assertEqual(hashlib.sha256(retained_rows.encode()).hexdigest(), audit['legacy_map_rows_sha256'])
        self.assertEqual(g.get('shader_scan', ''), '')
        sources = [s for s in g.table('shader_files.tsv').read_text().splitlines() if s and not s.startswith('#')]
        self.assertEqual(sources, ['darksiders.shadercache'])


if __name__ == '__main__':
    unittest.main()
