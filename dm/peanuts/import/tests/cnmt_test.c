// Synthetic multiprogram CNMT: index one is deliberately listed first.
#include "../nx_internal.h"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
static void row(uint8_t *r, int type, int index, uint8_t id) {
    memset(r, 0, 0x38); memset(r, id, 32); memset(r + 0x20, id, 16);
    r[0x30] = id; r[0x36] = (uint8_t)type; r[0x37] = (uint8_t)index;
}
int main(void) {
    uint8_t rows[6 * 0x38];
    for (int k = 0; k < 6; k++) row(rows + k*0x38, 1 + k/2, k%2 == 0, (uint8_t)(k+1));
    NxTitle title = {0};
    assert(nx_cnmt_contents(&title, rows, sizeof rows, 6) == 0);
    assert(!strcmp(title.program, "02020202020202020202020202020202"));
    assert(!strcmp(title.data, "04040404040404040404040404040404"));
    assert(!strcmp(title.control, "06060606060606060606060606060606"));
    assert(title.program_size == 2 && title.data_size == 4 && title.control_size == 6);
    assert(title.program_sha[31] == 2 && title.control_sha[0] == 6);
    memset(&title, 0, sizeof title);
    assert(nx_cnmt_contents(&title, rows, sizeof rows - 1, 6) == -1);
    row(rows + 0x38, 1, 1, 2); memset(&title, 0, sizeof title);
    assert(nx_cnmt_contents(&title, rows, sizeof rows, 6) == 0 && !title.program[0]);
    row(rows, 1, 0, 1); row(rows + 0x38, 1, 0, 2); memset(&title, 0, sizeof title);
    assert(nx_cnmt_contents(&title, rows, sizeof rows, 6) == -1);
    puts("CNMT primary-program selection passed");
    return 0;
}
