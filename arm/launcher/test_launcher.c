#define _POSIX_C_SOURCE 200809L
#include "rrproto.h"
#include "rr_ports.h"
#include "rr_fb.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

static void test_input_decode(void) {
    uint8_t pay[12] = {
        0x11, 0xC0,             /* P1: UP | A | SELECT | START */
        128, 0, 255, 128,       /* P1 sticks */
        0x02, 0x00,             /* P2: DOWN */
        128, 128, 128, 128
    };
    uint8_t frame[32];
    size_t n = rr_encode(frame, RR_INPUT, pay, 12);
    assert(n == 16);

    struct rr_parser p;
    memset(&p, 0, sizeof(p));
    int rc = 0;
    for (size_t i = 0; i < n; i++) rc = rr_feed(&p, frame[i]);
    assert(rc == 1);
    assert(p.cmd == RR_INPUT);
    assert(p.len == 12);

    struct rr_input_state st;
    assert(rr_decode_input(p.buf, p.len, &st) == 0);
    assert(st.p1_keys == (RR_BTN_UP | RR_BTN_A | RR_BTN_SELECT | RR_BTN_START));
    assert(st.p1_lx == 0 && st.p1_ly == -128 && st.p1_rx == 127 && st.p1_ry == 0);
    assert(st.p2_keys == RR_BTN_DOWN);
}

static void test_ports_and_menu(void) {
    char tmpdir[] = "/tmp/rr_ports_test_XXXXXX";
    assert(mkdtemp(tmpdir) != NULL);

    /* Create PortMaster-style game 1 with port.json */
    char sub[256], path[512];
    snprintf(sub, sizeof(sub), "%s/sm64", tmpdir);
    assert(mkdir(sub, 0755) == 0);

    snprintf(path, sizeof(path), "%s/port.json", sub);
    FILE *f = fopen(path, "w");
    assert(f != NULL);
    fprintf(f, "{\n  \"title\": \"Super Mario 64 (ARM64)\",\n  \"desc\": \"Native ARM64 recompiled port with Mali-G52 GLES.\",\n  \"genre\": \"Platformer\"\n}\n");
    fclose(f);

    snprintf(path, sizeof(path), "%s/SM64.sh", tmpdir);
    f = fopen(path, "w");
    assert(f != NULL);
    fprintf(f, "#!/bin/sh\necho \"LAUNCHED:$RR_CARD:$controlfolder\" > \"%s/ran.txt\"\n", tmpdir);
    fclose(f);
    chmod(path, 0755);

    /* Create game 2 with inline # RR_* headers */
    snprintf(path, sizeof(path), "%s/DaytonaRecomp.sh", tmpdir);
    f = fopen(path, "w");
    assert(f != NULL);
    fprintf(f, "#!/bin/sh\n# RR_TITLE: Daytona Arcade Recomp\n# RR_GENRE: Racing\n# RR_DESC: Static recompilation running on RK3566.\nexit 0\n");
    fclose(f);
    chmod(path, 0755);

    struct rr_port_list list;
    int count = rr_ports_scan(tmpdir, &list);
    assert(count == 2);
    assert(strcmp(list.items[0].title, "Daytona Arcade Recomp") == 0);
    assert(strcmp(list.items[0].genre, "Racing") == 0);
    assert(strcmp(list.items[1].title, "Super Mario 64 (ARM64)") == 0);
    assert(strcmp(list.items[1].genre, "Platformer") == 0);

    /* Render menu to backbuf and dump PPM */
    struct rr_fb fb;
    memset(&fb, 0, sizeof(fb));
    fb.fd = -1;
    rr_fb_render_menu(&fb, &list, 1, 0, 1, NULL);
    assert(rr_fb_dump_ppm(&fb, "/tmp/rr_test_menu.ppm") == 0);

    /* Launch SM64.sh and verify PortMaster env vars */
    pid_t pid = rr_port_launch(&list.items[1], tmpdir);
    assert(pid > 0);
    int wstatus = 0;
    assert(waitpid(pid, &wstatus, 0) == pid);
    assert(WIFEXITED(wstatus) && WEXITSTATUS(wstatus) == 0);

    snprintf(path, sizeof(path), "%s/ran.txt", tmpdir);
    f = fopen(path, "r");
    assert(f != NULL);
    char line[256] = "";
    assert(fgets(line, sizeof(line), f) != NULL);
    fclose(f);
    assert(strstr(line, "LAUNCHED:1:") != NULL);

    /* Cleanup */
    char cmd[300];
    snprintf(cmd, sizeof(cmd), "rm -rf \"%s\"", tmpdir);
    (void)system(cmd);
}

int main(void) {
    test_input_decode();
    test_ports_and_menu();
    puts("test_launcher: PASS (protocol, PortMaster .sh scanner/runner, 640x480 menu render)");
    return 0;
}
