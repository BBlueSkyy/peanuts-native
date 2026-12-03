// Exercise the real account implementation without the ARM64 big-stack entry
// trampoline: native calls here already have a full host stack.
#include "../hle.h"
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG(mangled, why, ret, cname, ...) HLE_FORCE(mangled, why, ret, cname, __VA_ARGS__)
#include "../hle_account.c"
#include <assert.h>
#include <unistd.h>

void hle_signal_system_event(void *g) { (void)g; }
void dm_applet_enter(const char *name) { (void)name; }
void dm_applet_leave(void) {}

static void unchanged(const uint8_t *buf, size_t size) {
    for (size_t i = 0; i < size; i++) assert(buf[i] == 0xa5);
}

static void check_failure(const Uid *uid, uint64_t cap) {
    uint8_t buf[sizeof default_user_image + 2];
    memset(buf, 0xa5, sizeof buf);
    uint64_t n = UINT64_MAX;
    assert(h_acc_LoadImage(&n, buf + 1, cap, uid) == RES_FAIL);
    assert(n == 0);
    unchanged(buf, sizeof buf);
}

// JPEG COM segments can pad an otherwise valid synthetic image to the precise
// service size limit without changing its pixels or depending on game data.
static void image_file(const char *path, size_t size) {
    FILE *f = fopen(path, "wb"); assert(f);
    assert(size >= sizeof default_user_image);
    size_t extra = size - sizeof default_user_image;
    assert(fwrite(default_user_image, 1, 20, f) == 20);
    while (extra) {
        size_t seg = extra > 65537 ? 65537 : extra;
        assert(seg >= 4);
        const uint8_t header[] = {0xff, 0xfe, (uint8_t)((seg - 2) >> 8), (uint8_t)(seg - 2)};
        assert(fwrite(header, 1, 4, f) == 4);
        for (size_t i = 4; i < seg; i++) assert(fputc(0, f) != EOF);
        extra -= seg;
    }
    assert(fwrite(default_user_image + 20, 1, sizeof default_user_image - 20, f) == sizeof default_user_image - 20);
    assert(fclose(f) == 0);
}

int main(void) {
    unsetenv("DM_USERS"); unsetenv("DM_USER"); unsetenv("DM_USER_IMAGES");
    Uid unknown = {{0, 1}};
    uint64_t n = UINT64_MAX;
    uint8_t buf[USER_IMAGE_MAX + 2];
    memset(buf, 0xa5, sizeof buf);
    assert(h_acc_LoadImage(NULL, buf, sizeof buf, &k_uid) == RES_FAIL);
    unchanged(buf, sizeof buf);
    assert(h_acc_LoadImage(&n, NULL, sizeof buf, &k_uid) == RES_FAIL && n == 0);
    check_failure(NULL, sizeof default_user_image);
    check_failure(&unknown, sizeof default_user_image);
    check_failure(&k_uid, 0);
    check_failure(&k_uid, sizeof default_user_image - 1);
    assert(h_acc_LoadImage(&n, buf + 1, sizeof default_user_image, &k_uid) == RES_OK);
    assert(n == sizeof default_user_image && !memcmp(buf + 1, default_user_image, n));
    assert(buf[0] == 0xa5 && buf[n + 1] == 0xa5);

    char dir[] = "/tmp/account-image-XXXXXX"; assert(mkdtemp(dir));
    assert(setenv("DM_USER_IMAGES", dir, 1) == 0);
    char hex[33], path[256]; uid_hex(&k_uid, hex);
    int len = snprintf(path, sizeof path, "%s/%s.jpg", dir, hex);
    assert(len > 0 && (size_t)len < sizeof path);
    // Missing selected file -> default, not an account failure.
    assert(h_acc_LoadImage(&n, buf, sizeof buf, &k_uid) == RES_OK && n == sizeof default_user_image);
    image_file(path, sizeof default_user_image + 8);
    memset(buf, 0xa5, sizeof buf);
    n = UINT64_MAX;
    assert(h_acc_LoadImage(&n, buf + 1, sizeof default_user_image, &k_uid) == RES_FAIL && n == 0);
    unchanged(buf, sizeof buf);  // no truncated selected image and no small fallback
    assert(h_acc_LoadImage(&n, buf + 1, sizeof buf - 2, &k_uid) == RES_OK && n == sizeof default_user_image + 8);
    assert(buf[0] == 0xa5 && buf[n + 1] == 0xa5);
    assert(buf[21] == 0xff && buf[22] == 0xfe);  // selected image, not default

    image_file(path, USER_IMAGE_MAX);
    memset(buf, 0xa5, sizeof buf);
    assert(h_acc_LoadImage(&n, buf + 1, USER_IMAGE_MAX, &k_uid) == RES_OK && n == USER_IMAGE_MAX);
    assert(buf[0] == 0xa5 && buf[n + 1] == 0xa5);
    image_file(path, USER_IMAGE_MAX + 1);
    assert(h_acc_LoadImage(&n, buf, sizeof buf, &k_uid) == RES_OK && n == sizeof default_user_image);
    assert(!memcmp(buf, default_user_image, n));
    image_file(path, sizeof default_user_image);
    FILE *f = fopen(path, "ab"); assert(f); assert(fputc(0, f) != EOF); assert(fclose(f) == 0);
    assert(h_acc_LoadImage(&n, buf, sizeof buf, &k_uid) == RES_OK && n == sizeof default_user_image);
    assert(!memcmp(buf, default_user_image, n));  // missing terminal EOI -> default
    f = fopen(path, "wb"); assert(f); assert(fwrite("not jpeg", 1, 8, f) == 8); assert(fclose(f) == 0);
    assert(h_acc_LoadImage(&n, buf, sizeof buf, &k_uid) == RES_OK && n == sizeof default_user_image);
    assert(!memcmp(buf, default_user_image, n));
    assert(unlink(path) == 0 && rmdir(dir) == 0);
    puts("t_account_image: OK");
    return 0;
}
