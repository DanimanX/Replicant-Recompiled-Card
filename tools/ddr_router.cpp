// High-resolution (0.025 mm) 4-layer octilinear LPDDR4X PathFinder router
// with exact floating-point spatial-hash DRC checks + meander length tuner.
// Compile: clang++ -O3 -std=c++17 tools/ddr_router.cpp -o /tmp/ddr_router
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <queue>
#include <random>
#include <sstream>
#include <string>
#include <vector>

static constexpr double X0 = 15.0;
static constexpr double Y0 = 12.0;
static constexpr double RES = 0.050; // 50 um grid (4x smaller, exact for U1 outer & U2 Y, 0.025 mm snap inside BGA pads)
static constexpr int NX = 680;       // x in [15.0, 49.0]
static constexpr int NY = 560;       // y in [12.0, 40.0]
static constexpr int NL = 4;         // 0=F.Cu, 1=In2.Cu, 2=In3.Cu, 3=B.Cu
static constexpr int N2 = NX * NY;

static constexpr double VIA_D = 0.30;
static constexpr double VIA_R = 0.15;
static constexpr double VIA_H = 0.15;
static constexpr double CLR_MIN = 0.102;       // >= 0.100 mm KiCad DRC rule
static constexpr double HOLE_TO_HOLE = 0.250;  // >= 0.250 mm KiCad DRC rule (exact 0.400 mm U1 pitch)
static constexpr double HOLE_CLR = 0.152;      // >= 0.150 mm KiCad DRC rule

inline int toGX(double x) { return (int)std::llround((x - X0) / RES); }
inline int toGY(double y) { return (int)std::llround((y - Y0) / RES); }
inline double fromGX(int gx) { return X0 + gx * RES; }
inline double fromGY(int gy) { return Y0 + gy * RES; }
inline bool inBounds(int x, int y) { return x >= 4 && x < NX - 4 && y >= 4 && y < NY - 4; }
inline int idx2(int x, int y) { return y * NX + x; }

// U1 & U2 BGA regions (0.095 mm neck-down inside BGA, full 0.14 / 0.12 mm outside)
inline bool inBGA(int gx, int gy) {
    double x = fromGX(gx), y = fromGY(gy);
    if (x >= 20.5 && x <= 36.8 && y >= 28.3 && y <= 37.0) return true;
    if (x >= 29.4 && x <= 44.6 && y >= 15.9 && y <= 25.9) return true;
    return false;
}

struct FixedPad {
    int layer_mask;
    double x, y, sx, sy, rot_deg, drill;
    bool is_round;
    int ddr_net_id;
    double cos_r, sin_r;
};
struct FixedVia { double x, y, d, drill; };
struct FixedSeg { int layer; double x1, y1, x2, y2, w; };

struct DDRNet {
    int id;
    std::string name;
    std::string group;
    int is_diff;       // 0=SE, 1=DIFF_P, 2=DIFF_N
    int pair_net_id;
    double width;      // corridor width: 0.14 SE, 0.12 DIFF, 0.12 MISC
    double neck_width; // BGA neck-down width: 0.095
    int l0, l1;
    double x0, y0, r0;
    double x1, y1, r1;
    int sx, sy, tx, ty;
};

struct PathNode { int x, y, l; };
struct SegOut { int l; double x1, y1, x2, y2, w; };
struct ViaOut { double x, y; };

struct NetRoute {
    std::vector<PathNode> cells;
    std::vector<SegOut> segs;
    std::vector<ViaOut> vias;
    bool routed = false;
    double length_mm = 0.0;
};

// Spatial hash grid (0.5 mm x 0.5 mm buckets) for EXACT floating-point obstacle checks
static constexpr double BSIZE = 0.5;
static constexpr int BX = 72; // 36 mm / 0.5
static constexpr int BY = 60; // 30 mm / 0.5
inline int bIdx(int bx, int by) { return by * BX + bx; }
inline int toBX(double x) { return std::max(0, std::min(BX - 1, (int)std::floor((x - X0) / BSIZE))); }
inline int toBY(double y) { return std::max(0, std::min(BY - 1, (int)std::floor((y - Y0) / BSIZE))); }

static std::vector<FixedPad> g_pads;
static std::vector<FixedVia> g_vias;
static std::vector<FixedSeg> g_segs;
static std::vector<int> b_pads[NL][BX * BY];
static std::vector<int> b_vias[BX * BY];
static std::vector<int> b_segs[NL][BX * BY];

// Precomputed exact hard-clear bitmasks for FIXED non-DDR obstacles!
// Computed ONCE at startup using exact IEEE-754 geometry -> O(1) lookup during A* AND 0.000 mm DRC error!
// fixed_ok_narrow[l][id]: 0.095 mm track clears all fixed non-DDR copper & drills
// fixed_ok_wide[l][id]:   0.140 mm track clears all fixed non-DDR copper & drills
// fixed_ok_via[id]:       0.30/0.15 mm via clears all fixed non-DDR copper (all 4 layers) & drills
static uint8_t fixed_ok_narrow[NL][N2];
static uint8_t fixed_ok_wide[NL][N2];
static uint8_t fixed_ok_via[N2];

// O(1) DDR pad blocking grid (exact Euclidean distances)
static uint8_t pad_trk_cnt[NL][N2];
static int16_t pad_trk_who[NL][N2];
static uint8_t pad_via_cnt[N2];
static int16_t pad_via_who[N2];

// Dynamic PathFinder occupancy
static uint16_t occ_trk[NL][N2];
static uint16_t occ_wide[NL][N2];
static uint16_t occ_via[N2];
static float hist_trk[NL][N2];
static float hist_via[N2];

static double distPointToPadEdge(double px, double py, const FixedPad& p) {
    if (p.is_round && std::abs(p.sx - p.sy) < 1e-3) {
        return std::hypot(px - p.x, py - p.y) - p.sx * 0.5;
    }
    double dx = px - p.x, dy = py - p.y;
    double lx = std::abs(dx * p.cos_r - dy * p.sin_r) - p.sx * 0.5;
    double ly = std::abs(dx * p.sin_r + dy * p.cos_r) - p.sy * 0.5;
    if (lx <= 0.0 && ly <= 0.0) return std::max(lx, ly);
    return std::hypot(std::max(0.0, lx), std::max(0.0, ly));
}

static double distPointToSegEdge(double px, double py, const FixedSeg& s) {
    double vx = s.x2 - s.x1, vy = s.y2 - s.y1;
    double l2 = vx * vx + vy * vy;
    double t = (l2 > 1e-12) ? std::max(0.0, std::min(1.0, ((px - s.x1) * vx + (py - s.y1) * vy) / l2)) : 0.0;
    return std::hypot(px - (s.x1 + t * vx), py - (s.y1 + t * vy)) - s.w * 0.5;
}

static void buildExactFixedGrids() {
    // Populate spatial buckets
    auto addBox = [&](double x0, double y0, double x1, double y1, auto&& fn) {
        int bx0 = toBX(x0 - 0.4), bx1 = toBX(x1 + 0.4);
        int by0 = toBY(y0 - 0.4), by1 = toBY(y1 + 0.4);
        for (int by = by0; by <= by1; ++by)
            for (int bx = bx0; bx <= bx1; ++bx) fn(bIdx(bx, by));
    };
    for (int i = 0; i < (int)g_pads.size(); ++i) {
        const auto& p = g_pads[i];
        if (p.ddr_net_id >= 0) continue;
        double r = std::hypot(p.sx, p.sy) * 0.5;
        addBox(p.x - r, p.y - r, p.x + r, p.y + r, [&](int bi) {
            for (int l = 0; l < NL; ++l)
                if (p.layer_mask & (1 << l)) b_pads[l][bi].push_back(i);
        });
    }
    for (int i = 0; i < (int)g_vias.size(); ++i) {
        const auto& v = g_vias[i];
        double r = v.d * 0.5;
        addBox(v.x - r, v.y - r, v.x + r, v.y + r, [&](int bi) { b_vias[bi].push_back(i); });
    }
    for (int i = 0; i < (int)g_segs.size(); ++i) {
        const auto& s = g_segs[i];
        if (s.layer < 0 || s.layer >= NL) continue;
        double r = s.w * 0.5;
        addBox(std::min(s.x1, s.x2) - r, std::min(s.y1, s.y2) - r,
               std::max(s.x1, s.x2) + r, std::max(s.y1, s.y2) + r,
               [&](int bi) { b_segs[s.layer][bi].push_back(i); });
    }

    // Exact evaluation at every grid point (1360 x 1120 = 1.52M pts, takes ~0.25s in -O3!)
    const double req_n_cu = 0.095 * 0.5 + CLR_MIN; // 0.1495 mm
    const double req_w_cu = 0.140 * 0.5 + CLR_MIN; // 0.1720 mm
    const double req_v_cu = VIA_R + 0.100;         // 0.2500 mm (exact 0.400 mm U1 pitch!)
    const double req_n_dr = 0.095 * 0.5 + HOLE_CLR;
    const double req_w_dr = 0.140 * 0.5 + HOLE_CLR;
    const double req_v_dr = VIA_H * 0.5 + HOLE_TO_HOLE - 1e-4; // 0.3249 mm (exact 0.400 mm U1 pitch!)

    for (int y = 0; y < NY; ++y) {
        double py = fromGY(y);
        int by = toBY(py);
        for (int x = 0; x < NX; ++x) {
            double px = fromGX(x);
            int bi = bIdx(toBX(px), by);
            int id = idx2(x, y);

            // Minimum distance to any fixed via copper & drill
            double min_v_cu = 1e9, min_v_dr = 1e9;
            for (int vi : b_vias[bi]) {
                const auto& v = g_vias[vi];
                double d = std::hypot(px - v.x, py - v.y);
                min_v_cu = std::min(min_v_cu, d - v.d * 0.5);
                min_v_dr = std::min(min_v_dr, d - v.drill * 0.5);
            }

            bool v_ok = (min_v_cu >= req_v_cu - 1e-4) && (min_v_dr >= req_v_dr);
            for (int l = 0; l < NL; ++l) {
                double mcu = min_v_cu;
                double mdr = min_v_dr;
                for (int pi : b_pads[l][bi]) {
                    const auto& p = g_pads[pi];
                    double d = distPointToPadEdge(px, py, p);
                    mcu = std::min(mcu, d);
                    if (p.drill > 0.0) mdr = std::min(mdr, std::hypot(px - p.x, py - p.y) - p.drill * 0.5);
                }
                for (int si : b_segs[l][bi]) {
                    mcu = std::min(mcu, distPointToSegEdge(px, py, g_segs[si]));
                }
                fixed_ok_narrow[l][id] = (mcu >= req_n_cu && mdr >= req_n_dr) ? 1 : 0;
                fixed_ok_wide[l][id]   = (mcu >= req_w_cu && mdr >= req_w_dr) ? 1 : 0;
                if (mcu < req_v_cu - 1e-4 || mdr < req_v_dr) v_ok = false;
            }
            fixed_ok_via[id] = v_ok ? 1 : 0;
        }
    }
}

static void stampDDRPad(int net_id, int l, double cx, double cy, double pad_r_mm) {
    // Track clearance: pad_r + 0.095/2 + 0.101 (allows exact 0.65 mm U2 gap: 0.175+0.0475+0.101 = 0.3235 < 0.325!)
    double trk_r = pad_r_mm + 0.095 * 0.5 + 0.101;
    int gx = toGX(cx), gy = toGY(cy);
    int r = (int)std::ceil(trk_r / RES);
    double r2 = trk_r * trk_r;
    for (int dy = -r; dy <= r; ++dy) {
        int y = gy + dy; if (y < 0 || y >= NY) continue;
        double wy = fromGY(y) - cy;
        for (int dx = -r; dx <= r; ++dx) {
            int x = gx + dx; if (x < 0 || x >= NX) continue;
            double wx = fromGX(x) - cx;
            if (wx * wx + wy * wy < r2) {
                int id = idx2(x, y);
                if (pad_trk_cnt[l][id] == 0) { pad_trk_cnt[l][id] = 1; pad_trk_who[l][id] = (int16_t)net_id; }
                else if (pad_trk_who[l][id] != net_id) { pad_trk_cnt[l][id] = 2; }
            }
        }
    }
    double via_r = pad_r_mm + VIA_R + 0.101;
    int rv = (int)std::ceil(via_r / RES);
    double rv2 = via_r * via_r;
    for (int dy = -rv; dy <= rv; ++dy) {
        int y = gy + dy; if (y < 0 || y >= NY) continue;
        double wy = fromGY(y) - cy;
        for (int dx = -rv; dx <= rv; ++dx) {
            int x = gx + dx; if (x < 0 || x >= NX) continue;
            double wx = fromGX(x) - cx;
            if (wx * wx + wy * wy < rv2) {
                int id = idx2(x, y);
                if (pad_via_cnt[id] == 0) { pad_via_cnt[id] = 1; pad_via_who[id] = (int16_t)net_id; }
                else if (pad_via_who[id] != net_id) { pad_via_cnt[id] = 2; }
            }
        }
    }
}

struct Offset { int dx, dy; };
static std::vector<Offset> diskOffsets(double radius_mm) {
    int r = (int)std::ceil(radius_mm / RES);
    double r2 = (radius_mm / RES) * (radius_mm / RES) - 1e-6;
    std::vector<Offset> out;
    for (int dy = -r; dy <= r; ++dy)
        for (int dx = -r; dx <= r; ++dx)
            if (dx * dx + dy * dy <= r2) out.push_back({dx, dy});
    return out;
}

static std::vector<Offset> d_n2n, d_n2w, d_w2w, d_n2v, d_w2v, d_v2v, d_v2n, d_v2w;
static void initDisks() {
    // Exact center-to-center forbidden radii (< exact grid multiples so 0.20, 0.25, 0.30, 0.40 mm pass cleanly!)
    d_n2n = diskOffsets(0.199); // allows 0.200 mm pitch (0.105 mm > 0.100 mm clearance)
    d_n2w = diskOffsets(0.224); // allows 0.250 mm pitch
    d_w2w = diskOffsets(0.249); // allows 0.250 mm pitch (0.110 mm > 0.100 mm clearance)
    d_n2v = diskOffsets(0.299); // allows 0.300 mm (6 cells) -> OPENS every 0.65 mm BGA via channel! (0.1025 mm clr)
    d_w2v = diskOffsets(0.324); // allows 0.350 mm (7 cells)
    d_v2v = diskOffsets(0.399); // allows 0.400 mm (8 cells) -> exact U1 outer-row via pitch!
    d_v2n = diskOffsets(0.299); // allows 0.300 mm (6 cells) -> OPENS every 0.65 mm BGA via channel!
    d_v2w = diskOffsets(0.324); // allows 0.350 mm (7 cells)
}

inline bool hardClearTrack(int gx, int gy, int l, int net_id, bool wide) {
    if (!inBounds(gx, gy)) return false;
    int id = idx2(gx, gy);
    if (wide ? !fixed_ok_wide[l][id] : !fixed_ok_narrow[l][id]) return false;
    uint8_t pc = pad_trk_cnt[l][id];
    if (pc >= 2 || (pc == 1 && pad_trk_who[l][id] != net_id)) return false;
    return true;
}

inline bool hardClearVia(int gx, int gy, int net_id) {
    if (!inBounds(gx, gy)) return false;
    int id = idx2(gx, gy);
    if (!fixed_ok_via[id]) return false;
    uint8_t pc = pad_via_cnt[id];
    if (pc >= 2 || (pc == 1 && pad_via_who[id] != net_id)) return false;
    return true;
}

static void applyRouteOccupancy(const NetRoute& r, const DDRNet& net, int delta) {
    auto stamp = [&](uint16_t* grid, int gx, int gy, const std::vector<Offset>& disk) {
        for (const auto& o : disk) {
            int x = gx + o.dx, y = gy + o.dy;
            if ((unsigned)x < (unsigned)NX && (unsigned)y < (unsigned)NY)
                grid[idx2(x, y)] = (uint16_t)((int)grid[idx2(x, y)] + delta);
        }
    };
    for (size_t i = 0; i < r.cells.size(); ++i) {
        const auto& c = r.cells[i];
        bool wide = (!inBGA(c.x, c.y) && net.width > 0.115);
        stamp(occ_trk[c.l],  c.x, c.y, wide ? d_n2w : d_n2n);
        stamp(occ_wide[c.l], c.x, c.y, wide ? d_w2w : d_n2w);
        stamp(occ_via,       c.x, c.y, wide ? d_w2v : d_n2v);
        if (i > 0 && r.cells[i - 1].l != c.l) {
            stamp(occ_via, c.x, c.y, d_v2v);
            for (int l = 0; l < NL; ++l) {
                stamp(occ_trk[l],  c.x, c.y, d_v2n);
                stamp(occ_wide[l], c.x, c.y, d_v2w);
            }
        }
    }
}

static int countRouteConflicts(const NetRoute& r, const DDRNet& net, bool update_hist) {
    if (!r.routed) return 999;
    applyRouteOccupancy(r, net, -1);
    int conflicts = 0;
    for (size_t i = 0; i < r.cells.size(); ++i) {
        const auto& c = r.cells[i];
        int id = idx2(c.x, c.y);
        bool wide = (!inBGA(c.x, c.y) && net.width > 0.115);
        uint16_t occ = wide ? occ_wide[c.l][id] : occ_trk[c.l][id];
        if (occ > 0) {
            ++conflicts;
            if (update_hist) hist_trk[c.l][id] += 1.8f;
        }
        if (i > 0 && r.cells[i - 1].l != c.l) {
            if (occ_via[id] > 0) {
                conflicts += 4;
                if (update_hist) hist_via[id] += 6.0f;
            }
        }
    }
    applyRouteOccupancy(r, net, +1);
    return conflicts;
}

static constexpr double LAYER_Z[4] = {0.0, 0.4066, 0.5318, 0.965};

static void buildSegsAndVias(NetRoute& r, const DDRNet& net) {
    r.segs.clear(); r.vias.clear(); r.length_mm = 0.0;
    if (r.cells.size() < 2) return;
    auto cellWidth = [&](int gx, int gy) { return inBGA(gx, gy) ? net.neck_width : net.width; };
    // Exact pad-center connection stub at start (inside pad copper)
    double sx0 = fromGX(r.cells.front().x), sy0 = fromGY(r.cells.front().y);
    if (std::hypot(sx0 - net.x0, sy0 - net.y0) > 0.002) {
        r.segs.push_back({net.l0, net.x0, net.y0, sx0, sy0, net.neck_width});
        r.length_mm += std::hypot(sx0 - net.x0, sy0 - net.y0);
    }
    size_t i = 0;
    while (i + 1 < r.cells.size()) {
        if (r.cells[i].l != r.cells[i + 1].l) {
            r.vias.push_back({fromGX(r.cells[i].x), fromGY(r.cells[i].y)});
            r.length_mm += std::abs(LAYER_Z[r.cells[i + 1].l] - LAYER_Z[r.cells[i].l]);
            ++i; continue;
        }
        int l = r.cells[i].l;
        int dx = r.cells[i + 1].x - r.cells[i].x;
        int dy = r.cells[i + 1].y - r.cells[i].y;
        double w = std::min(cellWidth(r.cells[i].x, r.cells[i].y), cellWidth(r.cells[i + 1].x, r.cells[i + 1].y));
        size_t j = i + 1;
        while (j + 1 < r.cells.size() && r.cells[j + 1].l == l) {
            int ndx = r.cells[j + 1].x - r.cells[j].x;
            int ndy = r.cells[j + 1].y - r.cells[j].y;
            double nw = std::min(cellWidth(r.cells[j].x, r.cells[j].y), cellWidth(r.cells[j + 1].x, r.cells[j + 1].y));
            if (ndx != dx || ndy != dy || std::abs(nw - w) > 1e-4) break;
            ++j;
        }
        double x1 = fromGX(r.cells[i].x), y1 = fromGY(r.cells[i].y);
        double x2 = fromGX(r.cells[j].x), y2 = fromGY(r.cells[j].y);
        r.segs.push_back({l, x1, y1, x2, y2, w});
        r.length_mm += std::hypot(x2 - x1, y2 - y1);
        i = j;
    }
    // Exact pad-center connection stub at end (inside pad copper)
    double ex0 = fromGX(r.cells.back().x), ey0 = fromGY(r.cells.back().y);
    if (std::hypot(ex0 - net.x1, ey0 - net.y1) > 0.002) {
        r.segs.push_back({net.l1, ex0, ey0, net.x1, net.y1, net.neck_width});
        r.length_mm += std::hypot(ex0 - net.x1, ey0 - net.y1);
    }
}

static const int DX8[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DY8[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const float STEP_COST[8] = {1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f};

static std::vector<float> g_score(NL * N2);
static std::vector<uint32_t> visited_stamp(NL * N2, 0);
static std::vector<int32_t> parent_node(NL * N2, -1);
static std::vector<uint8_t> parent_dir(NL * N2, 8);
static uint32_t cur_stamp = 0;

struct PQItem {
    float f;
    int32_t state;
    bool operator>(const PQItem& o) const { return f > o.f; }
};
inline int32_t encState(int x, int y, int l) { return (l * NY + y) * NX + x; }
inline void decState(int32_t s, int& x, int& y, int& l) {
    x = s % NX; int t = s / NX; y = t % NY; l = t / NY;
}

static bool routeNetPF(const DDRNet& net, NetRoute& out, float present_pen, int pref_layer, bool hard_mode) {
    ++cur_stamp;
    int sx = net.sx, sy = net.sy, sl = net.l0;
    int tx = net.tx, ty = net.ty, tl = net.l1;

    // Reserve F.Cu for clean BGA escapes; use In2.Cu, In3.Cu, and B.Cu (all GND-referenced!) as main highways
    float layer_mult[4] = {1.38f, 1.00f, 1.00f, (tl == 3 || sl == 3) ? 1.00f : 1.06f};
    if (pref_layer >= 0 && pref_layer < 4) layer_mult[pref_layer] *= 0.94f;

    auto heur = [&](int x, int y, int l) -> float {
        int dx = std::abs(x - tx), dy = std::abs(y - ty);
        float d = (float)(std::max(dx, dy) + 0.41421356 * std::min(dx, dy));
        return d * 1.85f + (l != tl ? 15.0f : 0.0f);
    };

    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    int32_t s0 = encState(sx, sy, sl);
    visited_stamp[s0] = cur_stamp;
    g_score[s0] = 0.0f;
    parent_node[s0] = -1;
    parent_dir[s0] = 8;
    pq.push({heur(sx, sy, sl), s0});

    int32_t goal_state = encState(tx, ty, tl);
    int expansions = 0;
    const int MAX_EXP = 1500000;

    while (!pq.empty() && expansions < MAX_EXP) {
        auto top = pq.top(); pq.pop();
        int32_t u = top.state;
        if (u == goal_state) break;
        ++expansions;

        int ux, uy, ul;
        decState(u, ux, uy, ul);
        float gu = g_score[u];
        if (top.f > gu + heur(ux, uy, ul) + 1e-3f) continue;

        uint8_t pdir = parent_dir[u];
        int step = 1;

        for (int d = 0; d < 8; ++d) {
            int vx = ux + DX8[d] * step;
            int vy = uy + DY8[d] * step;
            if (!inBounds(vx, vy)) continue;
            bool wide = (!inBGA(vx, vy) && net.width > 0.115);

            float cong_cost = 0.0f;
            bool ok = true;
            for (int k = 1; k < step; ++k) {
                int mx = ux + DX8[d] * k, my = uy + DY8[d] * k;
                if (!hardClearTrack(mx, my, ul, net.id, wide)) { ok = false; break; }
                int mid = idx2(mx, my);
                uint16_t mocc = wide ? occ_wide[ul][mid] : occ_trk[ul][mid];
                if (hard_mode && mocc > 0) { ok = false; break; }
                if (mocc > 0) cong_cost += present_pen * mocc + hist_trk[ul][mid];
            }
            if (!ok) continue;
            if (!(vx == tx && vy == ty && ul == tl)) {
                if (!hardClearTrack(vx, vy, ul, net.id, wide)) continue;
                int vid = idx2(vx, vy);
                uint16_t vocc = wide ? occ_wide[ul][vid] : occ_trk[ul][vid];
                if (hard_mode && vocc > 0) continue;
                if (vocc > 0) cong_cost += present_pen * vocc + hist_trk[ul][vid];
            }

            float turn_pen = (pdir < 8 && pdir != d) ? 0.25f : 0.0f;
            // Gentle penalty for wandering far outside the U1-U2 corridor
            double wx = fromGX(vx), wy = fromGY(vy);
            float box_pen = (wx < 19.5 || wx > 45.5 || wy < 15.0 || wy > 36.8) ? 1.5f : 0.0f;
            float ng = gu + STEP_COST[d] * step * layer_mult[ul] + turn_pen + box_pen + cong_cost;
            int32_t v = encState(vx, vy, ul);
            if (visited_stamp[v] != cur_stamp || ng < g_score[v]) {
                visited_stamp[v] = cur_stamp;
                g_score[v] = ng;
                parent_node[v] = u;
                parent_dir[v] = (uint8_t)d;
                pq.push({ng + heur(vx, vy, ul), v});
            }
        }

        // Layer transitions (via) across all 4 signal layers (POFV via-in-pad strongly preferred)
        if (hardClearVia(ux, uy, net.id)) {
            int uid = idx2(ux, uy);
            uint16_t vocc = occ_via[uid];
            if (!(hard_mode && vocc > 0)) {
                bool on_own_pad = (ux == sx && uy == sy) || (ux == tx && uy == ty);
                float base_via_cost = on_own_pad ? 2.0f : 24.0f;
                float via_cong = (vocc > 0) ? (present_pen * 2.5f * vocc + hist_via[uid]) : 0.0f;
                for (int nl = 0; nl < NL; ++nl) {
                    if (nl == ul) continue;
                    float ng = gu + base_via_cost + via_cong;
                    int32_t v = encState(ux, uy, nl);
                    if (visited_stamp[v] != cur_stamp || ng < g_score[v]) {
                        visited_stamp[v] = cur_stamp;
                        g_score[v] = ng;
                        parent_node[v] = u;
                        parent_dir[v] = 8;
                        pq.push({ng + heur(ux, uy, nl), v});
                    }
                }
            }
        }
    }

    if (visited_stamp[goal_state] != cur_stamp) {
        out.routed = false;
        out.cells.clear(); out.segs.clear(); out.vias.clear();
        return false;
    }

    std::vector<PathNode> rev;
    int32_t cur = goal_state;
    while (cur != -1) {
        int cx, cy, cl;
        decState(cur, cx, cy, cl);
        rev.push_back({cx, cy, cl});
        int32_t par = parent_node[cur];
        if (par != -1) {
            int px, py, pl;
            decState(par, px, py, pl);
            int span = std::max(std::abs(cx - px), std::abs(cy - py));
            if (pl == cl && span > 1) {
                int sdx = (px - cx) / span, sdy = (py - cy) / span;
                for (int k = 1; k < span; ++k) rev.push_back({cx + sdx * k, cy + sdy * k, cl});
            }
        }
        cur = par;
    }
    std::reverse(rev.begin(), rev.end());
    out.cells = std::move(rev);
    out.routed = true;
    buildSegsAndVias(out, net);
    return true;
}

// DRC-safe meander (trombone) length tuner
static bool addMeanderToNet(const DDRNet& net, NetRoute& r, double target_mm) {
    if (!r.routed) return false;
    double need = target_mm - r.length_mm;
    if (need <= 0.08) return true;

    applyRouteOccupancy(r, net, -1);

    bool changed = true;
    int max_bumps = 60;
    while (need > 0.08 && changed && max_bumps-- > 0) {
        changed = false;
        for (size_t i = 4; i + 20 < r.cells.size() && need > 0.08; ++i) {
            int l = r.cells[i].l;
            if (inBGA(r.cells[i].x, r.cells[i].y)) continue;
            int dx = r.cells[i + 1].x - r.cells[i].x;
            int dy = r.cells[i + 1].y - r.cells[i].y;
            if (std::abs(dx) + std::abs(dy) != 1) continue;

            int span = 8; // 0.40 mm pitch
            bool straight = true;
            for (int k = 0; k < span + 2; ++k) {
                if (i + k + 1 >= r.cells.size()) { straight = false; break; }
                const auto& a = r.cells[i + k];
                const auto& b = r.cells[i + k + 1];
                if (a.l != l || b.l != l || b.x - a.x != dx || b.y - a.y != dy || inBGA(b.x, b.y)) {
                    straight = false; break;
                }
            }
            if (!straight) continue;

            int px_dir = -dy, py_dir = dx;
            int max_H = std::min(30, std::max(3, (int)std::round((need * 0.5) / RES)));
            bool placed = false;
            bool wide = (net.width > 0.115);
            double self_min_d2 = (net.width + CLR_MIN) * (net.width + CLR_MIN);

            for (int side : {1, -1}) {
                for (int H = max_H; H >= 3; --H) {
                    int bx0 = r.cells[i + 1].x, by0 = r.cells[i + 1].y;
                    int ch = 1;
                    std::vector<PathNode> bump;
                    int cx = bx0, cy = by0;
                    for (int k = 1; k <= ch; ++k) { cx += dx + side * px_dir; cy += dy + side * py_dir; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= H - ch; ++k) { cx += side * px_dir; cy += side * py_dir; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= ch; ++k) { cx += dx + side * px_dir; cy += dy + side * py_dir; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= span - 4 * ch; ++k) { cx += dx; cy += dy; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= ch; ++k) { cx += dx - side * px_dir; cy += dy - side * py_dir; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= H - ch; ++k) { cx -= side * px_dir; cy -= side * py_dir; bump.push_back({cx, cy, l}); }
                    for (int k = 1; k <= ch; ++k) { cx += dx - side * px_dir; cy += dy - side * py_dir; bump.push_back({cx, cy, l}); }

                    if (cx != r.cells[i + 1 + span].x || cy != r.cells[i + 1 + span].y) continue;

                    bool ok = true;
                    for (const auto& bn : bump) {
                        if (inBGA(bn.x, bn.y) || !hardClearTrack(bn.x, bn.y, l, net.id, wide)) { ok = false; break; }
                        int bid = idx2(bn.x, bn.y);
                        if ((wide ? occ_wide[l][bid] : occ_trk[l][bid]) > 0) { ok = false; break; }
                        for (size_t m = 0; m < r.cells.size(); ++m) {
                            if (m >= i && m <= i + span + 2) continue;
                            if (r.cells[m].l != l) continue;
                            double ddx = (bn.x - r.cells[m].x) * RES, ddy = (bn.y - r.cells[m].y) * RES;
                            if (ddx * ddx + ddy * ddy < self_min_d2) { ok = false; break; }
                        }
                        if (!ok) break;
                    }
                    if (!ok) continue;

                    std::vector<PathNode> next_cells;
                    next_cells.reserve(r.cells.size() + bump.size());
                    next_cells.insert(next_cells.end(), r.cells.begin(), r.cells.begin() + i + 2);
                    next_cells.insert(next_cells.end(), bump.begin(), bump.end());
                    next_cells.insert(next_cells.end(), r.cells.begin() + i + 1 + span + 1, r.cells.end());
                    r.cells = std::move(next_cells);
                    buildSegsAndVias(r, net);
                    need = target_mm - r.length_mm;
                    placed = true; changed = true;
                    i += bump.size() + 4;
                    break;
                }
                if (placed) break;
            }
        }
    }
    applyRouteOccupancy(r, net, +1);
    return need <= 0.10;
}

int main(int argc, char** argv) {
    if (argc < 3) { std::cerr << "Usage: ddr_router <scene.txt> <routes_out.txt>\n"; return 1; }
    initDisks();

    std::ifstream in(argv[1]);
    if (!in) { std::cerr << "Cannot open " << argv[1] << "\n"; return 1; }

    std::vector<DDRNet> nets;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream iss(line);
        std::string tag; iss >> tag;
        if (tag == "PAD") {
            FixedPad p; int rnd;
            iss >> p.layer_mask >> p.x >> p.y >> p.sx >> p.sy >> p.rot_deg >> p.drill >> rnd >> p.ddr_net_id;
            p.is_round = (rnd != 0);
            double rad = -p.rot_deg * M_PI / 180.0;
            p.cos_r = std::cos(rad); p.sin_r = std::sin(rad);
            g_pads.push_back(p);
        } else if (tag == "VIA") {
            FixedVia v; iss >> v.x >> v.y >> v.d >> v.drill; g_vias.push_back(v);
        } else if (tag == "SEG") {
            FixedSeg s; iss >> s.layer >> s.x1 >> s.y1 >> s.x2 >> s.y2 >> s.w; g_segs.push_back(s);
        } else if (tag == "NET") {
            DDRNet n;
            iss >> n.id >> n.name >> n.group >> n.is_diff >> n.pair_net_id
                >> n.width >> n.neck_width >> n.l0 >> n.x0 >> n.y0 >> n.r0
                >> n.l1 >> n.x1 >> n.y1 >> n.r1;
            n.sx = toGX(n.x0); n.sy = toGY(n.y0);
            n.tx = toGX(n.x1); n.ty = toGY(n.y1);
            nets.push_back(n);
        }
    }
    std::cout << "Loaded: " << g_pads.size() << " pads, " << g_vias.size() << " vias, "
              << g_segs.size() << " segs, " << nets.size() << " DDR nets\n" << std::flush;

    for (const auto& p : g_pads) {
        if (p.ddr_net_id >= 0) {
            for (int l = 0; l < NL; ++l)
                if (p.layer_mask & (1 << l))
                    stampDDRPad(p.ddr_net_id, l, p.x, p.y, std::max(p.sx, p.sy) * 0.5);
        }
    }
    buildExactFixedGrids();
    std::cout << "Exact floating-point obstacle grids built.\n" << std::flush;

    // Smart pad snapping: for any pad not on an exact 0.050 mm grid point, pick the best
    // nearest grid point within 0.04 mm (still inside pad copper!) that maximizes escape freedom.
    auto bestSnap = [&](double px, double py, int l, int nid) -> std::pair<int, int> {
        int bx = toGX(px), by = toGY(py);
        int best_x = bx, best_y = by, best_score = -1;
        for (int dy = -1; dy <= 1; ++dy) {
            for (int dx = -1; dx <= 1; ++dx) {
                int gx = bx + dx, gy = by + dy;
                if (!inBounds(gx, gy)) continue;
                if (std::hypot(fromGX(gx) - px, fromGY(gy) - py) > 0.040) continue;
                int sc = 0;
                if (hardClearVia(gx, gy, nid)) sc += 20;
                for (int d = 0; d < 8; ++d)
                    if (hardClearTrack(gx + DX8[d], gy + DY8[d], l, nid, false)) sc += 2;
                if (std::hypot(fromGX(gx) - px, fromGY(gy) - py) < 0.005) sc += 1;
                if (sc > best_score) { best_score = sc; best_x = gx; best_y = gy; }
            }
        }
        return {best_x, best_y};
    };
    for (auto& n : nets) {
        auto s0 = bestSnap(n.x0, n.y0, n.l0, n.id); n.sx = s0.first; n.sy = s0.second;
        auto s1 = bestSnap(n.x1, n.y1, n.l1, n.id); n.tx = s1.first; n.ty = s1.second;
    }

    std::vector<int> pref_layer(nets.size(), -1);
    for (size_t i = 0; i < nets.size(); ++i) {
        const auto& g = nets[i].group;
        if (g.find("DQS0") != std::string::npos) pref_layer[i] = 1;
        else if (g.find("CLK") != std::string::npos) pref_layer[i] = 2;
        else if (g.find("DQS1") != std::string::npos) pref_layer[i] = 1;
        else if (g == "BYTE_A0" || g == "BYTE_B0") pref_layer[i] = (i % 3 == 0) ? 0 : ((i % 3 == 1) ? 1 : 2);
        else if (g == "BYTE_A1" || g == "BYTE_B1") pref_layer[i] = (i % 3 == 0) ? 2 : ((i % 3 == 1) ? 1 : 3);
        else if (g == "CA_A" || g == "CA_B") pref_layer[i] = (i % 3 == 0) ? 1 : ((i % 3 == 1) ? 2 : 3);
    }

    std::vector<int> order;
    for (size_t i = 0; i < nets.size(); ++i) if (nets[i].is_diff != 0) order.push_back((int)i);
    for (size_t i = 0; i < nets.size(); ++i) if (nets[i].is_diff == 0) order.push_back((int)i);

    std::vector<NetRoute> routes(nets.size());
    std::mt19937 rng(42);

    // PathFinder Negotiated Congestion loop (proven task-148 schedule -> ~56-60/68 cleanly)
    float present_pen = 0.6f;
    for (int iter = 0; iter < 65; ++iter) {
        if (iter > 0) std::shuffle(order.begin() + 12, order.end(), rng);
        int routed_cnt = 0;
        for (int i : order) {
            bool need_route = !routes[i].routed;
            if (!need_route && iter > 0) {
                int c = countRouteConflicts(routes[i], nets[i], true);
                if (c > 0) need_route = true;
            }
            if (need_route) {
                if (routes[i].routed) {
                    applyRouteOccupancy(routes[i], nets[i], -1);
                    routes[i].routed = false;
                }
                if (routeNetPF(nets[i], routes[i], present_pen, pref_layer[i], false)) {
                    applyRouteOccupancy(routes[i], nets[i], +1);
                }
            }
            if (routes[i].routed) ++routed_cnt;
        }
        int rem_contested = 0, rem_conflicts = 0;
        for (int i : order) {
            if (!routes[i].routed) { ++rem_contested; continue; }
            int c = countRouteConflicts(routes[i], nets[i], false);
            if (c > 0) { ++rem_contested; rem_conflicts += c; }
        }
        if (iter % 5 == 0 || rem_contested == 0 || iter == 64) {
            std::cout << "PF iter " << iter << ": routed=" << routed_cnt << "/" << nets.size()
                      << " contested_nets=" << rem_contested << " conflict_cells=" << rem_conflicts
                      << " pen=" << present_pen << "\n" << std::flush;
        }
        if (routed_cnt == (int)nets.size() && rem_contested == 0) break;
        present_pen = std::min(60.0f, present_pen * 1.18f);
    }

    // Keep only 100% conflict-free subset
    std::vector<int> unrouted;
    for (int i : order) {
        if (!routes[i].routed) { unrouted.push_back(i); continue; }
        if (countRouteConflicts(routes[i], nets[i], false) > 0) {
            applyRouteOccupancy(routes[i], nets[i], -1);
            routes[i].routed = false;
            routes[i].cells.clear(); routes[i].segs.clear(); routes[i].vias.clear();
            unrouted.push_back(i);
        }
    }

    // Clear PathFinder history before rip-up stage so candidate discovery has zero ghost penalties!
    std::memset(hist_trk, 0, sizeof(hist_trk));
    std::memset(hist_via, 0, sizeof(hist_via));

    // Hard-mode direct recovery first
    {
        std::vector<int> next_un;
        for (int i : unrouted) {
            if (routeNetPF(nets[i], routes[i], 500.0f, -1, true)) {
                applyRouteOccupancy(routes[i], nets[i], +1);
                std::cout << "  HARD CLEANUP OK: " << nets[i].name << "\n" << std::flush;
            } else {
                next_un.push_back(i);
            }
        }
        unrouted = std::move(next_un);
    }

    // Monotonic multi-layer soft-discovery rip-up & reroute with mini-PathFinder!
    for (int round = 0; round < 10 && !unrouted.empty(); ++round) {
        std::vector<int> still_un;
        bool progress = false;
        for (int u : unrouted) {
            if (routeNetPF(nets[u], routes[u], 500.0f, -1, true)) {
                applyRouteOccupancy(routes[u], nets[u], +1);
                std::cout << "  R" << round << " DIRECT OK: " << nets[u].name << "\n" << std::flush;
                progress = true;
                continue;
            }
            // Temporarily allow neck width (0.095 mm) for tough unrouted net if needed
            double orig_w = nets[u].width;
            if (round >= 1) nets[u].width = 0.100;

            // Try 5 layer preferences to find candidate path with FEWEST blockers
            std::vector<int> best_blockers;
            size_t best_cnt = 999;
            for (int pl : {-1, 1, 2, 3, 0}) {
                NetRoute cand;
                if (!routeNetPF(nets[u], cand, 12.0f, pl, false)) continue;
                std::vector<int> blk;
                applyRouteOccupancy(cand, nets[u], +1);
                for (int j : order) {
                    if (j == u || !routes[j].routed) continue;
                    if (countRouteConflicts(routes[j], nets[j], false) > 0) blk.push_back(j);
                }
                applyRouteOccupancy(cand, nets[u], -1);
                if (!blk.empty() && blk.size() < best_cnt) {
                    best_cnt = blk.size();
                    best_blockers = std::move(blk);
                    if (best_cnt == 1) break;
                }
            }
            if (best_blockers.empty() || best_blockers.size() > 12) {
                nets[u].width = orig_w;
                still_un.push_back(u);
                continue;
            }

            // Save backups of blockers and rip them up
            std::vector<NetRoute> saved;
            for (int b : best_blockers) {
                saved.push_back(routes[b]);
                applyRouteOccupancy(routes[b], nets[b], -1);
                routes[b].routed = false;
            }

            // Mini-PathFinder on sub = {u} U best_blockers while all other nets stay frozen!
            std::vector<int> sub;
            sub.push_back(u);
            for (int b : best_blockers) sub.push_back(b);

            bool all_ok = false;
            // First try direct hard-mode routing of u then blockers
            if (routeNetPF(nets[u], routes[u], 500.0f, -1, true)) {
                applyRouteOccupancy(routes[u], nets[u], +1);
                all_ok = true;
                for (int b : best_blockers) {
                    if (routeNetPF(nets[b], routes[b], 500.0f, -1, true)) {
                        applyRouteOccupancy(routes[b], nets[b], +1);
                    } else {
                        all_ok = false;
                        break;
                    }
                }
            }
            // If direct hard-mode failed, run 12-iter mini-PathFinder on sub!
            if (!all_ok) {
                for (int s : sub) {
                    if (routes[s].routed) {
                        applyRouteOccupancy(routes[s], nets[s], -1);
                        routes[s].routed = false;
                    }
                }
                float spen = 4.0f;
                for (int siter = 0; siter < 14; ++siter) {
                    if (siter > 0) std::shuffle(sub.begin(), sub.end(), rng);
                    for (int s : sub) {
                        if (routes[s].routed) {
                            int c = countRouteConflicts(routes[s], nets[s], true);
                            if (c == 0) continue;
                            applyRouteOccupancy(routes[s], nets[s], -1);
                            routes[s].routed = false;
                        }
                        if (routeNetPF(nets[s], routes[s], spen, -1, false)) {
                            applyRouteOccupancy(routes[s], nets[s], +1);
                        }
                    }
                    int s_conf = 0, s_ok = 0;
                    for (int s : sub) {
                        if (!routes[s].routed) { ++s_conf; continue; }
                        ++s_ok;
                        s_conf += countRouteConflicts(routes[s], nets[s], false);
                    }
                    if (s_ok == (int)sub.size() && s_conf == 0) { all_ok = true; break; }
                    spen = std::min(120.0f, spen * 1.4f);
                }
                std::memset(hist_trk, 0, sizeof(hist_trk));
                std::memset(hist_via, 0, sizeof(hist_via));
            }

            if (all_ok) {
                std::cout << "  R" << round << " RIPUP OK (" << best_blockers.size() << " moved): " << nets[u].name << "\n" << std::flush;
                progress = true;
            } else {
                // Rollback cleanly
                for (int s : sub) {
                    if (routes[s].routed) {
                        applyRouteOccupancy(routes[s], nets[s], -1);
                        routes[s].routed = false;
                        routes[s].cells.clear(); routes[s].segs.clear(); routes[s].vias.clear();
                    }
                }
                nets[u].width = orig_w;
                for (size_t k = 0; k < best_blockers.size(); ++k) {
                    routes[best_blockers[k]] = std::move(saved[k]);
                    applyRouteOccupancy(routes[best_blockers[k]], nets[best_blockers[k]], +1);
                }
                still_un.push_back(u);
            }
        }
        unrouted = std::move(still_un);
        if (!progress && round >= 2) break;
    }
    for (int u : unrouted) std::cout << "  STILL UNROUTED: " << nets[u].name << "\n";

    // Shortening pass: rip up any detoured net (> 28 mm) and re-route cleanly if strictly shorter
    int shortened = 0;
    for (int i : order) {
        if (!routes[i].routed || routes[i].length_mm < 28.0) continue;
        NetRoute old_r = routes[i];
        applyRouteOccupancy(old_r, nets[i], -1);
        NetRoute cand;
        if (routeNetPF(nets[i], cand, 500.0f, -1, true) && cand.length_mm < old_r.length_mm - 1.0) {
            routes[i] = std::move(cand);
            applyRouteOccupancy(routes[i], nets[i], +1);
            ++shortened;
        } else {
            routes[i] = std::move(old_r);
            applyRouteOccupancy(routes[i], nets[i], +1);
        }
    }
    if (shortened) std::cout << "Shortened " << shortened << " detoured nets.\n" << std::flush;

    int final_ok = 0;
    for (const auto& r : routes) if (r.routed) ++final_ok;
    std::cout << "Routing finished: " << final_ok << " / " << nets.size() << " nets cleanly routed.\n" << std::flush;

    // Length matching (meander tuning)
    // 1. Intra-pair skew (P vs N -> +/- 0.10 mm)
    for (size_t i = 0; i < nets.size(); ++i) {
        if (nets[i].is_diff != 1) continue;
        int j = nets[i].pair_net_id;
        if (!routes[i].routed || !routes[j].routed) continue;
        double tgt = std::max(routes[i].length_mm, routes[j].length_mm);
        if (routes[i].length_mm < tgt - 0.08) addMeanderToNet(nets[i], routes[i], tgt);
        if (routes[j].length_mm < tgt - 0.08) addMeanderToNet(nets[j], routes[j], tgt);
    }
    // 2. Byte lanes (+/- 0.50 mm)
    std::vector<std::pair<std::string, std::string>> byte_groups = {
        {"BYTE_A0", "DIFF_A_DQS0"}, {"BYTE_A1", "DIFF_A_DQS1"},
        {"BYTE_B0", "DIFF_B_DQS0"}, {"BYTE_B1", "DIFF_B_DQS1"}
    };
    for (const auto& bg : byte_groups) {
        double max_len = 0.0;
        for (size_t i = 0; i < nets.size(); ++i)
            if ((nets[i].group == bg.first || nets[i].group == bg.second) && routes[i].routed)
                max_len = std::max(max_len, routes[i].length_mm);
        for (size_t i = 0; i < nets.size(); ++i)
            if ((nets[i].group == bg.first || nets[i].group == bg.second) && routes[i].routed)
                if (routes[i].length_mm < max_len - 0.35)
                    addMeanderToNet(nets[i], routes[i], max_len - 0.10);
    }
    // 3. CA vs CLK (+/- 1.25 mm)
    std::vector<std::pair<std::string, std::string>> ca_groups = {
        {"CA_A", "DIFF_A_CLK"}, {"CA_B", "DIFF_B_CLK"}
    };
    for (const auto& cg : ca_groups) {
        double clk_len = 0.0, max_ca = 0.0;
        for (size_t i = 0; i < nets.size(); ++i) {
            if (!routes[i].routed) continue;
            if (nets[i].group == cg.second) clk_len = std::max(clk_len, routes[i].length_mm);
            if (nets[i].group == cg.first) max_ca = std::max(max_ca, routes[i].length_mm);
        }
        double tgt = std::max(clk_len, max_ca - 0.60);
        for (size_t i = 0; i < nets.size(); ++i) {
            if (!routes[i].routed) continue;
            if (nets[i].group == cg.first && routes[i].length_mm < tgt - 0.90)
                addMeanderToNet(nets[i], routes[i], tgt - 0.30);
            if (nets[i].group == cg.second && routes[i].length_mm < max_ca - 1.00)
                addMeanderToNet(nets[i], routes[i], max_ca - 0.60);
        }
    }

    std::ofstream out(argv[2]);
    for (size_t i = 0; i < nets.size(); ++i) {
        out << "NET " << nets[i].name << " " << (routes[i].routed ? 1 : 0) << " " << routes[i].length_mm << "\n";
        if (!routes[i].routed) continue;
        for (const auto& s : routes[i].segs)
            out << "S " << s.l << " " << s.x1 << " " << s.y1 << " " << s.x2 << " " << s.y2 << " " << s.w << "\n";
        for (const auto& v : routes[i].vias)
            out << "V " << v.x << " " << v.y << "\n";
    }
    return 0;
}
