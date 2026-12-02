// Strict LZO1X decoder for Forge v27. This is a port of forge_v27.lzo1x_python,
// not a permissive library fallback: every token, offset, exact size and end
// marker is checked. No external library or Android API dependency.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

#define NX_LZO_MAX ((size_t)128 << 20)

static int extended(const uint8_t *s, size_t len, size_t *p, size_t *n, size_t cap) {
    unsigned v;
    do {
        if (*p == len) return -1;
        v = s[(*p)++];
        if (!v) {
            *n += 255;
            if (*n > cap) return -1;
        }
    } while (!v);
    *n += v;
    return 0;
}

// All arithmetic is on bounded offsets; pointers are formed only after checks.
static int lzo1x(const uint8_t *s, size_t len, uint8_t *out, size_t cap) {
    size_t p = 0, o = 0, n, dist, tail;
    unsigned state = 0, t, w;
    if (!len) return -1;
    t = s[p++];
    if (t > 17) {
        n = t - 17;
        if (n > len - p || n > cap - o) return -1;
        memcpy(out + o, s + p, n); o += n; p += n;
        state = n < 4 ? (unsigned)n : 4;
        if (p == len) return -1;
        t = s[p++];
    }
    for (;;) {
        if (t < 16 && !state) {
            n = t;
            if (!n) { n = 15; if (extended(s, len, &p, &n, cap)) return -1; }
            n += 3;
            if (n > len - p || n > cap - o) return -1;
            memcpy(out + o, s + p, n); o += n; p += n;
            state = 4;
            if (p == len) return -1;
            t = s[p++];
            continue;
        }
        if (t >= 64) {
            if (p == len) return -1;
            n = (t >> 5) + 1; dist = 1 + ((t >> 2) & 7) + ((size_t)s[p++] << 3); tail = t & 3;
        } else if (t >= 32) {
            n = t & 31;
            if (!n) { n = 31; if (extended(s, len, &p, &n, cap)) return -1; }
            if (len - p < 2) return -1;
            w = s[p] | ((unsigned)s[p + 1] << 8); p += 2;
            dist = 1 + (w >> 2); tail = w & 3; n += 2;
        } else if (t >= 16) {
            n = t & 7;
            if (!n) { n = 7; if (extended(s, len, &p, &n, cap)) return -1; }
            if (len - p < 2) return -1;
            w = s[p] | ((unsigned)s[p + 1] << 8); p += 2;
            dist = ((size_t)(t & 8) << 11) + (w >> 2); tail = w & 3;
            if (!dist) return t == 17 && !w && p == len && o == cap ? 0 : -1;
            dist += 0x4000; n += 2;
        } else {
            if (p == len) return -1;
            n = state == 4 ? 3 : 2;
            dist = (state == 4 ? 0x801 : 1) + (t >> 2) + ((size_t)s[p++] << 2); tail = t & 3;
        }
        if (!dist || dist > o || n > cap - o) return -1;
        if (n <= dist) memcpy(out + o, out + o - dist, n);
        else if (dist == 1) memset(out + o, out[o - 1], n);
        else {
            // Grow the initialized prefix by doubling, with no overlapping memcpy.
            size_t copied = dist;
            memcpy(out + o, out + o - dist, dist);
            while (copied < n) {
                size_t take = n - copied < copied ? n - copied : copied;
                memcpy(out + o + copied, out + o, take); copied += take;
            }
        }
        o += n;
        if (tail > len - p || tail > cap - o) return -1;
        memcpy(out + o, s + p, tail); p += tail; o += tail; state = (unsigned)tail;
        if (p == len) return -1;
        t = s[p++];
    }
}

#ifndef NX_LZO_STANDALONE
static PyObject *decode(PyObject *self, PyObject *args) {
    (void)self;
    Py_buffer src;
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args, "y*n:decode", &src, &size)) return NULL;
    if (size < 0 || (size_t)size > NX_LZO_MAX) {
        PyBuffer_Release(&src); PyErr_SetString(PyExc_ValueError, "invalid LZO output size"); return NULL;
    }
    PyObject *out = PyBytes_FromStringAndSize(NULL, size);
    if (!out) { PyBuffer_Release(&src); return NULL; }
    int bad;
    Py_BEGIN_ALLOW_THREADS
    bad = lzo1x(src.buf, (size_t)src.len, (uint8_t *)PyBytes_AS_STRING(out), (size_t)size);
    Py_END_ALLOW_THREADS
    PyBuffer_Release(&src);
    if (bad) { Py_DECREF(out); PyErr_SetString(PyExc_ValueError, "invalid LZO stream or decoded size"); return NULL; }
    return out;
}
static PyMethodDef METHODS[] = {{"decode", decode, METH_VARARGS, "decode(data, exact_size) -> bytes; invalid streams raise ValueError"}, {NULL, NULL, 0, NULL}};
static struct PyModuleDef MOD = {PyModuleDef_HEAD_INIT, "_nxlzo", NULL, -1, METHODS, NULL, NULL, NULL, NULL};
PyMODINIT_FUNC PyInit__nxlzo(void) { return PyModule_Create(&MOD); }
#endif
