"""Exercise the offline applet's C ABI and extraction path guards without game files."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]


def function(text, name):
    start = text.index("static int " + name + "(")
    pos = text.index("{", start)
    depth = 1
    end = pos + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


class OfflineWebAbi(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "C compiler unavailable")
    def test_tlv_return_and_paths(self):
        host = (ROOT / "dm/host/hle_offline.c").read_text()
        imp = (ROOT / "dm/peanuts/import/nx_direct.c").read_text()
        src = "#define _POSIX_C_SOURCE 200809L\n#include <assert.h>\n#include <stdint.h>\n#include <string.h>\n"
        src += "\n".join(function(host, n) for n in ("web_document_path", "web_write_result"))
        src += "\n" + "\n".join(function(imp, n) for n in ("html_safe_name", "html_safe_page"))
        src += r'''
int main(void) {
    uint8_t arg[0x2000] = {0}, rv[0x1012];
    char path[256];
    const char *page = "legalterms.htdocs/termsofservice.html";
    uint16_t count=2, type=3, size=3;
    memcpy(arg,&count,2); memcpy(arg+8,&type,2); memcpy(arg+10,&size,2);
    type=6; size=(uint16_t)(strlen(page)+1);
    memcpy(arg+19,&type,2); memcpy(arg+21,&size,2); memcpy(arg+27,page,size);
    assert(web_document_path(arg,path,sizeof path) && !strcmp(page,path));
    assert(!web_document_path(arg,path,4));
    size=0xffff; memcpy(arg+21,&size,2);
    assert(!web_document_path(arg,path,sizeof path));
    assert(!web_document_path(NULL,path,sizeof path));
    memset(rv,0xa5,sizeof rv);
    assert(!web_write_result(rv+1,-1) && rv[1]==0xa5);
    assert(!web_write_result(rv+1,3) && rv[1]==0xa5);
    assert(web_write_result(rv+1,4));
    uint64_t reason; memcpy(&reason,rv+1,8); assert(reason==4);
    assert(rv[0]==0xa5 && rv[0x1011]==0xa5);
    for(unsigned i=9;i<0x1011;i++) assert(rv[i]==0);
    assert(html_safe_page(page));
    assert(!html_safe_page("../secret") && !html_safe_page("/absolute"));
    assert(!html_safe_page("a/../b") && !html_safe_page("a//b") && !html_safe_page("a/"));
    assert(!html_safe_page("a\\b") && !html_safe_page("a?q"));
    assert(html_safe_name("script.js") && !html_safe_name("..") && !html_safe_name("a/b"));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            c = pathlib.Path(tmp) / "web.c"
            exe = pathlib.Path(tmp) / "web"
            c.write_text(src)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
