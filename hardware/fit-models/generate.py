"""Generate printable fit gauges and the trial FeTAp holder in millimetres."""

import json
from pathlib import Path
import sys

import manifold3d as m
import trimesh

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from autoroute import rot
from enclosure import BODY
import fetap_fit as fit
from gen_3d import footprint_geometry
from gen_board import parts

PCB_X, PCB_Y = 2, 32                 # original photo coordinates, mm
PCB_W, PCB_H = 65, 48
PCB_T = 1.6
SEAT_Z = 1.6
DATUM = SEAT_Z + PCB_T               # original PCB component-side plane
PLAY = .25
SD_X, SD_Y = 47.7, 38.25              # J12 TF-01A origin on the board, mm
BOSS_HOLE = 4.1                     # trial allowance, measure donor first
PIN_HOLE = 1.8

def box(x0, y0, x1, y1, z0, z1):
    return m.Manifold.cube((x1-x0, y1-y0, z1-z0)).translate((x0, y0, z0))


def hole(x, y, d, z0=-1, z1=6):
    return m.Manifold.cylinder(z1-z0, d/2, quality=40).translate((x, y, z0))


def holder(microsd_access=False):
    x0, y0, x1, y1 = PCB_X, PCB_Y, PCB_X + PCB_W, PCB_Y + PCB_H
    # The GU plate sits directly on the original boss faces at the
    # original PCB underside datum.
    gu = box(63.6, 0, 114, 25.2, SEAT_Z, DATUM)
    for x, y, _ in fit.HOLES[:2]:
        gu -= hole(x, y, BOSS_HOLE)
    for x, y in fit.PINS:
        gu -= hole(x, y, PIN_HOLE)
    # Pass a small tie around a fixed insulated part of the GU housing.
    # These are trial slots. Confirm static tie path and screw head access on the donor.
    for x in (70.8, 105.7):
        gu -= box(x-1.6, 10.1, x+1.6, 11.6, -1, 6)
    # Add a second pair for a second tie or alternate tie path.
    for x in (71.4, 105.7):
        gu -= box(x-1.6, 15.0, x+1.6, 16.5, -1, 6)
    spine = box(67.3, 21, 96, 46, SEAT_Z, DATUM)
    spine += box(75.8, 44, 102, 57, SEAT_Z, DATUM)
    # Give the tab an extra 0.25 mm each side compared with the paper template.
    sx, sy, ex, ey = fit.SLOT
    spine -= box(sx-.25, sy-.25, ex+.25, ey+.25, -1, 6)
    cx, cy, _ = fit.HOLES[2]
    spine -= hole(cx, cy, 2.5)
    # Flat, open perimeter rails. Side rails reach PCB top. Front and back
    # rails stay below the cables. The centre has open air below all hot parts.
    left = box(.25, y0+22, x0-PLAY, y1+1.5, 0, DATUM)
    right = box(x1+PLAY, y0-2, x1+PLAY+2.6, y1+1.5, 0, DATUM)
    top = box(x0+8, y0-2, max(x1+2.85, 68), y0-PLAY, 0, DATUM)
    bottom = box(.25, y1+PLAY, x1+2.85, y1+1.5, 0, DATUM)
    # Top crossmember attaches to the left boss plate, without relying on the
    # centre pilot or lower shell for PCB retention.
    link = box(63.6, 24.7, 67, y0-PLAY, 0, DATUM)
    # Print the component-side faces on the bed. The shallow shelf
    # ledges project only 1.1 mm into the board opening.
    mount = gu + spine + left + right + top + bottom + link
    for x in (20, x1-8):
        mount += box(x-3, y0-1.9, x+3, y0+1.1, 0, SEAT_Z)
        # Straight ties loop through these under-rail tunnels and over
        # only the board's edge band. No flexure or PCB holes required.
        tie_x = x + 1 if microsd_access and x == 20 else x
        mount -= box(tie_x-1.35, y0-2.2, tie_x+1.35, y0+1.2, .30, 1.30)
    for x in (6, x1-4):
        mount += box(x-3, y1-1.1, x+3, y1+1.4, 0, SEAT_Z)
        mount -= box(x-1.35, y1-1.2, x+1.35, y1+1.6, .30, 1.30)
    for x, y, _ in fit.HOLES[:2]:
        mount -= hole(x, y, BOSS_HOLE)
    if microsd_access:
        # Rear J13 courtyard spans board x=8.55..15.85 and starts at y=1.425.
        # Recess the overlapping shelf tip by 1 mm. The shifted tie tunnel
        # leaves 0.4 mm of material between its side and the relief.
        mount -= box(x0 + 14, y0 + .10, x0 + 17.25, y0 + 1.2, -1, SEAT_Z + .10)
        # J12 is on the rear, with its mouth facing the long edge at PCB y=48.
        # Open the underside between the tie ledges. Keep the cross rail on
        # the component side of the seating plane, above the card path.
        # The opening spans board x=38..58 and stops at the corner ledge.
        access = box(x0 + 38, y1 - 2, x0 + 58, y1 + 2, -1, SEAT_Z + .10)
        mount -= access
        assert (mount ^ access).volume() < 0.001
    return mount


def microsd_envelope():
    """TF-01A lands, body and card path below the board, from the manufacturer drawing."""
    x, y = PCB_X + SD_X, PCB_Y + SD_Y
    body = box(x - 8.36, y - 5.925, x + 8.36, y + 9.575, SEAT_Z - 1.90, SEAT_Z)
    # The card is 11.05 mm wide. Extend its path past the rail for a full withdrawal.
    return body + box(x - 4.65, y + 9.5, x + 6.40, y + 30, SEAT_Z - 1.90, SEAT_Z)


def compact_gauge(module):
    gauge = box(PCB_X, PCB_Y, PCB_X + PCB_W, PCB_Y + PCB_H, SEAT_Z, DATUM)
    placement = json.loads((ROOT / "compact-placement.json").read_text())
    for ref, kind, _, footprint, _ in parts():
        if ref not in placement:
            continue
        if ref == "U3" and module == "doit":
            # Module envelope from the compact DOIT fit study. The antenna
            # connector and cable must be checked with the actual parts.
            gauge += box(9, 33.8, 28.2, 51.8, DATUM - 0.1, DATUM + 3.0)
            continue
        x, y, *angle = placement[ref]
        (left, top, right, bottom), _ = footprint_geometry(ref, kind, footprint)
        corners = [rot(a, b, angle[0] if angle else 0)
                   for a in (left, right) for b in (top, bottom)]
        xs, ys = zip(*corners)
        style, height = BODY[footprint]
        if style == "header":
            height += 6  # exposed pin above the insulator
        gauge += box(
            PCB_X + x + min(xs), PCB_Y + y + min(ys),
            PCB_X + x + max(xs), PCB_Y + y + max(ys),
            DATUM - 0.1, DATUM + height,
        )
    return gauge


def stepped_gauge():
    gauge = m.CrossSection([fit.OUTLINE]).extrude(PCB_T)
    for x, y, diameter in fit.HOLES:
        gauge -= hole(x, y, diameter)
    for x, y in fit.PINS:
        gauge -= hole(x, y, fit.PIN_DRILL)
    left, top, right, bottom = fit.SLOT
    return gauge - box(left, top, right, bottom, -1, 6)


def export(solid, name):
    assert solid.status() == m.Error.NoError
    mesh = solid.to_mesh()
    model = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts)
    assert model.is_watertight and model.is_winding_consistent and model.volume > 0
    assert len(solid.decompose()) == 1
    model.export(ROOT / name)
    dimensions = " × ".join(f"{size:.2f}" for size in model.extents)
    print(f"{name}: {dimensions} mm, watertight")


def main():
    mount = holder()
    # Print the shared component-side face down. Flip back for the dry fit.
    export(mount.rotate((180, 0, 0)).translate((0, 82, DATUM)), "fetap-compact-holder.stl")
    sd_mount = holder(microsd_access=True)
    assert (compact_gauge("wroom") ^ sd_mount).volume() < 0.001
    assert (microsd_envelope() ^ sd_mount).volume() < 0.001
    export(sd_mount.rotate((180, 0, 0)).translate((0, 82, DATUM)), "fetap-compact-microsd-holder.stl")
    for module in ("wroom", "doit"):
        gauge = compact_gauge(module)
        assert (gauge ^ mount).volume() < 0.001
        export(gauge.translate((0, 0, -SEAT_Z)), f"fetap-compact-{module}-gauge.stl")
    export(stepped_gauge(), "fetap-rev-a-outline-gauge.stl")


if __name__ == "__main__":
    main()
