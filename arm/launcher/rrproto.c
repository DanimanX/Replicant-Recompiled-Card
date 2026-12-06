#include "rrproto.h"
#include <string.h>

uint8_t rr_crc8(const uint8_t *p, size_t n) {
    uint8_t c = 0;
    while (n--) { c ^= *p++; for (int i = 0; i < 8; i++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1); }
    return c;
}

size_t rr_encode(uint8_t *out, uint8_t cmd, const uint8_t *payload, uint8_t len) {
    out[0] = RR_SOF; out[1] = cmd; out[2] = len;
    for (uint8_t i = 0; i < len; i++) out[3 + i] = payload[i];
    out[3 + len] = rr_crc8(out + 1, 2u + len);
    return 4u + len;
}

int rr_feed(struct rr_parser *p, uint8_t b) {
    switch (p->st) {
    case 0: if (b == RR_SOF) p->st = 1; return 0;
    case 1: p->cmd = b; p->st = 2; return 0;
    case 2: if (b > RR_MAX_PAYLOAD) { p->st = 0; return -1; } p->len = b; p->n = 0; p->st = b ? 3 : 4; return 0;
    case 3: p->buf[p->n++] = b; if (p->n == p->len) p->st = 4; return 0;
    default: {
        uint8_t tmp[2 + RR_MAX_PAYLOAD]; tmp[0] = p->cmd; tmp[1] = p->len;
        for (uint8_t i = 0; i < p->len; i++) tmp[2 + i] = p->buf[i];
        int ok = (rr_crc8(tmp, 2u + p->len) == b);
        p->st = 0; return ok ? 1 : -1;
    }
    }
}

int rr_decode_input(const uint8_t *payload, uint8_t len, struct rr_input_state *out) {
    if (!payload || !out || len < 2) return -1;
    memset(out, 0, sizeof(*out));
    out->p1_keys = (uint16_t)payload[0] | ((uint16_t)payload[1] << 8);
    if (len >= 6) {
        out->p1_lx = (int8_t)((int)payload[2] - 128);
        out->p1_ly = (int8_t)((int)payload[3] - 128);
        out->p1_rx = (int8_t)((int)payload[4] - 128);
        out->p1_ry = (int8_t)((int)payload[5] - 128);
    }
    if (len >= 8) {
        out->p2_keys = (uint16_t)payload[6] | ((uint16_t)payload[7] << 8);
    }
    if (len >= 12) {
        out->p2_lx = (int8_t)((int)payload[8]  - 128);
        out->p2_ly = (int8_t)((int)payload[9]  - 128);
        out->p2_rx = (int8_t)((int)payload[10] - 128);
        out->p2_ry = (int8_t)((int)payload[11] - 128);
    }
    return 0;
}
