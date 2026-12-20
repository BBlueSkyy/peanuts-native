"""Archive-owned paks must not enter the whole-file fallback; no game data needed."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from dm.tools.tests.test_split_targeted import ss
from dm.tools.tests.test_uepak_v9 import make


class UnrealPakJobs(unittest.TestCase):
    def test_archive_only_pak_is_claimed_without_raw_scan_jobs(self):
        for kind in ('legacy', 'frozen'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                path = str(Path(tmp) / 'pakchunk0-Switch.pak')
                make(path, {'Lava/ShaderArchive-Lava-GLSL_SWITCH.ushaderbytecode': (b'archive', 0)}, kind)
                jobs, handled = ss.ue_legacy_jobs([(path, 'pakchunk0-Switch.pak')])
                self.assertEqual(jobs, [])
                self.assertEqual(handled, {path})

    def test_mixed_inline_and_shared_archives_keep_the_inline_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'mixed.pak')
            make(path, {'Lava/ShaderArchive-Lava-GLSL_SWITCH.ushaderbytecode': (b'archive', 0),
                        'Lava/material.uexp': (b'inline shader', 0)}, 'legacy')
            # v8's mixed-source classifier must remain authoritative (Oceanhorn 2).
            with mock.patch.object(ss.uepak, 'pak_shader_sources', return_value=(True, True)):
                jobs, handled = ss.ue_legacy_jobs([(path, 'mixed.pak')])
            self.assertEqual(handled, {path})
            members = [name for _, _, job in jobs for name in job[1]]
            self.assertEqual(members, ['Lava/material.uexp'])

    def test_unclassified_file_remains_available_to_other_readers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'different-format.pak'; path.write_bytes(b'other engine')
            self.assertEqual(ss.ue_legacy_jobs([(str(path), path.name)]), ([], set()))


if __name__ == '__main__': unittest.main()
