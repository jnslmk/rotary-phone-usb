#!/usr/bin/env python3
"""Write kicad-src/rotary-phone.kicad_pcb: every part with its JLC footprint and pad nets.

PCBcraft reads the footprints from this board when importing the schematic
(`pcbcraft-cli import-kicad --board`). Parts are only laid out in a grid here;
real placement happens in PCBcraft.
"""
import os
import re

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


def parts():
    """Yield (ref, symbol key, value, footprint name, {pin: net}) in schematic order."""
    counters = {}
    for _, _, sheet_parts in gs.SHEETS:
        for skey, value, fp, _, conns in sheet_parts:
            prefix = gs.SYMBOLS[skey]["ref"]
            counters[prefix] = counters.get(prefix, 0) + 1
            yield f"{prefix}{counters[prefix]}", skey, value, gs.jlc(skey, value, fp)[1], conns


def load(name):
    """Return the footprint body (pads and graphics) in KiCad 6+ pad syntax."""
    text = open(os.path.join(LIB, name + ".kicad_mod")).read()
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
    number, kind, shape, rest = m.groups()
    number = number.strip('"')
    if shape == "custom":
        # EasyEDA exports plain rectangles as custom polygons; turn them back into rect pads.
        xs = [float(x) for x in re.findall(r"\(xy (\S+) \S+\)", rest)]
        ys = [float(y) for y in re.findall(r"\(xy \S+ (\S+)\)", rest)]
        at = re.search(r"\(at [^)]*\)", rest).group(0)
        layers = re.search(r"\(layers [^)]*\)", rest).group(0)
        rest = f"{at} (size {max(xs) - min(xs):.3f} {max(ys) - min(ys):.3f}) {layers}"
        shape = "rect"
    if kind == "thru_hole" and number == "":
        # Locating pegs: drill equals pad size, so they are unplated holes.
        kind = "np_thru_hole"
        rest = re.sub(r"\(layers [^)]*\)", "(layers *.Cu *.Mask)", rest)
    number = PAD_RENAME.get(fpname, {}).get(number, number)
    return f'(pad "{number}" {kind} {shape} {rest})'


def build():
    plist = list(parts())
    nets = sorted({n for *_, conns in plist for n in conns.values() if n})
    code = {n: i for i, n in enumerate(nets, start=1)}
    out = ['(kicad_pcb (version 20240108) (generator "gen_board")',
           '  (general (thickness 1.6))',
           '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (34 "B.Paste" user) (35 "F.Paste" user)'
           ' (36 "B.SilkS" user) (37 "F.SilkS" user) (38 "B.Mask" user) (39 "F.Mask" user)'
           ' (44 "Edge.Cuts" user) (46 "B.CrtYd" user) (47 "F.CrtYd" user) (48 "B.Fab" user) (49 "F.Fab" user))',
           '  (net 0 "")']
    out += [f'  (net {c} {gs.q(n)})' for n, c in code.items()]
    x, y, row = 10.0, 10.0, 0.0
    for ref, skey, value, fpname, conns in plist:
        body = load(fpname)
        size = 30.0 if skey == "WROOM" else 14.0 if skey in ("G6K2", "USBC", "CONN10", "CONN5") else 7.0
        if x + size > 200:
            x, y, row = 10.0, y + row, 0.0
        cx, cy = x + size / 2, y + size / 2
        x += size
        row = max(row, size)
        pads = []
        for line in body:
            if line.startswith("(pad "):
                number = re.match(r'\(pad "([^"]*)"', line).group(1)
                net = conns.get(number)
                if net:
                    line = line[:-1] + f" (net {code[net]} {gs.q(net)}))"
            pads.append("    " + line)
        out += [f'  (footprint {gs.q("jlc:" + fpname)} (layer "F.Cu")',
                f'    (uuid {gs.q(gs.uid("fp", ref))})',
                f'    (at {cx:.2f} {cy:.2f})',
                f'    (property "Reference" {gs.q(ref)} (at 0 -2 0) (layer "F.SilkS"))',
                f'    (property "Value" {gs.q(value)} (at 0 2 0) (layer "F.Fab"))',
                *pads, '  )']
    out.append(")")
    path = os.path.join(gs.OUT, f"{gs.PROJECT}.kicad_pcb")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path, len(plist)


if __name__ == "__main__":
    path, n = build()
    print(f"{n} footprints -> {path}")
