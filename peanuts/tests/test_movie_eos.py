"""Exercise the production movie queue/worker with synthetic AVC pictures on Linux."""
from pathlib import Path
import ctypes.util
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(sys.platform == 'linux', 'Linux POSIX decoder fixture; Apple decoder coverage is in t_movie_avc')
class MovieEOS(unittest.TestCase):
    def test_terminal_timestamp_sanitized(self):
        vpx = ctypes.util.find_library('vpx')
        self.assertIsNotNone(vpx, 'install libvpx-dev to run the decoder regression')
        for profile in ('010015100B514000', '010077B00E046000'):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                # Only the NV12 interleave needs NEON outside __aarch64__. This
                # scalar stand-in keeps the production queue and worker unmodified.
                (tmp / 'arm_neon.h').write_text('''
    #include <stdint.h>
    #include <string.h>
    typedef struct { uint8_t val[16]; } uint8x16_t;
    typedef struct { uint8x16_t val[2]; } uint8x16x2_t;
    static inline uint8x16_t vld1q_u8(const uint8_t *p) {
        uint8x16_t v; memcpy(v.val, p, 16); return v;
    }
    static inline void vst2q_u8(uint8_t *p, uint8x16x2_t v) {
        for (int i = 0; i < 16; i++) { p[2*i] = v.val[0].val[i]; p[2*i+1] = v.val[1].val[i]; }
    }
    ''')
                subprocess.run(['python3', str(ROOT / 'dm/games/game.py'), 'header',
                                profile, str(tmp / 'game_profile.h')], check=True)
                binary = tmp / 'movie_eos'
                build = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall',
                                '-Wno-unused-function', '-Wno-unused-variable',
                                '-Wno-format', '-Wno-tautological-compare', '-Wno-unknown-pragmas',
                                '-Wno-misleading-indentation', '-D_GNU_SOURCE',
                                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                                '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                                '-fsanitize=address,undefined', '-DDM_TEST_MEMORY_POSIX',
                                '-include', 'stdbool.h', '-I', str(tmp),
                                '-I', str(ROOT / 'dm/third_party/libvpx'),
                                '-I', str(ROOT / 'dm/third_party/stb_vorbis'),
                                str(ROOT / 'peanuts/tests/movie_eos.c'),
                                '-pthread', '-lm', '-l:' + vpx,
                                '-o', str(binary)], check=True)
                result = subprocess.run([str(binary)], capture_output=True, text=True,
                                        env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',
                                                 UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('movie EOS: passed', result.stdout)

if __name__ == '__main__':
    unittest.main()
