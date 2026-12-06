CC      ?= gcc
CFLAGS  ?= -O2 -Wall -Wextra -std=c11
LDFLAGS ?=

SRCS = rr_launcher.c rrproto.c rr_ports.c rr_uinput.c rr_fb.c

.PHONY: all test clean

all: rr-launcher

rr-launcher: $(SRCS) rrproto.h rr_ports.h rr_uinput.h rr_fb.h
	$(CC) $(CFLAGS) -o $@ $(SRCS) $(LDFLAGS)

test_rrproto: test_rrproto.c rrproto.c rrproto.h
	$(CC) $(CFLAGS) -o $@ test_rrproto.c rrproto.c

test_launcher: test_launcher.c rrproto.c rr_ports.c rr_fb.c rrproto.h rr_ports.h rr_fb.h
	$(CC) $(CFLAGS) -o $@ test_launcher.c rrproto.c rr_ports.c rr_fb.c

test: test_rrproto test_launcher rr-launcher
	./test_rrproto
	./test_launcher

clean:
	rm -f rr-launcher test_rrproto test_launcher /tmp/rr_test_menu.ppm
