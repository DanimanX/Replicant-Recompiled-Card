/* PortMaster-compatible .sh port scanner & process runner for RR Card */
#ifndef RR_PORTS_H
#define RR_PORTS_H

#include <sys/types.h>

#define RR_MAX_PORTS 128
#define RR_PATH_MAX  256

struct rr_port {
    char title[64];
    char genre[32];
    char desc[160];
    char script_path[RR_PATH_MAX];
    char filename[64];
};

struct rr_port_list {
    struct rr_port items[RR_MAX_PORTS];
    int count;
};

/* Scan ports_dir for *.sh PortMaster-style launchers and optional port.json metadata. */
int rr_ports_scan(const char *ports_dir, struct rr_port_list *list);

/* Launch a port script in its own process group. Returns child PID (>0) or -1 on error. */
pid_t rr_port_launch(const struct rr_port *port, const char *ports_dir);

/* Cleanly terminate a running port process group (SIGTERM -> wait -> SIGKILL). */
void rr_port_stop(pid_t pid);

#endif
