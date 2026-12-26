"""Apply and validate routes, ground pours and assembly settings in PCBcraft."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import autoroute
import gen_board as gb
from board_manufacturing import (
    exclude_test_points,
    nm,
    pt,
    set_paste_windows,
    set_via_finish,
)
from pcbcraft_mcp import MCP

COPPER_LAYERS = {"F.Cu": "Top", "B.Cu": "Bottom"}
# Top stays pour-free over the solid Inner 1 GND plane, avoiding sub-micron pad-gap slivers.
GROUND_LAYERS = ("Inner 1", "Inner 2", "Bottom")
ZONE_OPTIONS = {
    "priority": 0, "clearance_nm": 300_000, "thermal_gap_nm": 300_000, "spoke_width_nm": 400_000,
    "connection": "thermal", "min_width_nm": 200_000, "min_island_area_nm2": 0, "remove_unconnected_islands": True,
}


class Board:
    def __init__(self, mcp):
        self.mcp = mcp
        self.refresh()
        self.id = self.existing["id"]
        self.layers = {layer["name"]: layer["id"] for layer in self.existing["layers"]}
        self.nets = {net["name"]: net["id"] for net in self.project["net_registry"]["nets"]}

    def refresh(self):
        inspection = self.mcp.call("inspect_project", {})
        if hasattr(self, "revision") and self.revision != inspection["revision"]:
            raise RuntimeError("The PCBcraft project changed during route application")
        self.revision = inspection["revision"]
        self.project = inspection["project"]
        boards = self.project["boards"]
        if len(boards) != 1:
            raise RuntimeError("The rotary-phone-usb project must have one board")
        self.existing = boards[0]

    def edit(self, command, **params):
        result = self.mcp.execute(command, expected_revision=self.revision, **params)
        self.revision = result["revision"]

    def run(self, command, **params):
        self.edit(command, board=self.id, **params)

    def saved_state(self):
        return self.existing, self.project["board"]["setup"], self.project["board"]["footprints"], self.project["components"]


def set_stackup(board):
    setup = board.project["board"]["setup"]
    stack = setup["stackup"]
    strata = stack["strata"]
    # JLC04161H-7628: 1 oz outer copper, 0.5 oz inner, 210.4 µm prepreg, 1065 µm core.
    thicknesses = (35_000, 210_400, 15_200, 1_065_000, 15_200, 210_400, 35_000)
    if [s["kind"] for s in strata] != ["copper", "dielectric", "copper", "dielectric", "copper", "dielectric", "copper"]:
        raise RuntimeError("Expected the four-layer JLC04161H-7628 board stackup")
    if all(s.get("thickness_nm") == t for s, t in zip(strata, thicknesses)) and stack.get("finished_thickness_nm") == 1_600_000:
        return
    for stratum, thickness in zip(strata, thicknesses):
        stratum["thickness_nm"] = thickness
        if stratum["kind"] == "copper":
            stratum["thickness_basis"] = "nominal"
    stack["finished_thickness_nm"] = 1_600_000
    board.run("pcb.set_board_setup", setup=setup)


def add_routes(board, routes):
    for i, track in enumerate(routes["tracks"], 1):
        try:
            board.run("pcb.add_tracks", layer=board.layers[COPPER_LAYERS[track["layer"]]],
                      width_nm=nm(track["width"]), points=[pt(x, y) for x, y in track["points"]])
        except RuntimeError as err:
            raise RuntimeError(f"Track {i} on {track['net']}: {err}") from err
    for i, via in enumerate(routes["vias"], 1):
        try:
            # Give isolated stitching vias their net before the copper is poured.
            board.run("pcb.add_via", at=pt(*via["at"]), via_diameter_nm=autoroute.VIA[0] * 1000,
                      via_drill_nm=autoroute.VIA[1] * 1000, target={
                          "kind": "persistent", "project": board.project["id"],
                          "scope": {"kind": "board", "id": board.id}, "net": board.nets[via["net"]],
                      })
        except RuntimeError as err:
            raise RuntimeError(f"Via {i} on {via['net']}: {err}") from err


def validate_routes(board, routes, allow_kicad_rounding):
    def xy(point):
        return point["x_nm"], point["y_nm"]

    actual_tracks: Counter = Counter(
        (t["layer"], t["net"], t["width_nm"], *sorted((xy(t["start"]), xy(t["end"]))))
        for t in board.existing["tracks"]
    )
    actual_vias: Counter = Counter((xy(v["at"]), v["net"], v["diameter_nm"], v["drill_nm"])
                          for v in board.existing["vias"])
    precisions = (None, 4) if allow_kicad_rounding else (None,)
    expected_tracks: Counter = Counter()
    expected_vias: Counter = Counter()
    for precision in precisions:
        # KiCad's source exporter writes route coordinates to four decimal places in mm.
        def source_point(point, precision=precision):
            return tuple(nm(float(f"{v:.4f}")) if precision == 4 else nm(v) for v in point)

        expected_tracks = Counter(
            (board.layers[COPPER_LAYERS[t["layer"]]], t["net"], nm(t["width"]),
             *sorted((source_point(a), source_point(b))))
            for t in routes["tracks"]
            for a, b in zip(t["points"], t["points"][1:])
        )
        diameter, drill = (size * 1000 for size in autoroute.VIA)
        expected_vias = Counter((source_point(v["at"]), v["net"], diameter, drill) for v in routes["vias"])
        if expected_tracks == actual_tracks and expected_vias == actual_vias:
            return
    for kind, expected, actual in (("track", expected_tracks, actual_tracks), ("via", expected_vias, actual_vias)):
        if expected != actual:
            raise RuntimeError(f"PCBcraft {kind} geometry or nets differ from routes.json "
                               f"({(expected - actual).total()} missing, {(actual - expected).total()} unexpected). "
                               f"First expected record missing: {next(iter(expected - actual), None)}")


def validate_antenna_keepout(board):
    module = next(c["id"] for c in board.project["components"] if c["reference"] == "U3")
    layout = board.project["board"]
    footprint = next(f for f in layout["footprints"] if f["component"] == module)
    definition = next(
        d for d in layout["definitions"]
        if (d["library"], d["id"], d["revision"])
        == (footprint["library"], footprint["definition"], footprint["definition_revision"])
    )
    x0, y0, x1, y1 = gb.ANTENNA_KEEPOUT
    expected = {(nm(x), nm(y)) for x in (x0, x1) for y in (y0, y1)}
    layers = {("mounting", None), ("opposite", None), ("inner", 1), ("inner", 2)}
    restrictions = {"tracks", "vias", "pads", "pours"}
    for area in definition.get("rule_areas", []):
        # PCBcraft stores footprint rule coordinates relative to the placement.
        boundary = set()
        for point in area["boundary"]:
            x, y = gb._rot_pt(point["x_nm"], point["y_nm"], footprint["rotation"])
            boundary.add((footprint["x_nm"] + round(x), footprint["y_nm"] + round(y)))
        if (footprint["side"] == "front" and boundary == expected and not area.get("holes")
                and {(layer["side"], layer.get("index")) for layer in area["layers"]} == layers
                and restrictions.issubset(area["disallow"])):
            return
    raise RuntimeError("The ESP32-S3 antenna rule area is missing or differs from ANTENNA_KEEPOUT. "
                       "Regenerate and import the KiCad board before applying routes.")


def apply_geometry(board, routes, existing_routes):
    copper_present = any(board.existing[key] for key in ("tracks", "vias", "zones", "arcs", "teardrops"))
    if existing_routes:
        if board.existing["arcs"] or board.existing["teardrops"]:
            raise RuntimeError("Expected only the straight tracks and vias in routes.json")
        validate_routes(board, routes, allow_kicad_rounding=True)
    elif copper_present:
        raise RuntimeError("Board already has routed copper. Use a fresh import or --existing-routes")

    set_stackup(board)
    if not any(d["layer"] == board.layers["Board Outline"] for d in board.existing["drawings"]):
        raise RuntimeError("Import the FeTAp board with its outline and internal slot first")
    if not existing_routes:
        print("Applying tracks and vias from routes.json", flush=True)
        add_routes(board, routes)

    outline = [pt(x, y) for x, y in gb.POUR]
    if not board.existing["zones"]:
        for layer in GROUND_LAYERS:
            board.run("pcb.add_zone", layer=board.layers[layer], net=board.nets["GND"],
                      points=outline, options=ZONE_OPTIONS)
    board.refresh()
    if not existing_routes:
        validate_routes(board, routes, allow_kicad_rounding=False)
    zones = board.existing["zones"]
    if (len(zones) != len(GROUND_LAYERS) or {z["layer"] for z in zones} != {board.layers[n] for n in GROUND_LAYERS}
            or any(z["net"] != board.nets["GND"] or z["net_state"] != "active"
                   or z["points"] != outline or z["options"] != ZONE_OPTIONS or z.get("holes") for z in zones)):
        raise RuntimeError("Expected three active GND pours (Inner 1, Inner 2, Bottom) with the antenna notch and the project fill settings")


def check_design(board):
    print("Refilling and checking the three GND pours", flush=True)
    mcp = board.mcp
    fill = mcp.execute("pcb.refill_zones", board=board.id)["zone_fill"]["result"]
    deadline = time.monotonic() + 300
    while fill["state"] == "pending" and time.monotonic() < deadline:
        time.sleep(0.5)
        fill = mcp.execute("pcb.inspect_zone_fill", board=board.id)["zone_fill"]["result"]
    if fill["state"] != "ready":
        raise RuntimeError(f"GND zone refill did not complete: {fill.get('message', fill['state'])}")
    filled = {zone["id"] for zone in fill["zones"] if zone["islands"]}
    if filled != {zone["id"] for zone in board.existing["zones"]}:
        raise RuntimeError("The zone refill did not produce copper on all three GND layers")
    check = mcp.execute("pcb.check_design", board=board.id)["design_check"]
    print(f"Board: {len(board.existing['tracks'])} tracks, {len(board.existing['vias'])} vias, "
          f"{len(board.existing['zones'])} zones")
    print("Design check:", json.dumps(check["counts"], sort_keys=True))
    for violation in check["violations"][:8]:
        print(" ", violation["kind"], violation.get("message", ""))
    blocking = set(check["counts"]) - {"silkscreen_clearance"}
    if blocking:
        raise RuntimeError(f"Design check blocked the save: {', '.join(sorted(blocking))}")
    fab = mcp.execute("pcb.export_fabrication", board=board.id)["fabrication"]
    print(f"Fabrication export ready: {len(fab['files'])} files")
    if check["total"]:
        print("Non-blocking silkscreen clearance findings remain for review.")


def set_board_silkscreen(board):
    """Ensure the top silkscreen revision, date, title, and logo exist natively in PCBcraft."""
    silk_layer = board.layers["Front silkscreen"]
    polygons, texts = gb.board_silkscreen()
    expected_polys = [[pt(x, y) for x, y in poly] for poly in polygons]
    expected_texts = [
        (
            [pt(item["x"], item["y"])],
            nm(item["stroke"]),
            {
                "content": item["content"],
                "height_nm": nm(item["height"]),
                "width_nm": nm(item["width"]),
                "rotation_mdeg": 0,
                "horizontal": "start",
                "vertical": "middle",
                "mirrored": False,
            },
        )
        for item in texts
    ]

    existing_silk = [d for d in board.existing["drawings"] if d["layer"] == silk_layer]
    # Remove any partial/mismatched board-level top silkscreen drawings from KiCad import before adding exact ones.
    keep_poly_idx = set()
    keep_text_idx = set()
    to_delete = []
    for d in existing_silk:
        matched = False
        if d.get("closed") and d.get("filled") and not d.get("text"):
            for i, pts in enumerate(expected_polys):
                if i not in keep_poly_idx and d.get("points") == pts:
                    keep_poly_idx.add(i)
                    matched = True
                    break
        elif d.get("text") and not d.get("closed"):
            for i, (pts, stroke_nm, text_spec) in enumerate(expected_texts):
                if (i not in keep_text_idx and d.get("points") == pts
                        and d.get("stroke_nm") == stroke_nm and d.get("text") == text_spec):
                    keep_text_idx.add(i)
                    matched = True
                    break
        if not matched:
            to_delete.append(d["id"])

    if to_delete:
        board.run("pcb.delete_items", items={"drawings": to_delete})
    for i, pts in enumerate(expected_polys):
        if i not in keep_poly_idx:
            board.run("pcb.add_drawing", layer=silk_layer, points=pts, closed=True, filled=True)
    for i, (pts, stroke_nm, text_spec) in enumerate(expected_texts):
        if i not in keep_text_idx:
            board.run("pcb.add_drawing", layer=silk_layer, points=pts, closed=False,
                      stroke_nm=stroke_nm, text=text_spec)


def apply(mcp, existing_routes, initialize_baseline=False):
    board = Board(mcp)
    validate_antenna_keepout(board)
    with open(autoroute.ROUTES, encoding="utf-8") as stream:
        routes = json.load(stream)
    overlaps = autoroute.vias_over_smd_pads(routes["vias"], autoroute.world_pads())
    if overlaps:
        raise RuntimeError(f"Via lands overlap SMD pads: {overlaps}")
    apply_geometry(board, routes, existing_routes)
    if initialize_baseline:
        board.run("pcb.initialize_update_baseline")
    exclude_test_points(board)
    set_paste_windows(board)
    set_via_finish(board)
    set_board_silkscreen(board)
    board.refresh()
    # Zone fill is an in-memory cache. Inspect what a reopened project can reproduce.
    expected = board.saved_state()
    check_design(board)
    board.refresh()
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--project", type=Path, help="Headless project to update and save")
    target.add_argument("--connect", help="Apply to a live editor; save in the editor after validation")
    parser.add_argument("--token-file")
    parser.add_argument("--dry-run", action="store_true", help="Validate headless changes without saving")
    parser.add_argument("--existing-routes", action="store_true", help="Validate and keep routed copper already on the board")
    parser.add_argument("--initialize-baseline", action="store_true", help="Adopt connectivity on a fresh KiCad import")
    args = parser.parse_args()
    if args.connect and args.dry_run:
        parser.error("--dry-run requires --project")
    if args.project and args.token_file:
        parser.error("--token-file requires --connect")

    command = ["pcbcraft-cli", "mcp"]
    try:
        if args.project:
            project = args.project.resolve(strict=True)
            command += ["--project", str(project)]
        else:
            command += ["--connect", args.connect]
            if args.token_file:
                command += ["--token-file", args.token_file]

        with MCP(command) as mcp:
            expected = apply(mcp, args.existing_routes, args.initialize_baseline)
            if args.project and not args.dry_run:
                saved = mcp.execute("file.save")
            else:
                print("Validation complete. Save from the editor." if args.connect else "Dry run complete.")
                return

        with MCP([*command, "--read-only"]) as mcp:
            if Board(mcp).saved_state() != expected:
                raise RuntimeError(f"PCBcraft saved {saved['path']}, but the reopened board did not match the validated state")
        print(f"Saved and reopened {saved['path']}")
    except (OSError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")


if __name__ == "__main__":
    main()
