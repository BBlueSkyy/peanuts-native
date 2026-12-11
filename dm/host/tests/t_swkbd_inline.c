// InlineKeyboard's real registered HLE entries; only the native dialog is substituted.
#include "../hle.h"
#include <assert.h>
#if defined(__APPLE__)
#include <mach-o/getsect.h>
#include <mach-o/ldsyms.h>
#endif

static void *hook(const char *name) {
#if defined(__APPLE__)
    unsigned long size = 0;
    const hle_force_ent *begin = (const void *)getsectiondata(&_mh_execute_header, "__DATA", "swforce", &size);
    const hle_force_ent *end = begin + size / sizeof *begin;
#else
    extern const hle_force_ent __start_swforce[], __stop_swforce[];
    const hle_force_ent *begin = __start_swforce, *end = __stop_swforce;
#endif
    for (const hle_force_ent *p = begin; p < end; p++) if (!strcmp(p->name, name)) return p->fn;
    fprintf(stderr, "missing inline hook: %s\n", name); abort();
}
#define HOOK(member, type, suffix) type member = (type)hook("_ZN2nn5swkbd14InlineKeyboard" suffix)
typedef void (*cb0)(void);
// ABI checked independently against libnx's UTF-16 reply and both GRID builds.
typedef struct { uint16_t text[502]; int32_t length, dictionary_start, dictionary_end, cursor; } reply;
typedef void (*cb1)(const reply *);
typedef unsigned (*init_fn)(void *, void *);
typedef Result (*result_fn)(void *);
typedef void (*plain_fn)(void *);
typedef void (*set0_fn)(void *, cb0);
typedef void (*set1_fn)(void *, cb1);
typedef void (*arg_fn)(void *, const void *);
typedef int (*calc_fn)(void *);

static int checks, failures, changes, enters, cancels, finished, initialized, released, boxes, frozen;
static reply first, last, decided;
static char initial[1600];
static const char *typed = "kappa";
static int dialog_result = 1;
static int drop_initial, accepted_units, saw_visible, close_events;
static uint16_t name[502];
#define CHECK(c) do { checks++; if (!(c)) { failures++; fprintf(stderr, "line %d: %s\n", __LINE__, #c); } } while (0)
static void changed(const reply *r) {
    if (!changes++) first = *r;
    last = *r;
    // Model the consumer boundary: v0 discards the opening acknowledgement,
    // then generates key events up to cursor. This is not a save simulation.
    if (drop_initial) { drop_initial = 0; return; }
    accepted_units = r->cursor;
    memcpy(name, r->text, sizeof name);
}
static void enter(const reply *r) { enters++; decided = *r; }
static void cancel(void) { cancels++; }
static void finish(void) { finished++; }
static void init_done(void) { initialized++; }
static void release(void) { released++; }
static void reset(void) {
    changes = enters = cancels = finished = initialized = released = boxes = frozen = 0;
    accepted_units = saw_visible = close_events = 0; drop_initial = 1;
    memset(name, 0, sizeof name); memset(&first, 0, sizeof first);
    memset(&last, 0, sizeof last); initial[0] = 0;
    typed = "kappa"; dialog_result = 1;
}
void *guest_sym(const char *name_) { (void)name_; return NULL; }
void dm_applet_enter(const char *n) { (void)n; }
void dm_applet_leave(void) {}
// ShowKeyboard's unrelated BIG registration is linked with this source too.
// No test calls that trampoline; fail loudly if one ever does.
void dm_bigstack_enter(void) { abort(); }
void guest_clock_freeze_for(int reason, int on) { assert(reason == 2); frozen += on ? 1 : -1; CHECK(frozen >= 0); }
int front_text_input(const char *t, const char *s, const char *g, const char *i, int m, char *out, int cap) {
    (void)t; (void)s; (void)g; CHECK(m == 14); CHECK(frozen == 1);
    boxes++; snprintf(initial, sizeof initial, "%s", i);
    if (dialog_result > 0) snprintf(out, (size_t)cap, "%s", typed);
    return dialog_result;
}
static void observe(int state) {
    // Both GRID builds gate their keyboard-finished event on a visible Calc
    // result (2..5) preceding ready/hidden (0..1).
    if (state >= 2 && state <= 5) saw_visible = 1;
    if (state < 2 && saw_visible) { close_events++; saw_visible = 0; }
}
int main(void) {
    HOOK(init, init_fn, "10InitializeEPv");
    HOOK(finalize, plain_fn, "8FinalizeEv");
    HOOK(appear, arg_fn, "6AppearERKNS0_9AppearArgE");
    HOOK(disappear, plain_fn, "9DisappearEv");
    HOOK(calc, calc_fn, "4CalcEv");
    HOOK(set_text, arg_fn, "12SetInputTextERKNS0_9InputTextE");
    HOOK(set_changed, set1_fn, "24SetChangedStringCallbackEPFvPKNS0_16ChangedStringArgEE");
    HOOK(set_enter, set1_fn, "23SetDecidedEnterCallbackEPFvPKNS0_15DecidedEnterArgEE");
    HOOK(set_cancel, set0_fn, "24SetDecidedCancelCallbackEPFvvE");
    HOOK(set_finished, set0_fn, "27SetFinishedKeyboardCallbackEPFvvE");
    HOOK(set_init, set0_fn, "29SetFinishedInitializeCallbackEPFvvE");
    HOOK(set_released, set0_fn, "31SetReleasedUserWordInfoCallbackEPFvvE");
    HOOK(unset_words, result_fn, "17UnsetUserWordInfoEv");
    uint8_t kb[16] = {0}, arg[0x50] = {0}; int32_t max = 14;
    memcpy(arg + 0x20, &max, sizeof max);
    unsetenv("DM_KBD"); reset(); init(kb, NULL);
    set_changed(kb, changed); set_enter(kb, enter); set_cancel(kb, cancel);
    set_finished(kb, finish); set_init(kb, init_done); set_released(kb, release);
    CHECK(calc(kb) == 1); CHECK(initialized == 1); CHECK(calc(kb) == 1); CHECK(initialized == 1);

    // Fresh v0 name: the first ChangedString must be empty and distinct from
    // typed text. The update consumes length at +0x3ec instead of cursor.
    appear(kb, arg); int state = calc(kb); observe(state);
    CHECK(state == 3); CHECK(boxes == 0 && enters == 0 && changes == 1);
    CHECK(first.length == 0 && first.cursor == 0 && first.text[0] == 0);
    state = calc(kb); observe(state);
    const uint16_t kappa[] = {'k','a','p','p','a',0};
    CHECK(state == 1 && close_events == 1); CHECK(enters == 1 && changes == 2 && boxes == 1);
    CHECK(accepted_units == 5 && !memcmp(name, kappa, sizeof kappa));
    CHECK(last.length == 5 && last.cursor == 5 && !memcmp(last.text, kappa, sizeof kappa));
    CHECK(decided.length == 5 && !memcmp(decided.text, kappa, sizeof kappa));
    CHECK(last.dictionary_start == 0 && last.dictionary_end == 0);
    CHECK(calc(kb) == 1 && changes == 2 && enters == 1); CHECK(frozen == 0);

    // A consumer that uses length and does not drop the opening response
    // still receives exactly the same name and the visible/hidden transition.
    reset(); drop_initial = 0; appear(kb, arg); observe(calc(kb));
    CHECK(last.length == 0 && enters == 0); observe(calc(kb));
    CHECK(last.length == 5 && !memcmp(last.text, kappa, sizeof kappa) && close_events == 1);

    // A second naming field starts empty; no stale first name is echoed.
    reset(); typed = "second"; appear(kb, arg); CHECK(calc(kb) == 3); CHECK(first.length == 0);
    CHECK(calc(kb) == 1); CHECK(accepted_units == 6 && name[0] == 's');

    // An edited name reaches both the opening reply and native dialog as UTF-16/UTF-8.
    reset(); const uint16_t seed[502] = {'A',0xd83d,0xde00,0};
    set_text(kb, seed); appear(kb, arg); CHECK(calc(kb) == 3);
    CHECK(first.length == 3 && first.cursor == 3 && !memcmp(first.text, seed, 8));
    typed = "B\xf0\x9f\x98\x80"; CHECK(calc(kb) == 1);
    CHECK(!strcmp(initial, "A\xf0\x9f\x98\x80")); CHECK(last.length == 3 && last.text[1] == 0xd83d && last.text[2] == 0xde00);
    CHECK(last.text[3] == 0 && frozen == 0);

    // Limit is UTF-16 units, not UTF-8 bytes; never split a surrogate pair.
    reset(); typed = "abcdefghijklm\xf0\x9f\x98\x80";
    appear(kb, arg); calc(kb); calc(kb); CHECK(last.length == 13 && last.cursor == 13 && last.text[13] == 0);
    reset(); setenv("DM_KBD", "abcdefghijklmnop", 1);
    appear(kb, arg); CHECK(calc(kb) == 3); CHECK(calc(kb) == 1);
    CHECK(last.length == 14 && last.cursor == 14 && last.text[13] == 'n' && last.text[14] == 0 && boxes == 0);
    unsetenv("DM_KBD");

    // Cancel cannot confirm text, and the guest clock always resumes.
    reset(); dialog_result = 0; appear(kb, arg); CHECK(calc(kb) == 3); CHECK(calc(kb) == 1);
    CHECK(cancels == 1 && enters == 0 && changes == 1 && frozen == 0);
    reset(); dialog_result = -1; appear(kb, arg); calc(kb); calc(kb);
    CHECK(cancels == 1 && enters == 0 && frozen == 0);

    // Disappear before/after the opening reply cancels the pending prompt.
    for (int shown = 0; shown < 2; shown++) {
        reset(); set_text(kb, seed); appear(kb, arg); if (shown) calc(kb);
        disappear(kb); CHECK(calc(kb) == 1); CHECK(finished == 1 && enters == 0 && boxes == 0);
        CHECK(calc(kb) == 1 && finished == 1);
        reset(); appear(kb, arg); calc(kb); CHECK(first.length == 0); calc(kb);
    }
    reset(); set_text(kb, seed); init(kb, NULL); appear(kb, arg); calc(kb);
    CHECK(first.length == 0); calc(kb);
    reset(); unset_words(kb); calc(kb); calc(kb); CHECK(released == 1);
    set_text(kb, seed); finalize(kb); init(kb, NULL); set_changed(kb, changed); set_enter(kb, enter);
    reset(); appear(kb, arg); calc(kb); CHECK(first.length == 0); calc(kb); finalize(kb);
    // The official optional delay must not consume GRID's opening acknowledgement.
    init(kb, NULL); set_changed(kb, changed); set_enter(kb, enter); reset();
    setenv("DM_SWKBD_INLINE_DELAY", "3", 1);
    appear(kb, arg); CHECK(calc(kb) == 3); CHECK(changes == 1 && enters == 0 && boxes == 0);
    CHECK(calc(kb) == 3); CHECK(changes == 1 && boxes == 0);
    CHECK(calc(kb) == 1); CHECK(changes == 2 && enters == 1 && boxes == 1);
    unsetenv("DM_SWKBD_INLINE_DELAY"); finalize(kb);
    printf("inline keyboard: %d/%d checks passed\n", checks - failures, checks);
    return failures != 0;
}
