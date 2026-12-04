// Binary launch-data ABI, including truncation and single consumption.
#define _GNU_SOURCE
#include "../program_launch.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    struct dm_launch_state state; uint8_t buffer[8]; size_t n = 99;
    assert(dm_launch_init(&state, NULL, NULL) && state.previous == -1);
    assert(!dm_launch_pop(&state, &n, buffer, sizeof buffer) && n == 0);
    assert(dm_launch_init(&state, "2f0066ff", "0") && state.previous == 0);
    assert(dm_launch_pop(&state, &n, buffer, sizeof buffer) && n == 4);
    assert(!memcmp(buffer, "/\0f\xff", 4));
    assert(!dm_launch_pop(&state, &n, buffer, sizeof buffer) && n == 0);
    assert(dm_launch_init(&state, "2f0066ff", "0"));
    assert(dm_launch_pop(&state, &n, buffer, 2) && n == 2 && buffer[0] == '/' && !buffer[1]);
    assert(!dm_launch_pop(&state, &n, buffer, 8));
    assert(dm_launch_init(&state, "ab", "garbage") && state.previous == -1);
    assert(!dm_launch_pop(&state, &n, NULL, 1)); // invalid output does not consume
    assert(dm_launch_pop(&state, &n, buffer, 1) && n == 1 && buffer[0] == 0xab);
    assert(!dm_launch_init(&state, "a", "0"));
    assert(!dm_launch_init(&state, "gg", "0"));
    char max[2 * DM_LAUNCH_MAX + 2]; memset(max, 'f', sizeof max); max[sizeof max-1] = 0;
    assert(!dm_launch_init(&state, max, "0"));
    max[2 * DM_LAUNCH_MAX] = 0;
    assert(dm_launch_init(&state, max, "0") && state.size == DM_LAUNCH_MAX);
    puts("Program launch ABI passed");
    return 0;
}
