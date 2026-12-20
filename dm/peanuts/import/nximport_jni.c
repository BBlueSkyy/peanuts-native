// libnximport's JNI: dev.peanuts.importer.Native (static natives). Every call returns 0 on success, -1 with Native.lastError() set.
//   static native int    keys(String prodKeysPath);
//   static native String probe(String file);                                  // a JSON array of {title_id, app_id, kind, version, name, publisher}; null on failure
//   static native int    icon(String file, String titleId, String outPng);     // titleId may be null (the first title with an icon)
//   static native int    writeNup(String out, String[] inputs, String baseTitleId, long update, String[] without, Progress cb);   // update, without: NxTake
//   static native int    firmwareFonts(String firmwareDir, String outDir);
//   static native String lastError();
//   static native void   setThreads(int n);                                     // optional: writeNup's reader threads (0 = automatic: online CPUs, at most 6); the .nup is the same
//   interface Progress { void on(String step, long done, long total); }        // called from the thread that called writeNup (the readers never call back)
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nximport.h"

static int json_str(char **buf, size_t *n, size_t *cap, const char *s) {   // append a JSON string (UTF-8 passed through, control characters escaped)
    size_t need = 2; for (const char *p = s; *p; p++) need += (*p == '"' || *p == '\\') ? 2 : ((unsigned char)*p < 0x20 ? 6 : 1);
    if (*n + need + 1 > *cap) { size_t nc = *cap ? *cap * 2 : 1024; while (nc < *n + need + 1) nc *= 2; char *nb = realloc(*buf, nc); if (!nb) return -1; *buf = nb; *cap = nc; }
    char *o = *buf + *n; *o++ = '"';
    for (const char *p = s; *p; p++) {
        unsigned char c = (unsigned char)*p;
        if (c == '"' || c == '\\') { *o++ = '\\'; *o++ = (char)c; }
        else if (c < 0x20) { static const char hx[] = "0123456789abcdef"; *o++ = '\\'; *o++ = 'u'; *o++ = '0'; *o++ = '0'; *o++ = hx[c >> 4]; *o++ = hx[c & 15]; }
        else *o++ = (char)c;
    }
    *o++ = '"'; *n = (size_t)(o - *buf); (*buf)[*n] = 0; return 0;
}
static int json_raw(char **buf, size_t *n, size_t *cap, const char *s) {
    size_t l = strlen(s);
    if (*n + l + 1 > *cap) { size_t nc = *cap ? *cap * 2 : 1024; while (nc < *n + l + 1) nc *= 2; char *nb = realloc(*buf, nc); if (!nb) return -1; *buf = nb; *cap = nc; }
    memcpy(*buf + *n, s, l + 1); *n += l; return 0;
}

static const char *cstr(JNIEnv *env, jstring s) { return s ? (*env)->GetStringUTFChars(env, s, NULL) : NULL; }
static void cfree(JNIEnv *env, jstring s, const char *c) { if (s && c) (*env)->ReleaseStringUTFChars(env, s, c); }

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_keys(JNIEnv *env, jclass cls, jstring path) {
    const char *p = cstr(env, path); int rc = p ? nximport_keys(p) : -1; cfree(env, path, p); return rc;
}

JNIEXPORT jstring JNICALL Java_dev_peanuts_importer_Native_probe(JNIEnv *env, jclass cls, jstring file) {
    const char *p = cstr(env, file); if (!p) return NULL;
    NxImportInfo *info = calloc(64, sizeof *info); int n = 0; jstring out = NULL;
    if (info && !nximport_probe(p, info, 64, &n)) {
        char *b = NULL; size_t bn = 0, bc = 0; int bad = json_raw(&b, &bn, &bc, "[");
        char num[160];
        for (int i = 0; i < n && i < 64 && !bad; i++) {
            bad |= json_raw(&b, &bn, &bc, i ? ",{\"title_id\":" : "{\"title_id\":") | json_str(&b, &bn, &bc, info[i].title_id);
            bad |= json_raw(&b, &bn, &bc, ",\"app_id\":") | json_str(&b, &bn, &bc, info[i].app_id);
            snprintf(num, sizeof num, ",\"kind\":%d,\"version\":%u,\"name\":", info[i].kind, info[i].version); bad |= json_raw(&b, &bn, &bc, num) | json_str(&b, &bn, &bc, info[i].name);
            bad |= json_raw(&b, &bn, &bc, ",\"publisher\":") | json_str(&b, &bn, &bc, info[i].publisher);
            snprintf(num, sizeof num, ",\"size\":%llu,\"unpack\":%llu,\"check\":%llu}", info[i].size, info[i].unpack, info[i].check); bad |= json_raw(&b, &bn, &bc, num);
        }
        bad |= json_raw(&b, &bn, &bc, "]");
        if (!bad) out = (*env)->NewStringUTF(env, b);
        free(b);
    }
    free(info); cfree(env, file, p); return out;
}

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_icon(JNIEnv *env, jclass cls, jstring file, jstring tid, jstring out) {
    const char *f = cstr(env, file), *t = cstr(env, tid), *o = cstr(env, out);
    int rc = f && o ? nximport_icon(f, t, o) : -1;
    cfree(env, file, f); cfree(env, tid, t); cfree(env, out, o); return rc;
}

typedef struct Cb { JNIEnv *env; jobject cb; jmethodID on; } Cb;
static void jprogress(void *user, const char *step, long long done, long long total) {
    Cb *c = user; if (!c->cb) return;
    jstring s = (*c->env)->NewStringUTF(c->env, step);
    (*c->env)->CallVoidMethod(c->env, c->cb, c->on, s, (jlong)done, (jlong)total);
    if (s) (*c->env)->DeleteLocalRef(c->env, s);
    if ((*c->env)->ExceptionCheck(c->env)) (*c->env)->ExceptionClear(c->env);   // a throwing callback does not stop the writer
}

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_writeNup(JNIEnv *env, jclass cls, jstring out, jobjectArray inputs, jstring base, jlong update, jobjectArray without, jobject cb) {
    const char *o = cstr(env, out), *b = cstr(env, base); int n = inputs ? (*env)->GetArrayLength(env, inputs) : 0, w = without ? (*env)->GetArrayLength(env, without) : 0, rc = -1;
    // the inputs' strings, then the left-out add-ons'
    const char **in = calloc((size_t)(n + w) + 1, sizeof *in); jstring *js = calloc((size_t)(n + w) + 1, sizeof *js);
    if (o && b && in && js) {
        for (int i = 0; i < n + w; i++) { js[i] = (*env)->GetObjectArrayElement(env, i < n ? inputs : without, i < n ? i : i - n); in[i] = cstr(env, js[i]); }
        NxTake take = { update, in + n, w };
        Cb c = { env, cb, NULL };
        if (cb) { jclass k = (*env)->GetObjectClass(env, cb); c.on = (*env)->GetMethodID(env, k, "on", "(Ljava/lang/String;JJ)V"); if (!c.on) { (*env)->ExceptionClear(env); c.cb = NULL; } }
        rc = nximport_write_nup_take(o, in, n, b, &take, c.cb ? jprogress : NULL, &c);
        for (int i = 0; i < n + w; i++) { cfree(env, js[i], in[i]); if (js[i]) (*env)->DeleteLocalRef(env, js[i]); }
    }
    free(in); free(js); cfree(env, out, o); cfree(env, base, b); return rc;
}

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_firmwareFonts(JNIEnv *env, jclass cls, jstring dir, jstring out) {
    const char *d = cstr(env, dir), *o = cstr(env, out); int rc = d && o ? nximport_firmware_fonts(d, o) : -1;
    cfree(env, dir, d); cfree(env, out, o); return rc;
}

JNIEXPORT jstring JNICALL Java_dev_peanuts_importer_Native_lastError(JNIEnv *env, jclass cls) {
    return (*env)->NewStringUTF(env, nximport_last_error());
}

JNIEXPORT void JNICALL Java_dev_peanuts_importer_Native_setThreads(JNIEnv *env, jclass cls, jint n) { nximport_set_threads((int)n); }
// Stop (issue #149): any thread; writeNup then returns -1 within about a second ("the import was stopped"). on = false before an import starts
JNIEXPORT void JNICALL Java_dev_peanuts_importer_Native_cancel(JNIEnv *env, jclass cls, jboolean on) { nximport_cancel(on ? 1 : 0); }

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_extractExefs(JNIEnv *env, jclass cls, jstring outDir, jobjectArray inputs, jstring base, jobject cb) {
    const char *o = cstr(env, outDir), *b = cstr(env, base); int n = inputs ? (*env)->GetArrayLength(env, inputs) : 0, rc = -1;
    const char **in = calloc(n ? (size_t)n : 1, sizeof *in); jstring *js = calloc(n ? (size_t)n : 1, sizeof *js);
    if (o && b && in && js) {
        for (int i = 0; i < n; i++) { js[i] = (*env)->GetObjectArrayElement(env, inputs, i); in[i] = cstr(env, js[i]); }
        Cb c = { env, cb, NULL };
        if (cb) { jclass k = (*env)->GetObjectClass(env, cb); c.on = (*env)->GetMethodID(env, k, "on", "(Ljava/lang/String;JJ)V"); if (!c.on) { (*env)->ExceptionClear(env); c.cb = NULL; } }
        rc = nximport_extract_exefs(o, in, n, b, c.cb ? jprogress : NULL, &c);
        for (int i = 0; i < n; i++) { cfree(env, js[i], in[i]); if (js[i]) (*env)->DeleteLocalRef(env, js[i]); }
    }
    free(in); free(js); cfree(env, outDir, o); cfree(env, base, b); return rc;
}

JNIEXPORT jint JNICALL Java_dev_peanuts_importer_Native_extractHtml(JNIEnv *env, jclass cls, jstring out, jstring base, jstring update, jstring title, jlong version, jstring page) {
    (void)cls;
    const char *o = cstr(env, out), *b = cstr(env, base), *u = cstr(env, update), *t = cstr(env, title), *p = cstr(env, page);
    int rc = -1;
    if (o && b && t && p && version >= 0 && version <= 0xffffffffLL)
        rc = nximport_extract_html(o, b, u, t, (unsigned)version, p);
    cfree(env, out, o); cfree(env, base, b); cfree(env, update, u); cfree(env, title, t); cfree(env, page, p);
    return rc;
}

JNIEXPORT jbyteArray JNICALL Java_dev_peanuts_importer_Native_readRomfsFile(JNIEnv *env, jclass cls, jstring spec, jstring relPath, jint maxBytes) {
    const char *s = cstr(env, spec), *p = cstr(env, relPath);
    jbyteArray out = NULL;
    if (s && p && maxBytes > 0) {
        size_t cap = (size_t)maxBytes;
        if (cap > (16u << 20)) cap = 16u << 20;
        uint8_t *buf = malloc(cap);
        if (buf) {
            int64_t got = nximport_romfs_read_file(s, p, buf, cap);
            if (got >= 0) {
                out = (*env)->NewByteArray(env, (jsize)got);
                if (out && got > 0) (*env)->SetByteArrayRegion(env, out, 0, (jsize)got, (const jbyte *)buf);
            }
            free(buf);
        }
    }
    cfree(env, spec, s); cfree(env, relPath, p);
    return out;
}

// ---- Ranged direct RomFS reads (shader diagnostic): a handle over base + update, bounded reads, no copy of any archive ----
// PEANUTS: static long romfsOpen(String spec); static void romfsClose(long h); static String[] romfsFiles(long h, String suffix) ("path\tindex\tsize", at most 4096);
//          static byte[] romfsRead(long h, long index, long off, int len) (len at most 8 MiB; null on error, Native.lastError() says why)
JNIEXPORT jlong JNICALL Java_dev_peanuts_importer_Native_romfsOpen(JNIEnv *env, jclass cls, jstring spec) {
    const char *s = cstr(env, spec);
    NxRomfs *r = s ? nximport_romfs_open(s) : NULL;
    cfree(env, spec, s);
    return (jlong)(intptr_t)r;
}

JNIEXPORT void JNICALL Java_dev_peanuts_importer_Native_romfsClose(JNIEnv *env, jclass cls, jlong h) {
    if (h) nximport_romfs_close((NxRomfs *)(intptr_t)h);
}

#define RF_MAX_FILES 4096
#define RF_MAX_DEPTH 48
typedef struct { const NxRomfs *r; const char *suffix; size_t sl; char *out[RF_MAX_FILES]; int n; char path[2048]; } RfWalk;
static void rf_walk(RfWalk *w, uint64_t dir, size_t plen, int depth) {
    const NxRomfsEnt *e = nximport_romfs_entries(w->r);
    uint64_t pool = 0; const char *names = nximport_romfs_names(w->r, &pool);
    uint64_t n = nximport_romfs_count(w->r);
    if (depth > RF_MAX_DEPTH) return;
    for (uint64_t i = e[dir].first, end = e[dir].first + e[dir].size; i < end && i < n && w->n < RF_MAX_FILES; i++) {
        const NxRomfsEnt *x = &e[i];
        if ((uint64_t)x->name_off + x->name_len > pool || plen + x->name_len + 2 >= sizeof w->path) continue;
        size_t l = plen;
        if (l) w->path[l++] = '/';
        memcpy(w->path + l, names + x->name_off, x->name_len); l += x->name_len; w->path[l] = 0;
        if (x->is_dir) { rf_walk(w, i, l, depth + 1); continue; }
        if (l >= w->sl && !memcmp(w->path + l - w->sl, w->suffix, w->sl)) {
            char *line = malloc(l + 48);
            if (!line) continue;
            snprintf(line, l + 48, "%s\t%llu\t%llu", w->path, (unsigned long long)i, (unsigned long long)x->size);
            w->out[w->n++] = line;
        }
    }
}

JNIEXPORT jobjectArray JNICALL Java_dev_peanuts_importer_Native_romfsFiles(JNIEnv *env, jclass cls, jlong h, jstring suffix) {
    const NxRomfs *r = (const NxRomfs *)(intptr_t)h;
    const char *sfx = cstr(env, suffix);
    jobjectArray arr = NULL;
    if (r && sfx && nximport_romfs_count(r)) {
        RfWalk *w = calloc(1, sizeof *w);
        if (w) {
            w->r = r; w->suffix = sfx; w->sl = strlen(sfx);
            rf_walk(w, 0, 0, 0);
            jclass sc = (*env)->FindClass(env, "java/lang/String");
            arr = (*env)->NewObjectArray(env, w->n, sc, NULL);
            for (int i = 0; arr && i < w->n; i++) {
                jstring js = (*env)->NewStringUTF(env, w->out[i]);
                if (js) { (*env)->SetObjectArrayElement(env, arr, i, js); (*env)->DeleteLocalRef(env, js); }
            }
            for (int i = 0; i < w->n; i++) free(w->out[i]);
            free(w);
        }
    }
    cfree(env, suffix, sfx);
    return arr;
}

JNIEXPORT jbyteArray JNICALL Java_dev_peanuts_importer_Native_romfsRead(JNIEnv *env, jclass cls, jlong h, jlong index, jlong off, jint len) {
    const NxRomfs *r = (const NxRomfs *)(intptr_t)h;
    if (!r || index < 0 || off < 0 || len < 0 || len > (8 << 20)) return NULL;
    uint8_t *buf = len ? malloc((size_t)len) : NULL;
    if (len && !buf) return NULL;
    int64_t got = len ? nximport_romfs_read(r, (uint64_t)index, (uint64_t)off, buf, (size_t)len) : 0;
    jbyteArray out = NULL;
    if (got >= 0) {
        out = (*env)->NewByteArray(env, (jsize)got);
        if (out && got > 0) (*env)->SetByteArrayRegion(env, out, 0, (jsize)got, (const jbyte *)buf);
    }
    free(buf);
    return out;
}

