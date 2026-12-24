"""FeTAp 791-1 mechanical trial. Millimetres, component side, GU at the top."""

# The photo is rotated 90 degrees CCW. Origin = intersection of the extended
# left edge and the top of the GU shelf. See README for the scale estimate.
OUTLINE = [
    (0, 13),
    (45, 13),
    (45, 0),
    (115, 0),
    (115, 20),
    (132.5, 20),
    (132.5, 28.5),
    (102, 61.5),
    (102, 82),
    (0, 82),
]
SLOT = (79.5, 48, 99.5, 53.5)
# Separate solder lands. The salvaged contact assignments are unknown.
PIN_DRILL = 1.4
# Trial 5: shift both rows together from the trial 4 overlay, keeping the pitch.
PINS = [
    (77.2, 2.65),
    (89.7, 2.65),
    (99.7, 2.65),
    (74.7, 7.65),
    (87.2, 7.65),
    (92.2, 7.65),
    (97.2, 7.65),
    (102.2, 7.65),
]
# Trial 4: the original board's mounting row is parallel to both pin rows.
# Photo estimates relative to the pins, retaining the trial 3 horizontal fit.
MOUNT_Y = 21
HOLES = [(67.1, MOUNT_Y, 3.8), (110.3, MOUNT_Y, 3.8), (89, 35.25, 2.2)]
ANTENNA = (45, 0, 66, 7)
FIDUCIALS = [(12, 19.5), (95, 42), (6, 50.5)]
# Reserve the area between the mounting holes for the salvaged mechanism.
GU = (65, 0, 113, 25)


def placement(base):
    result = {}
    lower = {
        "U5",
        "C29",
        "C37",
        "R39",
        "R40",
        "R38",
        "C30",
        "L1",
        "U6",
        "C31",
        "D3",
        "C33",
        "C44",
        "R41",
        "C32",
        "R43",
        "R42",
        "D4",
        "TP8",
        "U7",
        "R44",
        "R45",
        "R46",
        "C34",
        "C35",
        "D5",
        "J3",
        "U10",
        "C43",
        "D8",
        "R53",
        "J8",
        "TP10",
    }
    for ref, (x, y, angle) in base.items():
        result[ref] = (x, y + (18 if ref in lower else 13), angle)
    result.update(
        {
            "U3": (55.5, 16.39, 0),
            "SW1": (30.7, 18, 180),
            "C9": (42.8, 17.8, 90),
            "C10": (44.8, 17.8, 90),
            "R4": (43.5, 21.0, 0),
            "C11": (41.2, 22.8, 270),
            "R55": (38.8, 21.0, 180),
            "R37": (44.2, 23.2, 0),
            "TP4": (36, 19, 0),
            "TP6": (39.5, 24.5, 0),
            "R54": (70, 28, 270),
            "SW2": (78, 44, 0),
            "R5": (78, 40, 0),
            "TP7": (83, 42.15, 0),
            "J2": (94, 33, 90),
        }
    )
    return result


def mechanics(origin_x=0):
    """Keep local pad offsets below PCBcraft's 100 mm limit on the production board."""
    x0, y0, x1, y1 = SLOT
    yield (
        f"  (gr_rect (start {x0} {y0}) (end {x1} {y1})"
        ' (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts"))'
    )
    yield f'  (footprint "FeTAp:GU" (layer "F.Cu") (at {origin_x} 0) (attr through_hole board_only exclude_from_bom exclude_from_pos_files)'
    yield f'    (property "Reference" "GU1" (at {68 - origin_x} 8) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))'
    for i, (x, y) in enumerate(PINS, 1):
        yield (
            f'    (pad "{i}" thru_hole circle (at {x - origin_x:g} {y}) (size 2.4 2.4)'
            f' (drill {PIN_DRILL}) (layers "*.Cu" "*.Mask"))'
        )
    for x, y, drill in HOLES:
        yield (
            f'    (pad "" np_thru_hole circle (at {x - origin_x:g} {y}) (size {drill} {drill})'
            f' (drill {drill}) (layers "*.Cu" "*.Mask"))'
        )
    yield "  )"


def obstacles():
    x, y, d = HOLES[-1]
    r = d / 2 + 0.4
    return [GU, SLOT, (0, 0, 45, 13), (x - r, y - r, x + r, y + r)]


def template():
    """A4 vector proof, including a printer scale check independent of the PCB."""
    points = " ".join(f"{x},{y}" for x, y in OUTLINE)
    x0, y0, x1, y1 = SLOT
    span = HOLES[1][0] - HOLES[0][0]
    marks = []
    for x, y, d in [*((x, y, PIN_DRILL) for x, y in PINS), *HOLES]:
        marks.append(
            f'<circle cx="{x}" cy="{y}" r="{d / 2}"/>'
            f'<path d="M{x - 1.5} {y}h3 M{x} {y - 1.5}v3" stroke-width=".1"/>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">
<g font-family="sans-serif" fill="#192d39" font-size="3.7">
<text x="30" y="34" font-size="6" font-weight="bold">FeTAp 791-1   /   Mechanical fit trial 5</text>
<text x="30" y="44">Print A4 at 100% (actual size). Check both 50 mm lines before cutting.</text>
<text x="30" y="51">Component side up. Turn the phone so the bells are on the right.</text>
<g transform="translate(30 72)" fill="none" stroke="#111" stroke-width=".18">
<polygon points="{points}"/>
<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}"/>
<g id="switch">{"".join(marks)}</g>
<path d="M0 100h50 M0 98v4 M50 98v4"/>
<path d="M145 0v50 M143 0h4 M143 50h4 M76 100h{span:g} M76 98v4 M{76+span:g} 98v4"/>
</g>
<text x="179" y="98">50 mm</text>
<text x="153" y="173">{span:g} mm</text>
<text x="84" y="173">50 mm</text>
<text x="30" y="190" font-weight="bold">Check the switch on the spare strip first</text>
<text x="30" y="199">Punch the eight {PIN_DRILL} mm circles on a backing board before cutting the strip.</text>
<text x="30" y="206">Leave the three larger targets intact. Seat the pins without bending the paper.</text>
<text x="30" y="213">Check the targets through the mounts and compare the centre mark with the base.</text>
<g transform="translate(-15 234)" fill="none" stroke="#111" stroke-width=".18">
<rect x="45" y="-6" width="70" height="48"/>
<path d="M45 0h70" stroke-dasharray="2 1" stroke-width=".12"/>
<use href="#switch"/>
</g>
<text x="106" y="234" font-weight="bold">Spare strip · 1:1</text>
<text x="106" y="242">The dashed line marks the PCB edge.</text>
<text x="106" y="248">Keep the extra paper for support.</text>
<text x="106" y="260" font-weight="bold">On the full template</text>
<text x="106" y="268">Punch first, then cut the slot and outline.</text>
<text x="106" y="274">Check the tab and bell clearance in the case.</text>
</g></svg>
"""


if __name__ == "__main__":
    from pathlib import Path

    Path(__file__).with_name("fetap-fit.svg").write_text(template(), encoding="utf-8")
