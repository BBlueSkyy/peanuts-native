"""PEANUTS: validate only the new capture facilities; no game data required."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Capture(unittest.TestCase):
    def test_capture_configuration(self):
        env = dict(line.split('=', 1) for line in (ROOT / 'peanuts/diagnostics/bulletstorm-movie.env').read_text().splitlines() if line and not line.startswith('#'))
        self.assertEqual(env['DM_DIAG_BUILD'], 'main:32fc35df1c50e1f139b180e1c938db97')
        self.assertLess(len(env['DM_PROBE']), 512)
        self.assertEqual(len(env['DM_PROBE'].split(',')), 14)
        self.assertLessEqual(len(env['DM_WATCH_READ'].split(';')), 16)
        self.assertLess(len(env['DM_WATCH_READ']), 4096)
        self.assertGreaterEqual(int(env['DM_PROBE_INTERVAL_MS']), 2000)
        self.assertEqual(env['DM_PROBE_RING'], '1')
        self.assertEqual(env['DM_WATCH'], '120')
        # The config is diagnostic only, including the live-pointer reads.
        self.assertFalse(any(k in env for k in ('DM_FASTBOOT', 'DM_CHEATS', 'DM_PROBE_WATCH', 'DM_PREEMPT', 'DM_SAVE')))

    @unittest.skipUnless(shutil.which('cc'), 'C compiler unavailable')
    def test_diagnostic_helpers_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'watch_diag'
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-fno-omit-frame-pointer', '-no-pie', '-fsanitize=address,undefined', str(ROOT / 'peanuts/tests/watch_diag.c'), '-pthread', '-ldl', '-o', str(binary)], check=True)
            # LSan cannot inspect threads in traced workspaces; this harness owns no heap allocations.
            result = subprocess.run([str(binary)], capture_output=True, text=True, env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('16000 concurrent hits', result.stdout)
            self.assertIn('active frames (native and guest)', result.stderr)
            self.assertIn('watch invalid unreadable or invalid', result.stderr)
            self.assertIn('watch valid address=', result.stderr)

    @unittest.skipUnless(shutil.which('cc'), 'C compiler unavailable')
    def test_native_wait_capture_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'watch_native'
            profile = Path(tmp) / 'game_profile.h'
            subprocess.run(['python3', str(ROOT / 'dm/games/game.py'), 'header', '01003DD00D658000', str(profile)], cwd=ROOT, check=True)
            subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-fno-omit-frame-pointer', '-no-pie', '-fsanitize=address,undefined', '-Wall', '-Wno-format', '-Wno-unused-function', '-Wno-unused-variable', '-D__ANDROID__=1', '-D__aarch64__=1', '-D_ASM_X86_SIGCONTEXT_H', '-DDM_TEST_THREAD_ENTER', '-include', 'stdbool.h', '-I', str(ROOT / 'dm/host'), '-I', tmp, str(ROOT / 'peanuts/tests/watch_native.c'), '-pthread', '-lm', '-ldl', '-o', str(binary)], cwd=ROOT, check=True)
            for enabled in ('0', '1'):
                result = subprocess.run([str(binary), enabled], capture_output=True, text=True, env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('unchanged nesting', result.stdout)


if __name__ == '__main__':
    unittest.main()
