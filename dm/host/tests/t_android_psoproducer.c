#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../../gfx/vk_android/vka_psoproducer.h"

int main(void) {
    static vkpg_state s;
    // Looking up/compiling a pipeline, then culling or refusing its draw, must
    // not consume initialization, even when the next attempt is a later frame.
    assert(vkpg_first(&s, 1, 0, 0, 1, 5, 0));
    assert(vkpg_first(&s, 1, 0, 0, 1, 6, 0));
    assert(vkpg_first(&s, 1, 0, 0, 1, 6, 1));
    assert(vkpg_first(&s, 1, 0, 0, 1, 6, 0)); // every draw of the first frame
    assert(!vkpg_first(&s, 1, 0, 0, 1, 7, 0));
    assert(vkpg_first(&s, 1, 1, 0, 1, 7, 0)); // a new mip
    assert(vkpg_first(&s, 1, 0, 1, 1, 7, 0)); // a new layer range
    assert(vkpg_first(&s, 1, 0, 0, 2, 7, 0));
    assert(vkpg_first(&s, 2, 0, 0, 1, 7, 0)); // a new generation
    assert(vkpg_first(&s, 1, 0, 0, 1, 0, 0)); // frame counter rewind is conservative
    assert(vkpg_first(NULL, 1, 0, 0, 1, 7, 0));
    assert(vkpg_first(&s, 0, 0, 0, 1, 7, 0));
    assert(vkpg_first(&s, 1, 0, 0, 0, 7, 0));
    assert(vkpg_why(3, 1, 1) == VKPS_MRT);
    assert(vkpg_why(2, 0, 0) == VKPS_MRT); // persistent MRT stays protected after its first frame
    assert(vkpg_why(1, 1, 0) == VKPS_DEPTH);
    assert(vkpg_why(0, 1, 0) == VKPS_DEPTH);
    assert(vkpg_why(1, 0, 1) == VKPS_FRESH);
    assert(!vkpg_why(1, 0, 0)); // ordinary initialized single-color work stays asynchronous
    memset(&s, 0, sizeof s);
    for (unsigned n = 0; n < VKPG_CAP; n++) assert(vkpg_first(&s, n + 1, 0, 0, 1, 10, 1));
    assert(!vkpg_first(&s, 1, 0, 0, 1, 11, 0));
    assert(vkpg_first(&s, VKPG_CAP + 1, 0, 0, 1, 11, 0) && !s.overflow);
    assert(vkpg_first(&s, VKPG_CAP + 1, 0, 0, 1, 11, 1) && s.overflow == 1);
    assert(vkpg_first(&s, 1, 0, 0, 1, 11, 0)); // saturated history conservatively protects all writes
    puts("t_android_psoproducer: ok");
    return 0;
}
