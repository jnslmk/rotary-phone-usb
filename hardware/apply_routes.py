#!/usr/bin/env python3
"""Apply routes.json to the PCBcraft project: outline, tracks, vias, ground pours, then a design check.

Rehearse on a copy (headless; PCBcraft cannot save headless sessions):
    python apply_routes.py --project /path/to/copy
Apply to the open editor (Settings > Local MCP > Enable local connection), then save there:
    python apply_routes.py --connect PORT --token-file FILE
"""
import argparse
import json
import os
import subprocess

import autoroute
import gen_board as gb

HERE = os.path.dirname(os.path.abspath(__file__))


class MCP:
    def __init__(self, args):
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.i = 0
        self.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "apply_routes", "version": "1"}})
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")

    def req(self, method, params):
        self.i += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.i, "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        while True:
            msg = json.loads(self.p.stdout.readline())
            if msg.get("id") == self.i:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def call(self, name, args):
        r = self.req("tools/call", {"name": name, "arguments": args})
        text = "\n".join(c.get("text", "") for c in r.get("content", []))
        if r.get("isError"):
            raise RuntimeError(text[:2000])
        return json.loads(text)


def nm(v):
    return int(round(v * 1_000_000))


def pt(x, y):
    return {"x_nm": nm(x), "y_nm": nm(y)}


class Board:
    def __init__(self, mcp):
        self.mcp = mcp
        p = mcp.call("inspect_project", {})
        self.rev = p["revision"]
        b = p["project"]["boards"][0]
        self.board = b["id"]
        self.project = p["project"]["id"]
        self.layers = {lyr["name"]: lyr["id"] for lyr in b["layers"]}
        self.nets = {n["name"]: n["id"] for n in p["project"]["net_registry"]["nets"]}
        self.existing = b

    def run(self, command, params):
        params = dict(params, board=self.board, expected_revision=self.rev)
        r = self.mcp.call("execute", {"command": command, "params": params, "inspect": False})
        self.rev = r.get("revision", self.rev)
        return r


# JLCPCB 4-layer JLC04161H-7628, 1.6 mm FR-4 (1 oz outer / 0.5 oz inner copper, 210.4 um prepreg, 1065 um core).
# Without copper thickness and layer distances, pcb.analyze_track_capacity and pcb.analyze_voltage_drop report "unknown".
OUTER_COPPER_NM = 35_000
INNER_COPPER_NM = 15_200
PREPREG_NM = 210_400
CORE_NM = 1_065_000
FINISHED_NM = 1_600_000


def set_stackup(mcp, b):
    """Write copper and dielectric thicknesses into the board setup; no-op when already set."""
    inspected = mcp.call("inspect_project", {})
    setup = inspected["project"]["board"]["setup"]
    strata = setup["stackup"]["strata"]
    copper_idxs = [i for i, s in enumerate(strata) if s["kind"] == "copper"]
    diel_idxs = [i for i, s in enumerate(strata) if s["kind"] == "dielectric"]
    n_copper = len(copper_idxs)
    want_t = {}
    if n_copper == 4 and len(diel_idxs) == 3:
        for pos, idx in enumerate(copper_idxs):
            want_t[idx] = OUTER_COPPER_NM if pos in (0, 3) else INNER_COPPER_NM
        want_t[diel_idxs[0]] = PREPREG_NM
        want_t[diel_idxs[1]] = CORE_NM
        want_t[diel_idxs[2]] = PREPREG_NM
    else:
        dielectric = FINISHED_NM - n_copper * OUTER_COPPER_NM
        for idx in copper_idxs:
            want_t[idx] = OUTER_COPPER_NM
        for idx in diel_idxs:
            want_t[idx] = dielectric // max(len(diel_idxs), 1)
    if all(strata[i].get("thickness_nm") == want_t[i] for i in range(len(strata))) and \
            setup["stackup"].get("finished_thickness_nm") == FINISHED_NM:
        return
    for i, s in enumerate(strata):
        s["thickness_nm"] = want_t[i]
        if s["kind"] == "copper":
            s["thickness_basis"] = "nominal"
    setup["stackup"]["finished_thickness_nm"] = FINISHED_NM
    b.run("pcb.set_board_setup", {"setup": setup})


def apply(mcp, refill=True, check_design=True):
    b = Board(mcp)
    set_stackup(mcp, b)
    if b.existing["tracks"] or b.existing["zones"]:
        raise SystemExit("board already has tracks or zones; start from a fresh import")
    w, h = gb.BOARD_W, gb.BOARD_H
    if not b.existing["drawings"]:
        b.run("pcb.add_drawing", {"layer": b.layers["Board Outline"], "closed": True,
                                  "points": [pt(0, 0), pt(w, 0), pt(w, h), pt(0, h)]})
    routes = json.load(open(autoroute.ROUTES))
    copper = {"F.Cu": b.layers["Top"], "B.Cu": b.layers["Bottom"]}
    failed = []
    for t in routes["tracks"]:
        try:
            b.run("pcb.add_tracks", {"layer": copper[t["layer"]], "width_nm": nm(t["width"]),
                                     "points": [pt(x, y) for x, y in t["points"]]})
        except RuntimeError as e:
            failed.append(("track", t["net"], str(e)[:200]))
    for v in routes["vias"]:
        try:
            # Stitching vias touch no copper, so name the net instead of letting it follow contact.
            b.run("pcb.add_via", {"at": pt(*v["at"]), "target": {
                "kind": "persistent", "project": b.project, "scope": {"kind": "board", "id": b.board},
                "net": b.nets[v["net"]]}})
        except RuntimeError as e:
            failed.append(("via", v["net"], str(e)[:200]))
    # Ground pour on all copper layers (solid GND on Inner 1 & Inner 2, poured Top & Bottom), notched under the antenna.
    e = 0.3
    x0, _, x1, y1 = gb.ANTENNA_KEEPOUT
    outline = [pt(e, e), pt(x0, e), pt(x0, y1), pt(x1, y1), pt(x1, e), pt(w - e, e), pt(w - e, h - e), pt(e, h - e)]
    options = {"priority": 0, "clearance_nm": 300000, "thermal_gap_nm": 300000, "spoke_width_nm": 400000,
               "connection": "thermal", "min_island_area_nm2": 1_000_000, "remove_unconnected_islands": True}
    for layer in ("Top", "Inner 1", "Inner 2", "Bottom"):
        if layer in b.layers:
            b.run("pcb.add_zone", {"layer": b.layers[layer], "net": b.nets["GND"], "points": outline, "options": options})
    if refill:
        mcp.call("execute", {"command": "pcb.refill_zones", "params": {"board": b.board}, "inspect": False})
    check = (
        mcp.call("execute", {"command": "pcb.check_design", "params": {"board": b.board}, "inspect": False})
        if check_design
        else None
    )
    board = mcp.call("inspect_project", {})["project"]["boards"][0]
    total_str = check["design_check"]["total"] if check is not None else "skipped"
    print(f'board: {len(board["tracks"])} tracks, {len(board["vias"])} vias, {len(board["zones"])} zones, '
          f'{len(board["drawings"])} drawings; design check total {total_str}')
    return failed, check["design_check"] if check is not None else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project")
    ap.add_argument("--connect")
    ap.add_argument("--token-file")
    a = ap.parse_args()
    if a.connect:
        args = ["pcbcraft-cli", "mcp", "--connect", a.connect] + (["--token-file", a.token_file] if a.token_file else [])
    else:
        args = ["pcbcraft-cli", "mcp", "--project", a.project]
    failed, check = apply(MCP(args))
    for f in failed:
        print("FAILED", *f)
    print("design check:", json.dumps(check["counts"]))
    for v in check["violations"][:40]:
        print(" ", v["kind"], v.get("message", "")[:160], v.get("at"))


if __name__ == "__main__":
    main()
