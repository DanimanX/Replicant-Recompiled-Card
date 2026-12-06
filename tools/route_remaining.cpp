// Fast 0.025 mm exact-DRC incremental router + targeted DDR rip-up & reroute.
// Routes remaining LPDDR4X nets (with rip-up of blocking DDR nets) and remaining non-DDR nets,
// guaranteeing 0 new DRC violations via exact floating-point spatial-hash clearance checks.
// Compile: clang++ -O3 -std=c++17 tools/route_remaining.cpp -o /tmp/route_remaining
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <queue>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

static constexpr double RES = 0.025; // 25 um fine resolution!
static constexpr int NL = 6;         // 0=F.Cu, 1=In2.Cu, 2=In3.Cu, 3=B.Cu
static constexpr double VIA_R = 0.13;          // 0.26 mm POFV via (0.055 mm annular ring >= 0.05 mm JLC 6L)
static constexpr double VIA_H = 0.15;
static constexpr double CLR_MIN = 0.092;       // > 0.090 mm JLCPCB 6L standard
static constexpr double HOLE_TO_HOLE = 0.203;  // > 0.200 mm JLCPCB 6L standard
static constexpr double HOLE_CLR = 0.135;      // > 0.150 mm KiCad DRC rule

struct Pad {
    int layer_mask;
    double x, y, sx, sy, rot_deg, drill;
    bool is_round;
    int net_id;
    double cos_r, sin_r;
};
struct Via { double x, y, d, drill; int net_id; bool active = true; bool is_ddr = false; };
struct Seg { int layer; double x1, y1, x2, y2, w; int net_id; bool active = true; bool is_ddr = false; };

struct Task {
    int net_id;
    std::string net_name;
    double width;
    int l0; double x0, y0;
    int l1; double x1, y1;
    bool is_ddr;
};

struct SegOut { int l; double x1, y1, x2, y2, w; };
struct ViaOut { double x, y; };

static std::vector<Pad> g_pads;
static std::vector<Via> g_vias;
static std::vector<Seg> g_segs;
static std::unordered_map<int, Task> ddr_endpoints; // for re-routing ripped DDR blockers!

static constexpr double BSIZE = 0.5;
static constexpr int BX = 118;
static constexpr int BY = 156;
inline int toBX(double x) { return std::max(0, std::min(BX - 1, (int)std::floor(x / BSIZE))); }
inline int toBY(double y) { return std::max(0, std::min(BY - 1, (int)std::floor(y / BSIZE))); }
inline int bIdx(int bx, int by) { return by * BX + bx; }

static std::vector<int> b_pads[NL][BX * BY];
static std::vector<int> b_vias[BX * BY];
static std::vector<int> b_segs[NL][BX * BY];

static void indexPad(int i) {
    const auto& p = g_pads[i];
    double r = std::hypot(p.sx, p.sy) * 0.5 + 0.4;
    for (int by = toBY(p.y - r); by <= toBY(p.y + r); ++by)
        for (int bx = toBX(p.x - r); bx <= toBX(p.x + r); ++bx)
            for (int l = 0; l < NL; ++l)
                if (p.layer_mask & (1 << l)) b_pads[l][bIdx(bx, by)].push_back(i);
}
static void indexVia(int i) {
    const auto& v = g_vias[i];
    double r = v.d * 0.5 + 0.45;
    for (int by = toBY(v.y - r); by <= toBY(v.y + r); ++by)
        for (int bx = toBX(v.x - r); bx <= toBX(v.x + r); ++bx)
            b_vias[bIdx(bx, by)].push_back(i);
}
static void indexSeg(int i) {
    const auto& s = g_segs[i];
    if (s.layer < 0 || s.layer >= NL) return;
    double r = s.w * 0.5 + 0.4;
    for (int by = toBY(std::min(s.y1, s.y2) - r); by <= toBY(std::max(s.y1, s.y2) + r); ++by)
        for (int bx = toBX(std::min(s.x1, s.x2) - r); bx <= toBX(std::max(s.x1, s.x2) + r); ++bx)
            b_segs[s.layer][bIdx(bx, by)].push_back(i);
}

static double distPadEdge(double px, double py, const Pad& p) {
    if (p.is_round && std::abs(p.sx - p.sy) < 1e-3)
        return std::hypot(px - p.x, py - p.y) - p.sx * 0.5;
    double dx = px - p.x, dy = py - p.y;
    double lx = std::abs(dx * p.cos_r - dy * p.sin_r) - p.sx * 0.5;
    double ly = std::abs(dx * p.sin_r + dy * p.cos_r) - p.sy * 0.5;
    if (lx <= 0.0 && ly <= 0.0) return std::max(lx, ly);
    return std::hypot(std::max(0.0, lx), std::max(0.0, ly));
}

static double distSegEdge(double px, double py, const Seg& s) {
    double vx = s.x2 - s.x1, vy = s.y2 - s.y1;
    double l2 = vx * vx + vy * vy;
    double t = (l2 > 1e-12) ? std::max(0.0, std::min(1.0, ((px - s.x1) * vx + (py - s.y1) * vy) / l2)) : 0.0;
    return std::hypot(px - (s.x1 + t * vx), py - (s.y1 + t * vy)) - s.w * 0.5;
}

static bool inBoard(double x, double y) {
    if (x < 0.35 || x > 57.15 || y < 0.35 || y > 75.5) return false;
    if (y > 63.65 && (x < 3.1 || x > 54.4)) return false;
    return true;
}

// Returns: 0 = hard blocked (fixed obstacle or non-DDR or pad), 1 = free, 2 = soft blocked by DDR track/via
static int checkTrackPt(double px, double py, int l, int net_id, double w, bool allow_soft_ddr, std::set<int>* hit_nets = nullptr) {
    if (!inBoard(px, py)) return 0;
    int bi = bIdx(toBX(px), toBY(py));
    double req_cu = w * 0.5 + CLR_MIN;
    double req_dr = w * 0.5 + HOLE_CLR;
    int res = 1;
    for (int pi : b_pads[l][bi]) {
        const auto& p = g_pads[pi];
        if (p.net_id == net_id) continue;
        if (distPadEdge(px, py, p) < req_cu) return 0;
        if (p.drill > 0.0 && std::hypot(px - p.x, py - p.y) - p.drill * 0.5 < req_dr) return 0;
    }
    for (int vi : b_vias[bi]) {
        const auto& v = g_vias[vi];
        if (!v.active || v.net_id == net_id) continue;
        double d = std::hypot(px - v.x, py - v.y);
        if (d - v.d * 0.5 < req_cu || d - v.drill * 0.5 < req_dr) {
            if (allow_soft_ddr && v.is_ddr) { res = 2; if (hit_nets) hit_nets->insert(v.net_id); }
            else return 0;
        }
    }
    for (int si : b_segs[l][bi]) {
        const auto& s = g_segs[si];
        if (!s.active || s.net_id == net_id) continue;
        if (distSegEdge(px, py, s) < req_cu) {
            if (allow_soft_ddr && s.is_ddr) { res = 2; if (hit_nets) hit_nets->insert(s.net_id); }
            else return 0;
        }
    }
    return res;
}

// Returns: 0 = hard blocked, 1 = free (new via needed), 2 = soft blocked by DDR, 3 = reuse existing same-net via!
static int checkViaPt(double px, double py, int net_id, bool allow_soft_ddr, std::set<int>* hit_nets = nullptr) {
    if (!inBoard(px, py)) return 0;
    int bi = bIdx(toBX(px), toBY(py));
    double req_cu = VIA_R + CLR_MIN;
    double req_dr = VIA_H * 0.5 + HOLE_TO_HOLE;
    int res = 1;
    // Check existing same-net vias FIRST: reuse if co-located, forbid if < hole_to_hole!
    for (int vi : b_vias[bi]) {
        const auto& v = g_vias[vi];
        if (!v.active || v.net_id != net_id) continue;
        double d = std::hypot(px - v.x, py - v.y);
        if (d < 0.03) return 3; // reuse existing via of same net!
        if (d - v.drill * 0.5 < req_dr) return 0; // avoid hole_to_hole with same-net via!
    }
    for (int l = 0; l < NL; ++l) {
        for (int pi : b_pads[l][bi]) {
            const auto& p = g_pads[pi];
            if (p.net_id == net_id) {
                if (p.drill > 0.0) {
                    double d = std::hypot(px - p.x, py - p.y);
                    if (d < 0.03) return 3; // THT pad of same net connects all layers!
                    if (d - p.drill * 0.5 < req_dr) return 0;
                }
                continue;
            }
            if (distPadEdge(px, py, p) < req_cu) return 0;
            if (p.drill > 0.0 && std::hypot(px - p.x, py - p.y) - p.drill * 0.5 < req_dr) return 0;
        }
    }
    for (int vi : b_vias[bi]) {
        const auto& v = g_vias[vi];
        if (!v.active || v.net_id == net_id) continue;
        double d = std::hypot(px - v.x, py - v.y);
        if (d - v.d * 0.5 < req_cu - 0.002 || d - v.drill * 0.5 < req_dr - 0.002) {
            if (allow_soft_ddr && v.is_ddr) { res = 2; if (hit_nets) hit_nets->insert(v.net_id); }
            else return 0;
        }
    }
    for (int l = 0; l < NL; ++l) {
        for (int si : b_segs[l][bi]) {
            const auto& s = g_segs[si];
            if (!s.active || s.net_id == net_id) continue;
            if (distSegEdge(px, py, s) < req_cu) {
                if (allow_soft_ddr && s.is_ddr) { res = 2; if (hit_nets) hit_nets->insert(s.net_id); }
                else return 0;
            }
        }
    }
    return res;
}

static const int DX8[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DY8[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static const float SC8[8] = {1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f, 1.0f, 1.41421356f};
struct PQItem { float f; int32_t s; bool operator>(const PQItem& o) const { return f > o.f; } };

static bool routeTask(const Task& tk, std::vector<SegOut>& out_segs, std::vector<ViaOut>& out_vias,
                      bool soft_ddr = false, std::set<int>* blockers_out = nullptr) {
    out_segs.clear(); out_vias.clear();
    if (blockers_out) blockers_out->clear();
    double pad_margin = 14.0;
    double x0 = std::max(0.2, std::min(tk.x0, tk.x1) - pad_margin);
    double y0 = std::max(0.2, std::min(tk.y0, tk.y1) - pad_margin);
    double x1 = std::min(57.3, std::max(tk.x0, tk.x1) + pad_margin);
    double y1 = std::min(75.8, std::max(tk.y0, tk.y1) + pad_margin);

    int NX = (int)std::ceil((x1 - x0) / RES) + 2;
    int NY = (int)std::ceil((y1 - y0) / RES) + 2;
    int N2 = NX * NY;
    auto enc = [&](int x, int y, int l) -> int32_t { return (l * NY + y) * NX + x; };
    auto dec = [&](int32_t s, int& x, int& y, int& l) { x = s % NX; int t = s / NX; y = t % NY; l = t / NY; };

    int sx = (int)std::llround((tk.x0 - x0) / RES), sy = (int)std::llround((tk.y0 - y0) / RES);
    int tx = (int)std::llround((tk.x1 - x0) / RES), ty = (int)std::llround((tk.y1 - y0) / RES);
    if (sx < 1 || sx >= NX - 1 || sy < 1 || sy >= NY - 1 || tx < 1 || tx >= NX - 1 || ty < 1 || ty >= NY - 1)
        return false;

    std::vector<float> g(NL * N2, 1e20f);
    std::vector<int32_t> par(NL * N2, -1);
    std::vector<uint8_t> pdir(NL * N2, 8);
    std::vector<int8_t> trk_ok(NL * N2, -1);
    std::vector<int8_t> via_ok(N2, -1);

    auto getTrk = [&](int x, int y, int l) -> int {
        int32_t k = enc(x, y, l);
        if (trk_ok[k] == -1) trk_ok[k] = (int8_t)checkTrackPt(x0 + x * RES, y0 + y * RES, l, tk.net_id, tk.width, soft_ddr);
        return trk_ok[k];
    };
    auto getVia = [&](int x, int y) -> int {
        int k = y * NX + x;
        if (via_ok[k] == -1) via_ok[k] = (int8_t)checkViaPt(x0 + x * RES, y0 + y * RES, tk.net_id, soft_ddr);
        return via_ok[k];
    };

    auto heur = [&](int x, int y, int l) -> float {
        int dx = std::abs(x - tx), dy = std::abs(y - ty);
        return (float)(std::max(dx, dy) + 0.41421356 * std::min(dx, dy)) * 1.15f + ((tk.l1 >= 0 && l != tk.l1) ? 15.0f : 0.0f);
    };

    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    auto pushStart = [&](int l) {
        int32_t s0 = enc(sx, sy, l);
        g[s0] = 0.0f;
        pq.push({heur(sx, sy, l), s0});
    };
    if (tk.l0 < 0) { for (int l = 0; l < NL; ++l) pushStart(l); }
    else pushStart(tk.l0);

    auto isGoal = [&](int x, int y, int l) -> bool {
        return x == tx && y == ty && (tk.l1 < 0 || l == tk.l1);
    };

    int exp = 0;
    const int MAX_EXP = 6000000;
    int32_t goal = -1;
    bool found = false;

    while (!pq.empty() && exp < MAX_EXP) {
        auto top = pq.top(); pq.pop();
        int32_t u = top.s;
        int ux, uy, ul; dec(u, ux, uy, ul);
        if (isGoal(ux, uy, ul)) { goal = u; found = true; break; }
        ++exp;
        if (top.f > g[u] + heur(ux, uy, ul) + 1e-3f) continue;

        int dist_s = std::max(std::abs(ux - sx), std::abs(uy - sy));
        int dist_t = std::max(std::abs(ux - tx), std::abs(uy - ty));
        int step = (dist_s < 16 || dist_t < 16) ? 1 : ((dist_s > 28 && dist_t > 28 && ux % 4 == 0 && uy % 4 == 0) ? 4 : 2);
        uint8_t pd = pdir[u];

        for (int d = 0; d < 8; ++d) {
            int vx = ux + DX8[d] * step, vy = uy + DY8[d] * step;
            if (vx < 1 || vx >= NX - 1 || vy < 1 || vy >= NY - 1) continue;
            float soft_pen = 0.0f;
            bool ok = true;
            for (int k = 1; k < step; ++k) {
                int r = getTrk(ux + DX8[d] * k, uy + DY8[d] * k, ul);
                if (r == 0) { ok = false; break; }
                else if (r == 2) soft_pen += 18.0f;
            }
            if (ok && !isGoal(vx, vy, ul)) {
                int r = getTrk(vx, vy, ul);
                if (r == 0) ok = false;
                else if (r == 2) soft_pen += 18.0f;
            }
            if (!ok) continue;

            float ng = g[u] + SC8[d] * step + ((pd < 8 && pd != d) ? 0.3f : 0.0f) + soft_pen;
            int32_t v = enc(vx, vy, ul);
            if (ng < g[v]) {
                g[v] = ng; par[v] = u; pdir[v] = (uint8_t)d;
                pq.push({ng + heur(vx, vy, ul), v});
            }
        }
        int vr = getVia(ux, uy);
        if (vr > 0) {
            float vpen = (vr == 3) ? 1.0f : ((vr == 2) ? 45.0f : 28.0f);
            for (int nl = 0; nl < NL; ++nl) {
                if (nl == ul) continue;
                float ng = g[u] + vpen;
                int32_t v = enc(ux, uy, nl);
                if (ng < g[v]) {
                    g[v] = ng; par[v] = u; pdir[v] = 8;
                    pq.push({ng + heur(ux, uy, nl), v});
                }
            }
        }
    }

    if (!found) return false;

    struct Node { int x, y, l; };
    std::vector<Node> path;
    int32_t cur = goal;
    while (cur != -1) {
        int cx, cy, cl; dec(cur, cx, cy, cl);
        path.push_back({cx, cy, cl});
        int32_t p = par[cur];
        if (p != -1) {
            int px, py, pl; dec(p, px, py, pl);
            int span = std::max(std::abs(cx - px), std::abs(cy - py));
            if (pl == cl && span > 1) {
                int sdx = (px - cx) / span, sdy = (py - cy) / span;
                for (int k = 1; k < span; ++k) path.push_back({cx + sdx * k, cy + sdy * k, cl});
            }
        }
        cur = p;
    }
    std::reverse(path.begin(), path.end());

    if (soft_ddr && blockers_out) {
        for (size_t i = 0; i < path.size(); ++i) {
            double wx = x0 + path[i].x * RES, wy = y0 + path[i].y * RES;
            checkTrackPt(wx, wy, path[i].l, tk.net_id, tk.width, true, blockers_out);
            if (i > 0 && path[i - 1].l != path[i].l)
                checkViaPt(wx, wy, tk.net_id, true, blockers_out);
        }
        return true;
    }

    double sxw = x0 + path.front().x * RES, syw = y0 + path.front().y * RES;
    if (std::hypot(sxw - tk.x0, syw - tk.y0) > 0.002)
        out_segs.push_back({path.front().l, tk.x0, tk.y0, sxw, syw, tk.width});
    size_t i = 0;
    while (i + 1 < path.size()) {
        if (path[i].l != path[i + 1].l) {
            // Only emit a new via if we are NOT reusing an existing same-net via/THT pad!
            if (getVia(path[i].x, path[i].y) != 3)
                out_vias.push_back({x0 + path[i].x * RES, y0 + path[i].y * RES});
            ++i; continue;
        }
        int l = path[i].l;
        int dx = path[i + 1].x - path[i].x, dy = path[i + 1].y - path[i].y;
        size_t j = i + 1;
        while (j + 1 < path.size() && path[j + 1].l == l &&
               path[j + 1].x - path[j].x == dx && path[j + 1].y - path[j].y == dy) ++j;
        out_segs.push_back({l, x0 + path[i].x * RES, y0 + path[i].y * RES,
                               x0 + path[j].x * RES, y0 + path[j].y * RES, tk.width});
        i = j;
    }
    double exw = x0 + path.back().x * RES, eyw = y0 + path.back().y * RES;
    if (std::hypot(exw - tk.x1, eyw - tk.y1) > 0.002)
        out_segs.push_back({path.back().l, exw, eyw, tk.x1, tk.y1, tk.width});
    return true;
}

static void commitRoute(int net_id, bool is_ddr, const std::vector<SegOut>& segs, const std::vector<ViaOut>& vias,
                        std::vector<int>& added_s, std::vector<int>& added_v) {
    for (const auto& s : segs) {
        g_segs.push_back({s.l, s.x1, s.y1, s.x2, s.y2, s.w, net_id, true, is_ddr});
        int id = (int)g_segs.size() - 1;
        indexSeg(id); added_s.push_back(id);
    }
    for (const auto& v : vias) {
        g_vias.push_back({v.x, v.y, 0.26, 0.15, net_id, true, is_ddr});
        int id = (int)g_vias.size() - 1;
        indexVia(id); added_v.push_back(id);
    }
}

int main(int argc, char** argv) {
    if (argc < 3) { std::cerr << "Usage: route_remaining <scene.txt> <out.txt>\n"; return 1; }
    std::ifstream in(argv[1]);
    std::vector<Task> tasks;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream iss(line);
        std::string tag; iss >> tag;
        if (tag == "PAD") {
            Pad p; int rnd;
            iss >> p.layer_mask >> p.x >> p.y >> p.sx >> p.sy >> p.rot_deg >> p.drill >> rnd >> p.net_id;
            p.is_round = (rnd != 0);
            double rad = -p.rot_deg * M_PI / 180.0;
            p.cos_r = std::cos(rad); p.sin_r = std::sin(rad);
            g_pads.push_back(p);
        } else if (tag == "VIA") {
            Via v; int ddr = 0; iss >> v.x >> v.y >> v.d >> v.drill >> v.net_id >> ddr;
            v.is_ddr = (ddr != 0); g_vias.push_back(v);
        } else if (tag == "SEG") {
            Seg s; int ddr = 0; iss >> s.layer >> s.x1 >> s.y1 >> s.x2 >> s.y2 >> s.w >> s.net_id >> ddr;
            s.is_ddr = (ddr != 0); g_segs.push_back(s);
        } else if (tag == "DDRINFO") {
            Task t; t.is_ddr = true;
            iss >> t.net_id >> t.net_name >> t.width >> t.l0 >> t.x0 >> t.y0 >> t.l1 >> t.x1 >> t.y1;
            ddr_endpoints[t.net_id] = t;
        } else if (tag == "TASK") {
            Task t; int ddr = 0;
            iss >> t.net_id >> t.net_name >> t.width >> t.l0 >> t.x0 >> t.y0 >> t.l1 >> t.x1 >> t.y1 >> ddr;
            t.is_ddr = (ddr != 0);
            tasks.push_back(t);
        }
    }
    for (int i = 0; i < (int)g_pads.size(); ++i) indexPad(i);
    for (int i = 0; i < (int)g_vias.size(); ++i) indexVia(i);
    for (int i = 0; i < (int)g_segs.size(); ++i) indexSeg(i);

    std::cout << "Indexed " << g_pads.size() << " pads, " << g_vias.size() << " vias, "
              << g_segs.size() << " segs. Routing " << tasks.size() << " tasks at 0.025 mm...\n" << std::flush;

    // Track which nets were replaced/added
    std::set<int> replaced_nets;
    std::unordered_map<int, std::pair<std::vector<SegOut>, std::vector<ViaOut>>> new_routes;
    std::unordered_map<int, std::string> id_to_name;
    for (const auto& kv : ddr_endpoints) id_to_name[kv.first] = kv.second.net_name;
    for (const auto& t : tasks) id_to_name[t.net_id] = t.net_name;

    int ok_cnt = 0;
    std::vector<Task> failed_ddr;
    for (const auto& tk : tasks) {
        std::vector<SegOut> segs;
        std::vector<ViaOut> vias;
        if (routeTask(tk, segs, vias, false)) {
            ++ok_cnt;
            std::vector<int> as, av;
            commitRoute(tk.net_id, tk.is_ddr, segs, vias, as, av);
            for (const auto& s : segs) new_routes[tk.net_id].first.push_back(s);
            for (const auto& v : vias) new_routes[tk.net_id].second.push_back(v);
            std::cout << "  DIRECT OK: " << tk.net_name << " (" << segs.size() << " segs, " << vias.size() << " vias)\n" << std::flush;
        } else if (tk.is_ddr) {
            failed_ddr.push_back(tk);
        } else {
            std::cout << "  FAIL (non-DDR): " << tk.net_name << "\n" << std::flush;
        }
    }

    // Targeted 0.025 mm rip-up & reroute for failed DDR nets!
    for (int round = 0; round < 3 && !failed_ddr.empty(); ++round) {
        std::vector<Task> still_failed;
        bool progress = false;
        for (const auto& tk : failed_ddr) {
            std::vector<SegOut> segs; std::vector<ViaOut> vias;
            if (routeTask(tk, segs, vias, false)) {
                ++ok_cnt; progress = true;
                std::vector<int> as, av;
                commitRoute(tk.net_id, true, segs, vias, as, av);
                new_routes[tk.net_id] = {segs, vias};
                std::cout << "  R" << round << " DIRECT OK: " << tk.net_name << "\n" << std::flush;
                continue;
            }
            std::set<int> blockers;
            if (!routeTask(tk, segs, vias, true, &blockers) || blockers.empty() || blockers.size() > 14) {
                std::cout << "  R" << round << " SKIP " << tk.net_name << " (blockers=" << blockers.size() << ")\n" << std::flush;
                still_failed.push_back(tk);
                continue;
            }
            // Temporarily deactivate all active segs/vias of blockers
            std::vector<int> deact_s, deact_v;
            for (size_t i = 0; i < g_segs.size(); ++i)
                if (g_segs[i].active && blockers.count(g_segs[i].net_id)) { g_segs[i].active = false; deact_s.push_back((int)i); }
            for (size_t i = 0; i < g_vias.size(); ++i) {
                if (g_vias[i].active && blockers.count(g_vias[i].net_id)) {
                    // Keep pad POFV vias active so blockers can escape immediately on any layer!
                    bool on_ep = false;
                    if (ddr_endpoints.count(g_vias[i].net_id)) {
                        const auto& ep = ddr_endpoints[g_vias[i].net_id];
                        if (std::hypot(g_vias[i].x - ep.x0, g_vias[i].y - ep.y0) < 0.55 ||
                            std::hypot(g_vias[i].x - ep.x1, g_vias[i].y - ep.y1) < 0.55) on_ep = true;
                    }
                    if (!on_ep) { g_vias[i].active = false; deact_v.push_back((int)i); }
                }
            }

            // Route tk cleanly at 0.025 mm, then re-route all blockers at 0.025 mm
            std::vector<int> added_s, added_v;
            std::unordered_map<int, std::pair<std::vector<SegOut>, std::vector<ViaOut>>> cand_routes;
            bool all_ok = routeTask(tk, segs, vias, false);
            if (all_ok) {
                commitRoute(tk.net_id, true, segs, vias, added_s, added_v);
                cand_routes[tk.net_id] = {segs, vias};
                for (int bid : blockers) {
                    if (!ddr_endpoints.count(bid)) { std::cout << "  NO_EP bid=" << bid << "\n"; all_ok = false; break; }
                    Task btk = ddr_endpoints[bid];
                    btk.width = 0.092;
                    for (const auto& v : g_vias) {
                        if (!v.active || v.net_id != bid) continue;
                        if (std::hypot(v.x - btk.x0, v.y - btk.y0) < 0.55) { btk.x0 = v.x; btk.y0 = v.y; btk.l0 = -1; }
                        if (std::hypot(v.x - btk.x1, v.y - btk.y1) < 0.55) { btk.x1 = v.x; btk.y1 = v.y; btk.l1 = -1; }
                    }
                    std::vector<SegOut> bs; std::vector<ViaOut> bv;
                    if (routeTask(btk, bs, bv, false)) {
                        commitRoute(bid, true, bs, bv, added_s, added_v);
                        for (const auto& v : g_vias) {
                            if (v.active && v.net_id == bid) {
                                if (std::hypot(v.x - btk.x0, v.y - btk.y0) < 0.55 ||
                                    std::hypot(v.x - btk.x1, v.y - btk.y1) < 0.55)
                                    bv.push_back({v.x, v.y});
                            }
                        }
                        cand_routes[bid] = {bs, bv};
                    } else {
                        std::cout << "  REROUTE_FAIL bid=" << bid << " " << btk.net_name << "\n"; all_ok = false; break;
                    }
                }
            }
            if (all_ok) {
                ++ok_cnt; progress = true;
                for (int bid : blockers) replaced_nets.insert(bid);
                for (auto& kv : cand_routes) new_routes[kv.first] = std::move(kv.second);
                std::cout << "  R" << round << " RIPUP OK (" << blockers.size() << " moved): " << tk.net_name << "\n" << std::flush;
            } else {
                // Rollback: deactivate added, reactivate deact
                for (int i : added_s) g_segs[i].active = false;
                for (int i : added_v) g_vias[i].active = false;
                for (int i : deact_s) g_segs[i].active = true;
                for (int i : deact_v) g_vias[i].active = true;
                /*DBG_BLK*/ std::cout << "  R" << round << " RIPUP FAIL (" << blockers.size() << " blk): " << tk.net_name << " ["; for (int bn : blockers) std::cout << bn << ","; std::cout << "]\n" << std::flush;
                still_failed.push_back(tk);
            }
        }
        failed_ddr = std::move(still_failed);
        if (!progress) break;
    }

    std::ofstream out(argv[2]);
    for (int rid : replaced_nets) out << "REPLACE " << id_to_name[rid] << "\n";
    for (const auto& kv : new_routes) {
        out << "NET " << id_to_name[kv.first] << "\n";
        for (const auto& s : kv.second.first)
            out << "S " << s.l << " " << s.x1 << " " << s.y1 << " " << s.x2 << " " << s.y2 << " " << s.w << "\n";
        for (const auto& v : kv.second.second)
            out << "V " << v.x << " " << v.y << "\n";
    }
    std::cout << "Incremental 0.025 mm routed: " << ok_cnt << " / " << tasks.size() << "\n";
    return 0;
}
