// PEANUTS(upstream-candidate): binary launch parameters for a fresh program process.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#define DM_LAUNCH_MAX 0x1000u
struct dm_launch_state { uint8_t bytes[DM_LAUNCH_MAX]; size_t size; int previous, popped; };
static int dm_launch_hex_digit(unsigned char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}
static int dm_launch_init(struct dm_launch_state *s, const char *hex, const char *previous) {
    memset(s, 0, sizeof *s); s->previous = -1;
    if (previous && !strcmp(previous, "0")) s->previous = 0;
    if (!hex || !*hex) return 1;
    size_t n = strnlen(hex, 2 * DM_LAUNCH_MAX + 1);
    if ((n & 1) || n > 2 * DM_LAUNCH_MAX) return 0;
    for (size_t i = 0; i < n / 2; i++) {
        int a = dm_launch_hex_digit((unsigned char)hex[2*i]), b = dm_launch_hex_digit((unsigned char)hex[2*i+1]);
        if (a < 0 || b < 0) { memset(s->bytes, 0, sizeof s->bytes); return 0; }
        s->bytes[i] = (uint8_t)((a << 4) | b);
    }
    s->size = n / 2; return 1;
}
static unsigned dm_launch_pop(struct dm_launch_state *s, size_t *out, void *buf, size_t capacity) {
    if (out) *out = 0;
    if (s->popped || !s->size) return 0;
    if (!buf && capacity) return 0;
    size_t n = s->size < capacity ? s->size : capacity;
    if (n) memcpy(buf, s->bytes, n);
    if (out) *out = n;
    s->popped = 1;
    return 1;
}
