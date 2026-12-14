// PEANUTS(upstream-candidate): the colour space an H.264 stream declares in its SPS's VUI, by the rule of the SDK's own decoder, for the movie key nv12-colorspace
// (hle_movie.c md_colorspace). Read in Kirby Star Allies 4.0.0a's subsdk0 (NintendoSDK_movie, SDK 4.4.1): NVMM's decoder picks an NvColorSpace in cbBeginSequence
// (+0x62f80): BT.709 only when the stream declares matrix_coefficients 1, colour_primaries 1 and transfer_characteristics 1 or 13, BT.2020 for matrix 9, else BT.601;
// full range from video_full_range_flag; no rule by picture size. ACodec::sendFormatChange passes it on as hw-buf-ColorSpace and movie::convertMessageToMediaData
// (+0x2d8c48) sets nv12-colorspace = hw-buf-ColorSpace / 32 + 1: 1 BT.601 limited, 2 BT.601 full, 3 BT.709 limited, 4 BT.709 full, 5 BT.2020.
// Android's MediaCodec reports a default by resolution instead (BT.709 for HD) when the stream declares nothing: Devil May Cry 3's HD movies drew red with 3 (#975); their SPSs have no VUI, so they get 1.
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef struct { const uint8_t *p; size_t n, bit; int bad; } vui_bits;
static unsigned vui_u(vui_bits *b, int k) {   // k bits, MSB first; the emulation prevention bytes (00 00 03) are skipped as they are met
    unsigned v = 0;
    while (k-- > 0) {
        size_t i = b->bit >> 3;
        if ((b->bit & 7) == 0 && i >= 2 && i < b->n && b->p[i] == 3 && !b->p[i - 1] && !b->p[i - 2]) { b->bit += 8; i++; }
        if (i >= b->n) { b->bad = 1; return 0; }
        v = v << 1 | (b->p[i] >> (7 - (b->bit & 7)) & 1); b->bit++;
    }
    return v;
}
static unsigned vui_ue(vui_bits *b) { int z = 0; while (!vui_u(b, 1) && !b->bad) if (++z > 31) { b->bad = 1; return 0; } return z ? (1u << z) - 1 + vui_u(b, z) : 0; }
static void vui_scaling(vui_bits *b, int size) { int last = 8, next = 8; for (int j = 0; j < size && !b->bad; j++) { if (next) { unsigned u = vui_ue(b); int d = u & 1 ? (int)(u + 1) / 2 : -(int)(u / 2); next = (last + d + 256) % 256; } if (next) last = next; } }

// sps: the SPS NAL unit with its header byte. 1 with *cs (0 BT.601, 1 BT.709, 2 BT.2020) and *full; 0 when it cannot be read (the caller keeps its own default)
static int h264_sps_colour(const uint8_t *sps, size_t n, int *cs, int *full) {
    vui_bits b = {sps, n, 8, 0};
    unsigned profile = vui_u(&b, 8); vui_u(&b, 16); vui_ue(&b);
    if (profile == 100 || profile == 110 || profile == 122 || profile == 244 || profile == 44 || profile == 83 || profile == 86 || profile == 118 || profile == 128 || profile == 138 || profile == 139 || profile == 134 || profile == 135) {
        unsigned chroma = vui_ue(&b); if (chroma == 3) vui_u(&b, 1);
        vui_ue(&b); vui_ue(&b); vui_u(&b, 1);
        if (vui_u(&b, 1)) for (int i = 0; i < (chroma != 3 ? 8 : 12) && !b.bad; i++) if (vui_u(&b, 1)) vui_scaling(&b, i < 6 ? 16 : 64);
    }
    vui_ue(&b);
    unsigned poc = vui_ue(&b);
    if (poc == 0) vui_ue(&b);
    else if (poc == 1) { vui_u(&b, 1); vui_ue(&b); vui_ue(&b); unsigned k = vui_ue(&b); for (unsigned i = 0; i < k && !b.bad; i++) vui_ue(&b); }
    vui_ue(&b); vui_u(&b, 1); vui_ue(&b); vui_ue(&b);
    if (!vui_u(&b, 1)) vui_u(&b, 1);
    vui_u(&b, 1);
    if (vui_u(&b, 1)) { vui_ue(&b); vui_ue(&b); vui_ue(&b); vui_ue(&b); }
    unsigned prim = 2, trc = 2, mat = 2, range = 0;
    if (vui_u(&b, 1)) {   // vui_parameters_present_flag
        if (vui_u(&b, 1) && vui_u(&b, 8) == 255) vui_u(&b, 32);   // aspect_ratio_info: Extended_SAR's width and height
        if (vui_u(&b, 1)) vui_u(&b, 1);                            // overscan_info
        if (vui_u(&b, 1)) {                                        // video_signal_type_present_flag
            vui_u(&b, 3); range = vui_u(&b, 1);
            if (vui_u(&b, 1)) { prim = vui_u(&b, 8); trc = vui_u(&b, 8); mat = vui_u(&b, 8); }
        }
    }
    if (b.bad) return 0;
    *cs = mat == 9 ? 2 : mat == 1 && prim == 1 && (trc == 1 || trc == 13) ? 1 : 0; *full = (int)range;
    return 1;
}

// The SDK's frame-rate key is Int32. For fixed progressive AVC, VUI gives
// time_scale / (2 * num_units_in_tick); round fractional rates to that integer
// interface only. Unknown, variable or field-coded timing is not a guessed rate.
// Stop at timing_info: HRD parameters after it need not be rewritten or rejected.
static int h264_sps_frame_rate(const uint8_t *sps, size_t n) {
    if (!sps || n < 4 || n > 512 || (sps[0] & 0x9f) != 7) return 0;
    vui_bits b = {sps, n, 8, 0};
    unsigned profile = vui_u(&b, 8); vui_u(&b, 16);
    if (vui_ue(&b) > 31) return 0;
    switch (profile) {
    case 44: case 83: case 86: case 100: case 110: case 118: case 122:
    case 128: case 134: case 135: case 138: case 139: case 144: case 244: {
        unsigned chroma = vui_ue(&b); if (chroma > 3) return 0;
        if (chroma == 3) vui_u(&b, 1);
        if (vui_ue(&b) > 6 || vui_ue(&b) > 6) return 0;
        vui_u(&b, 1);
        if (vui_u(&b, 1)) for (unsigned i = 0; i < (chroma == 3 ? 12u : 8u) && !b.bad; i++) {
            if (!vui_u(&b, 1)) continue;
            unsigned last = 8, next = 8;
            for (unsigned j = 0; j < (i < 6 ? 16u : 64u) && !b.bad; j++) {
                if (next) { unsigned u = vui_ue(&b); if (u > 256) return 0; next = (last + (u & 1 ? u / 2 + 1 : 256 - u / 2)) & 255; }
                if (next) last = next;
            }
        }
        break;
    }
    }
    if (vui_ue(&b) > 12) return 0;
    unsigned poc = vui_ue(&b);
    if (poc == 0) { if (vui_ue(&b) > 12) return 0; }
    else if (poc == 1) {
        vui_u(&b, 1); vui_ue(&b); vui_ue(&b);
        unsigned k = vui_ue(&b); if (k > 255) return 0;
        for (unsigned i = 0; i < k && !b.bad; i++) vui_ue(&b);
    } else if (poc != 2) return 0;
    vui_ue(&b); vui_u(&b, 1); vui_ue(&b); vui_ue(&b);
    if (!vui_u(&b, 1)) return 0; // frame_mbs_only_flag: do not infer frame rate from field timing
    vui_u(&b, 1);
    if (vui_u(&b, 1)) { vui_ue(&b); vui_ue(&b); vui_ue(&b); vui_ue(&b); }
    if (!vui_u(&b, 1)) return 0;
    if (vui_u(&b, 1) && vui_u(&b, 8) == 255) vui_u(&b, 32);
    if (vui_u(&b, 1)) vui_u(&b, 1);
    if (vui_u(&b, 1)) { vui_u(&b, 4); if (vui_u(&b, 1)) vui_u(&b, 24); }
    if (vui_u(&b, 1)) { vui_ue(&b); vui_ue(&b); }
    if (!vui_u(&b, 1)) return 0;
    uint32_t tick = vui_u(&b, 32), scale = vui_u(&b, 32);
    unsigned fixed = vui_u(&b, 1);
    if (b.bad || !tick || !scale || !fixed) return 0;
    uint64_t den = (uint64_t)tick * 2, fps = ((uint64_t)scale + den / 2) / den;
    return fps > 0 && fps <= INT32_MAX ? (int)fps : 0;
}
