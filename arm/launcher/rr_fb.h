/* Minimal 640x480 framebuffer/software menu renderer for RR Card */
#ifndef RR_FB_HEADER_H
#define RR_FB_HEADER_H

#include <stdint.h>
#include "rr_ports.h"

#define RR_FB_W 640
#define RR_FB_H 480

struct rr_fb {
    int       fd;
    uint32_t *fb_mmap;
    size_t    fb_size;
    int       fb_w, fb_h, fb_stride_px, fb_bpp;
    uint32_t  backbuf[RR_FB_W * RR_FB_H];
};

/* Open /dev/fb0 (returns 0 on success, -1 if unavailable; backbuf still works for PPM/testing). */
int  rr_fb_open(struct rr_fb *fb, const char *dev);
void rr_fb_close(struct rr_fb *fb);

/* Render the PortMaster-style game selection menu into backbuf and flush to /dev/fb0 if open. */
void rr_fb_render_menu(struct rr_fb *fb,
                       const struct rr_port_list *ports,
                       int selected,
                       int scroll_top,
                       int pocket_online,
                       const char *status_msg);

/* Save current backbuf as a binary PPM image (useful for host verification & screenshots). */
int  rr_fb_dump_ppm(const struct rr_fb *fb, const char *path);

#endif
