#ifndef DM_HLE_SWKBD_H
#define DM_HLE_SWKBD_H

#include <stdint.h>

// Shared native callback types. Identical payload bytes alone do not make
// independently declared C structures compatible function parameter types.
typedef void (*ikb_cb0)(void);
typedef struct ikb_str_arg {
    uint16_t str[502];
    int32_t length, dic_start, dic_end, cursor;
} ikb_str_arg;
typedef void (*ikb_cb1)(const ikb_str_arg *);
typedef struct ikb_str_arg_u8 {
    char str[2004];
    int32_t length, dic_start, dic_end, cursor;
} ikb_str_arg_u8;
typedef void (*ikb_cb1_u8)(const ikb_str_arg_u8 *);

#endif
