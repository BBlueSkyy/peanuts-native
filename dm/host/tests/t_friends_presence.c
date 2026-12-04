// Production account/friends entry points with local users and no network backend.
#include "../hle.h"
#undef HLE_FORCE_BIG
#define HLE_FORCE_BIG HLE_FORCE   // no guest stack switch in this native fixture
#include "../hle_account.c"
#include "../hle_friends.c"
#include <assert.h>

void hle_signal_system_event(void *g) { (void)g; }
void hle_bind_system_event(void *g, int autoclear) { (void)g; (void)autoclear; }
void dm_applet_enter(const char *name) { (void)name; }
void dm_applet_leave(void) {}

static void *worker(void *arg) {
    const Uid *uid = arg;
    for (int i = 0; i < 2000; i++) {
        uint8_t object[0xe0] = {0};
        assert(!h_fr_UpInit(object, uid) && !h_fr_UpCommit(object));
        assert(!memcmp(object, uid, sizeof *uid));
    }
    return NULL;
}

int main(void) {
    users();
    Uid uid = g_users[g_def].uid, zero = {{0, 0}}, unknown = {{0xdead, 0xbeef}};
    struct { uint8_t before[16], object[0xe0], after[16]; } guarded;
    memset(&guarded, 0xa5, sizeof guarded);
    assert(!h_fr_UpInit(guarded.object, &uid));   // the SDK Result consumed by the post-movie caller
    uint8_t expected[sizeof guarded]; memcpy(expected, &guarded, sizeof expected);
    assert(h_fr_UpInit(NULL, &uid) == 0x479 && h_fr_UpInit(guarded.object, NULL) == 0x479);
    assert(h_fr_UpInit(guarded.object, &zero) == 0x479);
    assert(h_fr_UpInit(guarded.object, &unknown) == 0x679);
    assert(!memcmp(&guarded, expected, sizeof expected));
    memset(guarded.object, 0, sizeof guarded.object);
    assert(h_fr_UpCommit(NULL) == 0x479 && h_fr_UpCommit(guarded.object) == 0x479);
    memset(guarded.object + 16, 0x5a, sizeof guarded.object - 16);
    assert(!h_fr_UpInit(guarded.object, &uid));
    assert(!memcmp(guarded.object, &uid, 16));
    for (size_t i = 16; i < sizeof guarded.object; i++) assert(guarded.object[i] == 0x5a);
    memcpy(expected, &guarded, sizeof expected);
    for (int i = 0; i < 8; i++) assert(!h_fr_UpCommit(guarded.object));
    assert(!memcmp(&guarded, expected, sizeof expected));   // no synthetic handles or state outside the SDK object
    for (int i = 0; i < g_nusers; i++) {
        assert(dm_account_user_exists(&g_users[i].uid));
        assert(!h_fr_UpInit(guarded.object, &g_users[i].uid));
        assert(!h_fr_UpCommit(guarded.object));
    }
    memcpy(guarded.object, &unknown, 16);
    assert(h_fr_UpCommit(guarded.object) == 0x679);
    for (int i = 0; i < 16; i++) assert(guarded.before[i] == 0xa5 && guarded.after[i] == 0xa5);
    pthread_t threads[4];
    for (int i = 0; i < 4; i++) assert(!pthread_create(&threads[i], NULL, worker, &g_users[i % g_nusers].uid));
    for (int i = 0; i < 4; i++) assert(!pthread_join(threads[i], NULL));
    int count = -1;
    assert(h_fr_GetFriendList(&count, NULL, 0, 0, NULL) == RES_FAIL && count == 0);
    assert(h_fr_NqInit(NULL, &uid) == RES_FAIL && h_fr_AcResult(NULL) == RES_FAIL);
    assert(h_fr_OpenSession(&uid) == RES_FAIL && h_fr_CloseSession(&uid) == RES_FAIL);
    assert(h_acc_EnsureNsa(NULL) == RES_FAIL);   // local presence does not authorize a network account
    assert(!strcmp(hle_force_h_fr_UpInit.name, "_ZN2nn7friends12UserPresence10InitializeERKNS_7account3UidE"));
    assert(!strcmp(hle_force_h_fr_UpCommit.name, "_ZN2nn7friends12UserPresence6CommitEv"));
    puts("local UserPresence lifecycle, account isolation, guards, concurrency and network failures passed");
    return 0;
}
