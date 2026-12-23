"""Write board-3d.html: an orbitable three.js model of the routed board with simplified part bodies.

Board, pads, tracks, vias and silkscreen come from the generators and routes.json. Part bodies are
boxes sized from each footprint's courtyard, with nominal datasheet heights, not vendor 3D models.
"""
import json
import os
import re
from pathlib import Path

import autoroute as a
import gen_board as gb
from enclosure import ARM, BODY, GU_FIXED, PRESSED, RELEASED

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "board-3d.html")

NUM = r"(-?[0-9.]+)"


def footprint_geometry(fpname):
    """Courtyard box and silkscreen line segments, in footprint coordinates."""
    crt, silk = [], []
    for line in gb.load(fpname):
        if not line.startswith("(fp_"):
            continue
        layer = re.search(r'\(layer "?([^" )]+)', line)
        layer = layer.group(1) if layer else ""
        pts = [(float(x), float(y)) for x, y in re.findall(rf"\((?:start|end|xy) {NUM} {NUM}\)", line)]
        if layer == "F.CrtYd":
            crt += pts
        elif layer == "F.SilkS" and line.startswith(("(fp_line", "(fp_poly")) and len(pts) >= 2:
            closed = line.startswith("(fp_poly")
            silk += [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)] + ([(pts[-1], pts[0])] if closed else [])
    xs, ys = [p[0] for p in crt], [p[1] for p in crt]
    return (min(xs), min(ys), max(xs), max(ys)), silk


def model():
    routes = json.loads(Path(a.ROUTES).read_text())
    world = a.world_pads()
    parts, silk = [], []
    for ref, kind, value, fpname, _ in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        if fpname not in BODY:
            continue  # test points: pads only
        style, height = BODY[fpname]
        box, lines = footprint_geometry(fpname)
        local_pads = []
        for line in gb.load(fpname):
            m = re.match(rf'\(pad "[^"]*" \S+ \S+ \(at {NUM} {NUM}', line)
            if m:
                local_pads.append([float(m.group(1)), float(m.group(2))])
        parts.append({"ref": ref, "value": value, "style": style, "h": height, "x": cx, "y": cy, "r": r,
                      "box": [round(v, 3) for v in box], "pads": local_pads,
                      "tht": any(p["drill"] for p in world if p["ref"] == ref)})
        if kind in {"R", "C"}:
            continue
        for (x0, y0), (x1, y1) in lines:
            if ref == "U3" and min(y0, y1) < -16.3:
                continue
            p0, p1 = a.rot(x0, y0, r), a.rot(x1, y1, r)
            silk.append([round(cx + p0[0], 3), round(cy + p0[1], 3), round(cx + p1[0], 3), round(cy + p1[1], 3)])
    pads = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.items() if k in
             ("ref", "net", "x", "y", "w", "h", "shape", "kind", "drill")} for p in world]
    return {
        "fixed": GU_FIXED, "arm": ARM, "travel": [RELEASED, PRESSED],
        "w": gb.BOARD_W, "h": gb.BOARD_H, "keepout": gb.ANTENNA_KEEPOUT, "fiducials": gb.FIDUCIALS,
        "outline": gb.OUTLINE, "slot": gb.fit.SLOT, "holes": gb.fit.HOLES, "pour": gb.POUR,
        "pads": pads, "tracks": routes["tracks"], "vias": routes["vias"],
        "parts": parts, "silk": silk,
    }


def main():
    template = Path(HERE, "board-3d.template.html").read_text()
    data = json.dumps(model(), separators=(",", ":"))
    Path(OUT).write_text(template.replace("/*BOARD_DATA*/null", data))
    print(f"wrote {OUT} ({os.path.getsize(OUT) // 1024} KiB)")


if __name__ == "__main__":
    main()
