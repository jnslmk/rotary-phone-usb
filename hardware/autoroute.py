#!/usr/bin/env python3
"""Route the board with Freerouting and write the result as tracks for PCBcraft.

    python autoroute.py check      # placement overlap check
    python autoroute.py route      # write kicad-src/rotary-phone.dsn, run Freerouting, write routes.json

Freerouting (https://github.com/freerouting/freerouting) reads a Specctra DSN file
and writes a session (.ses). The board geometry comes from gen_board.py.
"""
import json
import math
import os
import re
import subprocess
import sys

import gen_board as gb
import gen_schematic as gs

HERE = os.path.dirname(os.path.abspath(__file__))
DSN = os.path.join(gs.OUT, "rotary-phone.dsn")
SES = os.path.join(gs.OUT, "rotary-phone.ses")
ROUTES = os.path.join(HERE, "routes.json")
FREEROUTING = os.environ.get(
    "FREEROUTING", os.path.expanduser("~/.local/share/freerouting/linux/freerouting-2.6.0-linux-x64/bin/freerouting"))

# VBUS and +5V carry the full load; GND and the 3.3 V rails also reach 0.4 mm-pitch codec pins.
CLASSES = {"power": {"VBUS", "+5V"}, "supply": {"GND", "+3V3", "+3V3A", "RELAY_COIL_N"}}
WIDTH_UM = {"power": 500, "supply": 300, "signal": 250}
CLEARANCE_UM = 200
VIA = (600, 300)  # diameter, drill in um


def rot(x, y, deg):
    """Rotate counterclockwise on screen (Y down), as KiCad and PCBcraft do."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def world_pads():
    """Every pad on the board: ref, number, net, centre, size along the board axes, shape, drill."""
    pads = []
    for ref, skey, value, fpname, conns in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        for line in gb.load(fpname):
            if not line.startswith("(pad "):
                continue
            m = re.match(r'\(pad "([^"]*)" (\S+) (\S+) \(at (\S+) (\S+)(?: (\S+))?\) \(size (\S+) (\S+)\)', line)
            number, kind, shape, x, y, a, w, h = m.groups()
            x, y, w, h = float(x), float(y), float(w), float(h)
            angle = (float(a or 0) + r) % 180
            if abs(angle - 90) < 1:
                w, h = h, w
            dx, dy = rot(x, y, r)
            drill = re.search(r"\(drill (oval )?([0-9.]+)", line)
            pads.append({
                "ref": ref, "pad": number, "net": conns.get(number), "x": cx + dx, "y": cy + dy, "w": w, "h": h,
                "shape": shape, "kind": kind,
                "drill": None if not drill else float(drill.group(2)),
            })
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        pads.append({"ref": f"H{i}", "pad": "", "net": None, "x": hx, "y": hy, "w": 3.2, "h": 3.2,
                     "shape": "circle", "kind": "np_thru_hole", "drill": 3.2})
    return pads


def body_boxes():
    """Rough keep-apart box per part: pads plus silkscreen/courtyard lines, in board coordinates."""
    boxes = {}
    for ref, skey, value, fpname, conns in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        pts = []
        for line in gb.load(fpname):
            for m in re.finditer(r"\((?:start|end|xy) (\S+) (\S+?)\)", line):
                if line.startswith("(fp_"):
                    pts.append(rot(float(m.group(1)), float(m.group(2)), r))
        for p in world_pads():
            if p["ref"] == ref:
                pts += [(p["x"] - cx - p["w"] / 2, p["y"] - cy - p["h"] / 2), (p["x"] - cx + p["w"] / 2, p["y"] - cy + p["h"] / 2)]
        xs = [cx + x for x, _ in pts]
        ys = [cy + y for _, y in pts]
        boxes[ref] = (min(xs), min(ys), max(xs), max(ys))
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        boxes[f"H{i}"] = (hx - 3, hy - 3, hx + 3, hy + 3)
    return boxes


def check():
    boxes = body_boxes()
    problems = 0
    refs = sorted(boxes)
    for i, a in enumerate(refs):
        ax0, ay0, ax1, ay1 = boxes[a]
        if ax0 < -0.5 or ay0 < -0.5 or ax1 > gb.BOARD_W + 0.5 or ay1 > gb.BOARD_H + 0.5:
            print(f"{a} leaves the board: {boxes[a]}")
            problems += 1
        for b in refs[i + 1:]:
            bx0, by0, bx1, by1 = boxes[b]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                print(f"overlap {a} {b}")
                problems += 1
    print(f"{problems} placement problems")
    return problems


def stitch_vias():
    """Ground vias inside the exposed pads of the ESP32 module and the codec (fixed before routing)."""
    return [(p["x"], p["y"]) for p in world_pads() if (p["ref"], p["pad"]) in (("U3", "41"), ("U4", "21"))]


def um(v):
    return int(round(v * 1000))


def write_dsn():
    pads = world_pads()
    nets = {}
    for p in pads:
        if p["net"]:
            nets.setdefault(p["net"], []).append(p)
    out = ['(pcb rotary-phone',
           '  (parser (string_quote ") (space_in_quoted_tokens on) (host_cad "gen_board") (host_version 1))',
           '  (resolution um 10) (unit um)',
           '  (structure',
           '    (layer F.Cu (type signal) (property (index 0)))',
           '    (layer B.Cu (type signal) (property (index 1)))',
           f'    (boundary (path pcb 0 0 0 {um(gb.BOARD_W)} 0 {um(gb.BOARD_W)} {-um(gb.BOARD_H)} 0 {-um(gb.BOARD_H)} 0 0))']
    x0, y0, x1, y1 = gb.ANTENNA_KEEPOUT
    out.append(f'    (keepout "antenna" (rect signal {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    out.append(f'    (via "via{VIA[0]}")')
    out.append(f'    (rule (width {WIDTH_UM["signal"]}) (clearance {CLEARANCE_UM}))')
    out.append('  )')
    # One image per pad, placed at its board position, so no rotation is left to interpretation.
    out.append('  (placement')
    for i, p in enumerate(pads):
        out.append(f'    (component "img{i}" (place "{p["ref"]}#{p["pad"]}#{i}" {um(p["x"])} {-um(p["y"])} front 0))')
    out.append('  )')
    out.append('  (library')
    for i, p in enumerate(pads):
        out.append(f'    (image "img{i}" (pin "ps{i}" "{p["pad"] or "x"}" 0 0))')
        layers = ["F.Cu"] if p["kind"] == "smd" else ["F.Cu", "B.Cu"]
        shapes = []
        for layer in layers:
            if p["kind"] == "np_thru_hole":
                shapes.append(f'(shape (circle {layer} {um(p["w"])}))')
            elif p["shape"] == "circle":
                shapes.append(f'(shape (circle {layer} {um(p["w"])}))')
            elif p["shape"] == "oval":
                r = min(p["w"], p["h"]) / 2
                if p["w"] >= p["h"]:
                    seg = f'{-um(p["w"] / 2 - r)} 0 {um(p["w"] / 2 - r)} 0'
                else:
                    seg = f'0 {-um(p["h"] / 2 - r)} 0 {um(p["h"] / 2 - r)}'
                shapes.append(f'(shape (path {layer} {um(2 * r)} {seg}))')
            else:
                shapes.append(f'(shape (rect {layer} {-um(p["w"] / 2)} {-um(p["h"] / 2)} {um(p["w"] / 2)} {um(p["h"] / 2)}))')
        out.append(f'    (padstack "ps{i}" {" ".join(shapes)} (attach off))')
    d, _ = VIA
    out.append(f'    (padstack "via{d}" (shape (circle F.Cu {d})) (shape (circle B.Cu {d})) (attach off))')
    out.append('  )')
    out.append('  (network')
    for net, members in sorted(nets.items()):
        pins = " ".join(f'"{p["ref"]}#{p["pad"]}#{pads.index(p)}"-"{p["pad"]}"' for p in members)
        out.append(f'    (net "{net}" (pins {pins}))')
    grouped = set().union(*CLASSES.values())
    for cls, names in (("power", sorted(n for n in nets if n in CLASSES["power"])),
                       ("supply", sorted(n for n in nets if n in CLASSES["supply"])),
                       ("signal", sorted(n for n in nets if n not in grouped))):
        out.append(f'    (class {cls} {" ".join(chr(34) + n + chr(34) for n in names)}'
                   f' (circuit (use_via "via{d}")) (rule (width {WIDTH_UM[cls]}) (clearance {CLEARANCE_UM})))')
    out.append('  )')
    out.append('  (wiring')
    for x, y in stitch_vias():
        out.append(f'    (via "via{d}" {um(x)} {-um(y)} (net "GND") (type fix))')
    out.append('  )')
    out.append(')')
    with open(DSN, "w") as f:
        f.write("\n".join(out) + "\n")
    return DSN


def tokens(text):
    return re.findall(r'"[^"]*"|\(|\)|[^\s()]+', text)


def parse(text):
    stack = [[]]
    for t in tokens(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(t.strip('"'))
    return stack[0][0]


def find(node, head):
    for child in node:
        if isinstance(child, list) and child and child[0] == head:
            yield child


def read_ses():
    tree = parse(open(SES).read())
    routes = next(find(tree, "routes"))
    res = next(find(routes, "resolution"))
    scale = 1000.0 * float(res[2])  # units per mm
    tracks, vias = [], []
    for net in find(next(find(routes, "network_out")), "net"):
        name = net[1]
        for wire in find(net, "wire"):
            path = next(find(wire, "path"))
            layer, width = path[1], float(path[2]) / scale
            coords = [float(v) for v in path[3:] if not isinstance(v, list)]
            pts = [(coords[i] / scale, -coords[i + 1] / scale) for i in range(0, len(coords), 2)]
            tracks.append({"net": name, "layer": layer, "width": width, "points": pts})
        for via in find(net, "via"):
            vias.append({"net": name, "at": (float(via[2]) / scale, -float(via[3]) / scale)})
    return tracks, vias


def route(passes=100):
    write_dsn()
    if os.path.exists(SES):
        os.remove(SES)
    subprocess.run([FREEROUTING, "-de", DSN, "-do", SES, "-mp", str(passes), "--gui.enabled=false"],
                   check=True, timeout=3600)
    tracks, vias = read_ses()
    with open(ROUTES, "w") as f:
        known = {(round(v["at"][0], 3), round(v["at"][1], 3)) for v in vias}
        vias += [{"net": "GND", "at": (x, y)} for x, y in stitch_vias() if (round(x, 3), round(y, 3)) not in known]
        json.dump({"tracks": tracks, "vias": vias}, f, indent=1)
    print(f"{len(tracks)} tracks, {len(vias)} vias -> {ROUTES}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        sys.exit(1 if check() else 0)
    elif cmd == "dsn":
        print(write_dsn())
    elif cmd == "route":
        route()
