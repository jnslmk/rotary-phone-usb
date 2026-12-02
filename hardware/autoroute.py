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
USB_LAYER = None  # "F.Cu" pins the USB pair to one layer (use_layer); it left 4 connections unrouted, see README
# The bell boost input and switch node get 0.4 mm: wide enough for the ~1 A inductor peaks, narrow enough
# for the 0.65 mm-pitch TPS61170 pins. The 28 V rail and the bell coil lines carry under 20 mA.
CLASSES = {"power": {"VBUS", "+5V"}, "supply": {"GND", "+3V3", "+3V3A", "RELAY_COIL_N", "VBELL", "BELL_A", "BELL_B"},
           "boost": {"VBST_IN", "BST_SW"},
           "usb": {"USB_DN", "USB_DP", "USB_DN_ESP", "USB_DP_ESP"}}
WIDTH_UM = {"power": 500, "supply": 300, "boost": 400, "usb": 250, "signal": 250}
CLEARANCE_UM = 200
VIA = (600, 300)  # diameter, drill in um
# B.Cu is kept as a near-solid ground plane (Espressif 2-layer guidance): Freerouting gets a high per-layer
# trace cost on B.Cu (autoroute_settings in the DSN structure) so it routes on F.Cu and uses B.Cu only for
# short jumpers. Cost per mm relative to F.Cu = 1.0; via cost in the same units.
BCU_COST = 20.0
LAYER_COSTS = {"F.Cu": ("horizontal", 1.0, 1.0), "B.Cu": ("vertical", BCU_COST, BCU_COST)}
VIA_COST = 100
# No bottom-layer routing under these regions, so the ground plane there stays unbroken:
# (name, x0, y0, x1, y1) in mm. The codec analog side, the supply filter, the LDO and the module body.
BCU_KEEPOUTS = [
    ("analog_filter", 33.5, 16.2, 45.5, 18.2),
    ("codec_analog", 38.0, 18.0, 49.0, 27.0),
    ("ldo", 16.5, 4.0, 27.0, 15.0),
    ("module", 64.3, 0.0, 83.7, 27.4),
    ("bell_boost", 72.0, 40.4, 84.4, 47.0),  # boost switching loop: keep the plane under it whole
]
# Ground stitching after routing: greedy spots on a 1 mm grid. Spacing is dense (5 mm) near the module,
# the USB path and the codec, sparse (9 mm) elsewhere, plus a row along the board edges.
# The clearance is well above the 0.3 mm pour clearance so the via sits in open pour, not in a sliver.
STITCH_STEP, STITCH_CLEARANCE = 1.0, 0.8
STITCH_DENSE, STITCH_SPARSE = 5.0, 9.0
EDGE_PITCH, EDGE_INSETS = 5.0, (1.25, 1.0, 1.5)
FIDUCIAL_CLEARANCE = 2.0
MODULE_MARGIN, CODEC_MARGIN, USB_MARGIN = 3.0, 6.0, 3.0
# Bell driver: fixed ground vias right beside the boost's GND returns (U6 GND/EP and C33, the input cap C30)
# and the H-bridge pad, so the switching loop closes into the bottom plane within a few mm; the block also
# gets the dense stitching grid.
BELL_GND_VIAS = [(81.0, 44.0), (76.6, 40.3), (77.6, 52.5)]
BELL_MARGIN = 2.0
# The boost's high di/dt paths are fixed before routing, so Freerouting cannot detour them (left to itself it
# ran the switch node 16 mm round the block through two vias): (net, layer, width mm, points).
FIXED_WIRES = [
    ("BST_SW", "F.Cu", 0.4, [(76.1, 44.35), (77.8, 44.35), (77.8, 42.0)]),   # L1.2 -> U6.4 SW -> D3 anode
    ("VBELL", "F.Cu", 0.4, [(81.2, 41.7), (83.2, 41.7)]),                    # D3 cathode -> C33
    ("GND", "F.Cu", 0.4, [(80.03, 44.35), (83.2, 44.35)]),                   # U6.3 GND -> C33 return
    ("VBST_IN", "F.Cu", 0.4, [(73.3, 41.4), (73.3, 44.0)]),                  # C30 -> L1.1
    ("VBST_IN", "F.Cu", 0.3, [(77.97, 45.0), (77.97, 46.3), (77.38, 46.9), (77.38, 47.7)]),  # U6.5/6 -> C31
]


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


def _box_dist(x, y, box):
    x0, y0, x1, y1 = box
    return math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))


def ground_stitching(tracks, vias):
    """GND vias on free spots after routing, so both pours join wherever a track splits one of them.

    A spot is free when the via keeps STITCH_CLEARANCE from all other copper, stays off part bodies,
    the antenna area, the mounting holes, the fiducials and the board edge. Spots are taken greedily
    on a grid, STITCH_DENSE apart near the module (body + 3 mm), the USB path (J1, U1, R35/R36 and
    the USB_D tracks + 3 mm) and the codec (+- 6 mm), STITCH_SPARSE apart elsewhere, then a row along
    the board edges (EDGE_PITCH apart, 1-1.5 mm in from the edge).
    """
    r = VIA[0] / 2000 + STITCH_CLEARANCE
    pads = world_pads()
    bodies = body_boxes()
    boxes = list(bodies.values())
    ax0, ay0, ax1, ay1 = gb.ANTENNA_KEEPOUT
    dense = [(bodies["U3"], MODULE_MARGIN), (bodies["U4"], CODEC_MARGIN)]
    dense += [(bodies[ref], USB_MARGIN + 1) for ref in ("J1", "U1", "R35", "R36")]
    dense += [(bodies[ref], BELL_MARGIN) for ref in ("U5", "U6", "L1", "D3", "C33", "U7")]
    usb = [(a, b) for t in tracks if t["net"].startswith("USB_D") for a, b in zip(t["points"], t["points"][1:])]
    taken = [tuple(v["at"]) for v in vias if v["net"] == "GND"]
    others = [tuple(v["at"]) for v in vias]
    found = []

    def free(x, y):
        if ax0 - 1 < x < ax1 + 1 and y < ay1 + 1:
            return False
        if any(math.hypot(x - hx, y - hy) < 3.5 for hx, hy in gb.MOUNTING_HOLES):
            return False
        if any(math.hypot(x - fx, y - fy) < FIDUCIAL_CLEARANCE for fx, fy in gb.FIDUCIALS):
            return False
        if any(bx0 - 0.3 < x < bx1 + 0.3 and by0 - 0.3 < y < by1 + 0.3 for bx0, by0, bx1, by1 in boxes):
            return False
        if any(math.hypot(x - vx, y - vy) < VIA[0] / 1000 + STITCH_CLEARANCE for vx, vy in others + found):
            return False
        if any(max(abs(x - p["x"]) - p["w"] / 2, 0) ** 2 + max(abs(y - p["y"]) - p["h"] / 2, 0) ** 2 < r * r
               for p in pads):
            return False
        return not any(_seg_dist(x, y, *a, *b) < r + t["width"] / 2
                       for t in tracks for a, b in zip(t["points"], t["points"][1:]))

    def spacing(x, y):
        if any(_box_dist(x, y, box) <= m for box, m in dense) or any(_seg_dist(x, y, *a, *b) <= USB_MARGIN for a, b in usb):
            return STITCH_DENSE
        return STITCH_SPARSE

    steps_x = int((gb.BOARD_W - 3) / STITCH_STEP) + 1
    steps_y = int((gb.BOARD_H - 3) / STITCH_STEP) + 1
    for j in range(steps_y):
        for i in range(steps_x):
            x, y = 1.5 + i * STITCH_STEP, 1.5 + j * STITCH_STEP
            sp = spacing(x, y)
            if any(math.hypot(x - vx, y - vy) < sp for vx, vy in taken + found):
                continue
            if free(x, y):
                found.append((x, y))
    # Edge row: walk each edge in 0.5 mm steps, take a spot when no edge via is within EDGE_PITCH.
    W, H = gb.BOARD_W, gb.BOARD_H
    edge = [(x, y) for x, y in taken + found if min(x, y, W - x, H - y) <= 1.6]
    for inset in EDGE_INSETS:
        path = [(i * 0.5, inset) for i in range(int(W / 0.5) + 1)] + [(W - inset, j * 0.5) for j in range(int(H / 0.5) + 1)] \
            + [(W - i * 0.5, H - inset) for i in range(int(W / 0.5) + 1)] + [(inset, H - j * 0.5) for j in range(int(H / 0.5) + 1)]
        for x, y in path:
            if not (inset - 1e-6 <= x <= W - inset + 1e-6 and inset - 1e-6 <= y <= H - inset + 1e-6):
                continue
            if any(math.hypot(x - vx, y - vy) < EDGE_PITCH * 0.85 for vx, vy in edge):
                continue
            if any(math.hypot(x - vx, y - vy) < 2.5 for vx, vy in taken + found):
                continue
            if free(x, y):
                found.append((x, y))
                edge.append((x, y))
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
    for name, x0, y0, x1, y1 in BCU_KEEPOUTS:
        out.append(f'    (keepout "{name}" (rect B.Cu {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    # Fiducials: keep top copper out of the 2 mm mask opening plus clearance.
    for i, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
        r = 1.0 + CLEARANCE_UM / 1000
        out.append(f'    (keepout "fid{i}" (rect F.Cu {um(fx - r)} {-um(fy + r)} {um(fx + r)} {-um(fy - r)}))')
    out.append(f'    (via "via{VIA[0]}")')
    out.append('    (autoroute_settings (fanout off) (autoroute on) (postroute on) (vias on)'
               f' (via_costs {VIA_COST}) (plane_via_costs 5) (start_ripup_costs 100) (start_pass_no 1)')
    for layer, (direction, pref, against) in LAYER_COSTS.items():
        out.append(f'      (layer_rule {layer} (active on) (preferred_direction {direction})'
                   f' (preferred_direction_trace_costs {pref}) (against_preferred_direction_trace_costs {against}))')
    out.append('    )')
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
                       ("usb", sorted(n for n in nets if n in CLASSES["usb"])),
                       ("supply", sorted(n for n in nets if n in CLASSES["supply"])),
                       ("boost", sorted(n for n in nets if n in CLASSES["boost"])),
                       ("signal", sorted(n for n in nets if n not in grouped))):
        out.append(f'    (class {cls} {" ".join(chr(34) + n + chr(34) for n in names)}'
                   f' (circuit (use_via "via{d}"){f" (use_layer {USB_LAYER})" if cls == "usb" and USB_LAYER else ""}) (rule (width {WIDTH_UM[cls]}) (clearance {CLEARANCE_UM})))')
    out.append('  )')
    out.append('  (wiring')
    for x, y in stitch_vias() + BELL_GND_VIAS:
        out.append(f'    (via "via{d}" {um(x)} {-um(y)} (net "GND") (type fix))')
    for net, layer, width, pts in FIXED_WIRES:
        coords = " ".join(f"{um(x)} {-um(y)}" for x, y in pts)
        out.append(f'    (wire (path {layer} {um(width)} {coords}) (net "{net}") (type fix))')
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


MIN_SEGMENT = 0.1  # mm; PCBcraft's zone fill fails on shorter track segments


def _clean_forward(points, tol=1e-6):
    """Drop zero-length segments and interior points closer than MIN_SEGMENT to the last kept point
    (an interior point too close to the exact last point is dropped instead), then merge consecutive
    collinear segments. The first and last point stay exact."""
    pts = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, pts[-1]) >= MIN_SEGMENT:
            pts.append(p)
    last = points[-1]
    while len(pts) > 1 and math.dist(last, pts[-1]) < MIN_SEGMENT:
        pts.pop()
    pts.append(last)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        dot = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
        if abs(cross) / max(math.dist(a, c), 1e-9) < tol and dot > 0:
            continue
        out.append(b)
    out.append(pts[-1])
    return out


def _corner(points):
    """Replace each run of sub-MIN_SEGMENT segments between two long segments by the point where the two
    long segments' lines meet, so both keep their exact position. Skipped when the lines do not meet
    close to the run (parallel jogs are left to _slide)."""
    pts = list(points)
    i = 1
    while i < len(pts) - 2:
        if math.dist(pts[i], pts[i + 1]) >= MIN_SEGMENT:
            i += 1
            continue
        j = i
        while j + 1 < len(pts) - 1 and math.dist(pts[j], pts[j + 1]) < MIN_SEGMENT:
            j += 1
        # run is pts[i..j]; incoming segment pts[i-1] -> pts[i], outgoing pts[j] -> pts[j+1]
        a, b, c, d = pts[i - 1], pts[i], pts[j], pts[j + 1]
        r = (b[0] - a[0], b[1] - a[1])
        q = (d[0] - c[0], d[1] - c[1])
        det = r[0] * q[1] - r[1] * q[0]
        if abs(det) > 1e-9 and math.dist(a, b) >= MIN_SEGMENT and math.dist(c, d) >= MIN_SEGMENT:
            t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / det
            X = (a[0] + t * r[0], a[1] + t * r[1])
            ra = math.dist(a, b)
            ahead_in = ((X[0] - a[0]) * r[0] + (X[1] - a[1]) * r[1]) / ra
            back_out = ((d[0] - X[0]) * q[0] + (d[1] - X[1]) * q[1]) / math.dist(c, d)
            if (ahead_in >= MIN_SEGMENT and back_out >= MIN_SEGMENT and math.dist(X, b) < 0.2 and math.dist(X, c) < 0.2):
                pts[i:j + 1] = [X]
                continue
        i = j + 1
    return pts


def _slide(points):
    """Lengthen each sub-MIN_SEGMENT segment by sliding one of its interior ends along the neighbouring
    segment's line, so that neighbour keeps its exact position (dropping the point would tilt it)."""
    pts = list(points)
    goal = MIN_SEGMENT + 1e-4
    for _ in range(4 * len(pts)):
        i = next((k for k in range(len(pts) - 1) if math.dist(pts[k], pts[k + 1]) < MIN_SEGMENT), None)
        if i is None:
            return pts
        moved = False
        # (moving point index, neighbour beyond it, fixed other end)
        for mv, nb, fixed in ((i, i - 1, i + 1), (i + 1, i + 2, i)):
            if not 0 < mv < len(pts) - 1 or not 0 <= nb < len(pts):
                continue
            P, O, Q = pts[mv], pts[nb], pts[fixed]
            d = math.dist(P, O)
            if d < 1e-9:
                continue
            u = ((P[0] - O[0]) / d, (P[1] - O[1]) / d)
            w = (P[0] - Q[0], P[1] - Q[1])
            b = u[0] * w[0] + u[1] * w[1]
            disc = b * b - (w[0] ** 2 + w[1] ** 2 - goal ** 2)
            if disc < 0:
                continue
            roots = sorted((-b + sgn * math.sqrt(disc) for sgn in (-1, 1)), key=abs)
            for sroot in roots:
                X = (P[0] + sroot * u[0], P[1] + sroot * u[1])
                if (X[0] - O[0]) * u[0] + (X[1] - O[1]) * u[1] >= MIN_SEGMENT and math.dist(X, Q) >= MIN_SEGMENT:
                    trial = pts[:mv] + [X] + pts[mv + 1:]
                    if all((trial[k][0] - trial[k - 1][0]) * (trial[k + 1][0] - trial[k][0])
                           + (trial[k][1] - trial[k - 1][1]) * (trial[k + 1][1] - trial[k][1]) >= 0
                           for k in range(max(mv - 1, 1), min(mv + 2, len(trial) - 1))):
                        pts[mv] = X
                        moved = True
                        break
            if moved:
                break
        if not moved:
            return pts
    return pts


def _seg_seg_dist(a, b, c, d):
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
        return 0.0
    return min(_seg_dist(*a, *c, *d), _seg_dist(*b, *c, *d), _seg_dist(*c, *a, *b), _seg_dist(*d, *a, *b))


def _min_gap(track, pts, tracks, vias, pads):
    """Smallest copper-to-copper gap between a polyline of `track` and the other nets' copper."""
    half = track["width"] / 2
    best = 9.0
    for a, b in zip(pts, pts[1:]):
        x0, x1, y0, y1 = min(a[0], b[0]) - 3, max(a[0], b[0]) + 3, min(a[1], b[1]) - 3, max(a[1], b[1]) + 3
        for o in tracks:
            if o is track or o["net"] == track["net"] or o["layer"] != track["layer"]:
                continue
            for c, d in zip(o["points"], o["points"][1:]):
                if min(c[0], d[0]) > x1 or max(c[0], d[0]) < x0 or min(c[1], d[1]) > y1 or max(c[1], d[1]) < y0:
                    continue
                best = min(best, _seg_seg_dist(a, b, c, d) - half - o["width"] / 2)
        for v in vias:
            if v["net"] != track["net"] and x0 <= v["at"][0] <= x1 and y0 <= v["at"][1] <= y1:
                best = min(best, _seg_dist(*v["at"], *a, *b) - half - VIA[0] / 2000)
        for p in pads:
            if p["net"] == track["net"] or not (x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1):
                continue
            if track["layer"] == "B.Cu" and p["kind"] == "smd":
                continue
            # Distance from the segment to the pad rectangle: corners and centre line approximation.
            px0, px1, py0, py1 = p["x"] - p["w"] / 2, p["x"] + p["w"] / 2, p["y"] - p["h"] / 2, p["y"] + p["h"] / 2
            corners = [(px0, py0), (px1, py0), (px1, py1), (px0, py1)]
            d = min(_seg_seg_dist(a, b, corners[i], corners[(i + 1) % 4]) for i in range(4))
            inside = px0 <= a[0] <= px1 and py0 <= a[1] <= py1
            best = min(best, (0.0 if inside else d) - half)
    return best


def _shallow_bends(pts):
    """Corners that deflect the track by a nonzero angle under 3 degrees: they make slivers in the pours."""
    n = 0
    for p, q, r in zip(pts, pts[1:], pts[2:]):
        ang = abs(math.degrees(math.atan2((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0]),
                                          (q[0] - p[0]) * (r[0] - q[0]) + (q[1] - p[1]) * (r[1] - q[1]))))
        n += 1e-6 < ang < 3
    return n


def clean_track(track, tracks, vias, pads):
    """Clean one track in place. A dropped point moves the copper, so the polyline is cleaned three ways:
    sliding the corner along its neighbour (both neighbours stay put), dropping forward, dropping backward.
    The first of them that keeps the clearance to other nets within 3 um of the original and adds no
    shallow bend wins; if none does, the one with the largest clearance."""
    pts = track["points"]
    fwd = _clean_forward(pts)
    if len(fwd) == len(pts):
        return
    bwd = _clean_forward(pts[::-1])[::-1]
    slid = _clean_forward(_slide(_corner(pts)))
    cands = [c for c in (slid, fwd, bwd) if short_segments([{"points": c}]) == 0] or [fwd]
    gaps = [_min_gap(track, c, tracks, vias, pads) for c in cands]
    floor = min(_min_gap(track, pts, tracks, vias, pads), CLEARANCE_UM / 1000) - 0.003
    for c, g in zip(cands, gaps):
        if g >= floor and _shallow_bends(c) <= _shallow_bends(pts):
            track["points"] = c
            return
    track["points"] = cands[max(range(len(cands)), key=lambda i: round(gaps[i], 4))]


def short_segments(tracks):
    return sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:]) if math.dist(a, b) < MIN_SEGMENT)


def weld_stubs(tracks, vias, pads):
    """Remove two-point tracks shorter than MIN_SEGMENT and put the ends of the tracks that met them on one
    point (ends a few um apart make PCBcraft's zone fill fail). The meeting point is the stub's near end,
    far end or middle, whichever leaves the largest clearance to other nets."""
    for stub in [t for t in tracks if len(t["points"]) == 2 and math.dist(*t["points"]) < MIN_SEGMENT]:
        tracks.remove(stub)
        p, q = stub["points"]
        ends = [(t, k) for t in tracks if t["net"] == stub["net"] and t["layer"] == stub["layer"]
                for k in (0, -1) if min(math.dist(t["points"][k], p), math.dist(t["points"][k], q)) < 1e-3]
        best = None
        for target in (p, q, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)):
            for t, k in ends:
                t["points"][k] = target
            gap = min([_min_gap(t, t["points"], tracks, vias, pads) for t, _ in ends] or [9.0])
            if best is None or gap > best[0] + 1e-4:
                best = (gap, target)
        for t, k in ends:
            t["points"][k] = best[1]


def nudge_vias(tracks, vias, fixed):
    """Move a via, with the track ends on it, by a few micrometres when it misses the clearance to another
    net's track by under 10 um (Freerouting rounds coordinates; PCBcraft checks to the nanometre)."""
    moved = 0
    clr, r = CLEARANCE_UM / 1000, VIA[0] / 2000
    for v in vias:
        at = tuple(v["at"])
        if (round(at[0], 3), round(at[1], 3)) in fixed:
            continue
        for t in tracks:
            if t["net"] == v["net"]:
                continue
            for a, b in zip(t["points"], t["points"][1:]):
                gap = _seg_dist(*at, *a, *b) - t["width"] / 2 - r
                if not 0 < clr - gap < 0.01:
                    continue
                dx, dy = b[0] - a[0], b[1] - a[1]
                k = max(0.0, min(1.0, ((at[0] - a[0]) * dx + (at[1] - a[1]) * dy) / max(dx * dx + dy * dy, 1e-12)))
                cx, cy = a[0] + k * dx, a[1] + k * dy
                d = math.hypot(at[0] - cx, at[1] - cy)
                step = clr - gap + 0.002
                new = (at[0] + (at[0] - cx) / d * step, at[1] + (at[1] - cy) / d * step)
                for u in tracks:
                    if u["net"] == v["net"]:
                        u["points"] = [new if math.dist(q, at) < 1e-6 else q for q in u["points"]]
                v["at"] = at = new
                moved += 1
    return moved


def write_routes():
    """routes.json from the Freerouting session plus the fixed exposed-pad vias and ground stitching."""
    tracks, vias = read_ses()
    have = {(t["net"], tuple((round(x, 2), round(y, 2)) for x, y in t["points"])) for t in tracks}
    for net, layer, width, pts in FIXED_WIRES:
        if (net, tuple((round(x, 2), round(y, 2)) for x, y in pts)) not in have:
            tracks.append({"net": net, "layer": layer, "width": width, "points": [tuple(p) for p in pts]})
    before = short_segments(tracks)
    pads = world_pads()
    weld_stubs(tracks, vias, pads)
    for t in tracks:
        clean_track(t, tracks, vias, pads)
    tracks = [t for t in tracks if len(t["points"]) > 2 or math.dist(*t["points"]) >= MIN_SEGMENT]
    fixed = {(round(x, 3), round(y, 3)) for x, y in stitch_vias() + BELL_GND_VIAS}
    print(f"vias nudged to clearance: {nudge_vias(tracks, vias, fixed)}")
    print(f"segments < {MIN_SEGMENT} mm: {before} before cleaning, {short_segments(tracks)} after")
    known = {(round(v["at"][0], 3), round(v["at"][1], 3)) for v in vias}
    vias += [{"net": "GND", "at": (x, y)} for x, y in stitch_vias() + BELL_GND_VIAS if (round(x, 3), round(y, 3)) not in known]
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
