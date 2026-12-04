"""Run the production source-inventory reader against real filesystem mutations."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which('java'), 'JDK required')
class FullScanSources(unittest.TestCase):
    def test_source_bytes_inventory_outputs_and_interruption(self):
        with tempfile.TemporaryDirectory() as directory:
            command = ['javac'] if shutil.which('javac') else ['java', '--module', 'jdk.compiler/com.sun.tools.javac.Main']
            sources = [REPO / 'android/app/src' / group / 'java/dev/nxnative/android' / name
                       for group, name in [('ondevice', 'FullScanSources.java'), ('jvmtest', 'FullScanSourcesJvmTest.java')]]
            built = subprocess.run(command + ['-Xlint:all', '-Werror', '-d', directory] + [str(path) for path in sources], capture_output=True, text=True)
            if 'jdk.compiler' in built.stderr and 'not' in built.stderr:
                self.skipTest('Java compiler module unavailable')
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run(['java', '-cp', directory, 'dev.nxnative.android.FullScanSourcesJvmTest'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('full-scan source identity cases passed', run.stdout)


if __name__ == '__main__':
    unittest.main()
