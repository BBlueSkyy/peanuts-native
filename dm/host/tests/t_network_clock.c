// Cached network-clock reads remain available offline, independently of the user clock and fresh network calibration.
// Real hle_time.c with controllable host clocks; no game code or network access. Each case starts with fresh per-process anchors.
#include "../hle.h"
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG HLE_FORCE
#include "../hle_time.c"
#include <sys/wait.h>
#include <unistd.h>

static int64_t rt = 1796486400, boot = 100, mono = 100;
uint64_t plat_clock_ns(clockid_t c) { return (uint64_t)(c == CLOCK_REALTIME ? rt : c == HOST_SLEEP_CLOCK ? boot : mono) * 1000000000ull; }
uint64_t guest_ns(void) { return (uint64_t)mono * 1000000000ull; }
static int64_t read_clock(void) { int64_t v = -1; return h_time_NetNow(&v) == RES_OK ? v : -1; }
static void *first_read(void *p) { *(int64_t *)p = read_clock(); return NULL; }

static int test(int mode) {
    const int64_t epoch = 1796486400;
    unsetenv("DM_TIME"); unsetenv("DM_TIME_OFFSET"); unsetenv("DM_FIXED_TIME");
    if (mode == 0) {
        int64_t guarded[] = {0x12345678, -1, 0x76543210};
        if (h_time_NetNow(&guarded[1]) != RES_OK || guarded[1] != epoch || guarded[0] != 0x12345678 || guarded[2] != 0x76543210) return 1;
        CalendarTime ct; CalendarAdditionalInfo ai;
        if (h_time_ToCalendarTime(&ct, &ai, &guarded[1]) != RES_OK) return 1;
        return ct.year != 2026 || ct.month != 12 || ct.day != 5 || ct.hour != 16 || ct.minute || ct.second;
    }
    if (mode == 1) {
        int64_t start = read_clock();
        for (int i = 0; i <= 480; i++) {
            boot = mono = 100 + i;
            if (read_clock() != start + i || (read_clock() - start > 5) != (i > 5)) return 1;
        }
        return 0;
    }
    if (mode == 2) {
        int64_t a = read_clock(); rt -= 600; boot += 5; mono += 5;
        int64_t b = read_clock(); rt += 1200; boot += 5; mono += 5;
        return b - a != 5 || read_clock() - b != 5;
    }
    if (mode == 3) {
        int64_t a = read_clock(); boot += 3 * 3600;   // deep sleep: the guest's monotonic clock stops
        return read_clock() - a != 3 * 3600;
    }
    if (mode == 4 || mode == 5 || mode == 6) {
        if (mode == 4) setenv("DM_TIME_OFFSET", "7200", 1);
        if (mode == 5) setenv("DM_TIME", "2020-01-01T00:00", 1);
        if (mode == 6) setenv("DM_FIXED_TIME", "1700000000", 1);
        int64_t expected = mode == 4 ? epoch + 7200 : mode == 5 ? 1577836800 : 1700000000;
        if (user_now() != expected || read_clock() != epoch) return 1;
        boot += 6; mono += 6;
        return read_clock() != epoch + 6 || user_now() != expected + (mode == 6 ? 0 : 6);
    }
    if (mode == 7) {
        pthread_t th[8]; int64_t v[8] = {0};
        for (int i = 0; i < 8; i++) if (pthread_create(&th[i], NULL, first_read, &v[i])) return 1;
        for (int i = 0; i < 8; i++) { pthread_join(th[i], NULL); if (v[i] != epoch) return 1; }
        return 0;
    }
    if (mode == 8) {
        int64_t a = read_clock();
        return a != epoch || h_time_NetAccurate() != 0 || read_clock() != epoch;
    }
    return 1;
}

int main(void) {
    setenv("TZ", "UTC", 1); tzset();
    const char *cases[] = {"offline output, guards and calendar", "advancing deadline over 480 seconds", "host clock corrections", "deep sleep",
                          "custom user offset", "custom user date", "fixed user clock", "concurrent first reads", "availability versus accuracy"};
    int bad = 0;
    for (int i = 0; i < (int)(sizeof cases / sizeof *cases); i++) {
        pid_t p = fork(); if (p < 0) return 1;
        if (!p) _exit(test(i));
        int st = 0; if (waitpid(p, &st, 0) != p || !WIFEXITED(st) || WEXITSTATUS(st)) { bad++; printf("FAIL %s\n", cases[i]); }
        else printf("ok %s\n", cases[i]);
    }
    return bad != 0;
}
