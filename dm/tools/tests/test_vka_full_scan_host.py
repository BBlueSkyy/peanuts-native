"""PEANUTS: the native host resolves library-only shader keys and binding facts.

The fixture has 33,147 synthetic entries, with no profile shader map or pairs.
It runs the production library reader and descriptor walker, including a cube
binding at 261. No game SPIR-V is required or distributed.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
VK = REPO / 'dm/gfx/vk_android'
PROGRAM = r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_shlib.h"
#include "vka_bind.h"
int main(void) {
 enum { N=33147 };
 size_t eo=128, bo=eo+64*N, mo=bo+24, blob=mo+16, bytes=blob+20;
 uint8_t *data=calloc(1,bytes); assert(data);
 dmsh_vk_header *h=(dmsh_vk_header *)data;
 h->magic=DMSH_VK_LIB_MAGIC;h->version=DMSH_VK_LIB_VERSION;
 memcpy(h->game,"010044700DEB0000",16);memcpy(h->inputs,"7e49a4f07b8a",12);
 h->entry_count=N;h->entry_off=eo;h->bind_count=1;h->bind_off=bo;
 h->mod_count=1;h->mod_off=mo;h->blob_off=blob;h->blob_size=20;
 dmsh_vk_entry *entries=(dmsh_vk_entry *)(data+eo);
 for(unsigned i=0;i<N;i++) entries[i]=(dmsh_vk_entry){.key=i+1,.stage=DMSH_VK_STAGE_FS,.mod_count=1};
 dmsh_vk_entry *last=&entries[N-1];last->bind_count=1;last->fout_mask=3;
 dmsh_vk_bind *b=(dmsh_vk_bind *)(data+bo);
 *b=(dmsh_vk_bind){.kind=DMSH_VK_KIND_TEX,.desc=1,.binding=261,.count=1,.reg=5,
                 .skind=DMSH_VK_KIND_SAMP_TEX,.sreg=5,.dim=3};
 dmsh_vk_module *m=(dmsh_vk_module *)(data+mo);
 *m=(dmsh_vk_module){.size=20,.stored=20,.codec=DMSH_VK_CODEC_RAW};
 uint32_t words[]={0x07230203,0x00010000,0,1,0};memcpy(data+blob,words,sizeof words);
 vka_shlib lib;char why[256];
 assert(vka_shlib_check(&lib,data,bytes,NULL,NULL,"010044700DEB0000",NULL,why,sizeof why));
 // This key is beyond the partial survey count; it remains available with its own facts.
 const dmsh_vk_entry *e=vka_shlib_find(&lib,N);assert(e==last && e->fout_mask==3);
 const dmsh_vk_bind *bindings=vka_shlib_binds(&lib,e);assert(bindings==b);
 uint64_t hash=vka_shlib_entry_hash(&lib,e);assert(hash);
 vka_bstate *state=calloc(1,sizeof *state);assert(state);
 state->tex[1][5]=364u | (7u<<20);vka_res out[2];int pool=0;
 assert(vka_walk(state,1,e,bindings,64,64,NULL,NULL,out,2,&pool,why,sizeof why)==1);
 assert(out[0].what==VKA_R_TEX && out[0].binding==261 && out[0].dim==3 && out[0].tid==364 && out[0].sid==7);
 b->dim=1;assert(vka_shlib_entry_hash(&lib,e)!=hash);b->dim=3;
 // Changing the library's bindings, not a shipped survey, changes descriptor resolution.
 b->reg=b->sreg=6;state->tex[1][6]=912u|(9u<<20);
 assert(vka_walk(state,1,e,bindings,64,64,NULL,NULL,out,2,&pool,why,sizeof why)==1 && out[0].tid==912 && out[0].sid==9);
 assert(vka_shlib_find(&lib,N+1)==NULL);
 free(state);free(data);
 puts("33,147-entry native library: library-only keys, bindings, output facts and content stamps passed");return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class FullScanHost(unittest.TestCase):
    def test_native_reader_and_walker(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'host.c'; c.write_text(PROGRAM); binary = Path(tmp) / 'host'
            build = subprocess.run(['cc', '-O1', '-g', '-fsanitize=undefined', '-Wall', '-Werror', '-Wno-format', '-I' + str(VK), str(c),
                                    str(VK / 'vka_shlib.c'), str(VK / 'vka_bind.c'), '-lzstd', '-o', str(binary)], capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('runtime error:', result.stderr)
            print(result.stdout.strip())

    def test_host_wiring_keeps_profile_pairs_out_of_draw_resolution(self):
        source = (VK / 'vka_shader.c').read_text()
        make = source.split('vka_shader *vka_shader_make(', 1)[1].split('int vka_shader_lib_has(', 1)[0]
        self.assertIn('vka_shlib_find(L, key)', make)
        self.assertIn('s->b = vka_shlib_binds(L, e)', make)
        resolve = source.split('int vka_shaders_by_keys(', 1)[1].split('// PEANUTS end', 1)[0]
        self.assertIn('lib_find(key, &L)', resolve)
        self.assertIn('vka_shlib_find(&g_lib, key)', source[source.index('static const dmsh_vk_entry *lib_find('):source.index('vka_shader *vka_shader_make(')])
        self.assertNotIn('DM_PROFILE_PAIRS', source)
        self.assertIn('pl_slurp(getenv("DM_PROFILE_PAIRS")', (VK / 'vka_pso.c').read_text())


if __name__ == '__main__':
    unittest.main()
