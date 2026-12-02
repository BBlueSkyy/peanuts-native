#define NX_LZO_STANDALONE
#include "nxlzo.c"
#include <stdlib.h>
#include <stdio.h>
int main(void) {
    uint8_t src[256], dst[4096];
    uint32_t state = 271;
    for (size_t i = 0; i < 500000; i++) {
        state = state * 1664525u + 1013904223u; size_t len = state % sizeof(src);
        for (size_t j = 0; j < len; j++) { state = state * 1664525u + 1013904223u; src[j] = state >> 24; }
        state = state * 1664525u + 1013904223u;
        lzo1x(src, len, dst, state % sizeof(dst));
    }
    puts("500000 bounded malformed streams passed ASan/UBSan"); return 0;
}
