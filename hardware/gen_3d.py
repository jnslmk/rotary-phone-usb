"""Write board-3d.html: an orbitable three.js model of the routed board with simplified part bodies.

Board, pads, tracks, vias and silkscreen come from the generators and routes.json. Part bodies are
boxes sized from each footprint's courtyard, with nominal datasheet heights, not vendor 3D models.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
import autoroute as a  # noqa: E402
import gen_board as gb  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "board-3d.html")

# footprint -> (style, body height mm)
BODY = {
    "R0402": ("res", 0.35), "R0603": ("res", 0.45), "R1206": ("res", 0.55),
    "C0402": ("cap", 0.5), "C0603": ("cap", 0.8), "C0805": ("cap", 1.25),
    "L0603": ("ind", 0.8), "F1206": ("ptc", 0.85), "LED0805-R-RD": ("led", 0.8),
    "SOD-123F_L2.7-W1.6-LS3.8-RD": ("diode", 1.0),
    "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR": ("ic", 1.0), "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL": ("ic", 1.1),
    "SOT-25-5_L2.9-W1.6-P0.95-LS2.8-BL": ("ic", 1.1), "WQFN-20_L3.0-W3.0-P0.40-BL-EP1.7": ("qfn", 0.75),
    "WIRELM-SMD_ESP32-S3-WROOM-1": ("module", 3.1), "USB-C_SMD-TYPE-C-31-M-12_1": ("usbc", 3.2),
    "RELAY-SMD_G6K-2F-X-XX": ("relay", 5.2), "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5": ("switch", 1.5),
    "HDR-TH_3P-P2.54-V-M-1": ("header", 2.5), "HDR-TH_6P-P2.54-V-M": ("header", 2.5),
    "CONN-TH_B2B-XH-A-LF-SN": ("xh", 7.0), "CONN-TH_B4B-XH-A-LF-SN": ("xh", 7.0),
    "CONN-TH_6P-P2.50_B6B-XH-A-LF-SN": ("xh", 7.0),
    # Bell driver
    "C1206": ("cap", 1.6), "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR": ("ic", 1.1),
    "QFN-6_L2.0-W2.0-P0.65-TL-EP": ("qfn", 0.8), "SO-8_L4.9-W3.9-P1.27-LS6.0-BL-EP": ("ic", 1.6),
    "IND-SMD_L4.0-W4.0": ("ind", 3.0), "SOD-123_L2.7-W1.6-LS3.7-RD-1": ("diode", 1.1),
    "SOD-123FL_L2.8-W1.8-LS3.8-RD": ("diode", 1.1), "SOD-523_L1.2-W0.8-LS1.6-BI": ("diode", 0.7),
    "SMA_L4.3-W2.6-LS5.2-RD": ("diode", 2.3), "SMA_L4.4-W2.6-LS5.0-BI": ("diode", 2.3),
}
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
    routes = json.load(open(a.ROUTES))
    world = a.world_pads()
    parts, silk = [], []
    for ref, _, value, fpname, _ in gb.parts():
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
        for (x0, y0), (x1, y1) in lines:
            p0, p1 = a.rot(x0, y0, r), a.rot(x1, y1, r)
            silk.append([round(cx + p0[0], 3), round(cy + p0[1], 3), round(cx + p1[0], 3), round(cy + p1[1], 3)])
    pads = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.items() if k in
             ("ref", "net", "x", "y", "w", "h", "shape", "kind", "drill")} for p in world]
    return {
        "w": gb.BOARD_W, "h": gb.BOARD_H, "keepout": gb.ANTENNA_KEEPOUT, "fiducials": gb.FIDUCIALS,
        "holes": gb.MOUNTING_HOLES, "pads": pads, "tracks": routes["tracks"], "vias": routes["vias"],
        "parts": parts, "silk": silk,
    }


def main():
    template = open(os.path.join(HERE, "board-3d.template.html")).read()
    data = json.dumps(model(), separators=(",", ":"))
    open(OUT, "w").write(template.replace("/*BOARD_DATA*/null", data))
    print(f"wrote {OUT} ({os.path.getsize(OUT) // 1024} KiB)")


if __name__ == "__main__":
    main()
