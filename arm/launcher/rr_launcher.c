/* rr-launcher: Minimal Linux launcher menu + Pocket UART<->uinput bridge for RR Card (RK3566).
 *
 * Usage:
 *   rr-launcher [--uart /dev/ttyS2] [--fb /dev/fb0] [--ports /ports] [--dump-ppm menu.ppm]
 *
 * Operation:
 *   1. Opens UART2 (1 Mbaud 8N1) to Analogue Pocket FPGA (rr_ctrl.v) and /dev/uinput virtual gamepad.
 *   2. Scans /ports/ for *.sh (PortMaster-style scripts + optional <slug>/port.json).
 *   3. Renders a minimal 640x480 retro menu on /dev/fb0 (sent to Pocket via VOP2 BT.1120).
 *   4. When user presses A, releases /dev/fb0 and launches the selected .sh script while keeping
 *      the Pocket UART -> Linux uinput virtual gamepad active.
 *   5. Returns to the menu when the game exits, when Select+Start is held for 1.2s, or when
 *      the Analogue Pocket openFPGA interact menu sends RR_RETURN_MENU.
 */
#define _DEFAULT_SOURCE
#define _POSIX_C_SOURCE 200809L

#include "rrproto.h"
#include "rr_ports.h"
#include "rr_uinput.h"
#include "rr_fb.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/reboot.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t g_quit = 0;
static void on_sig(int s) { (void)s; g_quit = 1; }

static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)ts.tv_nsec / 1000000ULL;
}

static int open_uart(const char *dev) {
    if (!dev || strcmp(dev, "none") == 0) return -1;
    int fd = open(dev, O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (fd < 0) return -1;

    struct termios tio;
    if (tcgetattr(fd, &tio) == 0) {
        tio.c_iflag &= ~(unsigned)(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL | IXON);
        tio.c_oflag &= ~(unsigned)OPOST;
        tio.c_lflag &= ~(unsigned)(ECHO | ECHONL | ICANON | ISIG | IEXTEN);
        tio.c_cflag &= ~(unsigned)(CSIZE | PARENB | CSTOPB);
        tio.c_cflag |= (CS8 | CLOCAL | CREAD);
        cfsetispeed(&tio, B1000000);
        cfsetospeed(&tio, B1000000);
        tcsetattr(fd, TCSANOW, &tio);
    }
    return fd;
}

static uint8_t read_soc_temp_c(void) {
    FILE *f = fopen("/sys/class/thermal/thermal_zone0/temp", "r");
    if (!f) return 0;
    int mc = 0;
    if (fscanf(f, "%d", &mc) != 1) mc = 0;
    fclose(f);
    int c = mc / 1000;
    return (uint8_t)(c < 0 ? 0 : (c > 125 ? 125 : c));
}

static uint8_t read_batt_pct(void) {
    FILE *f = fopen("/sys/class/power_supply/battery/capacity", "r");
    if (!f) return 100;
    int pct = 100;
    if (fscanf(f, "%d", &pct) != 1) pct = 100;
    fclose(f);
    return (uint8_t)(pct < 0 ? 0 : (pct > 100 ? 100 : pct));
}

static void send_frame(int uart_fd, uint8_t cmd, const uint8_t *payload, uint8_t len) {
    if (uart_fd < 0) return;
    uint8_t buf[4 + RR_MAX_PAYLOAD];
    size_t n = rr_encode(buf, cmd, payload, len);
    (void)write(uart_fd, buf, n);
}

static int usb_charger_online(void) {
    FILE *f = fopen("/sys/class/power_supply/rk817-charger/online", "r");
    if (!f) return 0;
    int v = 0;
    if (fscanf(f, "%d", &v) != 1) v = 0;
    fclose(f);
    return v != 0;
}

static void trigger_poweroff(const char *reason, pid_t game_pid) {
    fprintf(stderr, "[rr-launcher] auto-poweroff (%s): shutting down RK3566/RK817 to save battery...\n", reason);
    if (game_pid > 0) rr_port_stop(game_pid);
    sync();
    execl("/sbin/poweroff", "poweroff", (char *)NULL);
    execl("/usr/sbin/poweroff", "poweroff", (char *)NULL);
    reboot(RB_POWER_OFF);
}

int main(int argc, char **argv) {
    const char *uart_dev  = "/dev/ttyS2";
    const char *fb_dev    = "/dev/fb0";
    const char *ports_dir = "/ports";
    const char *dump_ppm  = NULL;
    int         dump_sel  = 0;
    const char *dump_msg  = NULL;
    int         auto_poweroff_s = 15;  /* Auto-poweroff 15s after Pocket core closes (0 = disabled) */

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--uart") == 0 && i + 1 < argc)        uart_dev  = argv[++i];
        else if (strcmp(argv[i], "--fb") == 0 && i + 1 < argc)     fb_dev    = argv[++i];
        else if (strcmp(argv[i], "--ports") == 0 && i + 1 < argc)  ports_dir = argv[++i];
        else if (strcmp(argv[i], "--dump-ppm") == 0 && i + 1 < argc) dump_ppm = argv[++i];
        else if (strcmp(argv[i], "--select") == 0 && i + 1 < argc) dump_sel  = atoi(argv[++i]);
        else if (strcmp(argv[i], "--status") == 0 && i + 1 < argc) dump_msg  = argv[++i];
        else if (strcmp(argv[i], "--auto-poweroff") == 0 && i + 1 < argc) auto_poweroff_s = atoi(argv[++i]);
        else if (strcmp(argv[i], "--help") == 0) {
            printf("Usage: %s [--uart /dev/ttyS2|none] [--fb /dev/fb0] [--ports /ports] [--auto-poweroff SEC] [--dump-ppm out.ppm] [--select N] [--status MSG]\n", argv[0]);
            return 0;
        }
    }

    signal(SIGINT, on_sig);
    signal(SIGTERM, on_sig);

    struct rr_port_list ports;
    rr_ports_scan(ports_dir, &ports);

    struct rr_fb fb;
    rr_fb_open(&fb, fb_dev);

    if (dump_ppm) {
        if (dump_sel < 0 || dump_sel >= ports.count) dump_sel = 0;
        rr_fb_render_menu(&fb, &ports, dump_sel, 0, 1, dump_msg);
        int rc = rr_fb_dump_ppm(&fb, dump_ppm);
        rr_fb_close(&fb);
        return rc == 0 ? 0 : 1;
    }

    int uart_fd = open_uart(uart_dev);
    struct rr_uinput uin;
    rr_uinput_open(&uin);

    struct rr_parser parser;
    memset(&parser, 0, sizeof(parser));

    int selected    = 0;
    int scroll_top  = 0;
    const int vis_rows = 11;
    pid_t game_pid  = -1;
    uint16_t prev_keys = 0;
    uint64_t boot_ms = now_ms();
    uint64_t last_rx_ms = 0;
    uint64_t last_status_ms = 0;
    uint64_t exit_combo_start = 0;
    int need_redraw = 1;
    char status_msg[80] = "";

    fprintf(stderr, "[rr-launcher] started: ports=%s (%d found), uart=%s (fd=%d), fb=%s (fd=%d), uinput=%d, auto_poweroff=%ds\n",
            ports_dir, ports.count, uart_dev, uart_fd, fb_dev, fb.fd, uin.fd, auto_poweroff_s);

    while (!g_quit) {
        uint64_t t = now_ms();
        int pocket_online = (last_rx_ms > 0 && (t - last_rx_ms) < 2500);

        /* Auto-poweroff watchdog: when Pocket core closes or sleeps, shut down RK817 (<50 uA) */
        if (auto_poweroff_s > 0 && uart_fd >= 0 && !usb_charger_online()) {
            if (last_rx_ms > 0 && (t - last_rx_ms) >= (uint64_t)auto_poweroff_s * 1000ULL) {
                trigger_poweroff("Pocket core closed / UART timeout", game_pid);
            } else if (last_rx_ms == 0 && (t - boot_ms) >= 60000ULL) {
                trigger_poweroff("No Pocket host detected for 60s", game_pid);
            }
        }

        /* Reap exited game process */
        if (game_pid > 0) {
            int st = 0;
            pid_t r = waitpid(game_pid, &st, WNOHANG);
            if (r == game_pid) {
                fprintf(stderr, "[rr-launcher] game exited (pid=%d)\n", (int)game_pid);
                game_pid = -1;
                exit_combo_start = 0;
                rr_fb_open(&fb, fb_dev);
                snprintf(status_msg, sizeof(status_msg), "Returned to RR Menu");
                need_redraw = 1;
            }
        }

        /* Send 1 Hz RR_STATUS heartbeat to Pocket */
        if (uart_fd >= 0 && (t - last_status_ms) >= 1000) {
            uint8_t st_pay[3] = {
                (uint8_t)(game_pid > 0 ? RR_STATE_GAME : RR_STATE_MENU),
                read_batt_pct(),
                read_soc_temp_c()
            };
            send_frame(uart_fd, RR_STATUS, st_pay, 3);
            last_status_ms = t;
        }

        if (game_pid <= 0 && need_redraw) {
            rr_fb_render_menu(&fb, &ports, selected, scroll_top, pocket_online,
                              status_msg[0] ? status_msg : NULL);
            need_redraw = 0;
        }

        struct pollfd pfd;
        pfd.fd = uart_fd;
        pfd.events = POLLIN;
        int prc = 0;
        if (uart_fd >= 0) {
            prc = poll(&pfd, 1, 50);
        } else {
            struct timespec ts = { 0, 50000000L };
            nanosleep(&ts, NULL);
        }

        if (prc > 0 && (pfd.revents & POLLIN)) {
            uint8_t rbuf[128];
            ssize_t n = read(uart_fd, rbuf, sizeof(rbuf));
            for (ssize_t i = 0; i < n; i++) {
                int f = rr_feed(&parser, rbuf[i]);
                if (f != 1) continue;
                last_rx_ms = now_ms();

                if (parser.cmd == RR_HELLO) {
                    send_frame(uart_fd, RR_ACK, NULL, 0);
                    need_redraw = 1;
                } else if (parser.cmd == RR_RETURN_MENU) {
                    if (game_pid > 0) {
                        fprintf(stderr, "[rr-launcher] RR_RETURN_MENU received, stopping game\n");
                        rr_port_stop(game_pid);
                        game_pid = -1;
                        rr_fb_open(&fb, fb_dev);
                        snprintf(status_msg, sizeof(status_msg), "Game stopped by Pocket menu");
                        need_redraw = 1;
                    }
                    send_frame(uart_fd, RR_ACK, NULL, 0);
                } else if (parser.cmd == RR_LOAD && parser.len >= 1 && game_pid <= 0) {
                    int idx = parser.buf[0];
                    if (idx < ports.count) {
                        selected = idx;
                        rr_fb_close(&fb);
                        game_pid = rr_port_launch(&ports.items[selected], ports_dir);
                        send_frame(uart_fd, RR_ACK, NULL, 0);
                    }
                } else if (parser.cmd == RR_INPUT) {
                    struct rr_input_state inp;
                    if (rr_decode_input(parser.buf, parser.len, &inp) == 0) {
                        uint16_t k = inp.p1_keys;
                        uint16_t pressed = k & (uint16_t)(~prev_keys);
                        prev_keys = k;

                        if (game_pid > 0) {
                            /* Forward to virtual gamepad */
                            rr_uinput_update(&uin, &inp);

                            /* Hold Select + Start for 1.2s to exit back to menu */
                            if ((k & (RR_BTN_SELECT | RR_BTN_START)) == (RR_BTN_SELECT | RR_BTN_START)) {
                                if (exit_combo_start == 0) exit_combo_start = now_ms();
                                else if (now_ms() - exit_combo_start >= 1200) {
                                    fprintf(stderr, "[rr-launcher] Select+Start hotkey: returning to menu\n");
                                    rr_port_stop(game_pid);
                                    game_pid = -1;
                                    exit_combo_start = 0;
                                    rr_fb_open(&fb, fb_dev);
                                    snprintf(status_msg, sizeof(status_msg), "Exited game");
                                    need_redraw = 1;
                                }
                            } else {
                                exit_combo_start = 0;
                            }
                        } else {
                            /* Menu navigation */
                            if ((pressed & RR_BTN_DOWN) && ports.count > 0) {
                                selected = (selected + 1) % ports.count;
                                if (selected < scroll_top) scroll_top = selected;
                                else if (selected >= scroll_top + vis_rows) scroll_top = selected - vis_rows + 1;
                                status_msg[0] = '\0';
                                need_redraw = 1;
                            } else if ((pressed & RR_BTN_UP) && ports.count > 0) {
                                selected = (selected - 1 + ports.count) % ports.count;
                                if (selected < scroll_top) scroll_top = selected;
                                else if (selected >= scroll_top + vis_rows) scroll_top = selected - vis_rows + 1;
                                status_msg[0] = '\0';
                                need_redraw = 1;
                            } else if (pressed & RR_BTN_START) {
                                rr_ports_scan(ports_dir, &ports);
                                if (selected >= ports.count) selected = 0;
                                scroll_top = 0;
                                snprintf(status_msg, sizeof(status_msg), "Rescanned %s (%d ports)", ports_dir, ports.count);
                                need_redraw = 1;
                            } else if ((pressed & RR_BTN_A) && ports.count > 0) {
                                fprintf(stderr, "[rr-launcher] launching %s\n", ports.items[selected].script_path);
                                rr_fb_close(&fb);
                                game_pid = rr_port_launch(&ports.items[selected], ports_dir);
                                if (game_pid < 0) {
                                    rr_fb_open(&fb, fb_dev);
                                    snprintf(status_msg, sizeof(status_msg), "Failed to launch %s", ports.items[selected].filename);
                                    need_redraw = 1;
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (game_pid > 0) rr_port_stop(game_pid);
    rr_uinput_close(&uin);
    rr_fb_close(&fb);
    if (uart_fd >= 0) close(uart_fd);
    return 0;
}
