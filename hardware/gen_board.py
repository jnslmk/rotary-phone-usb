"""Write kicad-src/rotary-phone.kicad_pcb: every part with its JLC footprint and pad nets.

PCBcraft reads the footprints from this board when importing the schematic
(`pcbcraft-cli import-kicad --board`). The placement and copper use FeTAp coordinates.
"""
import math
import os
import re
from itertools import pairwise

import fetap_fit as fit
import gen_schematic as gs

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "footprints", "jlc.pretty")

# Pad renames so footprint pad numbers match the symbol pin numbers.
PAD_RENAME = {
    # TS-1187A: pads 1+2 are one contact (A-B), 3+4 the other (C-D).
    "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5": {"2": "1", "3": "2", "4": "2"},
    # Shell tabs all go to the shield net.
    "USB-C_SMD-TYPE-C-31-M-12_1": {"1": "S1", "2": "S1", "3": "S1", "4": "S1"},
}


OUTLINE = fit.OUTLINE
BOARD_W, BOARD_H = map(max, zip(*OUTLINE))
ANTENNA_KEEPOUT = (0, 13, 7, 33.5)
MOUNTING_HOLES = [(x, y) for x, y, _ in fit.HOLES[:2]]
FIDUCIALS = [(52, 4), (96, 59), (6, 50.5)]
RC_X = {"HOOK": 42.15, "NSI": 48.45, "NSA": 53.30, "AUX": 59.60}

# Top silkscreen identity block in the open zone below the hook mechanism (y > 43),
# left of the slot (x < 79.5), and above TP10/U5/C37 (y < 52.9).
BOARD_REV = "REV A"
BOARD_DATE = "2026-12-23"
BOARD_SILK_BOX = (55.0, 44.8, 78.8, 51.0)
# User mark from personal-website/site/art/mark.svg (viewBox 120x100, stroke-width 18, butt caps, miter joins).
_LOGO_PATHS = (
    ((8.0, 71.0), (16.0, 79.0), (31.0, 79.0), (45.5, 64.5), (45.5, 13.0)),
    ((74.5, 13.0), (74.5, 64.5), (89.0, 79.0), (115.0, 79.0)),
)
_LOGO_HALF_W = 9.0


def _stroke_to_polygon(pts, half_w):
    """Convert an open stroked polyline (butt caps, miter joins) to an exact closed polygon."""
    segs = []
    for (x0, y0), (x1, y1) in pairwise(pts):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        ux, uy = dx / length, dy / length
        segs.append(((x0, y0), (x1, y1), ux, uy, -uy, ux))

    def offset_chain(sign):
        out = []
        p0, _, _, _, nx0, ny0 = segs[0]
        out.append((p0[0] + sign * half_w * nx0, p0[1] + sign * half_w * ny0))
        for i in range(len(segs) - 1):
            _, p1, u1x, u1y, n1x, n1y = segs[i]
            _, _, u2x, u2y, n2x, n2y = segs[i + 1]
            bx = sign * half_w * (n2x - n1x)
            by = sign * half_w * (n2y - n1y)
            det = u1x * (-u2y) - u1y * (-u2x)
            t = (bx * (-u2y) - by * (-u2x)) / det
            out.append((p1[0] + sign * half_w * n1x + t * u1x,
                        p1[1] + sign * half_w * n1y + t * u1y))
        _, pend, _, _, nxe, nye = segs[-1]
        out.append((pend[0] + sign * half_w * nxe, pend[1] + sign * half_w * nye))
        return out

    return offset_chain(+1) + list(reversed(offset_chain(-1)))


def board_silkscreen():
    """Return (polygons, texts) for the top silkscreen revision, date, title, and logo in mm."""
    raw = [_stroke_to_polygon(pts, _LOGO_HALF_W) for pts in _LOGO_PATHS]
    min_x = min(x for poly in raw for x, _ in poly)
    min_y = min(y for poly in raw for _, y in poly)
    max_y = max(y for poly in raw for _, y in poly)
    scale = 4.8 / (max_y - min_y)  # 4.80 mm tall x 7.26 mm wide (stroke 1.15 mm)
    ox, oy = 71.0, 45.4
    polygons = [
        [(round(ox + (x - min_x) * scale, 4), round(oy + (y - min_y) * scale, 4)) for x, y in poly]
        for poly in raw
    ]
    texts = [
        {"content": "ROTARY PHONE USB", "x": 55.5, "y": 46.0, "height": 1.1, "width": 0.85, "stroke": 0.18},
        {"content": f"{BOARD_REV}  {BOARD_DATE}", "x": 55.5, "y": 49.5, "height": 1.1, "width": 0.85, "stroke": 0.18},
    ]
    return polygons, texts

# ref -> (x mm, y mm, rotation degrees counterclockwise on screen)
PLACEMENT = {
    # USB-C, ESD, power
    "J1": (4.6, 20.0, 270), "U1": (13.8, 20.0, 270), "C36": (17.55, 20.0, 0),
    "R1": (11.0, 15.0, 0), "R2": (11.0, 25.0, 0),
    # LDO: rotated 270° so +5V enters on the left, +3V3 exits right to C6/C4, and GND opens wide to the right.
    "F1": (12.0, 9.5, 0), "D14": (13.8, 12.5, 180),
    "C2": (16.4, 7.6, 90), "C3": (17.6, 12.6, 270), "U2": (21.0, 10.5, 270),
    "C6": (24.2, 8.4, 90), "C4": (26.0, 7.8, 90),
    "FB1": (35.5, 19.2, 0), "C7": (40.8, 19.2, 0), "C8": (44.2, 19.2, 0),
    # ESP32-S3 module and its support parts
    "U3": (74.0, 16.39, 0), "C9": (62.5, 7.6, 90), "C10": (63.9, 8.35, 90),
    "R4": (62.5, 10.1, 0), "C11": (60.5, 11.1, 270), "R55": (58.5, 10.2, 180),
    # 22R series resistors next to the module pins: USB D-/D+ (pins 13/14) and MCLK (pin 4)
    "R35": (62.4, 22.60, 0), "R36": (62.4, 24.15, 0), "R37": (62.4, 11.8, 0),
    "SW1": (48.0, 5.1, 180), "SW2": (78.0, 33.0, 0), "R5": (78.0, 29.2, 0),
    "R6": (72.0, 30.6, 0), "D1": (72.0, 32.6, 0),
    # UART header on the right edge beside the module's UART pins (with R54 series resistor); expansion header
    # on the bottom edge, so the module's right-hand pins have a free corridor down to the bell driver.
    "J2": (86.5, 25.5, 90), "R54": (86.5, 11.74, 270), "J3": (74.45, 61.2, 0),
    "U10": (76.40, 57.2, 0), "C43": (76.40, 53.9, 90), "D8": (79.90, 57.2, 90), "R53": (82.40, 58.2, 90),
    # Codec (digital side faces the module, analog side faces the handset)
    "U4": (45.0, 24.0, 90),
    # Decoupling ~1.5-4.7 mm from the pins (0603): C12/C13/C14 at DVDD/PVDD, C15/C16 at AVDD, C17-C19 under VMID/ADCVREF/DACVREF.
    "C12": (48.0, 23.2, 90), "C13": (49.6, 23.2, 90), "C14": (51.2, 23.2, 90),
    "C15": (40.8, 22.4, 90), "C16": (39.0, 22.4, 90),
    "C19": (40.6, 27.8, 270), "C18": (42.2, 27.8, 270), "C17": (43.8, 27.8, 270),
    "C22": (45.5, 29.4, 90), "C21": (47.1, 29.4, 90), "R13": (45.5, 32.35, 270), "R50": (47.1, 32.35, 90),
    "D7": (50.0, 32.8, 0), "R49": (47.9, 36.1, 90), "C20": (46.2, 35.8, 90), "R11": (44.5, 35.8, 270),
    "R9": (39.8, 33.2, 270), "C40": (39.8, 36.8, 270), "R48": (42.2, 35.6, 0),
    "R12": (47.5, 38.4, 180), "R10": (51.8, 38.4, 180),
    "R7": (52.8, 30.2, 0), "R8": (52.8, 28.1, 0),
    "C23": (35.6, 23.0, 180), "C24": (35.6, 25.4, 180),
    "R51": (32.0, 21.2, 180), "R52": (33.0, 28.0, 270),
    "R14": (31.4, 23.0, 180), "R15": (31.4, 25.4, 180),
    # Relay, driver and interlock
    "K1": (30.0, 40.0, 0), "D2": (23.8, 40.2, 90), "Q1": (23.4, 33.8, 180), "R16": (18.4, 34.5, 0),
    "R17": (16.2, 36.6, 90), "Q2": (13.8, 39.6, 270),
    "R18": (6.0, 45.0, 0), "R21": (8.5, 44.8, 90), "C38": (10.3, 43.2, 90),
    "R19": (12.0, 46.2, 90), "C39": (12.0, 43.2, 90), "R20": (13.8, 44.0, 90),
    "D6": (8.2, 49.5, 90), "R47": (10.75, 53.8, 90),
    # Jack mono sum, sleeve ground lift, ESD diodes (D9-D11) & RF ferrite beads (FB4-FB6)
    "R22": (13.25, 49.8, 90), "R23": (19.2, 49.6, 90), "R24": (16.4, 49.6, 90),
    "R25": (21.3, 46.8, 90), "R26": (16.2, 46.0, 180),
    "D9": (17.60, 55.75, 0), "D10": (15.10, 55.75, 0), "D11": (12.60, 55.75, 0),
    "FB4": (17.60, 53.60, 90), "FB5": (15.10, 53.60, 90), "FB6": (12.60, 53.60, 90),
    # Handset ESD diodes (D12-D13) & RF ferrite beads (FB2-FB3, FB7-FB8) inline directly north of J5
    "D12": (24.65, 54.80, 180), "D13": (27.15, 54.80, 0),
    "FB2": (24.65, 51.80, 90), "FB3": (27.15, 51.80, 90),
    "FB8": (32.15, 51.80, 90), "FB7": (34.65, 51.80, 90),
    # Connectors along the bottom edge (>= 2.0 mm gaps; J7 <-> J3 >= 2.5 mm; J5 turned for mic/earpiece alignment)
    "J4": (13.85, 60.0, 0), "J5": (28.40, 59.0, 180), "J6": (40.40, 60.0, 0), "J7": (55.20, 59.5, 0),
    # Hook/dial ESD clamps + decoupling caps inline directly north of J6/J7
    "U8": (45.30, 54.4, 0), "C41": (45.30, 51.1, 90),
    "U9": (56.45, 54.4, 0), "C42": (56.45, 51.1, 90),
}
# Bell driver in the bottom-right corner, away from the codec (x < 53) and the antenna (y < 7).
# 5 V switch U5 + bulk cap C37 on top-left, boost row beside/below it (L1 -> U6 SW -> D3 -> C33, with
# R42/R43 FB tight at U6.1 and >= 2 mm clear of J8), VBELL directly on F.Cu through D4/C35/C34 into U7.5,
# leaving the x >= 87 mm right-edge routing corridor open.
PLACEMENT.update({
    "J8": (86.5, 53.0, 90),
    "U5": (68.5, 38.2, 180), "C29": (65.7, 37.4, 270), "C37": (63.8, 37.4, 270),
    "R39": (66.5, 41.3, 270), "R40": (69.5, 41.3, 90), "R38": (71.1, 38.2, 270),
    "C30": (74.0, 38.5, 0), "L1": (74.0, 42.0, 0), "U6": (78.5, 42.0, 180), "C31": (76.6, 45.0, 0),
    "D3": (79.0, 38.5, 180), "C33": (82.5, 39.7, 270), "C44": (85.0, 39.7, 270),
    "R41": (81.7, 43.0, 0), "C32": (84.7, 43.0, 0), "R43": (79.6, 44.7, 180), "R42": (82.5, 44.7, 180),
    "D4": (83.8, 47.0, 0), "TP8": (87.5, 38.1, 0),
    "U7": (68.0, 49.5, 0), "R44": (70.14, 55.4, 270), "R45": (68.64, 55.4, 270), "R46": (67.14, 55.4, 270),
    "C34": (76.6, 48.8, 270), "C35": (79.0, 48.8, 270), "D5": (73.6, 52.0, 270),
})
# Test points (TP1-TP7, TP9-TP15: +5V, +3V3, +3V3A, GNDx2, EN, BOOT, VBUS, VBST_IN, I2S MCLK/BCLK/LRCK/DOUT/DIN)
PLACEMENT.update({
    "TP1": (12.5, 4.0, 0),    # +5V, beside the polyfuse
    "TP2": (29.0, 8.8, 0),    # +3V3, on the main trunk right of C4
    "TP3": (35.5, 21.1, 0),   # +3V3A, beside the codec supply filter
    "TP4": (34.0, 6.2, 0),    # GND, above the supply trunk
    "TP5": (10.0, 33.0, 0),   # GND, by the USB-C connector
    "TP6": (58.93, 12.6, 0),  # EN, by the module reset circuit
    "TP7": (83.0, 31.15, 0),  # BOOT, beside the boot button
    "TP9": (8.0, 9.5, 0),     # VBUS, pre-PTC USB-C supply
    "TP10": (71.5, 35.4, 0),  # VBST_IN, TPS2553 out / TPS61170 boost input
    "TP11": (56.0, 24.4, 0),  # I2S_MCLK, codec <-> ESP32 corridor
    "TP12": (54.8, 22.0, 0),  # I2S_BCLK
    "TP13": (52.0, 19.6, 0),  # I2S_LRCK
    "TP14": (49.5, 18.9, 0),  # I2S_DOUT
    "TP15": (55.4, 20.0, 0),  # I2S_DIN
})
# Phone inputs: one column per signal (2.2k pull-up beside 1k series, 10n cap north) in matching X-order.
PLACEMENT.update({
    "R28": (RC_X["HOOK"], 49.6, 90), "R27": (RC_X["HOOK"] + 1.50, 50.6, 90),
    "C25": (RC_X["HOOK"] - 0.42, 47.0, 180),
    "R30": (RC_X["NSI"], 49.6, 90), "R29": (RC_X["NSI"] - 1.50, 50.6, 90),
    "C26": (RC_X["NSI"] + 0.42, 47.0, 0),
    "R32": (RC_X["NSA"], 49.6, 90), "R31": (RC_X["NSA"] + 1.50, 50.6, 90),
    "C27": (RC_X["NSA"] - 0.42, 47.0, 180),
    "R34": (RC_X["AUX"], 49.6, 90), "R33": (RC_X["AUX"] - 1.50, 50.6, 90),
    "C28": (RC_X["AUX"] + 0.42, 47.0, 0),
})


TRIAL_PLACEMENT = fit.placement(PLACEMENT)
PLACEMENT = {r: pos for r, pos in TRIAL_PLACEMENT.items() if r not in {"R1", "R2"}}
for ref in ("U1", "C36"):
    x, y, angle = TRIAL_PLACEMENT[ref]
    PLACEMENT[ref] = x, y + 7, angle
for ref in ("F1", "D14", "U2", "C2", "C3", "C4", "C6", "TP1", "TP2", "TP9"):
    x, y, angle = TRIAL_PLACEMENT[ref]
    PLACEMENT[ref] = x + 20, y - 2, angle
PLACEMENT.update({
    "U3": (16.39, 23, 90), "C9": (9.0, 34.0, 180), "C10": (9.3, 35.85, 180),
    "R35": (22.60, 34.8, 90), "R36": (24.15, 34.8, 90),
    "R37": (13.4, 34.6, 90), "C11": (16.6, 34.6, 270), "TP6": (20.1, 34.6, 0),
    "J1": (14, 45, 180), "TP5": (7, 37, 0), "TP2": (49, 20.5, 0), "R4": (15.0, 34.6, 90), "R55": (18.2, 34.6, 270),
    "SW1": (35, 28, 180), "SW2": (53, 17, 0), "TP4": (30, 30, 0),
    "R5": (53, 13, 0), "TP7": (58, 15.15, 0), "R6": (48, 9, 0), "D1": (48, 11, 0),
    "R54": (28, 15, 270), "J2": (5, 78, 0),
    "TP11": (28, 32, 0), "TP12": (30, 32, 0), "TP13": (28, 28, 0),
    "TP14": (28, 26, 0), "TP15": (28, 24, 0),
})


def parts():
    """Yield (ref, symbol key, value, footprint name, {pin: net}) in schematic order."""
    for _, _, _, ref, skey, value, fp, _, conns in gs.iter_parts():
        yield ref, skey, value, gs.jlc(skey, value, fp)[1], conns


def trial_parts():
    """Reproduce the accepted fit coupon with its original USB parts."""
    yield "J1", "USBC", "USB-C", "USB-C_SMD-TYPE-C-31-M-12_1", {
        "A4B9": "VBUS", "B4A9": "VBUS", "A5": "CC1", "B5": "CC2",
        "A6": "USB_DP_EXT", "B6": "USB_DP_EXT", "A7": "USB_DN_EXT", "B7": "USB_DN_EXT",
        "A1B12": "GND", "B1A12": "GND", "S1": "GND",
    }
    for i in (1, 2):
        yield f"R{i}", "R", "5.1k", "R0402", {"1": f"CC{i}", "2": "GND"}
    yield from (part for part in parts() if part[0] != "J1")


def load(name):
    """Return the footprint body (pads and graphics) in KiCad 6+ pad syntax."""
    with open(os.path.join(LIB, name + ".kicad_mod")) as source:
        text = source.read()
    body = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("(pad "):
            # Collect a multi-line pad (custom pads carry primitives).
            depth = line.count("(") - line.count(")")
            block = [line]
            while depth > 0:
                i += 1
                block.append(lines[i].strip())
                depth += lines[i].count("(") - lines[i].count(")")
            body.append(fix_pad(" ".join(block), name))
        elif line.startswith(("(fp_line", "(fp_circle", "(fp_arc", "(fp_poly", "(fp_rect")):
            depth = line.count("(") - line.count(")")
            block = [line]
            while depth > 0:
                i += 1
                block.append(lines[i].strip())
                depth += lines[i].count("(") - lines[i].count(")")
            body.append(" ".join(block))
        i += 1
    return body


def fix_pad(pad, fpname):
    m = re.match(r'\(pad ("[^"]*"|\S+) (\S+) (\S+) (.*)\)$', pad)
    if not m:
        raise ValueError(f"Malformed pad in {fpname}: {pad}")
    number, kind, shape, rest = m.groups()
    number = number.strip('"')
    if shape == "custom":
        # EasyEDA exports plain rectangles as custom polygons; turn them back into rect pads.
        xs = [float(x) for x in re.findall(r"\(xy (\S+) \S+\)", rest)]
        ys = [float(y) for y in re.findall(r"\(xy \S+ (\S+)\)", rest)]
        at_match = re.search(r"\(at [^)]*\)", rest)
        layer_match = re.search(r"\(layers [^)]*\)", rest)
        if not at_match or not layer_match:
            raise ValueError(f"Malformed custom pad in {fpname}: {pad}")
        at, layers = at_match.group(), layer_match.group()
        rest = f"{at} (size {max(xs) - min(xs):.3f} {max(ys) - min(ys):.3f}) {layers}"
        shape = "rect"
    if kind == "thru_hole" and number == "":
        # Locating pegs: drill equals pad size, so they are unplated holes.
        kind = "np_thru_hole"
        rest = re.sub(r"\(layers [^)]*\)", "(layers *.Cu *.Mask)", rest)
    number = PAD_RENAME.get(fpname, {}).get(number, number)
    return f'(pad "{number}" {kind} {shape} {rest})'


# Coordinates in footprint millimetres. D1's cathode is pad 2.
PIN_ONE_DOTS = {
    "USBLC6": (-1.75, 1.15), "AP2112K": (-1.75, 1.30),
    "WROOM": (-8.75, -9.89), "SW": (-3.00, -2.75),
    "NMOS": (1.00, 1.85), "BAV99": (1.00, 1.85),
    "TPS2553": (1.35, 1.75), "TPS61170": (-1.03, -1.35),
    "DRV8871": (-2.70, 3.00),
}
CATHODE_BARS = {
    "D1": ((-1.95, -0.40), (-1.95, 0.40)),
    "D2": ((-2.73, -0.40), (-2.73, 0.40)),
    "D3": ((-2.06, -0.90), (-1.34, -0.90)),
    "D4": ((-2.56, 1.40), (-1.84, 1.40)),
    "D14": ((-2.50, -0.40), (-2.50, 0.40)),
}
FAB_OUTLINE_KINDS = {"R", "C", "F", "L", "FB", "TVS_BI", "TP"}


def production_footprint(ref, kind, body):
    """Keep vendor outlines on fabrication and print clear assembly marks."""
    move_outline = kind in FAB_OUTLINE_KINDS or kind in PIN_ONE_DOTS or ref in CATHODE_BARS
    footprint = []
    for line in body:
        origin_dot = line.startswith("(fp_circle ") and "(width 0.06)" in line
        if line.startswith("(fp_") and (move_outline or origin_dot):
            line = line.replace("F.SilkS", "F.Fab")
        footprint.append(line)
    if kind in PIN_ONE_DOTS:
        x, y = PIN_ONE_DOTS[kind]
        footprint.append(f'(fp_circle (center {x:g} {y:g}) (end {x + 0.1:g} {y:g}) (layer F.SilkS) (width 0.2))')
    if ref in CATHODE_BARS:
        (x0, y0), (x1, y1) = CATHODE_BARS[ref]
        footprint.append(f'(fp_line (start {x0:g} {y0:g}) (end {x1:g} {y1:g}) (layer F.SilkS) (width 0.2))')
    if kind == "TP":
        footprint.append('(fp_circle (center 0 0) (end 0.86 0) (layer F.SilkS) (width 0.15))')
    return footprint


def rotate_pad(line, rot):
    """KiCad board files store pad angles including the footprint rotation."""
    if not rot:
        return line
    def turn(m):
        angle = float(m.group(3) or 0) + rot
        return f"(at {m.group(1)} {m.group(2)} {angle % 360:g})"
    return re.sub(r"\(at (\S+) (\S+?)(?: (\S+))?\)", turn, line, count=1)


REF_AT = {}


def _rot_pt(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def modern_arc(line):
    """KiCad 8+ uses three points instead of the legacy centre/start/sweep."""
    match = re.fullmatch(r"\(fp_arc \(start (\S+) (\S+)\) \(end (\S+) (\S+)\) \(angle (\S+)\) (.*)", line)
    if not match:
        raise ValueError(f"Unrecognized legacy footprint arc: {line}")
    cx, cy, x, y, sweep = map(float, match.groups()[:5])
    mx, my = _rot_pt(x - cx, y - cy, -sweep / 2)
    ex, ey = _rot_pt(x - cx, y - cy, -sweep)
    return (f"(fp_arc (start {x:g} {y:g}) (mid {cx + mx:.6f} {cy + my:.6f}) "
            f"(end {cx + ex:.6f} {cy + ey:.6f}) {match[6]}")


def _rect_overlap(a, b, margin=0.0):
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ox = min(ax1, bx1 + margin) - max(ax0, bx0 - margin)
    oy = min(ay1, by1 + margin) - max(ay0, by0 - margin)
    return max(0.0, ox) * max(0.0, oy)


def _place_references(items, width=BOARD_W, height=BOARD_H, obstacles=()):
    """Choose Reference silkscreen positions outside each part's pads and fp_line/courtyard bbox.

    items: list of (ref, cx, cy, rot, body_lines) where body_lines are footprint primitives.
    Returns dict ref -> (lx, ly, text_angle) in footprint-local coordinates.
    """
    pad_rects: list[tuple[float, float, float, float]] = list(obstacles)
    boxes = {}
    centers = {}
    for ref, cx, cy, r, body in items:
        centers[ref] = (cx, cy, r)
        pts = []
        for line in body:
            if line.startswith("(pad "):
                m = re.match(r'\(pad "[^"]*" \S+ \S+ \(at (\S+) (\S+)(?: (\S+))?\) \(size (\S+) (\S+)\)', line)
                if not m:
                    continue
                x, y, ang, w, h = float(m.group(1)), float(m.group(2)), float(m.group(3) or 0), float(m.group(4)), float(m.group(5))
                if abs(((ang + r) % 180) - 90) < 1:
                    w, h = h, w
                dx, dy = _rot_pt(x, y, r)
                px, py = cx + dx, cy + dy
                pad_rects.append((px - w / 2, py - h / 2, px + w / 2, py + h / 2))
                pts += [(dx - w / 2, dy - h / 2), (dx + w / 2, dy + h / 2)]
            elif line.startswith("(fp_circle "):
                mc = re.search(r"\(center (\S+) (\S+?)\)", line)
                me = re.search(r"\(end (\S+) (\S+?)\)", line)
                mw = re.search(r"\(width (\S+?)\)", line)
                if mc and me:
                    ccx, ccy = float(mc.group(1)), float(mc.group(2))
                    eex, eey = float(me.group(1)), float(me.group(2))
                    rc = math.hypot(eex - ccx, eey - ccy) + (float(mw.group(1)) / 2 if mw else 0.0)
                    pts += [_rot_pt(ccx + dx, ccy + dy, r) for dx in (-rc, rc) for dy in (-rc, rc)]
            elif line.startswith("(fp_"):
                mw = re.search(r"\(width (\S+?)\)", line)
                lw = float(mw.group(1)) / 2 if mw else 0.0
                for m in re.finditer(r"\((?:start|end|xy) (\S+) (\S+?)\)", line):
                    px0, py0 = float(m.group(1)), float(m.group(2))
                    for sx in (-lw, lw):
                        for sy in (-lw, lw):
                            pts.append(_rot_pt(px0 + sx, py0 + sy, r))
        boxes[ref] = (min(cx + x for x, _ in pts), min(cy + y for _, y in pts),
                      max(cx + x for x, _ in pts), max(cy + y for _, y in pts))

    all_boxes = list(boxes.values())
    placed = []
    out = {}
    # Place smaller parts first? Actually largest connectors/ICs stay anchored while small passives tuck around.
    order = sorted(centers, key=lambda ref: (boxes[ref][2] - boxes[ref][0]) * (boxes[ref][3] - boxes[ref][1]), reverse=True)
    for ref in order:
        cx, cy, r = centers[ref]
        if ref in REF_AT:
            out[ref] = REF_AT[ref]
            continue
        bx0, by0, bx1, by1 = boxes[ref]
        tw = max(1.6, len(ref) * 0.85 + 0.25)
        th = 1.15
        rx0, ry0, rx1, ry1 = bx0 - 6.0, by0 - 6.0, bx1 + 6.0, by1 + 6.0
        near_pads = [p for p in pad_rects if p[2] > rx0 and p[0] < rx1 and p[3] > ry0 and p[1] < ry1]
        near_boxes = [b for b in all_boxes if b[2] > rx0 and b[0] < rx1 and b[3] > ry0 and b[1] < ry1]
        near_placed = [p for p in placed if p[2] > rx0 and p[0] < rx1 and p[3] > ry0 and p[1] < ry1]
        cands = []
        for tang in (0, 90):
            w, h = (tw, th) if tang == 0 else (th, tw)
            for m in (0.30, 0.65, 1.10, 1.65, 2.30, 3.10, 4.00):
                for slide in (0.0, -0.8, 0.8, -1.6, 1.6, -2.6, 2.6):
                    mx, my = (bx0 + bx1) / 2, (by0 + by1) / 2
                    cands.append((mx + slide, by0 - m - h / 2, w, h, tang))
                    cands.append((mx + slide, by1 + m + h / 2, w, h, tang))
                    cands.append((bx0 - m - w / 2, my + slide, w, h, tang))
                    cands.append((bx1 + m + w / 2, my + slide, w, h, tang))
        best_score, best = None, (cx, cy - 2.0, tw, th, 0)
        for tx, ty, w, h, tang in cands:
            tbox = (tx - w / 2, ty - h / 2, tx + w / 2, ty + h / 2)
            score = 0.8 * math.hypot(tx - cx, ty - cy) + (0.25 if tang else 0.0)
            if best_score is not None and score >= best_score:
                continue
            if tbox[0] < 0.6 or tbox[1] < 0.6 or tbox[2] > width - 0.6 or tbox[3] > height - 0.6:
                score += 10000.0
            for pr in near_pads:
                ov = _rect_overlap(tbox, pr, margin=0.15)
                if ov > 0:
                    score += 2000.0 + ov * 500.0
            for ob in near_boxes:
                ov = _rect_overlap(tbox, ob, margin=0.18)
                if ov > 0:
                    score += 150.0 + ov * 40.0
            for pb in near_placed:
                ov = _rect_overlap(tbox, pb, margin=0.15)
                if ov > 0:
                    score += 400.0 + ov * 40.0
            if best_score is None or score < best_score:
                best_score = score
                best = (tx, ty, w, h, tang)
        tx, ty, w, h, tang = best
        placed.append((tx - w / 2, ty - h / 2, tx + w / 2, ty + h / 2))
        lx, ly = _rot_pt(tx - cx, ty - cy, -r)
        out[ref] = (lx, ly, tang)
    return out


# Inset the bevel by 0.3 mm normal to its edge. Both tools clip the
# planes at the internal Edge.Cuts slot and the unconnected GU lands.
POUR = [(7.3, 13.3), (45.3, 13.3), (45.3, 0.3), (114.7, 0.3),
        (114.7, 20.3), (132.2, 20.3), (132.2, 28.38), (101.7, 61.38),
        (101.7, 81.7), (0.3, 81.7), (0.3, 33.8), (7.3, 33.8)]


def build(include_routes=False, *, fetap=False):
    placement = TRIAL_PLACEMENT if fetap else PLACEMENT
    fiducials = fit.FIDUCIALS if fetap else FIDUCIALS
    antenna, outline = (fit.ANTENNA if fetap else ANTENNA_KEEPOUT), OUTLINE
    obstacles = fit.obstacles()
    extra = list(fit.mechanics(origin_x=0 if fetap else 89))
    name = gs.PROJECT
    if fetap:
        if include_routes:
            raise ValueError("The fit-only board must remain unrouted")
        name += "-fetap-fit"
    plist = list(trial_parts() if fetap else parts())
    nets = sorted({n for *_, conns in plist for n in conns.values() if n})
    code = {n: i for i, n in enumerate(nets, start=1)}
    # 4-layer JLCPCB JLC04161H-7628 1.6 mm stackup:
    # F.Cu (1 oz, Sig) / In1.Cu (0.5 oz, Solid GND) / In2.Cu (0.5 oz, Solid GND) / B.Cu (1 oz, Sig+GND)
    out = ['(kicad_pcb (version 20240108) (generator "gen_board")',
           '  (general (thickness 1.6))',
           ('  (layers (0 "F.Cu" signal) (1 "In1.Cu" power) (2 "In2.Cu" power) (31 "B.Cu" signal)'
           ' (34 "B.Paste" user) (35 "F.Paste" user)'
           ' (36 "B.SilkS" user) (37 "F.SilkS" user) (38 "B.Mask" user) (39 "F.Mask" user)'
           ' (44 "Edge.Cuts" user) (46 "B.CrtYd" user) (47 "F.CrtYd" user) (48 "B.Fab" user) (49 "F.Fab" user))'),
           '  (setup',
           '    (stackup',
           '      (layer "F.Cu" (type "copper") (thickness 0.035))',
           '      (layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "FR4") (epsilon_r 4.05))',
           '      (layer "In1.Cu" (type "copper") (thickness 0.0152))',
           '      (layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6))',
           '      (layer "In2.Cu" (type "copper") (thickness 0.0152))',
           '      (layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "FR4") (epsilon_r 4.05))',
           '      (layer "B.Cu" (type "copper") (thickness 0.035))',
           '    )',
           '  )',
           '  (net 0 "")']
    out += [f'  (net {c} {gs.q(n)})' for n, c in code.items()]
    w, h = map(max, zip(*outline))
    out.extend(extra)
    for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1]):
        out.append(f'  (gr_line (start {x0:g} {y0:g}) (end {x1:g} {y1:g}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts"))')

    part_bodies = [(ref, skey, value, fpname, conns, load(fpname)) for ref, skey, value, fpname, conns in plist]
    fid_pad = '(pad "" smd circle (at 0 0) (size 2 2) (layers "F.Cu" "F.Mask"))'
    ref_items = [(ref, *placement[ref], body) for ref, _, _, _, _, body in part_bodies]
    ref_items += [(f"FID{i}", fx, fy, 0, [fid_pad]) for i, (fx, fy) in enumerate(fiducials, start=1)]
    ref_obstacles = list(obstacles) if fetap else [*obstacles, BOARD_SILK_BOX]
    ref_pos = _place_references(ref_items, w, h, ref_obstacles)
    if not fetap:
        # Leave space for the codec clamp's pin-1 dot.
        ref_pos["D7"] = (0.31, 3.05, 0)
        silk_polys, silk_texts = board_silkscreen()
        for poly in silk_polys:
            pts_s = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in poly)
            out.append(
                f'  (gr_poly (pts {pts_s}) (stroke (width 0) (type solid)) (fill solid) (layer "F.SilkS"))'
            )
        for item in silk_texts:
            out.append(
                f'  (gr_text {gs.q(item["content"])} (at {item["x"]:.3f} {item["y"]:.3f} 0) (layer "F.SilkS")'
                f' (effects (font (size {item["height"]:g} {item["width"]:g}) (thickness {item["stroke"]:g}))'
                ' (justify left)))'
            )

    for ref, skey, value, fpname, conns, body in part_bodies:
        cx, cy, rot = placement[ref]
        rx, ry, rang = ref_pos[ref]
        pads = []
        if not fetap:
            body = production_footprint(ref, skey, body)
        for line in body:
            if line.startswith("(pad "):
                match = re.match(r'\(pad "([^"]*)"', line)
                if not match:
                    raise ValueError(f'Invalid pad for {ref}: {line}')
                number = match.group(1)
                net = conns.get(number)
                if net:
                    line = line[:-1] + f" (net {code[net]} {gs.q(net)}))"
                line = rotate_pad(line, rot)
            if not fetap and line.startswith("(fp_arc "):
                line = modern_arc(line)
            pads.append("    " + line)
        if ref == "U3":
            x0, y0, x1, y1 = antenna
            pads += [
                '    (zone (net 0) (layers "*.Cu") (name "ESP32-S3 antenna keepout")',
                ('      (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed)'
                ' (copperpour not_allowed) (footprints allowed))'),
                (f'      (polygon (pts (xy {x0:g} {y0:g}) (xy {x1:g} {y0:g})'
                f' (xy {x1:g} {y1:g}) (xy {x0:g} {y1:g}))))'),
            ]
        # Dense groups have no legible space for a second reference.
        fab_refs = {"R51", "TP4", "FB2", "R22", "R43", "R41", "R36", "TP12", "TP13", "TP14", "TP15"}
        ref_layer = "F.Fab" if not fetap and ref in fab_refs else "F.SilkS"
        out += [f'  (footprint {gs.q("jlc:" + fpname)} (layer "F.Cu")',
                f'    (uuid {gs.q(gs.uid("fp", ref))})',
                f'    (at {cx:.2f} {cy:.2f} {rot})',
                (f'    (property "Reference" {gs.q(ref)} (at {rx:.2f} {ry:.2f} {rang}) (layer "{ref_layer}")'
                ' (effects (font (size 1 1) (thickness 0.15))))'),
                f'    (property "Value" {gs.q(value)} (at 0 2 0) (layer "F.Fab"))',
                *pads, '  )']
    for i, (fx, fy) in enumerate(fiducials, start=1):
        rx, ry, rang = ref_pos[f"FID{i}"]
        out += ['  (footprint "jlc:Fiducial_1mm_Mask2mm" (layer "F.Cu") (attr smd board_only)',
                f'    (uuid {gs.q(gs.uid("fid", i))}) (at {fx:.2f} {fy:.2f})',
                (f'    (property "Reference" "FID{i}" (at {rx:.2f} {ry:.2f} {rang}) (layer "F.SilkS")'
                ' (effects (font (size 1 1) (thickness 0.15))))'),
                '    (pad "" smd circle (at 0 0) (size 1 1) (layers "F.Cu" "F.Mask") (solder_mask_margin 0.5))',
                '  )']
    if include_routes:
        import json
        routes_path = os.path.join(HERE, "routes.json")
        with open(routes_path) as stream:
            routes = json.load(stream)
        for t in routes["tracks"]:
            nc = code[t["net"]]
            pts = t["points"]
            for (ax, ay), (bx, by) in pairwise(pts):
                out.append(f'  (segment (start {ax:.4f} {ay:.4f}) (end {bx:.4f} {by:.4f})'
                           f' (width {t["width"]:.4f}) (layer {gs.q(t["layer"])}) (net {nc}))')
        for v in routes["vias"]:
            vx, vy = v["at"]
            nc = code[v["net"]]
            out.append(f'  (via (at {vx:.4f} {vy:.4f}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net {nc}))')
        poly = POUR
        pts_s = " ".join(f"(xy {x:.3f} {y:.3f})" for x, y in poly)
        gnd_c = code["GND"]
        for lyr in ("In1.Cu", "In2.Cu", "B.Cu"):
            out += [f'  (zone (net {gnd_c}) (net_name "GND") (layer "{lyr}")',
                    '    (connect_pads (clearance 0.3))',
                    '    (min_thickness 0.20)',
                    '    (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4) (island_removal_mode 0))',
                    f'    (polygon (pts {pts_s}))',
                    '  )']
    out.append(")")
    path = os.path.join(gs.OUT, f"{name}.kicad_pcb")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path, len(plist)


if __name__ == "__main__":
    import sys
    path, n = build(include_routes="--with-routes" in sys.argv, fetap="--fetap-fit" in sys.argv)
    print(f"{n} footprints -> {path}")
