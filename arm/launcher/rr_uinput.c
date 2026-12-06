#include "rr_uinput.h"

#include <fcntl.h>
#include <linux/uinput.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

static void emit(int fd, uint16_t type, uint16_t code, int32_t val) {
    struct input_event ev;
    memset(&ev, 0, sizeof(ev));
    ev.type  = type;
    ev.code  = code;
    ev.value = val;
    (void)write(fd, &ev, sizeof(ev));
}

int rr_uinput_open(struct rr_uinput *u) {
    u->fd = -1;
    int fd = open("/dev/uinput", O_WRONLY | O_NONBLOCK);
    if (fd < 0) return -1;

    ioctl(fd, UI_SET_EVBIT, EV_KEY);
    ioctl(fd, UI_SET_EVBIT, EV_ABS);

    static const int btns[] = {
        BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST,
        BTN_TL, BTN_TR, BTN_TL2, BTN_TR2,
        BTN_SELECT, BTN_START, BTN_THUMBL, BTN_THUMBR,
        BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT
    };
    for (size_t i = 0; i < sizeof(btns) / sizeof(btns[0]); i++)
        ioctl(fd, UI_SET_KEYBIT, btns[i]);

    static const int axes[] = { ABS_X, ABS_Y, ABS_RX, ABS_RY };
    for (size_t i = 0; i < sizeof(axes) / sizeof(axes[0]); i++) {
        ioctl(fd, UI_SET_ABSBIT, axes[i]);
        struct uinput_abs_setup abs_cfg;
        memset(&abs_cfg, 0, sizeof(abs_cfg));
        abs_cfg.code = (uint16_t)axes[i];
        abs_cfg.absinfo.minimum = -128;
        abs_cfg.absinfo.maximum = 127;
        abs_cfg.absinfo.flat    = 4;
        ioctl(fd, UI_ABS_SETUP, &abs_cfg);
    }

    struct uinput_setup usetup;
    memset(&usetup, 0, sizeof(usetup));
    usetup.id.bustype = BUS_USB;
    usetup.id.vendor  = 0x1D6B;
    usetup.id.product = 0x5252;
    usetup.id.version = 1;
    strncpy(usetup.name, "Analogue Pocket RR Controller", UINPUT_MAX_NAME_SIZE - 1);

    if (ioctl(fd, UI_DEV_SETUP, &usetup) < 0 || ioctl(fd, UI_DEV_CREATE) < 0) {
        close(fd);
        return -1;
    }

    u->fd = fd;
    return 0;
}

void rr_uinput_update(struct rr_uinput *u, const struct rr_input_state *st) {
    if (!u || u->fd < 0 || !st) return;
    uint16_t k = st->p1_keys;

    emit(u->fd, EV_KEY, BTN_DPAD_UP,    (k & RR_BTN_UP)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_DPAD_DOWN,  (k & RR_BTN_DOWN)   ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_DPAD_LEFT,  (k & RR_BTN_LEFT)   ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_DPAD_RIGHT, (k & RR_BTN_RIGHT)  ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_EAST,       (k & RR_BTN_A)      ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_SOUTH,      (k & RR_BTN_B)      ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_NORTH,      (k & RR_BTN_X)      ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_WEST,       (k & RR_BTN_Y)      ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_TL,         (k & RR_BTN_L1)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_TR,         (k & RR_BTN_R1)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_TL2,        (k & RR_BTN_L2)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_TR2,        (k & RR_BTN_R2)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_THUMBL,     (k & RR_BTN_L3)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_THUMBR,     (k & RR_BTN_R3)     ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_SELECT,     (k & RR_BTN_SELECT) ? 1 : 0);
    emit(u->fd, EV_KEY, BTN_START,      (k & RR_BTN_START)  ? 1 : 0);

    emit(u->fd, EV_ABS, ABS_X,  st->p1_lx);
    emit(u->fd, EV_ABS, ABS_Y,  st->p1_ly);
    emit(u->fd, EV_ABS, ABS_RX, st->p1_rx);
    emit(u->fd, EV_ABS, ABS_RY, st->p1_ry);
    emit(u->fd, EV_SYN, SYN_REPORT, 0);
}

void rr_uinput_close(struct rr_uinput *u) {
    if (!u || u->fd < 0) return;
    ioctl(u->fd, UI_DEV_DESTROY);
    close(u->fd);
    u->fd = -1;
}
