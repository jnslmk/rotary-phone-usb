"""Apply this board's assembly exclusions, paste apertures and via finish."""

from copy import deepcopy

import autoroute
from gen_schematic import iter_parts

# Reference and pad: window width, height, corner radius, and pad-local offsets in mm.
# U3 has separate apertures. U7's PowerPAD needs the full existing aperture.
PASTE_WINDOWS = {
    ("U4", "21"): (0.68, 0.68, 0, (-0.44, 0.44), (-0.44, 0.44)),
    ("U6", "7"): (1.00, 0.70, 0.05, (0,), (-0.45, 0.45)),
}


def nm(mm):
    return round(mm * 1_000_000)


def pt(x, y):
    return {"x_nm": nm(x), "y_nm": nm(y)}


def exclude_test_points(board):
    test_points = {ref for _, _, _, ref, kind, *_ in iter_parts() if kind in {"TP", "PH6"}}
    project = board.project
    components = {component["reference"]: component for component in project["components"]}
    symbols = {
        symbol["component_id"]: (sheet["id"], symbol["id"])
        for sheet in project["sheets"]
        for symbol in sheet["schematic"]["symbols"]
    }
    for ref in sorted(test_points):
        component = components[ref]
        metadata = deepcopy(component["metadata"])
        if metadata["attributes"]["exclude_from_position_files"]:
            continue
        metadata["attributes"]["exclude_from_position_files"] = True
        sheet, symbol = symbols[component["id"]]
        board.edit("schematic.set_symbol_fields", sheet=sheet, symbol=symbol, metadata=metadata)


def set_paste_windows(board):
    project = board.project
    components = {component["reference"]: component["id"] for component in project["components"]}
    placements = {fp["component"]: fp for fp in project["board"]["footprints"] if fp["component"]}
    definitions = {(fp["library"], fp["id"], fp["revision"]): fp for fp in project["board"]["definitions"]}
    for (ref, number), (width, height, radius, xs, ys) in PASTE_WINDOWS.items():
        fp = placements[components[ref]]
        pin = next(pin for pin in fp["pins"] if pin["pad"]["pad"] == number)
        default = definitions[fp["library"], fp["definition"], fp["definition_revision"]]
        pad = deepcopy(pin.get("properties") or next(pad for pad in default["pads"] if pad["number"] == number))
        stack = pad.setdefault("pad_stack", {})
        stack.pop("mounting_paste", None)
        geometry = {"shape": "rectangle", "rotation": 0, "width_nm": nm(width), "height_nm": nm(height)}
        if radius:
            geometry.update(shape="rounded_rectangle", corner_radius_nm=nm(radius))
        stack["mounting_paste_openings"] = [{"offset": pt(x, y), "geometry": geometry} for x in xs for y in ys]
        board.run("pcb.set_pad_properties", footprint=fp["id"], pad=number, properties=pad)


def set_via_finish(board):
    in_pad = {(nm(x), nm(y)) for x, y in autoroute.stitch_vias()}
    vias = [v for v in board.existing["vias"] if (v["at"]["x_nm"], v["at"]["y_nm"]) in in_pad]
    if len(vias) != len(in_pad) or any(v["net"] != "GND" for v in vias):
        raise RuntimeError("The expected exposed-pad GND vias are missing or on a different net")
    in_pad_ids = {v["id"] for v in vias}
    for via in board.existing["vias"]:
        if via["id"] not in in_pad_ids and via["protection"] not in (None, "tented"):
            raise RuntimeError(f"Via {via['id']} at {via['at']} has a finish that overrides tenting. "
                               "Clear the override or review the via recipe.")
    board.run("pcb.set_via_protection", board_default=True, protection="tented")
    board.run("pcb.set_via_protection", vias=[v["id"] for v in vias], protection="filled_capped")
