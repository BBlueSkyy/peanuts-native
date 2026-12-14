"""BioShock 1.0.2 reviewed dynamic-resolution row and Android 30/60 choices."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
from test_android_frame_rate_games import JAVA, STUB, table

TITLE = '0100AD10102B2000'
BUILD = 'd89ffaa2062e373d914d04bb73ca6c6f'


class BioShockFPS(unittest.TestCase):
    def test_memory_row(self):
        p = ROOT / 'dm/games' / TITLE / 'game.tsv'
        rows = [l.split('\t') for l in p.read_text().splitlines() if l.startswith('fpslocker\t')]
        self.assertEqual(rows, [['fpslocker', BUILD, 'target_f32', '0x29b4ba0/0x0', '1', '0']])
        spec = ','.join(rows[0][1:])
        c = r'''
#include <assert.h>
#include "fpslocker_rows.h"
static uint64_t base=0x100000000, ptr=0x200000000;
static float target=30;
static unsigned writes;
static int read_mem(uint64_t a,void *v,size_t n){
    if(a==base+0x29b4ba0 && n==8){memcpy(v,&ptr,8);return 1;}
    if(a==ptr && ptr && n==4){memcpy(v,&target,4);return 1;}
    return 0;
}
static void write_mem(uint64_t a,uint32_t v){
    assert(a==ptr && ptr);memcpy(&target,&v,4);writes++;
}
int main(int argc,char **argv){
    assert(argc==3);
    struct fpw_rows r;
    assert(fpw_parse(argv[1],argv[2],&r)==1);
    assert(fpw_apply_context_storage(&r,base,0,60,0,0,read_mem,write_mem,NULL,NULL)==1);
    assert(target==60 && writes==1);
    assert(fpw_apply_context_storage(&r,base,0,30,0,0,read_mem,write_mem,NULL,NULL)==1);
    assert(target==30 && writes==2);
    ptr=0;
    assert(fpw_apply_context_storage(&r,base,0,60,0,0,read_mem,write_mem,NULL,NULL)==0);
    assert(writes==2);
    assert(fpw_parse(argv[1],"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",&r)==0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src, exe = Path(td)/'test.c', Path(td)/'test'
            src.write_text(c)
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-I',str(ROOT/'dm/host'),str(src),'-lm','-o',str(exe)],check=True)
            subprocess.run([str(exe),spec,BUILD],check=True)

    def test_launcher(self):
        source = '''package dev.nxnative.android;
import java.nio.file.*;
import java.util.*;
public class BioShockCaps {
    public static void main(String[] args) throws Exception {
        Profile p=Profile.parse(Files.readString(Path.of(args[0]))).get(0);
        if(p.fpsLimit!=30 || !FrameRateCaps.limited(p) || p.usesFpsModeTarget()) throw new AssertionError();
        if(!Arrays.equals(FrameRateCaps.paceOffered(p,60),new int[]{-2,0,30})) throw new AssertionError();
        if(!p.fpsRestart(30,-2) || p.fpsRestart(30,0)) throw new AssertionError();
    }
}
'''
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            (td/'BuildConfig.java').write_text(STUB)
            (td/'BioShockCaps.java').write_text(source)
            (td/'table.tsv').write_text(table([TITLE]))
            subprocess.run(['javac','-encoding','UTF-8','-d',str(td),str(JAVA/'Profile.java'),str(JAVA/'FrameRateCaps.java'),str(td/'BuildConfig.java'),str(td/'BioShockCaps.java')],check=True)
            subprocess.run(['java','-cp',str(td),'dev.nxnative.android.BioShockCaps',str(td/'table.tsv')],check=True)


if __name__ == '__main__':
    unittest.main()
