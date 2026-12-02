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
// Match the Android shared arena used by upstream's hook process views.
static int memory_shared_fd = -1;
static void *memory_shared_base;
static size_t memory_shared_size;
void *plat_mem_reserve_shared(size_t n) {
    int fd = memfd_create("memory-test", MFD_CLOEXEC);
    if (fd < 0) return NULL;
    if (ftruncate(fd, n)) { close(fd); return NULL; }
    void *p = mmap(NULL, n, PROT_NONE, MAP_SHARED, fd, 0);
    if (p == MAP_FAILED) { close(fd); return NULL; }
    memory_shared_fd = fd; memory_shared_base = p; memory_shared_size = n;
    return p;
}
int plat_mem_alias_at(void *at, void *addr, size_t n) {
    uintptr_t a = (uintptr_t)addr, b = (uintptr_t)memory_shared_base;
    if (!at || memory_shared_fd < 0 || a < b || a - b > memory_shared_size || n > memory_shared_size - (a - b)) return -1;
    return mmap(at, n, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, memory_shared_fd, a - b) == at ? 0 : -1;
}
void plat_icache_invalidate(void *p, size_t n) { __builtin___clear_cache(p, (char *)p + n); }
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
