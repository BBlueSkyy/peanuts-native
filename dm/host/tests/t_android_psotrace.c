// Bounded diagnostic provenance, not a rendering policy or a shader inventory.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_psotrace.h"

int main(void) {
    static vkpt_state s;
    vkpt_ref a = {11, 0x1000, 256}, same = {11, 0x9000, 64}, alias = {22, 0x10ff, 256}, edge = {22, 0x1100, 64};
    assert(vkpt_match(a, same) == 1);
    assert(vkpt_match(a, alias) == 2);
    assert(!vkpt_match(a, edge));
    assert(!vkpt_match(a, (vkpt_ref){0, 0, 256}));
    assert(!vkpt_match((vkpt_ref){0, UINT64_MAX - 8, 8}, (vkpt_ref){0, 1, 8}));
    assert(vkpt_match((vkpt_ref){0, UINT64_MAX - 8, 16}, (vkpt_ref){0, UINT64_MAX - 1, 1}) == 2);
    int fresh, i = vkpt_mark(&s, a, 0xabc, 8, 10, 55, &fresh);
    assert(i == 0 && fresh && s.used == 1 && s.r[i].skips == 1 && s.r[i].pass == 55);
    assert(vkpt_mark(&s, a, 0xabc, 8, 11, 56, &fresh) == i && !fresh && s.r[i].skips == 2);
    assert(!vkpt_use(&s.r[i], same, 9));
    assert(vkpt_use(&s.r[i], same, 11) == 1);
    assert(!vkpt_use(&s.r[i], same, 11));
    assert(vkpt_use(&s.r[i], alias, 12) == 2);
    assert(!vkpt_use(&s.r[i], same, 13));
    assert(!vkpt_clear(&s, 11, 0)); // partial clears cannot repair a skipped draw
    assert(!vkpt_clear(&s, 22, 1)); // a storage overlap is not an image-generation match
    int j = vkpt_mark(&s, a, 0xdef, 8, 12, 57, &fresh);
    assert(j != i && fresh); // two producers of the same image remain distinct
    assert(vkpt_clear(&s, 11, 1) == 2);
    assert(!vkpt_use(&s.r[i], same, 14));
    assert(vkpt_mark(&s, alias, 0xabc, 5, 15, 58, &fresh) == i && fresh); // bounded slot reused
    assert(s.r[i].first == 15 && !s.r[i].seen && s.r[i].stage == 5);
    j = vkpt_copy_mark(&s, edge, 0xabc, 5, 16, 59, &fresh);
    assert(fresh && s.r[j].skips == 0 && s.r[j].copies == 1);
    assert(vkpt_copy_mark(&s, edge, 0xabc, 5, 17, 60, &fresh) == j && !fresh);
    assert(s.r[j].skips == 0 && s.r[j].copies == 2);
    vkpt_mark(&s, edge, 0xabc, 5, 18, 61, &fresh);
    assert(s.r[j].skips == 1 && s.r[j].copies == 2);
    memset(&s, 0, sizeof s);
    for (unsigned n = 0; n < VKPT_CAP; n++) assert(vkpt_mark(&s, (vkpt_ref){n + 1, 0, 0}, n + 1, 8, 1, 1, &fresh) == (int)n);
    assert(vkpt_mark(&s, a, UINT64_MAX, 8, 2, 2, &fresh) == -1 && s.lost == 1 && s.used == VKPT_CAP);
    assert(vkpt_clear(&s, 1, 1) == 1);
    assert(vkpt_mark(&s, a, UINT64_MAX, 8, 2, 2, &fresh) == 0 && fresh);
    assert(!vkpt_key_selected(NULL, 1) && !vkpt_key_selected("", 1));
    assert(vkpt_key_selected("0xabc, FFFFFFFFFFFFFFFF, 2\t", UINT64_MAX));
    assert(vkpt_key_selected(" 0000000000000abc ", 0xabc));
    assert(!vkpt_key_selected("abc,def", 0xab));
    const char *bad[] = {"abc,", "abc, ", "abc,,def", "abc,xyz", "0x", "abc def", "abc;def", "abc,0", "10000000000000000", "-abc", ",abc"};
    for (unsigned n = 0; n < sizeof bad / sizeof *bad; n++) assert(!vkpt_key_selected(bad[n], 0xabc));
    puts("t_android_psotrace: ok");
    return 0;
}
