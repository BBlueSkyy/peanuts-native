"""The production video metadata accessor preserves original SDK calls and results."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'dm/host/hle_movie.c'


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class FormatTrace(unittest.TestCase):
    def test_sdk_forwarding_scope_failures_and_budget(self):
        source = SOURCE.read_text()
        trace = source[source.index('// Output-format query trace:'):source.index('// End output-format query trace.')]
        code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
static int enabled, calls, resolutions, logs, success;
static char last[512];
static int md_trace_all(void) { return enabled; }
static void log_line(const char *fmt, ...) __attribute__((format(printf,1,2)));
static void log_line(const char *fmt, ...) { va_list ap; va_start(ap,fmt); vsnprintf(last,sizeof last,fmt,ap); va_end(ap); logs++; }
#define LOG log_line
#define HLE_FORCE(symbol, note, ret, name, ...) ret name(__VA_ARGS__)
static int sdk_find(const void *md, const char *key, int *out) {
    assert(md && key); calls++;
    if (success && out) *out=1920;
    return success;
}
static void *msym(const char *name) {
    assert(!strcmp(name,"_ZNK5movie9MediaData9FindInt32EPKcPi")); resolutions++; return (void *)sdk_find;
}
''' + trace + r'''
int main(int argc, char **argv) {
    (void)argc; (void)argv;
    int format=0, other=0, value=17;
    md_trace_output_format(&format); assert(!logs); // off: do not register
    success=1;
    assert(h_movie_FindInt32(&format,"width",&value)==1 && value==1920);
    assert(calls==1 && resolutions==1 && !logs);
    enabled=1;
    assert(h_movie_FindInt32(&format,"width",&value)==1 && !logs); // object was never marked while tracing
    md_trace_output_format(&format); assert(logs==1);
    md_trace_output_format(&format); assert(logs==1); // repeated format does not reset the query budget
    assert(h_movie_FindInt32(&other,"unrelated",&value)==1 && logs==1);
    assert(h_movie_FindInt32(&format,"width",&value)==1 && value==1920 && logs==2);
    assert(strstr(last,"key width: result 1 value 1920"));
    success=0; value=0x12345678;
    assert(h_movie_FindInt32(&format,"frame-rate",&value)==0 && value==0x12345678 && logs==3);
    assert(strstr(last,"key frame-rate: result 0 value 0"));
    assert(h_movie_FindInt32(&format,"missing",NULL)==0 && logs==4); // no invalid output read
    success=1;
    for(int i=0;i<1000;i++) assert(h_movie_FindInt32(&format,"width",&value)==1);
    assert(logs==130 && strstr(last,"query limit reached")); // mark + 128 queries + limit notice
    enabled=0; int old=logs;
    assert(h_movie_FindInt32(&format,"width",&value)==1 && logs==old);
    assert(calls==1007 && resolutions==1);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'trace.c'
            path.write_text(code)
            exe = path.with_suffix('')
            run = subprocess.run(['cc', '-std=gnu11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                                  str(path), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0:halt_on_error=1', 'UBSAN_OPTIONS': 'halt_on_error=1'})
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_video_only_registration_and_no_extra_sdk_queries(self):
        source = SOURCE.read_text()
        body = source[source.index('static void md_format('):source.index('HLE_FORCE("_ZN5movie7Decoder15GetOutputFormat')]
        self.assertLess(body.index('if (MD_AUDIO(d))'), body.index('md_trace_output_format(md);'))
        trace = source[source.index('// Output-format query trace:'):source.index('// End output-format query trace.')]
        self.assertEqual(trace.count('original(md, key, value)'), 1)
        self.assertNotIn('G.set_', trace)
        self.assertNotIn('G.find_', trace)


if __name__ == '__main__':
    unittest.main()
