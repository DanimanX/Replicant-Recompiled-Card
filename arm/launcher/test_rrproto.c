#include <stdio.h>
#include <string.h>
#include "rrproto.h"
int main(void) {
    uint8_t f[64], pl[3] = {0x12, 0x34, 0x56}; struct rr_parser p; memset(&p, 0, sizeof p);
    size_t n = rr_encode(f, RR_INPUT, pl, 3); int got = 0, bad = 0;
    for (size_t i = 0; i < n; i++) if (rr_feed(&p, f[i]) == 1) got++;
    int ok1 = got == 1 && p.cmd == RR_INPUT && p.len == 3 && !memcmp(p.buf, pl, 3);
    f[4] ^= 0x01; memset(&p, 0, sizeof p);                       /* corrupt one payload byte */
    for (size_t i = 0; i < n; i++) if (rr_feed(&p, f[i]) == -1) bad++;
    int ok2 = bad == 1;
    n = rr_encode(f, RR_HELLO, NULL, 0); memset(&p, 0, sizeof p); got = 0;   /* empty payload, with garbage before the SOF */
    rr_feed(&p, 0x00); rr_feed(&p, 0xFF);
    for (size_t i = 0; i < n; i++) if (rr_feed(&p, f[i]) == 1) got++;
    int ok3 = got == 1 && p.cmd == RR_HELLO;
    printf("%s: roundtrip=%d crc_error=%d empty=%d\n", (ok1 && ok2 && ok3) ? "PASS" : "FAIL", ok1, ok2, ok3);
    return !(ok1 && ok2 && ok3);
}
