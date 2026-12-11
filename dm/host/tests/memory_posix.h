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
#include <errno.h>
int dm_program_return(int index) { (void)index; return 0; }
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
// Match the Android memfd boundary so upstream hook/view regressions remain runnable.
static int g_shared_fd = -1; static uint8_t *g_shared; static size_t g_shared_len;
void *plat_mem_reserve_shared(size_t size) {
    int fd = memfd_create("nxnative modules", MFD_CLOEXEC);
    if (fd < 0) { LOG("[RED] memfd_create errno %d: the modules have no writable view", errno); return NULL; }
    void *p = ftruncate(fd, (off_t)size) ? MAP_FAILED : mmap(NULL, size, PROT_NONE, MAP_SHARED, fd, 0);
    if (p == MAP_FAILED) { LOG("[RED] memfd of %#zx bytes not mapped (errno %d): the modules have no writable view", size, errno); close(fd); return NULL; }
    // the modules run from this memory: an executable mapping of a memfd that the device's policy refuses is found here, before any module is placed, and the run falls back to private memory
    if (mprotect(p, getpagesize(), PROT_READ | PROT_EXEC) || mprotect(p, getpagesize(), PROT_NONE)) { LOG("[RED] an executable mapping of a memfd is refused (errno %d): the modules have no writable view", errno); munmap(p, size); close(fd); return NULL; }
    g_shared_fd = fd; g_shared = p; g_shared_len = size;
    return p;
}
static void *shared_view(void *at, void *addr, size_t len) {
    uint64_t a = (uintptr_t)addr, b = (uintptr_t)g_shared, pg = (size_t)getpagesize();
    if (g_shared_fd < 0 || !len || a < b || len > g_shared_len || a - b > g_shared_len - len || ((a | len | (uintptr_t)at) & (pg - 1))) return MAP_FAILED;
    return mmap(at, len, PROT_READ | PROT_WRITE, MAP_SHARED | (at ? MAP_FIXED : 0), g_shared_fd, (off_t)(a - b));
}
int plat_mem_alias_at(void *at, void *addr, size_t len) { return at && shared_view(at, addr, len) == at ? 0 : -1; }
void plat_icache_invalidate(void *p, size_t len) { __builtin___clear_cache((char *)p, (char *)p + len); }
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
