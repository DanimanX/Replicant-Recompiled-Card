/* RR card <-> Pocket UART protocol (draft v0): 8N1, 1 Mbaud.
 * frame = 0xA5, cmd, len, payload[len], crc8   (crc8 poly 0x07 over cmd,len,payload)
 * Pocket -> card: HELLO, INPUT(state), LOAD(game id), STATUS_REQ      card -> Pocket: ACK, STATUS */
#ifndef RRPROTO_H
#define RRPROTO_H
#include <stdint.h>
#include <stddef.h>

#define RR_SOF 0xA5
#define RR_MAX_PAYLOAD 32
enum rr_cmd { RR_HELLO = 1, RR_INPUT = 2, RR_LOAD = 3, RR_STATUS_REQ = 4, RR_ACK = 0x80, RR_STATUS = 0x81 };

uint8_t rr_crc8(const uint8_t *p, size_t n);
size_t rr_encode(uint8_t *out, uint8_t cmd, const uint8_t *payload, uint8_t len);   /* returns frame size */

struct rr_parser { int st; uint8_t cmd, len, n, buf[RR_MAX_PAYLOAD], crc; };
/* feed one byte; returns 1 when a full valid frame is in p->cmd / p->buf / p->len, 0 otherwise, -1 on CRC error */
int rr_feed(struct rr_parser *p, uint8_t b);
#endif
