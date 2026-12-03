"""Android split admission and the persisted retry memory plan, on the JVM."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SplitMemory(unittest.TestCase):
    def test_retry_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = [ROOT / 'android/app/src' / p / 'java/dev/peanuts/build' / n for p, n in (
                ('main', 'BuildMemory.java'), ('jvmtest', 'SplitMemoryJvmTest.java'))]
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, *map(str, files)], check=True)
            subprocess.run(['java', '-cp', tmp, 'dev.peanuts.build.SplitMemoryJvmTest'], check=True)


if __name__ == '__main__': unittest.main()
