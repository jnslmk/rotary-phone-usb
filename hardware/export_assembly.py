#!/usr/bin/env python3
"""Export the PCBcraft board's BOM and a matching JLCPCB BOM and CPL."""

import argparse
import csv
import io
from pathlib import Path

from gen_schematic import BASIC, SHEETS
from pcbcraft_mcp import MCP

HERE = Path(__file__).resolve().parent
TEST_POINT_FOOTPRINT = "jlc:TestPoint_Pad_D1.0mm"
# The KiCad importer limits sheet names to 60 characters.
SHEET_TITLES = {title[:60]: title for _, title, _ in SHEETS}


def export(mcp, out):
    project = mcp.call("inspect_project", {})["project"]
    sheets = {
        symbol["component_id"]: SHEET_TITLES.get(sheet["name"], sheet["name"])
        for sheet in project["sheets"]
        for symbol in sheet["schematic"]["symbols"]
    }
    assembly = mcp.execute("pcb.export_assembly", board=project["board"]["id"])["assembly"]
    files = {f["name"]: f["contents"] for f in assembly["files"]}
    parts = csv.DictReader(io.StringIO(next(text for name, text in files.items() if name.endswith("-BOM.csv"))))
    placements = csv.DictReader(io.StringIO(next(
        text for name, text in files.items() if name.endswith("-Placement.csv")
    )))

    inventory = []
    groups = {}
    fitted = set()
    exclusion_flags = ("do_not_populate", "exclude_from_bom", "exclude_from_position_files", "exclude_from_board")
    excluded = {
        component["id"] for component in project["components"]
        if any(component["metadata"]["attributes"][flag] for flag in exclusion_flags)
    }
    sheet_order = {component_id: position for position, component_id in enumerate(sheets)}
    for row in sorted(parts, key=lambda row: sheet_order[row["Component ID"]]):
        ref, value, lcsc = row["Reference"], row["Value"], row.get("LCSC", "")
        source_footprint = row["KiCad footprint"]
        part_class = ("Basic" if lcsc in BASIC else "Extended") if lcsc else ""
        inventory.append((ref, value, source_footprint, row["MPN"] or row.get("MPN (custom field)", ""),
                          lcsc, part_class, sheets[row["Component ID"]]))
        component_id = row["Component ID"]
        if row["DNP"] or source_footprint == TEST_POINT_FOOTPRINT:
            excluded.add(component_id)
        if component_id in excluded:
            continue
        if not lcsc or not source_footprint.startswith("jlc:"):
            raise RuntimeError(f"{ref} needs an LCSC number and a JLC footprint")
        fitted.add(ref)
        key = (value, source_footprint.removeprefix("jlc:"), lcsc)
        groups.setdefault(key, []).append(ref)

    cpl = [
        (row["Reference"], row["X (mm)"], row["Y (mm)"], row["Side"].title(), row["Rotation (deg)"])
        for row in placements
        if row["Component ID"] not in excluded
    ]
    placed = {row[0] for row in cpl}
    if placed != fitted or len(placed) != len(cpl):
        raise RuntimeError(f"BOM and placement differ. Missing from placement: {sorted(fitted - placed)}. "
                           f"Extra in placement: {sorted(placed - fitted)}. "
                           "Check assembly attributes and duplicate placement references.")

    outputs = {
        "bom.csv": (
            ("Reference", "Value", "Footprint", "MPN", "LCSC", "JLC class", "Sheet"), inventory,
        ),
        "jlcpcb-bom.csv": (
            ("Comment", "Designator", "Footprint", "LCSC Part #"),
            [(value, ",".join(refs), footprint, lcsc)
             for (value, footprint, lcsc), refs in sorted(groups.items(), key=lambda group: group[1][0])],
        ),
        "jlcpcb-cpl.csv": (("Designator", "Mid X", "Mid Y", "Layer", "Rotation"), cpl),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, (header, rows) in outputs.items():
        with (out / name).open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerow(header)
            quoting = csv.QUOTE_MINIMAL if name == "jlcpcb-cpl.csv" else csv.QUOTE_ALL
            csv.writer(stream, lineterminator="\n", quoting=quoting).writerows(rows)
    print(f"{len(inventory)} parts, {len(fitted)} placements and {len(groups)} JLCPCB BOM rows -> {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=HERE / "pcbcraft")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        with MCP(["pcbcraft-cli", "mcp", "--read-only", "--project", str(args.project.resolve())]) as mcp:
            export(mcp, args.output_dir)
    except (OSError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")


if __name__ == "__main__":
    main()
