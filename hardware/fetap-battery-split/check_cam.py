# /// script
# requires-python = ">=3.11"
# dependencies = ["gerbonara==1.6.3", "shapely==2.2.0"]
# ///
"""Compare PCBcraft review Gerbers and through drills with the accepted board netlist."""

import argparse
import json
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from gerbonara import ExcellonFile, GerberFile
from gerbonara import graphic_primitives as graphics
from shapely import Polygon, STRtree, get_parts, make_valid, unary_union
from shapely.errors import GEOSException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pcbcraft_mcp import MCP

COPPER = {
    2: ("-Top.gbr", "-Bottom.gbr"),
    4: ("-Top.gbr", "-Inner_1.gbr", "-Inner_2.gbr", "-Bottom.gbr"),
}
GRID_MM = 0.000001


def polygon_parts(shape):
    """Discard zero-area edges left by cut-in Gerber contours."""
    for part in get_parts(shape):
        if part.geom_type == "Polygon":
            yield part
        elif part.geom_type in ("GeometryCollection", "MultiPolygon"):
            yield from polygon_parts(part)


def union(shapes):
    return unary_union(list(shapes), grid_size=GRID_MM)


def shape(primitive, arc_error):
    if isinstance(primitive, graphics.Circle):
        return Polygon(
            primitive.to_arc_poly().approximate_arcs(arc_error, False).outline
        )
    if isinstance(
        primitive, (graphics.Line, graphics.Rectangle, graphics.Arc, graphics.ArcPoly)
    ):
        outline = (
            primitive
            if isinstance(primitive, graphics.ArcPoly)
            else primitive.to_arc_poly()
        )
        return union(
            polygon_parts(
                make_valid(Polygon(outline.approximate_arcs(arc_error, False).outline))
            )
        )
    raise ValueError(f"Unsupported Gerber primitive {type(primitive).__name__}")


def member(bundle, suffix):
    names = [name for name in bundle.namelist() if name.endswith(suffix)]
    if len(names) != 1:
        raise ValueError(f"Expected one {suffix} member, found {len(names)}")
    return bundle.read(names[0]).decode()


def plot_material(plot, arc_error):
    pads = defaultdict(list)
    marks = []
    for obj in plot.objects:
        attrs = getattr(obj, "attrs", None)
        pin = attrs.get(".P") if isinstance(attrs, dict) else None
        for primitive in obj.to_primitives("mm"):
            geometry = shape(primitive, arc_error)
            marks.append((primitive.polarity_dark, geometry))
            if pin and pin[1] and primitive.polarity_dark:
                pads[tuple(pin[:2])].append(geometry)
    material = Polygon()
    for dark, batch in groupby(marks, key=lambda mark: mark[0]):
        combined = union(geometry for _, geometry in batch)
        if dark:
            material = material.union(combined, grid_size=GRID_MM)
        else:
            material = material.difference(combined, grid_size=GRID_MM)
    return material, pads


def board_outline(bundle):
    outline = GerberFile.from_string(member(bundle, "-Outline.gbr"))
    strokes = [
        primitive for obj in outline.objects for primitive in obj.to_primitives("mm")
    ]
    if len(strokes) != 4 or any(
        not isinstance(s, graphics.Line) or not s.polarity_dark for s in strokes
    ):
        raise ValueError("This checker supports one rectangular outline")
    corners = [(s.x1, s.y1) for s in strokes]
    end = [(s.x2, s.y2) for s in strokes]
    if (
        end != corners[1:] + corners[:1]
        or len({x for x, _ in corners}) != 2
        or len({y for _, y in corners}) != 2
    ):
        raise ValueError("Expected a closed rectangular Gerber outline")
    board = Polygon(corners)
    if not board.is_valid or not board.area:
        raise ValueError("Invalid rectangular Gerber outline")
    return board


def read_holes(bundle, suffix, plated, arc_error):
    text = member(bundle, suffix)
    hole_type = "PLATED" if plated else "NON_PLATED"
    if f"; TYPE={hole_type}\n" not in text:
        raise ValueError(
            f"{suffix} is missing the expected {hole_type} drill declaration"
        )
    # PCBcraft emits G90 after the tool header. Excellon absolute mode is the parser default.
    drill = ExcellonFile.from_string(text.replace("\nG90\n", "\n"), plated=plated)
    primitives = [
        primitive for obj in drill.objects for primitive in obj.to_primitives("mm")
    ]
    if any(not isinstance(p, graphics.Circle) for p in primitives):
        raise ValueError("This checker supports round through drills")
    return [shape(p, arc_error) for p in primitives]


def contacts(index, geometry, offset):
    """Return islands that have positive area in common with a pad or drill."""
    return {
        offset + int(i)
        for i in index.query(geometry)
        if index.geometries[i].intersection(geometry).area > GRID_MM**2
    }


def copper_groups(bundle, layer_count, arc_error):
    board = board_outline(bundle)
    if any(
        name.lower().endswith(".drl") and not name.endswith(("-PTH.drl", "-NPTH.drl"))
        for name in bundle.namelist()
    ):
        raise ValueError("This checker supports unambiguous through-drill files only")
    plated = read_holes(bundle, "-PTH.drl", True, arc_error)
    nonplated = (
        read_holes(bundle, "-NPTH.drl", False, arc_error)
        if any(name.endswith("-NPTH.drl") for name in bundle.namelist())
        else []
    )
    cut = union(nonplated)
    parent = []
    pad_nodes = defaultdict(set)
    barrels = [[] for _ in plated]

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for layer_number, suffix in enumerate(COPPER[layer_count], start=1):
        gerber = member(bundle, suffix)
        if f"%TF.FileFunction,Copper,L{layer_number}," not in gerber:
            raise ValueError(
                f"{suffix} is missing the expected copper layer declaration"
            )
        if "%TF.FilePolarity,Positive*%" not in gerber:
            raise ValueError(f"{suffix} is not a positive copper plot")
        plot = GerberFile.from_string(gerber)
        material, pads = plot_material(plot, arc_error)
        material = material.intersection(board, grid_size=GRID_MM).difference(
            cut, grid_size=GRID_MM
        )
        islands = list(polygon_parts(material))
        offset = len(parent)
        parent.extend(range(offset, offset + len(islands)))
        index = STRtree(islands)

        for pad, marks in pads.items():
            for mark in marks:
                pad_nodes[pad].update(contacts(index, mark, offset))
        for nodes, hole in zip(barrels, plated, strict=True):
            nodes.extend(contacts(index, hole, offset))

    for nodes in barrels:
        if nodes:
            first = root(nodes[0])
            for node in nodes[1:]:
                parent[root(node)] = first

    return (
        {pad: {root(n) for n in nodes} for pad, nodes in pad_nodes.items()},
        len(plated),
        len(nonplated),
    )


def expected_board(project):
    with MCP(["pcbcraft-cli", "mcp", "--read-only", "--project", str(project)]) as mcp:
        (board,) = mcp.call("inspect_project", {})["project"]["boards"]
        output = mcp.execute("pcb.export_netlist")["netlist"]["files"]
    layer_count = sum(layer["purpose"] == "copper" for layer in board["layers"])
    if layer_count not in COPPER:
        raise ValueError("This checker supports two or four copper layers")
    netlist = json.loads(output[0]["contents"])
    if netlist["basis"] != "accepted":
        raise ValueError("Expected an accepted PCBcraft board netlist")
    components = {component["id"]: component for component in netlist["components"]}
    pads = {}
    mapped = set()
    for component in components.values():
        reference = component["reference"]
        for terminal in component["terminals"]:
            mapped.update((reference, pad) for pad in terminal["pads"])
    for net in netlist["nets"]:
        for terminal in net["terminals"]:
            component = components[terminal["part"]]
            pin = next(
                pin
                for pin in component["terminals"]
                if pin["terminal"] == terminal["terminal"]
            )
            for pad in pin["pads"]:
                pads[component["reference"], pad] = net["name"]
    return layer_count, {
        pad: pads.get(pad, ".".join(pad) + " (unconnected)") for pad in mapped
    }


def compare(expected, actual):
    by_net = defaultdict(lambda: defaultdict(list))
    by_copper = defaultdict(set)
    missing = []
    for pad, net in sorted(expected.items()):
        roots = actual.get(pad, ())
        if not roots:
            missing.append(pad)
        for node in roots:
            by_net[net][node].append(".".join(pad))
            by_copper[node].add(net)

    opens = {
        net: sorted(sorted(pads) for pads in groups.values())
        for net, groups in by_net.items()
        if len(groups) > 1
    }
    shorts = sorted(
        {tuple(sorted(nets)) for nets in by_copper.values() if len(nets) > 1}
    )
    return {"opens": opens, "shorts": shorts, "missing_pads": missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("cam", type=Path, help="PCBcraft Prototype CAM review ZIP")
    args = parser.parse_args()
    try:
        layers, expected = expected_board(args.project)
        with ZipFile(args.cam) as bundle:
            coarse, _, _ = copper_groups(bundle, layers, arc_error=0.0001)
            fine, plated, nonplated = copper_groups(bundle, layers, arc_error=0.000025)
    except (BadZipFile, GEOSException, OSError, ValueError, RuntimeError) as err:
        print(json.dumps({"verdict": "incomplete", "reason": str(err)}, indent=2))
        return 2
    findings = compare(expected, fine)
    coarse_findings = compare(expected, coarse)
    if findings != coarse_findings:
        print(
            json.dumps(
                {
                    "verdict": "incomplete",
                    "reason": "Copper contact depends on arc resolution",
                    "fine": findings,
                    "coarse": coarse_findings,
                },
                indent=2,
            )
        )
        return 2
    mismatch = any(findings.values())
    print(
        json.dumps(
            {
                "verdict": "mismatch" if mismatch else "match",
                "pads": len(expected),
                "plated_holes": plated,
                "nonplated_holes": nonplated,
                **findings,
            },
            indent=2,
        )
    )
    return int(mismatch)


if __name__ == "__main__":
    sys.exit(main())
