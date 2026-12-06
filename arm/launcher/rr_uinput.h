/* Linux uinput virtual gamepad exposing Analogue Pocket buttons to recompiled games */
#ifndef RR_UINPUT_H
#define RR_UINPUT_H

#include "rrproto.h"

struct rr_uinput {
    int fd;
};

int  rr_uinput_open(struct rr_uinput *u);
void rr_uinput_update(struct rr_uinput *u, const struct rr_input_state *st);
void rr_uinput_close(struct rr_uinput *u);

#endif
