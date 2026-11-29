// Only the memory dispatcher fixtures may use the native Linux POSIX services.
// The production dispatcher, mappings, protection and copying remain real.
#pragma once
#if defined(__linux__) && !defined(__ANDROID__)
#define DM_TEST_MEMORY_POSIX 1
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#endif
#include "../dm.h"
#ifdef DM_TEST_MEMORY_POSIX
#include <sys/mman.h>
#include <sys/uio.h>
#include <unistd.h>
#define MINCORE_INCORE 1
uint64_t plat_abs_time(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * UINT64_C(1000000000) + (uint64_t)ts.tv_nsec;
}
void plat_timebase(plat_timebase_t *tb) { tb->numer = tb->denom = 1; }
void *plat_mem_reserve(size_t n) {
    void *p = mmap(NULL, n, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    return p == MAP_FAILED ? NULL : p;
}
void plat_mem_name_guest(void *p, size_t n) { (void)p; (void)n; }
int plat_maps_count(int *maximum) {
    FILE *f = fopen("/proc/sys/vm/max_map_count", "r");
    *maximum = 0;
    if (f) { (void)fscanf(f, "%d", maximum); fclose(f); }
    f = fopen("/proc/self/maps", "r");
    if (!f) return -1;
    int count = 0, c;
    while ((c = fgetc(f)) != EOF) count += c == '\n';
    fclose(f); return count;
}
int plat_mem_read(uint64_t addr, void *out, size_t n) {
    struct iovec local = {out, n}, remote = {(void *)(uintptr_t)addr, n};
    return process_vm_readv(getpid(), &local, 1, &remote, 1, 0) != (ssize_t)n;
}
void plat_thread_stack(uint64_t *top, uint64_t *n) {
    pthread_attr_t attr; void *base; size_t size;
    if (pthread_getattr_np(pthread_self(), &attr)) abort();
    if (pthread_attr_getstack(&attr, &base, &size)) abort();
    pthread_attr_destroy(&attr); *top = (uintptr_t)base + size; *n = size;
}
#endif
