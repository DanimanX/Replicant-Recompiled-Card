/* RR card <-> Pocket UART protocol (v1): 8N1, 1 Mbaud.
 * frame = 0xA5, cmd, len, payload[len], crc8   (crc8 poly 0x07 over cmd,len,payload)
 * Pocket -> card: HELLO, INPUT(state), LOAD(game id), STATUS_REQ, RETURN_MENU
 * card -> Pocket: ACK, STATUS */
#ifndef RRPROTO_H
#define RRPROTO_H
#include <stdint.h>
#include <stddef.h>

#define RR_SOF 0xA5
#define RR_MAX_PAYLOAD 32

enum rr_cmd {
    RR_HELLO       = 1,
    RR_INPUT       = 2,
    RR_LOAD        = 3,
    RR_STATUS_REQ  = 4,
    RR_RETURN_MENU = 5,
    RR_ACK         = 0x80,
    RR_STATUS      = 0x81
};

enum rr_card_state {
    RR_STATE_BOOTING = 0,
    RR_STATE_MENU    = 1,
    RR_STATE_GAME    = 2
};

/* Analogue Pocket APF cont1_key[15:0] bit positions */
#define RR_BTN_UP     (1u << 0)
#define RR_BTN_DOWN   (1u << 1)
#define RR_BTN_LEFT   (1u << 2)
#define RR_BTN_RIGHT  (1u << 3)
#define RR_BTN_A      (1u << 4)
#define RR_BTN_B      (1u << 5)
#define RR_BTN_X      (1u << 6)
#define RR_BTN_Y      (1u << 7)
#define RR_BTN_L1     (1u << 8)
#define RR_BTN_R1     (1u << 9)
#define RR_BTN_L2     (1u << 10)
#define RR_BTN_R2     (1u << 11)
#define RR_BTN_L3     (1u << 12)
#define RR_BTN_R3     (1u << 13)
#define RR_BTN_SELECT (1u << 14)
#define RR_BTN_START  (1u << 15)

struct rr_input_state {
    uint16_t p1_keys;
    int8_t   p1_lx, p1_ly, p1_rx, p1_ry;
    uint16_t p2_keys;
    int8_t   p2_lx, p2_ly, p2_rx, p2_ry;
};

uint8_t rr_crc8(const uint8_t *p, size_t n);
size_t rr_encode(uint8_t *out, uint8_t cmd, const uint8_t *payload, uint8_t len);   /* returns frame size */

struct rr_parser { int st; uint8_t cmd, len, n, buf[RR_MAX_PAYLOAD], crc; };
/* feed one byte; returns 1 when a full valid frame is in p->cmd / p->buf / p->len, 0 otherwise, -1 on CRC error */
int rr_feed(struct rr_parser *p, uint8_t b);

/* Decode a 12-byte RR_INPUT payload (or 2-byte minimal payload) into struct rr_input_state. Returns 0 on success. */
int rr_decode_input(const uint8_t *payload, uint8_t len, struct rr_input_state *out);

#endif
