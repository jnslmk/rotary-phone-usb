#!/usr/bin/env python3
"""Route the board with Freerouting and write the result as tracks for PCBcraft.

    python autoroute.py check      # placement overlap check
    python autoroute.py route      # write kicad-src/rotary-phone.dsn, run Freerouting, write routes.json
    python autoroute.py routes     # rewrite routes.json from the existing session (stitching changes only)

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
# Bottom-layer keepout under the codec's analog supply filter (FB1, C7, C8), so the USB pair stays off it.
FILTER_KEEPOUT = (33.5, 16.2, 45.5, 18.2)
# Ground stitching after routing: grid step, minimum spacing, and via-edge clearance to other nets.
# The clearance is well above the 0.3 mm pour clearance so the via sits in open pour, not in a sliver.
STITCH_STEP, STITCH_SPACING, STITCH_CLEARANCE = 1.0, 7.0, 0.8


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
    """Ground vias inside the exposed pads of the ESP32 module and the codec (fixed before routing).

    The module footprint already carries nine via pads in its pad 41; the codec pad (1.7 mm) gets four
    vias at its corners, 0.9 mm apart.
    """
    vias = [(p["x"], p["y"]) for p in world_pads() if (p["ref"], p["pad"]) == ("U3", "41")]
    for p in world_pads():
        if (p["ref"], p["pad"]) == ("U4", "21"):
            vias += [(p["x"] + dx, p["y"] + dy) for dx in (-0.45, 0.45) for dy in (-0.45, 0.45)]
    return vias


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def ground_stitching(tracks, vias):
    """GND vias on free spots after routing, so both pours join wherever a track splits one of them.

    A spot is free when the via keeps STITCH_CLEARANCE from all other copper, stays off part bodies,
    the antenna area, the mounting holes and the board edge. Spots are taken greedily on a grid,
    at least STITCH_SPACING from each other and from existing GND vias.
    """
    r = VIA[0] / 2000 + STITCH_CLEARANCE
    pads = world_pads()
    boxes = list(body_boxes().values())
    ax0, ay0, ax1, ay1 = gb.ANTENNA_KEEPOUT
    taken = [tuple(v["at"]) for v in vias if v["net"] == "GND"]
    others = [tuple(v["at"]) for v in vias]
    found = []
    steps_x = int((gb.BOARD_W - 3) / STITCH_STEP) + 1
    steps_y = int((gb.BOARD_H - 3) / STITCH_STEP) + 1
    for j in range(steps_y):
        for i in range(steps_x):
            x, y = 1.5 + i * STITCH_STEP, 1.5 + j * STITCH_STEP
            if ax0 - 1 < x < ax1 + 1 and y < ay1 + 1:
                continue
            if any(math.hypot(x - hx, y - hy) < 3.5 for hx, hy in gb.MOUNTING_HOLES):
                continue
            if any(bx0 - 0.3 < x < bx1 + 0.3 and by0 - 0.3 < y < by1 + 0.3 for bx0, by0, bx1, by1 in boxes):
                continue
            if any(math.hypot(x - vx, y - vy) < STITCH_SPACING for vx, vy in taken + found):
                continue
            if any(math.hypot(x - vx, y - vy) < VIA[0] / 1000 + STITCH_CLEARANCE for vx, vy in others):
                continue
            if any(max(abs(x - p["x"]) - p["w"] / 2, 0) ** 2 + max(abs(y - p["y"]) - p["h"] / 2, 0) ** 2 < r * r
                   for p in pads):
                continue
            if any(_seg_dist(x, y, *a, *b) < r + t["width"] / 2
                   for t in tracks for a, b in zip(t["points"], t["points"][1:])):
                continue
            found.append((x, y))
    return found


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
    x0, y0, x1, y1 = FILTER_KEEPOUT
    out.append(f'    (keepout "analog_filter" (rect B.Cu {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    out.append(f'    (via "via{VIA[0]}")')
    out.append(f'    (rule (width {WIDTH_UM["signal"]}) (clearance {CLEARANCE_UM}))')
    # Vias stay out of SMD pads; the exposed-pad vias are fixed in the wiring section instead.
    out.append('    (control (via_at_smd off))')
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
    # Freerouting turns via_in_pad on by itself when the board already has vias in pads (the exposed-pad
    # vias above), so switch it off explicitly: JLC leaves vias untented and solder would wick down them.
    subprocess.run([FREEROUTING, "-de", DSN, "-do", SES, f"--router.autorouter.max_passes={passes}",
                    "--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
                    "--gui.enabled=false"], check=True, timeout=3600)
    write_routes()


def write_routes():
    """routes.json from the Freerouting session plus the fixed exposed-pad vias and ground stitching."""
    tracks, vias = read_ses()
    known = {(round(v["at"][0], 3), round(v["at"][1], 3)) for v in vias}
    vias += [{"net": "GND", "at": (x, y)} for x, y in stitch_vias() if (round(x, 3), round(y, 3)) not in known]
    stitching = ground_stitching(tracks, vias)
    vias += [{"net": "GND", "at": (x, y)} for x, y in stitching]
    with open(ROUTES, "w") as f:
        json.dump({"tracks": tracks, "vias": vias}, f, indent=1)
    print(f"{len(tracks)} tracks, {len(vias)} vias ({len(stitching)} ground stitching) -> {ROUTES}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        sys.exit(1 if check() else 0)
    elif cmd == "dsn":
        print(write_dsn())
    elif cmd == "route":
        route()
    elif cmd == "routes":
        write_routes()
