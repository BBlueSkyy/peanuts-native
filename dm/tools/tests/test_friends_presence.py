"""Local presence uses real account/friends handlers, with no SDK binaries or network."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
HOST = REPO / 'dm/host'


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('cc'), 'POSIX C compiler required')
class FriendsPresence(unittest.TestCase):
    def test_local_users_and_offline_operations(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp)
            (host / 'tests').mkdir(); (host / 'plat').mkdir()
            for name in ('dm.h', 'hle.h', 'front.h', 'hle_account.c', 'hle_friends.c', 'hle_coop.h', 'tests/t_friends_presence.c'):
                shutil.copyfile(HOST / name, host / name)
            (host / 'game_profile.h').write_text('#pragma once\n')
            (host / 'plat/plat.h').write_text('#pragma once\n#define PLAT_TABLE(name) __attribute__((used, section(#name)))\n')
            binary = host / 'presence'
            build = subprocess.run(['cc', '-D_GNU_SOURCE', '-O1', '-g', '-Wall', '-Werror', '-Wno-unused-function',
                                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-I' + str(host),
                                    str(host / 'tests/t_friends_presence.c'), '-lpthread', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            for configured in (False, True):
                env = dict(os.environ)
                # LSan cannot inspect threads under some traced test hosts; the
                # address and undefined-behavior checks remain enabled.
                env['ASAN_OPTIONS'] = env.get('ASAN_OPTIONS', '') + ':detect_leaks=0'
                for name in ('DM_USERS', 'DM_USER', 'DM_COOP'): env.pop(name, None)
                if configured:
                    env['DM_USERS'] = '00000000000000010000000000000002:One,00000000000000030000000000000004:Two'
                    env['DM_USER'] = '00000000000000030000000000000004'
                run = subprocess.run([str(binary)], env=env, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertNotIn('runtime error:', run.stderr)
                print(run.stdout.strip())

    def test_pure_sdk_presence_operations_are_not_cut(self):
        source = (HOST / 'hle_friends.c').read_text()
        for method in ('14SetDescriptionEPKc', '28DeclareOpenOnlinePlaySessionEv', '29DeclareCloseOnlinePlaySessionEv', '5ClearEv', '11SetAppValueEPKcS3_'):
            self.assertNotIn('"_ZN2nn7friends12UserPresence' + method + '"', source)


if __name__ == '__main__':
    unittest.main()
