"""Bulletstorm's checked interval plan and the launcher's existing 30/60 policy.

Set BULLETSTORM_EXEFS to a private ExeFS directory to check the same transaction
against the original NSO. No game bytes are stored in the repository.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
from test_android_frame_rate_games import JAVA, STUB, table  # noqa: E402

TITLE = '01003DD00D658000'
BUILD = '32fc35df1c50e1f139b180e1c938db97'
PROFILE = ROOT / 'dm/games' / TITLE / 'game.tsv'


class BulletstormFPS(unittest.TestCase):
    def test_transaction(self):
        rows = [line.split('\t') for line in PROFILE.read_text().splitlines()
                if line.startswith('fps_plan\t')]
        self.assertEqual(rows, [['fps_plan', BUILD, 'm0x10264cc', 'e8031f32', 'e8030032']])
        spec = ','.join(rows[0][1:])
        source = r'''
#include <assert.h>
#include <stdio.h>
#include "fpslocker_plan.h"
#define AT 0x10264cc
static unsigned char image[AT + 64], before[sizeof image];
static void seed(void) {
    memset(image, 0xa5, sizeof image);
    uint32_t word = 0x321f03e8; memcpy(image + AT, &word, 4);
    memcpy(before, image, sizeof image);
}
int main(int argc, char **argv) {
    assert(argc == 3 || argc == 4);
    struct fpw_plan p = {0};
    assert(fpw_plan_parse(argv[1], argv[2], &p) == 1);
    assert(!p.aux && !p.clock); // no auxiliary clock, code cave or data page
    seed();
    assert(fpw_plan_apply(&p, image, sizeof image, 0, 0, 1) == 0);
    assert(!memcmp(before, image, sizeof image)); // Game owned does nothing
    assert(fpw_plan_apply(&p, image, AT + 3, 0, 0, 0) == -1);
    assert(!memcmp(before, image, sizeof image)); // truncated image, no writes
    image[AT] ^= 1; memcpy(before, image, sizeof image);
    assert(fpw_plan_apply(&p, image, sizeof image, 0, 0, 0) == -2);
    assert(!memcmp(before, image, sizeof image)); // changed word, no writes
    seed();
    if (argc == 4) { // private original image, never checked into the repo
        FILE *f = fopen(argv[3], "rb"); assert(f);
        assert(fread(image, 1, sizeof image, f) == sizeof image); fclose(f);
        memcpy(before, image, sizeof image);
    }
    assert(fpw_plan_apply(&p, image, sizeof image, 0, 0, 0) == 1);
    unsigned changed = 0;
    for (size_t i = 0; i < sizeof image; i++) if (image[i] != before[i]) {
        assert(i == AT + 2 && before[i] == 0x1f && image[i] == 0); changed++;
    }
    assert(changed == 1); // exactly MOV W8, #2 -> MOV W8, #1
    assert(fpw_plan_parse(argv[1], "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", &p) == 0);
    memcpy(before, image, sizeof image);
    assert(fpw_plan_apply(&p, image, sizeof image, 0, 0, 0) == 0);
    assert(!memcmp(before, image, sizeof image)); // another build is untouched
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            src, exe = td / 'plan.c', td / 'plan'
            src.write_text(source)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-I', str(ROOT / 'dm/host'),
                            str(src), '-o', str(exe)], check=True)
            args = [str(exe), spec, BUILD]
            subprocess.run(args, check=True)
            if os.environ.get('BULLETSTORM_EXEFS'):
                sys.path.insert(0, str(ROOT / 'dm/tools'))
                import nso
                module = nso.read(Path(os.environ['BULLETSTORM_EXEFS']) / 'main')
                self.assertEqual(module.build_id[:16].hex(), BUILD)
                image = td / 'original.bin'
                image.write_bytes(module.image)
                subprocess.run(args + [str(image)], check=True)

    def test_launcher_modes_and_build_gate(self):
        source = '''package dev.nxnative.android;
import java.nio.file.*;
import java.util.*;
public class BulletstormCaps {
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        Profile p = Profile.parse(Files.readString(Path.of(args[0]))).get(0);
        check(p.fpsLimit == 30 && p.fpsLimitMin == 30);
        check(FrameRateCaps.limited(p) && !FrameRateCaps.ownedBefore(p));
        check(!p.usesFpsModeTarget()); // leave UE3's clock alone
        for (int hz : new int[] {60, 90, 120})
            check(Arrays.equals(FrameRateCaps.paceOffered(p, hz), new int[] {-2, 0, 30}));
        check(p.fpsMode(30) == 30 && p.fpsMode(60) == 0);
        check(FrameRateCaps.limitRate(0, 60) == 60);
        check(FrameRateCaps.limitRate(30, 60) == 30);
        check(!p.fpsRestart(30, 0) && !p.fpsRestart(0, 30));
        check(p.fpsRestart(30, -2) && p.fpsRestart(-2, 0));
        check(p.fpsLockerPlanMatches("32fc35df1c50e1f139b180e1c938db97"));
        check(!p.fpsLockerPlanMatches("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));
    }
}
'''
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / 'BuildConfig.java').write_text(STUB)
            (td / 'BulletstormCaps.java').write_text(source)
            (td / 'table.tsv').write_text(table([TITLE]))
            subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(td),
                            str(JAVA / 'Profile.java'), str(JAVA / 'FrameRateCaps.java'),
                            str(td / 'BuildConfig.java'), str(td / 'BulletstormCaps.java')], check=True)
            subprocess.run(['java', '-cp', str(td), 'dev.nxnative.android.BulletstormCaps',
                            str(td / 'table.tsv')], check=True)


if __name__ == '__main__':
    unittest.main()
