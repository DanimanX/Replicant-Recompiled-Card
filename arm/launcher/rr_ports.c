#define _POSIX_C_SOURCE 200809L
#include "rr_ports.h"

#include <ctype.h>
#include <dirent.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Lightweight JSON string field extractor (e.g. "title": "Super Mario 64") */
static int extract_json_str(const char *json, const char *key, char *out, size_t out_sz) {
    char pat[64];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(json, pat);
    if (!p) return -1;
    p += strlen(pat);
    while (*p && (*p == ' ' || *p == '\t' || *p == ':' || *p == '\r' || *p == '\n')) p++;
    if (*p != '"') return -1;
    p++;
    size_t i = 0;
    while (*p && *p != '"' && i + 1 < out_sz) {
        if (*p == '\\' && p[1]) {
            p++;
            if (*p == 'n') out[i++] = ' ';
            else out[i++] = *p;
        } else {
            out[i++] = *p;
        }
        p++;
    }
    out[i] = '\0';
    return i > 0 ? 0 : -1;
}

/* Parse optional # RR_TITLE:, # RR_GENRE:, # RR_DESC: comments from the top of a .sh script */
static void parse_script_comments(const char *path, struct rr_port *port) {
    FILE *f = fopen(path, "r");
    if (!f) return;
    char line[256];
    for (int n = 0; n < 24 && fgets(line, sizeof(line), f); n++) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        const char *v = NULL;
        if ((v = strstr(line, "# RR_TITLE:")) != NULL) {
            v += 11;
            while (*v == ' ' || *v == '\t') v++;
            snprintf(port->title, sizeof(port->title), "%s", v);
        } else if ((v = strstr(line, "# RR_GENRE:")) != NULL) {
            v += 11;
            while (*v == ' ' || *v == '\t') v++;
            snprintf(port->genre, sizeof(port->genre), "%s", v);
        } else if ((v = strstr(line, "# RR_DESC:")) != NULL) {
            v += 10;
            while (*v == ' ' || *v == '\t') v++;
            snprintf(port->desc, sizeof(port->desc), "%s", v);
        }
    }
    fclose(f);
}

/* Try to load PortMaster-style <ports_dir>/<slug>/port.json metadata */
static void try_load_port_json(const char *ports_dir, const char *base_name, struct rr_port *port) {
    char lower[64];
    size_t j = 0;
    for (size_t i = 0; base_name[i] && j + 1 < sizeof(lower); i++) {
        if (isalnum((unsigned char)base_name[i]) || base_name[i] == '_' || base_name[i] == '-')
            lower[j++] = (char)tolower((unsigned char)base_name[i]);
    }
    lower[j] = '\0';

    const char *candidates[2] = { base_name, lower };
    for (int c = 0; c < 2; c++) {
        char jpath[RR_PATH_MAX];
        snprintf(jpath, sizeof(jpath), "%s/%s/port.json", ports_dir, candidates[c]);
        FILE *f = fopen(jpath, "r");
        if (!f) continue;
        char buf[4096];
        size_t n = fread(buf, 1, sizeof(buf) - 1, f);
        buf[n] = '\0';
        fclose(f);
        extract_json_str(buf, "title", port->title, sizeof(port->title));
        extract_json_str(buf, "desc",  port->desc,  sizeof(port->desc));
        if (extract_json_str(buf, "genres", port->genre, sizeof(port->genre)) != 0)
            extract_json_str(buf, "genre", port->genre, sizeof(port->genre));
        return;
    }
}

static int cmp_ports(const void *a, const void *b) {
    const struct rr_port *pa = (const struct rr_port *)a;
    const struct rr_port *pb = (const struct rr_port *)b;
    return strcmp(pa->title, pb->title);
}

int rr_ports_scan(const char *ports_dir, struct rr_port_list *list) {
    if (!ports_dir || !list) return -1;
    memset(list, 0, sizeof(*list));

    DIR *d = opendir(ports_dir);
    if (!d) return -1;

    struct dirent *ent;
    while ((ent = readdir(d)) != NULL && list->count < RR_MAX_PORTS) {
        const char *name = ent->d_name;
        if (name[0] == '.') continue;
        size_t len = strlen(name);
        if (len < 4 || strcmp(name + len - 3, ".sh") != 0) continue;

        char full[RR_PATH_MAX];
        snprintf(full, sizeof(full), "%s/%s", ports_dir, name);
        struct stat st;
        if (stat(full, &st) != 0 || !S_ISREG(st.st_mode)) continue;

        struct rr_port *p = &list->items[list->count++];
        memset(p, 0, sizeof(*p));
        snprintf(p->script_path, sizeof(p->script_path), "%s", full);
        snprintf(p->filename, sizeof(p->filename), "%s", name);

        /* Default title = filename without .sh */
        char base[64];
        size_t blen = len - 3;
        if (blen >= sizeof(base)) blen = sizeof(base) - 1;
        memcpy(base, name, blen);
        base[blen] = '\0';
        snprintf(p->title, sizeof(p->title), "%s", base);
        snprintf(p->genre, sizeof(p->genre), "Recompiled Port");
        snprintf(p->desc,  sizeof(p->desc),  "PortMaster-style launcher script (%s)", name);

        /* Override with port.json and/or # RR_* script headers */
        try_load_port_json(ports_dir, base, p);
        parse_script_comments(full, p);
    }
    closedir(d);

    if (list->count > 1)
        qsort(list->items, (size_t)list->count, sizeof(struct rr_port), cmp_ports);
    return list->count;
}

pid_t rr_port_launch(const struct rr_port *port, const char *ports_dir) {
    if (!port) return -1;
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid == 0) {
        setsid();
        setenv("RR_CARD", "1", 1);
        setenv("RR_PORTS_DIR", ports_dir, 1);
        setenv("controlfolder", ports_dir, 1);
        setenv("directory", ports_dir, 1);
        setenv("SDL_AUDIODRIVER", "alsa", 0);
        setenv("SDL_VIDEODRIVER", "kmsdrm", 0);
        setenv("SDL_GAMECONTROLLERCONFIG",
               "030000006b1d00005252000001000000,Analogue Pocket RR Controller,"
               "a:b1,b:b0,x:b3,y:b2,back:b8,start:b9,leftshoulder:b4,rightshoulder:b5,"
               "lefttrigger:b6,righttrigger:b7,dpup:b12,dpdown:b13,dpleft:b14,dpright:b15,"
               "leftx:a0,lefty:a1,rightx:a2,righty:a3,platform:Linux,", 0);

        execl("/bin/sh", "sh", port->script_path, (char *)NULL);
        _exit(127);
    }
    return pid;
}

void rr_port_stop(pid_t pid) {
    if (pid <= 0) return;
    kill(-pid, SIGTERM);
    for (int i = 0; i < 15; i++) {
        int st = 0;
        if (waitpid(pid, &st, WNOHANG) == pid) return;
        struct timespec ts = { 0, 100000000L };
        nanosleep(&ts, NULL);
    }
    kill(-pid, SIGKILL);
    waitpid(pid, NULL, 0);
}
