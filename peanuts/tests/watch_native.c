// PEANUTS: reuse only the existing host shims, not its previously run test cases.
#define main pn_existing_suite_not_run
#define process_vm_readv pn_watch_test_readv
#include "../../dm/host/tests/t_peanuts_syncstress.c"
#undef main
#undef process_vm_readv
#include <fcntl.h>

// The traced Linux test environment denies process_vm_readv. Test-only safe
// reads via /proc/self/mem leave the production reader untouched.
ssize_t pn_watch_test_readv(pid_t pid, const struct iovec *local, unsigned long ln, const struct iovec *remote, unsigned long rn, unsigned long flags) {
    if (pid != getpid() || ln != 1 || rn != 1 || flags || local->iov_len != remote->iov_len) { errno = EINVAL; return -1; }
    int fd = open("/proc/self/mem", O_RDONLY | O_CLOEXEC); if (fd < 0) return -1;
    ssize_t n = pread(fd, local->iov_base, local->iov_len, (off_t)remote->iov_base); int saved = errno; close(fd); errno = saved; return n;
}
int main(int argc, char **argv) {
    assert(argc == 2); int enabled = atoi(argv[1]);
    setenv("DM_WATCH_DETAIL", enabled ? "1" : "0", 1);
    svc_thread_main_init();
    thr_t *t = pthread_getspecific(g_keythr); assert(t && t->native_wait == 0);
    int runnable = thr_runnable(t);
    dm_thread_native_wait(1);
    assert(t->native_wait == 1 && !thr_runnable(t));
    unsigned n = t->watch_wait_n; assert(enabled ? n > 0 : n == 0);
    uint64_t bt[16], since = t->gnat_t0; memcpy(bt, t->watch_wait_bt, sizeof bt);
    dm_thread_native_wait(1);
    assert(t->native_wait == 2 && t->watch_wait_n == n && t->gnat_t0 == since && !memcmp(bt, t->watch_wait_bt, sizeof bt));
    dm_thread_native_wait(0); assert(t->native_wait == 1);
    dm_thread_native_wait(0); assert(t->native_wait == 0 && thr_runnable(t) == runnable);
    assert(!t->watch_wait_since && !t->watch_wait_n);
    puts(enabled ? "native wait: enabled capture retained outer frames and unchanged nesting" : "native wait: disabled capture retained unchanged nesting");
    return 0;
}
