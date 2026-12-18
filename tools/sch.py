#!/usr/bin/env python3
"""
Tiny KiCad schematic writer used by gen_schematic.py.

* reads .kicad_sym libraries (own + KiCad stock) to get pin positions and embed symbol definitions
* writes .kicad_sch sheets where every connection is made with global labels placed exactly on pin ends
  (no wires), plus no-connect flags on pins that are intentionally unused
"""
import re
import uuid
from pathlib import Path

_MAC_STOCK = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")
STOCK = _MAC_STOCK if _MAC_STOCK.exists() else Path("/usr/share/kicad/symbols")
NS = uuid.UUID("6f1c2f7e-1b0a-4f55-9d57-3e1f2a0c0d11")


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


# ----------------------------------------------------------------- s-expression
class Node(list):
    start = end = 0


def parse(text):
    root, stack, i, n = Node(), [], 0, len(text)
    stack = [root]
    while i < n:
        c = text[i]
        if c == "(":
            nd = Node(); nd.start = i
            stack[-1].append(nd); stack.append(nd); i += 1
        elif c == ")":
            nd = stack.pop(); nd.end = i + 1; i += 1
        elif c == '"':
            j = i + 1
            while text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            stack[-1].append(text[i + 1:j]); i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            stack[-1].append(text[i:j]); i = j
    return root


def find(node, key):
    return [c for c in node if isinstance(c, Node) and c and c[0] == key]


class Lib:
    def __init__(self, nickname, path):
        self.nick, self.text = nickname, Path(path).read_text()
        self.syms = {}
        for s in find(parse(self.text)[0], "symbol"):
            self.syms[s[1]] = s

    def raw(self, name):
        s = self.syms[name]
        txt = self.text[s.start:s.end]
        assert "(extends" not in txt, f"{name} uses extends"
        return txt.replace(f'(symbol "{name}"', f'(symbol "{self.nick}:{name}"', 1)

    def pins(self, name):
        """-> {unit: [(number, pin_name, x, y, angle)]}"""
        out = {}
        for sub in find(self.syms[name], "symbol"):
            m = re.fullmatch(re.escape(name) + r"_(\d+)_(\d+)", sub[1])
            unit = int(m.group(1))
            for p in find(sub, "pin"):
                at = find(p, "at")[0]
                num = find(p, "number")[0][1]
                nm = find(p, "name")[0][1]
                out.setdefault(unit, []).append((num, nm, float(at[1]), float(at[2]), float(at[3])))
        return out

    def pinsets(self, name):
        pu = self.pins(name)
        if 0 in pu:                       # unit 0 = common to all units
            common = pu.pop(0)
            if not pu:
                pu[1] = []
            for u in pu:
                pu[u] = pu[u] + common
        return pu


# --------------------------------------------------------------------- schematic
class Sheet:
    def __init__(self, project, root_uuid, sheet_uuid, title, paper="A2"):
        self.project, self.root, self.sheet, self.title, self.paper = project, root_uuid, sheet_uuid, title, paper
        self.libs, self.embed, self.items, self.n = {}, {}, [], 0
        self.refs = {}

    def lib(self, lib):
        self.libs[lib.nick] = lib

    def _embed(self, lib_id):
        nick, name = lib_id.split(":")
        if lib_id not in self.embed:
            self.embed[lib_id] = self.libs[nick].raw(name)

    def place(self, lib_id, ref, value, footprint, x, y, unit=1, labels=None, nc=(), datasheet="~", extra=None):
        """Place a symbol (or one unit of it).  labels: {pin_number: net}; nc: iterable of pin numbers (no-connect);
        pins not mentioned stay open.  Returns the occupied (w, h) box."""
        nick, name = lib_id.split(":")
        lib = self.libs[nick]
        self._embed(lib_id)
        pins = lib.pinsets(name).get(unit) or lib.pinsets(name)[1]
        self.n += 1
        u = uid(self.title, ref, unit, self.n)
        pr = lambda k, v, dy, hide=False: (
            f'\t\t(property {q(k)} {q(v)}\n\t\t\t(at {x:.2f} {y + dy:.2f} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)'
            + ("\n\t\t\t\t(hide yes)" if hide else "") + "\n\t\t\t)\n\t\t)")
        props = [pr("Reference", ref, -3.81), pr("Value", value, 3.81), pr("Footprint", footprint, 0, True),
                 pr("Datasheet", datasheet, 0, True)]
        for k, v in (extra or {}).items():
            props.append(pr(k, v, 0, True))
        pinuids = "\n".join(f'\t\t(pin {q(p[0])}\n\t\t\t(uuid {q(uid(u, p[0]))})\n\t\t)' for p in pins)
        self.items.append(
            f'\t(symbol\n\t\t(lib_id {q(lib_id)})\n\t\t(at {x:.2f} {y:.2f} 0)\n\t\t(unit {unit})\n\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom {"no" if ref == "J5" else "yes"})\n\t\t(on_board yes)\n\t\t(dnp {"yes" if getattr(self, "dnp_next", False) else "no"})\n\t\t(uuid {q(u)})\n' + "\n".join(props) + "\n" + pinuids +
            f'\n\t\t(instances\n\t\t\t(project {q(self.project)}\n\t\t\t\t(path {q("/" + self.root + self.sheet)}\n'
            f'\t\t\t\t\t(reference {q(ref)})\n\t\t\t\t\t(unit {unit})\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
        labels = labels or {}
        ncs = set(nc)
        for num, pname, px, py, ang in pins:
            X, Y = x + px, y - py
            if num in labels and labels[num]:
                self.label(labels[num], X, Y, ang)
            elif num in ncs:
                self.items.append(f'\t(no_connect\n\t\t(at {X:.2f} {Y:.2f})\n\t\t(uuid {q(uid(u, "nc", num))})\n\t)')
        xs = [p[2] for p in pins]; ys = [p[3] for p in pins]
        return (max(xs) - min(xs), max(ys) - min(ys))

    def label(self, net, x, y, pin_angle):
        ang = {0: 180, 180: 0, 270: 90, 90: 270}[int(pin_angle) % 360]
        just = "right" if ang in (180, 270) else "left"
        self.n += 1
        self.items.append(
            f'\t(global_label {q(net)}\n\t\t(shape bidirectional)\n\t\t(at {x:.2f} {y:.2f} {ang})\n\t\t(fields_autoplaced yes)\n'
            f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {just})\n\t\t)\n'
            f'\t\t(uuid {q(uid(self.title, "gl", self.n))})\n'
            f'\t\t(property "Intersheet References" "${{INTERSHEET_REFS}}"\n\t\t\t(at {x:.2f} {y:.2f} 0)\n'
            f'\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n\t)')

    def text(self, s, x, y, size=2.54):
        self.n += 1
        self.items.append(
            f'\t(text {q(s)}\n\t\t(exclude_from_sim no)\n\t\t(at {x:.2f} {y:.2f} 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size})\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n'
            f'\t\t(uuid {q(uid(self.title, "tx", self.n))})\n\t)')

    def write(self, path):
        body = "\n".join(self.embed.values())
        txt = (f'(kicad_sch\n\t(version 20250114)\n\t(generator "rr_gen_sch")\n\t(generator_version "1.0")\n'
               f'\t(uuid {q(self.sheet.strip("/") if self.sheet else self.root)})\n\t(paper {q(self.paper)})\n'
               f'\t(title_block\n\t\t(title {q(self.title)})\n\t\t(company "DanimanX")\n\t)\n'
               f'\t(lib_symbols\n{body}\n\t)\n' + "\n".join(self.items) +
               '\n\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
        Path(path).write_text(txt)


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'
