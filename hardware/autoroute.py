#!/usr/bin/env python3
"""Route the board with Freerouting and write the result as tracks for PCBcraft.

    python autoroute.py check      # placement and keepout check
    python autoroute.py dsn        # write kicad-src/rotary-phone.dsn
    python autoroute.py route      # write DSN, run Freerouting, write routes.json
    python autoroute.py routes     # rewrite routes.json from the existing session (stitching changes only)
    python autoroute.py audit      # print quantitative routing/DFM audit metrics

Freerouting (https://github.com/freerouting/freerouting) reads a Specctra DSN file
and writes a session (.ses). The board geometry comes from gen_board.py.
"""
import json
import math
import os
import re
import subprocess
import sys

import gen_board as gb
import gen_schematic as gs

HERE = os.path.dirname(os.path.abspath(__file__))
DSN = os.path.join(gs.OUT, "rotary-phone.dsn")
SES = os.path.join(gs.OUT, "rotary-phone.ses")
ROUTES = os.path.join(HERE, "routes.json")
FREEROUTING = os.environ.get(
    "FREEROUTING", os.path.expanduser("~/.local/share/freerouting/linux/freerouting-2.6.0-linux-x64/bin/freerouting"))

# VBUS and +5V carry the full load; +3V3 uses explicit 0.65 mm / 0.35 mm FIXED_WIRES trunks.
USB_LAYER = "F.Cu"  # USB_DP/DN/DP_ESP/DN_ESP stay on F.Cu over continuous B.Cu GND return
# The bell boost input and switch node get 0.4 mm: wide enough for the ~1 A inductor peaks, narrow enough
# for the 0.65 mm-pitch TPS61170 pins. The 28 V rail and the bell coil lines carry under 20 mA.
CLASSES = {"power": {"VBUS", "+5V"}, "power3v3": {"+3V3"},
           "supply": {"GND", "+3V3A", "RELAY_COIL_N", "VBELL", "BELL_A", "BELL_B"},
           "boost": {"VBST_IN", "BST_SW"},
           "usb": {"USB_DN", "USB_DP", "USB_DN_ESP", "USB_DP_ESP"},
           "usb_ext": {"USB_DN_EXT", "USB_DP_EXT"}}
WIDTH_UM = {"power": 500, "power3v3": 350, "supply": 300, "boost": 400, "usb": 250, "usb_ext": 250, "signal": 250}
CLEARANCE_UM = 200
HOLE_KEEPOUT_R = 3.5
VIA = (600, 300)  # diameter, drill in um
# B.Cu is kept as a near-solid ground plane (Espressif 2-layer guidance): Freerouting gets a high per-layer
# trace cost on B.Cu (autoroute_settings in the DSN structure) so it routes on F.Cu and uses B.Cu only for
# short jumpers. Cost per mm relative to F.Cu = 1.0; via cost in the same units.
BCU_COST = 20.0
LAYER_COSTS = {"F.Cu": ("horizontal", 1.0, 1.0), "B.Cu": ("vertical", BCU_COST, BCU_COST)}
VIA_COST = 100
# No bottom-layer routing under these regions, so the ground plane there stays unbroken:
# (name, x0, y0, x1, y1) in mm. The codec analog side, the supply filter, the LDO and the module body.
BCU_KEEPOUTS = [
    ("analog_filter", 33.5, 16.2, 45.5, 18.2),
    ("codec_analog", 38.0, 18.0, 49.0, 27.0),
    ("ldo", 16.5, 4.0, 27.0, 15.0),
    ("module", 64.3, 0.0, 83.7, 27.4),
    ("bell_boost", 71.5, 37.3, 83.7, 45.3),  # boost switching loop: keep the plane under it whole
]
# Ground stitching after routing: greedy spots on a 1 mm grid. Spacing is dense (5 mm) near the module,
# the USB path and the codec, sparse (9 mm) elsewhere, plus a row along the board edges.
# The clearance is well above the 0.3 mm pour clearance so the via sits in open pour, not in a sliver.
STITCH_STEP, STITCH_CLEARANCE = 1.0, 0.8
STITCH_DENSE, STITCH_SPARSE = 5.0, 9.0
EDGE_PITCH, EDGE_INSETS = 5.0, (1.25, 1.0, 1.5)
FIDUCIAL_CLEARANCE = 2.0
MODULE_MARGIN, CODEC_MARGIN, USB_MARGIN = 3.0, 6.0, 3.0
# Bell driver: fixed ground vias beside U5 bulk cap C37, boost input cap C30, clamp D4, and VM caps C34/C35
# (U6.7 and U7.9 EPs get dedicated stitched vias in stitch_vias()); the block also gets the dense stitching grid.
BELL_GND_VIAS = [(63.8, 40.1), (75.0, 36.75), (86.0, 45.2), (77.0, 51.0), (75.6, 57.0)]
BELL_MARGIN = 2.0
# Fixed vias (net, x, y) for local GND returns, LDO thermals, and fixed trunk/USB transitions.
FIXED_VIAS = [
    *[("GND", x, y) for x, y in BELL_GND_VIAS],
    # Local GND vias at U1.2 (center under SOT-23-6, >=0.31 mm from pads) & C36.2
    ("GND", 13.80, 20.00),
    ("GND", 19.05, 20.00),
    # U2 thermal GND cluster & decoupling GND vias
    ("GND", 21.00, 10.50),
    ("GND", 23.60, 10.50),
    ("GND", 23.60, 11.60),
    ("GND", 16.40, 5.05),
    ("GND", 17.60, 14.00),
    ("GND", 24.20, 6.80),
    ("GND", 26.00, 5.15),
    # U3 decoupling & reset GND vias
    ("GND", 62.50, 4.90),
    ("GND", 61.10, 7.50),
    ("GND", 60.50, 12.60),
    # USB_DP_EXT pin-swap bridge & VBUS / power trunk layer transitions
    ("USB_DP_EXT", 10.25, 19.35),
    ("USB_DP_EXT", 11.50, 20.75),
    ("VBUS", 8.50, 17.60),
    ("VBUS", 8.50, 22.40),
    ("VBUS", 9.20, 10.85),
    ("VBUS", 16.15, 20.00),
    ("+3V3", 48.50, 13.60),
    ("+3V3", 50.60, 21.60),
    ("+3V3", 33.00, 13.60),
    ("+3V3", 33.00, 16.60),
    ("+5V", 27.50, 13.60),
    ("+5V", 27.50, 16.80),
    # U3 right-edge B.Cu escape vias (outside module BCU keepout x1=83.70)
    ("JACK_DET", 84.35, 8.77),
    ("RELAY_EN", 84.35, 10.04),
    ("EXP_IO42", 84.35, 13.85),
    ("BELL_FAULT", 84.35, 15.12),
    ("BELL_IN2", 84.35, 16.39),
    ("BELL_IN1", 84.35, 17.66),
    # Bell H-bridge escape & output bridge vias
    ("BELL_IN2", 71.87, 56.24),
    ("BELL_IN1", 73.14, 56.24),
    ("BELL_A", 73.14, 46.70),
    ("BELL_A", 77.45, 52.80),
    ("BELL_B", 69.10, 48.80),
    ("BELL_B", 77.45, 56.80),
]
# Fixed wires before routing: bell boost loop, USB_EXT/USB flow-through pair, +3V3 main + codec star
# trunks, +5V trunk, F.Cu EN reset chain, and local GND/VBUS connections to fixed vias.
FIXED_WIRES = [
    # Bell boost switching loop, U5 input bulk decoupling, feedback/compensation, and direct F.Cu VBELL path
    ("BST_SW", "F.Cu", 0.4, [(75.60, 41.35), (77.30, 41.35), (77.47, 41.35)]),
    ("BST_SW", "F.Cu", 0.4, [(77.30, 41.35), (77.30, 38.50)]),              # L1.2/U6.4 SW -> D3 anode
    ("GND", "F.Cu", 0.35, [(78.50, 42.00), (78.50, 41.35), (79.53, 41.35), (79.59, 41.29), (82.50, 41.29)]),  # U6.7 EP -> U6.3 -> C33 return
    ("GND", "F.Cu", 0.30, [(77.72, 44.80), (78.50, 44.02), (78.50, 42.45)]),  # C31.2 -> U6.7 EP
    ("GND", "F.Cu", 0.30, [(77.72, 44.80), (79.37, 44.80)]),                  # C31.2 -> R43.2 GND
    ("GND", "F.Cu", 0.30, [(84.12, 43.20), (84.12, 41.29), (82.50, 41.29)]),  # C32.2 -> C33.2 GND
    ("VBST_IN", "F.Cu", 0.4, [(69.85, 37.25), (72.05, 37.25), (73.00, 38.20), (73.00, 38.50),
                              (73.00, 41.00), (72.40, 41.60), (72.40, 42.00)]),  # U5.6 -> C30.1 -> L1.1
    ("VBST_IN", "F.Cu", 0.4, [(72.40, 42.00), (72.40, 44.25), (76.88, 44.25), (76.88, 44.80)]),  # L1.1 -> C31.1
    ("VBST_IN", "F.Cu", 0.4, [(77.47, 42.00), (77.47, 43.40), (76.88, 43.99), (76.88, 44.80)]),  # U6.5/6 -> C31.1
    ("BST_FB", "F.Cu", 0.25, [(79.53, 42.65), (79.53, 43.00), (80.23, 43.70), (80.23, 44.80), (81.77, 44.80)]),  # U6.1 -> R43.1 -> R42.2
    ("BST_COMP", "F.Cu", 0.25, [(79.53, 42.00), (80.50, 42.00), (81.37, 42.87), (81.37, 43.20)]),  # U6.2 -> R41.1
    ("BST_CC", "F.Cu", 0.25, [(82.23, 43.20), (83.28, 43.20)]),              # R41.2 -> C32.1
    ("VBELL", "F.Cu", 0.4, [(80.70, 38.50), (81.09, 38.11), (82.50, 38.11), (85.50, 38.11),
                            (85.50, 40.00), (85.50, 44.30), (85.00, 44.80), (82.63, 44.80),
                            (81.60, 47.00), (79.00, 47.21), (76.40, 48.10), (74.41, 48.80)]),  # D3 -> C33 -> TP8 -> R42 -> D4 -> C35 -> C34 -> U7.5
    ("BELL_A", "F.Cu", 0.30, [(73.14, 48.80), (73.14, 46.70)]),              # U7.6 -> via
    ("BELL_A", "B.Cu", 0.30, [(73.14, 46.70), (74.80, 48.36), (74.80, 50.15), (77.45, 52.80)]),  # U7.6 bridge -> D5.1 side
    ("BELL_A", "F.Cu", 0.30, [(77.45, 52.80), (79.50, 52.80), (85.45, 52.80), (86.50, 51.75)]),  # D5.1 -> J8.1
    ("BELL_B", "F.Cu", 0.30, [(70.60, 48.80), (69.10, 48.80)]),              # U7.8 -> via
    ("BELL_B", "B.Cu", 0.30, [(69.10, 48.80), (69.10, 58.50), (76.00, 58.50), (77.45, 57.05), (77.45, 56.80)]),  # U7.8 bridge -> D5.2 side
    ("BELL_B", "F.Cu", 0.30, [(77.45, 56.80), (79.50, 56.80), (83.95, 56.80), (86.50, 54.25)]),  # D5.2 -> J8.2
    ("BELL_RILIM", "F.Cu", 0.25, [(74.41, 54.80), (74.41, 57.17)]),          # U7.4 -> R44.1
    ("BELL_IN1", "F.Cu", 0.25, [(73.14, 54.80), (73.14, 57.17)]),            # U7.3 -> R45.1
    ("BELL_IN2", "F.Cu", 0.25, [(71.87, 54.80), (71.87, 57.17)]),            # U7.2 -> R46.1
    ("BELL_ILIM", "F.Cu", 0.25, [(69.85, 38.20), (71.47, 38.20), (71.50, 38.17)]),  # U5.5 -> R38.1
    ("BELL_EN", "F.Cu", 0.25, [(67.15, 39.15), (67.15, 40.22), (66.50, 40.87)]),    # U5.3 -> R39.1
    ("BELL_FAULT", "F.Cu", 0.25, [(69.85, 39.15), (69.85, 40.52), (69.50, 40.87)]), # U5.4 -> R40.2
    ("BOOT", "F.Cu", 0.25, [(81.00, 31.15), (83.00, 31.15)]),                       # SW2.1 -> TP7
    ("+5V", "F.Cu", 0.50, [(63.80, 36.40), (65.12, 36.40), (65.70, 36.98), (66.88, 36.98), (67.15, 37.25)]),  # C37.1 -> C29.1 -> U5.1
    ("GND", "F.Cu", 0.30, [(63.80, 38.40), (63.80, 40.10)]),                        # C37.2 -> local GND via
    ("GND", "F.Cu", 0.30, [(65.70, 37.82), (66.08, 38.20), (67.15, 38.20)]),        # C29.2 -> U5.2 GND
    ("GND", "F.Cu", 0.30, [(75.00, 38.50), (75.00, 36.75)]),                  # C30.2 -> local GND via
    ("GND", "F.Cu", 0.30, [(86.00, 47.00), (86.00, 45.20)]),                  # D4.2 -> local GND via
    ("GND", "F.Cu", 0.30, [(76.40, 49.50), (77.00, 51.00), (79.00, 50.39)]),  # C34.2/C35.2 -> local GND via
    ("GND", "F.Cu", 0.30, [(71.87, 48.80), (71.87, 51.80)]),                  # U7.7 -> U7.9 EP
    ("GND", "F.Cu", 0.30, [(70.60, 54.80), (70.60, 53.05), (71.60, 52.05)]),  # U7.1 -> U7.9 EP
    ("GND", "F.Cu", 0.30, [(71.87, 58.03), (75.60, 58.03), (75.60, 57.00)]),  # R46/R45/R44.2 -> local GND via
    # USB-C -> U1 (USBLC6) flow-through at 0.25 mm (leaves CC1 & CC2 clear on F.Cu)
    ("USB_DN_EXT", "F.Cu", 0.25, [(7.07, 19.25), (9.00, 19.25), (9.65, 18.60), (12.20, 18.60), (12.65, 19.05)]),
    ("USB_DN_EXT", "F.Cu", 0.25, [(7.07, 20.25), (10.75, 20.25), (11.95, 19.05), (12.65, 19.05)]),
    ("USB_DP_EXT", "F.Cu", 0.25, [(7.07, 20.75), (12.45, 20.75), (12.65, 20.95)]),
    ("USB_DP_EXT", "F.Cu", 0.25, [(7.07, 19.75), (9.85, 19.75), (10.25, 19.35)]),
    ("USB_DP_EXT", "B.Cu", 0.25, [(10.25, 19.35), (11.50, 20.75)]),
    ("CC1", "F.Cu", 0.25, [(7.07, 18.75), (8.75, 18.75), (9.85, 17.65), (10.57, 16.93), (10.57, 15.00)]),
    ("CC2", "F.Cu", 0.25, [(7.07, 21.75), (8.20, 21.75), (8.55, 21.40), (9.85, 21.40), (10.57, 22.12), (10.57, 25.00)]),
    # U1 -> R35/R36 -> U3.13/14 (0.25 mm F.Cu, length-matched ~55.9 mm, outside H4 & antenna keepout)
    ("USB_DN", "F.Cu", 0.25, [(14.95, 19.05), (16.85, 17.15), (21.05, 17.15), (23.40, 14.80), (56.50, 14.80), (60.00, 18.30), (60.00, 22.74), (61.97, 22.74)]),
    ("USB_DP", "F.Cu", 0.25, [(14.95, 20.95), (15.30, 21.30), (19.90, 21.30), (25.90, 15.30), (56.00, 15.30), (59.50, 18.80), (59.50, 23.30), (60.21, 24.01), (61.97, 24.01)]),
    ("USB_DN_ESP", "F.Cu", 0.25, [(62.83, 22.74), (65.25, 22.74)]),
    ("USB_DP_ESP", "F.Cu", 0.25, [(62.83, 24.01), (65.25, 24.01)]),
    # VBUS -> U1.5 / C36.1 & F1.1
    ("VBUS", "F.Cu", 0.50, [(7.07, 17.60), (8.50, 17.60)]),
    ("VBUS", "F.Cu", 0.50, [(7.07, 22.40), (8.50, 22.40)]),
    ("VBUS", "B.Cu", 0.50, [(8.50, 22.40), (8.50, 17.60), (13.75, 17.60), (16.15, 20.00)]),
    ("VBUS", "B.Cu", 0.50, [(8.50, 17.60), (8.50, 11.55), (9.20, 10.85)]),
    ("VBUS", "F.Cu", 0.50, [(9.20, 10.85), (10.55, 9.50)]),
    ("VBUS", "F.Cu", 0.50, [(14.95, 20.00), (16.15, 20.00), (17.13, 20.00)]),
    # +5V trunk (0.50 mm): F1 -> C2 -> U2.1/U2.3 -> C3 -> relay K1 / D2 / R10 (clear of FID1)
    ("+5V", "F.Cu", 0.50, [(12.50, 4.00), (13.30, 4.00), (13.95, 4.65), (13.95, 9.00), (13.45, 9.50), (15.50, 9.50), (16.40, 8.60), (17.45, 9.55), (19.70, 9.55)]),
    ("+5V", "F.Cu", 0.50, [(18.20, 9.55), (18.20, 11.45), (19.70, 11.45)]),
    ("+5V", "F.Cu", 0.50, [(18.20, 11.45), (17.60, 12.18), (18.80, 12.18), (20.22, 13.60), (27.50, 13.60)]),
    ("+5V", "B.Cu", 0.50, [(27.50, 13.60), (27.50, 16.80)]),
    ("+5V", "F.Cu", 0.50, [(27.50, 16.80), (27.50, 34.08), (27.50, 42.21), (26.20, 43.51)]),
    ("+5V", "F.Cu", 0.50, [(26.20, 43.51), (24.42, 41.73), (23.00, 41.73)]),
    ("+5V", "F.Cu", 0.50, [(27.50, 34.08), (48.80, 34.08)]),
    # +3V3 main trunk (0.65 mm): U2.5 -> C6 -> C4 -> TP2 -> C9 -> C10 -> U3.2
    ("+3V3", "F.Cu", 0.65, [(22.30, 9.55), (23.05, 8.80), (26.00, 8.80), (29.00, 8.80), (62.30, 8.80), (62.50, 8.60), (62.67, 8.77), (63.90, 8.77), (65.25, 8.77)]),
    ("+3V3", "F.Cu", 0.35, [(62.07, 8.80), (62.07, 10.10)]),
    # +3V3 dedicated star branch (0.35 mm): C4 -> FB1 & codec U4 decoupling C12/C13/C14
    ("+3V3", "F.Cu", 0.35, [(26.00, 8.80), (27.70, 10.50), (48.50, 10.50), (48.50, 13.60)]),
    ("+3V3", "B.Cu", 0.35, [(48.50, 13.60), (50.60, 17.50), (50.60, 21.60)]),
    ("+3V3", "F.Cu", 0.35, [(47.50, 21.60), (49.10, 21.60), (50.60, 21.60), (50.60, 22.30), (51.40, 23.10), (52.80, 23.10)]),
    ("+3V3", "F.Cu", 0.35, [(33.00, 10.50), (33.00, 13.60)]),
    ("+3V3", "B.Cu", 0.35, [(33.00, 13.60), (33.00, 16.60)]),
    ("+3V3", "F.Cu", 0.35, [(33.00, 16.60), (33.60, 17.20), (34.80, 17.20)]),
    # EN reset chain purely on F.Cu
    ("EN", "F.Cu", 0.25, [(58.93, 10.20), (59.41, 10.68), (60.50, 10.68), (61.20, 10.68), (61.35, 10.83), (62.93, 10.83), (62.93, 10.10)]),
    ("EN", "F.Cu", 0.25, [(62.93, 10.10), (65.00, 10.10), (65.25, 10.04)]),
    ("EN", "F.Cu", 0.25, [(58.93, 10.20), (58.93, 12.60)]),
    ("RESET_SW", "F.Cu", 0.25, [(56.50, 9.75), (57.62, 9.75), (58.07, 10.20)]),
    # Local GND ties to thermal/decoupling vias
    ("GND", "F.Cu", 0.30, [(12.65, 20.00), (13.80, 20.00)]),
    ("GND", "F.Cu", 0.30, [(17.97, 20.00), (19.05, 20.00)]),
    ("GND", "F.Cu", 0.50, [(19.70, 10.50), (21.00, 10.50), (23.60, 10.50), (23.60, 11.60)]),
    ("GND", "F.Cu", 0.30, [(16.40, 6.60), (16.40, 5.05)]),
    ("GND", "F.Cu", 0.30, [(17.60, 13.02), (17.60, 14.00)]),
    ("GND", "F.Cu", 0.30, [(24.20, 7.98), (24.20, 6.80), (26.00, 6.80), (26.00, 5.15)]),
    ("GND", "F.Cu", 0.30, [(61.10, 7.50), (62.50, 6.60), (62.50, 4.90)]),
    ("GND", "F.Cu", 0.30, [(62.50, 6.60), (63.83, 7.93), (64.82, 7.93), (65.25, 7.50)]),
    ("GND", "F.Cu", 0.30, [(60.50, 11.52), (60.50, 12.60)]),
    # U4 (0.40 mm pitch QFN) clean 0.18 mm pad escapes and EP GND ties
    ("GND", "F.Cu", 0.18, [(46.50, 21.20), (45.50, 21.20)]),
    ("GND", "F.Cu", 0.18, [(44.20, 20.50), (44.20, 21.40)]),
    ("GND", "F.Cu", 0.18, [(44.20, 20.50), (43.88, 20.18)]),
    ("GND", "F.Cu", 0.30, [(43.88, 20.18), (42.00, 20.18)]),
    ("GND", "F.Cu", 0.18, [(45.80, 23.50), (45.80, 22.60)]),
    ("GND", "F.Cu", 0.18, [(45.80, 23.50), (46.12, 23.82)]),
    ("+3V3", "F.Cu", 0.18, [(46.50, 21.60), (47.50, 21.60)]),
    ("+3V3", "F.Cu", 0.18, [(46.50, 22.00), (47.10, 22.00), (47.50, 21.60)]),
    ("I2S_MCLK", "F.Cu", 0.18, [(46.50, 22.40), (47.50, 22.40), (48.50, 23.40)]),
    ("I2C_SCL", "F.Cu", 0.18, [(46.50, 22.80), (47.10, 22.80), (48.10, 23.80)]),
    ("I2S_DOUT", "F.Cu", 0.18, [(44.60, 20.50), (44.60, 19.60), (44.30, 19.30)]),
    ("I2S_DOUT", "F.Cu", 0.25, [(44.30, 19.30), (44.30, 18.58), (45.43, 17.45), (52.00, 17.45)]),
    ("I2S_LRCK", "F.Cu", 0.18, [(45.00, 20.50), (45.00, 19.30)]),
    ("I2S_LRCK", "F.Cu", 0.25, [(45.00, 19.30), (45.00, 18.58), (45.48, 18.10), (52.00, 18.10)]),
    ("I2S_DIN", "F.Cu", 0.18, [(45.40, 20.50), (45.40, 19.60), (45.70, 19.30)]),
    ("I2S_DIN", "F.Cu", 0.25, [(45.70, 19.30), (45.70, 19.05), (46.15, 18.60), (52.00, 18.60)]),
    ("I2S_BCLK", "F.Cu", 0.18, [(45.80, 20.50), (45.80, 19.80), (46.30, 19.30)]),
    ("I2S_BCLK", "F.Cu", 0.25, [(46.30, 19.30), (52.00, 19.30)]),
    ("+3V3A", "F.Cu", 0.18, [(43.50, 21.20), (42.40, 21.20), (42.22, 21.02), (42.00, 21.02)]),
    ("CODEC_OUTP", "F.Cu", 0.18, [(43.50, 21.60), (41.20, 21.60), (40.65, 22.15), (37.75, 22.15), (36.60, 21.00)]),
    ("CODEC_OUTN", "F.Cu", 0.18, [(43.50, 22.00), (42.20, 22.00), (41.20, 23.00), (37.00, 23.00), (36.60, 23.40)]),
    ("OUTP_AC", "F.Cu", 0.25, [(34.60, 21.00), (32.15, 21.00)]),
    ("OUTN_AC", "F.Cu", 0.25, [(34.60, 23.40), (32.15, 23.40)]),
    ("DACVREF", "F.Cu", 0.18, [(43.50, 22.40), (42.65, 22.40), (41.80, 23.25), (41.80, 24.48)]),
    ("ADCVREF", "F.Cu", 0.18, [(43.50, 22.80), (43.10, 22.80), (42.80, 23.10), (42.80, 24.48)]),
    ("VMID", "F.Cu", 0.18, [(44.20, 23.50), (44.20, 24.18), (43.80, 24.58)]),
    ("CODEC_MICN", "F.Cu", 0.18, [(44.60, 23.50), (44.60, 24.85), (45.40, 25.65), (45.40, 26.98)]),
    ("CODEC_MICP", "F.Cu", 0.18, [(45.00, 23.50), (45.00, 24.45), (45.55, 25.00), (46.80, 26.25), (46.80, 26.98)]),
    ("I2C_SDA", "F.Cu", 0.18, [(45.40, 23.50), (45.40, 24.05), (46.20, 24.85), (47.55, 26.20)]),
    ("UART_TX_ESP", "F.Cu", 0.25, [(82.75, 11.31), (86.50, 11.31)]),
    ("UART_TX", "F.Cu", 0.25, [(86.50, 12.17), (87.65, 12.17), (87.65, 24.35), (86.50, 25.50)]),
    ("UART_RX", "F.Cu", 0.25, [(82.75, 12.58), (85.15, 12.58), (85.15, 21.61), (86.50, 22.96)]),
    ("JACK_DET", "F.Cu", 0.25, [(82.75, 8.77), (84.35, 8.77)]),
    ("RELAY_EN", "F.Cu", 0.25, [(82.75, 10.04), (84.35, 10.04)]),
    ("EXP_IO42", "F.Cu", 0.25, [(82.75, 13.85), (84.35, 13.85)]),
    ("BELL_FAULT", "F.Cu", 0.25, [(82.75, 15.12), (84.35, 15.12)]),
    ("BELL_IN2", "F.Cu", 0.25, [(82.75, 16.39), (84.35, 16.39)]),
    ("BELL_IN1", "F.Cu", 0.25, [(82.75, 17.66), (84.35, 17.66)]),
]


def rot(x, y, deg):
    """Rotate counterclockwise on screen (Y down), as KiCad and PCBcraft do."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def world_pads():
    """Every pad on the board: ref, number, net, centre, size along the board axes, shape, drill."""
    pads = []
    for ref, skey, value, fpname, conns in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        for line in gb.load(fpname):
            if not line.startswith("(pad "):
                continue
            m = re.match(r'\(pad "([^"]*)" (\S+) (\S+) \(at (\S+) (\S+)(?: (\S+))?\) \(size (\S+) (\S+)\)', line)
            number, kind, shape, x, y, a, w, h = m.groups()
            x, y, w, h = float(x), float(y), float(w), float(h)
            angle = (float(a or 0) + r) % 180
            if abs(angle - 90) < 1:
                w, h = h, w
            dx, dy = rot(x, y, r)
            drill = re.search(r"\(drill (oval )?([0-9.]+)", line)
            pads.append({
                "ref": ref, "pad": number, "net": conns.get(number), "x": cx + dx, "y": cy + dy, "w": w, "h": h,
                "shape": shape, "kind": kind,
                "drill": None if not drill else float(drill.group(2)),
            })
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        pads.append({"ref": f"H{i}", "pad": "", "net": None, "x": hx, "y": hy, "w": 3.2, "h": 3.2,
                     "shape": "circle", "kind": "np_thru_hole", "drill": 3.2})
    return pads


def body_boxes():
    """Rough keep-apart box per part: pads plus silkscreen/courtyard lines, in board coordinates."""
    boxes = {}
    for ref, skey, value, fpname, conns in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        pts = []
        for line in gb.load(fpname):
            for m in re.finditer(r"\((?:start|end|xy) (\S+) (\S+?)\)", line):
                if line.startswith("(fp_"):
                    pts.append(rot(float(m.group(1)), float(m.group(2)), r))
        for p in world_pads():
            if p["ref"] == ref:
                pts += [(p["x"] - cx - p["w"] / 2, p["y"] - cy - p["h"] / 2), (p["x"] - cx + p["w"] / 2, p["y"] - cy + p["h"] / 2)]
        xs = [cx + x for x, _ in pts]
        ys = [cy + y for _, y in pts]
        boxes[ref] = (min(xs), min(ys), max(xs), max(ys))
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        boxes[f"H{i}"] = (hx - 3, hy - 3, hx + 3, hy + 3)
    return boxes


def _all_fixed_vias():
    """Return [(net, x, y)] for all pre-routed fixed vias (exposed pads + FIXED_VIAS)."""
    return [("GND", x, y) for x, y in stitch_vias()] + list(FIXED_VIAS)


def _seg_box_dist(a, b, box):
    x0, y0, x1, y1 = box
    if max(a[0], b[0]) >= x0 and min(a[0], b[0]) <= x1 and max(a[1], b[1]) >= y0 and min(a[1], b[1]) <= y1:
        # Check exact intersection with box edges or endpoint containment
        if (x0 <= a[0] <= x1 and y0 <= a[1] <= y1) or (x0 <= b[0] <= x1 and y0 <= b[1] <= y1):
            return 0.0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(_seg_seg_dist(a, b, corners[i], corners[(i + 1) % 4]) for i in range(4))


def _pad_dist(px, py, pad):
    return math.hypot(max(abs(px - pad["x"]) - pad["w"] / 2, 0.0),
                      max(abs(py - pad["y"]) - pad["h"] / 2, 0.0))


def check():
    boxes = body_boxes()
    pads = world_pads()
    problems = 0
    refs = sorted(boxes)
    for i, a in enumerate(refs):
        ax0, ay0, ax1, ay1 = boxes[a]
        if ax0 < -0.5 or ay0 < -0.5 or ax1 > gb.BOARD_W + 0.5 or ay1 > gb.BOARD_H + 0.5:
            print(f"{a} leaves the board: {boxes[a]}")
            problems += 1
        for b in refs[i + 1:]:
            bx0, by0, bx1, by1 = boxes[b]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                print(f"overlap {a} {b}")
                problems += 1
    # Mounting hole r=3.5 mm keepouts vs parts, fiducials, fixed vias, fixed wires.
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        for ref, box in boxes.items():
            if ref.startswith("H"):
                continue
            if _box_dist(hx, hy, box) < HOLE_KEEPOUT_R - 1e-6:
                print(f"part {ref} inside H{i} r={HOLE_KEEPOUT_R} mm keepout")
                problems += 1
        for j, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
            if math.hypot(fx - hx, fy - hy) < HOLE_KEEPOUT_R + 1.0 - 1e-6:
                print(f"FID{j} inside H{i} r={HOLE_KEEPOUT_R} mm keepout")
                problems += 1
    # Antenna keepout vs parts (excluding U3 itself) and fiducials.
    ax0, ay0, ax1, ay1 = gb.ANTENNA_KEEPOUT
    for ref, box in boxes.items():
        if ref == "U3":
            continue
        bx0, by0, bx1, by1 = box
        if bx0 < ax1 and ax0 < bx1 and by0 < ay1 and ay0 < by1:
            print(f"part {ref} overlaps antenna keepout")
            problems += 1
    for j, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
        if _box_dist(fx, fy, gb.ANTENNA_KEEPOUT) < 1.0 + CLEARANCE_UM / 1000 - 1e-6:
            print(f"FID{j} violates antenna keepout")
            problems += 1
        for ref, box in boxes.items():
            if _box_dist(fx, fy, box) < 1.0 - 1e-6:
                print(f"FID{j} overlaps {ref}")
                problems += 1
    # FIXED_WIRES and FIXED_VIAS checks: keepouts, pad-to-via clearance, inter-net clearance.
    vr = VIA[0] / 2000
    clr = CLEARANCE_UM / 1000
    jx0, jy0, jx1, jy1 = gb.J1_SHELL_KEEPOUT
    j1_inner = (jx0, jy0 + 0.82, jx1, jy1 - 0.82)
    fixed_vias = _all_fixed_vias()
    expose = {(round(x, 3), round(y, 3)) for x, y in stitch_vias()}
    for net, vx, vy in fixed_vias:
        if _box_dist(vx, vy, gb.ANTENNA_KEEPOUT) < vr - 1e-6:
            print(f"fixed via ({net} {vx},{vy}) in antenna keepout")
            problems += 1
        for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
            if math.hypot(vx - hx, vy - hy) - vr < HOLE_KEEPOUT_R - 1e-6:
                print(f"fixed via ({net} {vx},{vy}) in H{i} r={HOLE_KEEPOUT_R} mm keepout")
                problems += 1
        if (round(vx, 3), round(vy, 3)) not in expose:
            for p in pads:
                if p["kind"] == "smd" and _pad_dist(vx, vy, p) - vr < 0.25 - 1e-6:
                    print(f"fixed via ({net} {vx},{vy}) too close to SMD pad {p['ref']}.{p['pad']}: {_pad_dist(vx, vy, p) - vr:.3f} mm")
                    problems += 1
        else:
            for p in pads:
                if p["kind"] == "smd" and p["net"] != "GND" and _pad_dist(vx, vy, p) - vr < 0.25 - 1e-6:
                    print(f"EP stitch via ({net} {vx},{vy}) too close to non-GND SMD pad {p['ref']}.{p['pad']}: {_pad_dist(vx, vy, p) - vr:.3f} mm")
                    problems += 1
    # Check R42/R43 <-> J8 clearance (>= 2.0 mm between bodies and pads).
    j8_box = boxes["J8"]
    j8_pads = [p for p in pads if p["ref"] == "J8"]
    for ref in ("R42", "R43"):
        rbox = boxes[ref]
        dx = max(j8_box[0] - rbox[2], rbox[0] - j8_box[2], 0.0)
        dy = max(j8_box[1] - rbox[3], rbox[1] - j8_box[3], 0.0)
        bdist = math.hypot(dx, dy)
        pdist = min(
            math.hypot(max(abs(rp["x"] - jp["x"]) - (rp["w"] + jp["w"]) / 2, 0.0),
                       max(abs(rp["y"] - jp["y"]) - (rp["h"] + jp["h"]) / 2, 0.0))
            for rp in pads if rp["ref"] == ref for jp in j8_pads
        )
        if min(bdist, pdist) < 2.0 - 1e-6:
            print(f"{ref} <-> J8 clearance {min(bdist, pdist):.3f} < 2.000 mm (body={bdist:.3f}, pad={pdist:.3f})")
            problems += 1
    fixed_tracks = [{"net": net, "layer": layer, "width": w, "points": pts} for net, layer, w, pts in FIXED_WIRES]
    fixed_via_dicts = [{"net": net, "at": (vx, vy)} for net, vx, vy in fixed_vias]
    for net, layer, w, pts in FIXED_WIRES:
        hw = w / 2
        for a, b in zip(pts, pts[1:]):
            if _seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - hw < -1e-6:
                print(f"fixed wire ({net}) enters antenna keepout: {a}->{b}")
                problems += 1
            for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
                if _seg_dist(hx, hy, *a, *b) - hw < HOLE_KEEPOUT_R - 1e-6:
                    print(f"fixed wire ({net}) enters H{i} keepout: {a}->{b}")
                    problems += 1
            if layer == "F.Cu" and _seg_box_dist(a, b, j1_inner) - hw < -1e-6:
                print(f"fixed wire ({net}) enters J1 shell keepout: {a}->{b}")
                problems += 1
            if layer == "F.Cu":
                fr = 1.0 + clr
                for j, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
                    if _seg_box_dist(a, b, (fx - fr, fy - fr, fx + fr, fy + fr)) - hw < clr - 1e-6:
                        print(f"fixed wire ({net}) enters FID{j} keepout: {a}->{b}")
                        problems += 1
            if layer == "B.Cu":
                for name, kx0, ky0, kx1, ky1 in BCU_KEEPOUTS:
                    if _seg_box_dist(a, b, (kx0, ky0, kx1, ky1)) - hw < -1e-6:
                        print(f"fixed B.Cu wire ({net}) enters BCU keepout {name}: {a}->{b}")
                        problems += 1
        gap = _min_gap({"net": net, "layer": layer, "width": w, "points": pts}, pts, fixed_tracks, fixed_via_dicts, pads)
        if gap < clr - 1e-6:
            print(f"fixed wire ({net} {layer}) clearance {gap:.3f} < {clr:.3f}: {pts}")
            problems += 1
    print(f"{problems} placement problems")
    return problems


def stitch_vias():
    """Ground vias inside the exposed pads of the ESP32 module, codec, boost, and H-bridge (fixed before routing).

    The module footprint already carries nine via pads in its pad 41; the codec pad (1.7 mm) gets four
    vias at its corners, 0.9 mm apart; TPS61170 EP (1.0 x 1.6 mm) gets two vias 0.9 mm apart vertically;
    DRV8871 EP (3.2 x 2.5 mm) gets a 3x2 grid of six thermal vias.
    """
    vias = [(p["x"], p["y"]) for p in world_pads() if (p["ref"], p["pad"]) == ("U3", "41")]
    for p in world_pads():
        if (p["ref"], p["pad"]) == ("U4", "21"):
            vias += [(p["x"] + dx, p["y"] + dy) for dx in (-0.45, 0.45) for dy in (-0.45, 0.45)]
        elif (p["ref"], p["pad"]) == ("U6", "7"):
            vias += [(p["x"], p["y"] + dy) for dy in (-0.45, 0.45)]
        elif (p["ref"], p["pad"]) == ("U7", "9"):
            xs, ys = ((-0.95, 0.0, 0.95), (-0.50, 0.50)) if p["w"] >= p["h"] else ((-0.50, 0.50), (-0.95, 0.0, 0.95))
            vias += [(p["x"] + dx, p["y"] + dy) for dx in xs for dy in ys]
    return vias


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _box_dist(x, y, box):
    x0, y0, x1, y1 = box
    return math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))


def ground_stitching(tracks, vias):
    """GND vias on free spots after routing, so both pours join wherever a track splits one of them.

    A spot is free when the via keeps STITCH_CLEARANCE from all other copper, stays off part bodies,
    the antenna area, the mounting holes, the fiducials and the board edge. Spots are taken greedily
    on a grid, STITCH_DENSE apart near the module (body + 3 mm), the USB path (J1, U1, R35/R36 and
    the USB_D tracks + 3 mm) and the codec (+- 6 mm), STITCH_SPARSE apart elsewhere, then a row along
    the board edges (EDGE_PITCH apart, 1-1.5 mm in from the edge).
    """
    r = VIA[0] / 2000 + STITCH_CLEARANCE
    pads = world_pads()
    bodies = body_boxes()
    boxes = list(bodies.values())
    ax0, ay0, ax1, ay1 = gb.ANTENNA_KEEPOUT
    dense = [(bodies["U3"], MODULE_MARGIN), (bodies["U4"], CODEC_MARGIN)]
    dense += [(bodies[ref], USB_MARGIN + 1) for ref in ("J1", "U1", "C36", "R35", "R36")]
    dense += [(bodies[ref], BELL_MARGIN) for ref in ("U5", "U6", "L1", "D3", "C33", "U7")]
    usb = [(a, b) for t in tracks if t["net"].startswith("USB_D") for a, b in zip(t["points"], t["points"][1:])]
    taken = [tuple(v["at"]) for v in vias if v["net"] == "GND"]
    others = [tuple(v["at"]) for v in vias]
    jx0, jy0, jx1, jy1 = gb.J1_SHELL_KEEPOUT
    found = []

    def free(x, y):
        if ax0 - 1 < x < ax1 + 1 and y < ay1 + 1:
            return False
        if any(math.hypot(x - hx, y - hy) < HOLE_KEEPOUT_R + VIA[0] / 2000 for hx, hy in gb.MOUNTING_HOLES):
            return False
        if jx0 - 0.3 <= x <= jx1 + 0.3 and jy0 - 0.3 <= y <= jy1 + 0.3:
            return False
        if any(math.hypot(x - fx, y - fy) < FIDUCIAL_CLEARANCE for fx, fy in gb.FIDUCIALS):
            return False
        if any(bx0 - 0.3 < x < bx1 + 0.3 and by0 - 0.3 < y < by1 + 0.3 for bx0, by0, bx1, by1 in boxes):
            return False
        if any(math.hypot(x - vx, y - vy) < VIA[0] / 1000 + STITCH_CLEARANCE for vx, vy in others + found):
            return False
        if any(max(abs(x - p["x"]) - p["w"] / 2, 0) ** 2 + max(abs(y - p["y"]) - p["h"] / 2, 0) ** 2 < r * r
               for p in pads):
            return False
        return not any(_seg_dist(x, y, *a, *b) < r + t["width"] / 2
                       for t in tracks for a, b in zip(t["points"], t["points"][1:]))

    def spacing(x, y):
        if any(_box_dist(x, y, box) <= m for box, m in dense) or any(_seg_dist(x, y, *a, *b) <= USB_MARGIN for a, b in usb):
            return STITCH_DENSE
        return STITCH_SPARSE

    steps_x = int((gb.BOARD_W - 3) / STITCH_STEP) + 1
    steps_y = int((gb.BOARD_H - 3) / STITCH_STEP) + 1
    for j in range(steps_y):
        for i in range(steps_x):
            x, y = 1.5 + i * STITCH_STEP, 1.5 + j * STITCH_STEP
            sp = spacing(x, y)
            if any(math.hypot(x - vx, y - vy) < sp for vx, vy in taken + found):
                continue
            if free(x, y):
                found.append((x, y))
    # Edge row: walk each edge in 0.5 mm steps, take a spot when no edge via is within EDGE_PITCH.
    W, H = gb.BOARD_W, gb.BOARD_H
    edge = [(x, y) for x, y in taken + found if min(x, y, W - x, H - y) <= 1.6]
    for inset in EDGE_INSETS:
        path = [(i * 0.5, inset) for i in range(int(W / 0.5) + 1)] + [(W - inset, j * 0.5) for j in range(int(H / 0.5) + 1)] \
            + [(W - i * 0.5, H - inset) for i in range(int(W / 0.5) + 1)] + [(inset, H - j * 0.5) for j in range(int(H / 0.5) + 1)]
        for x, y in path:
            if not (inset - 1e-6 <= x <= W - inset + 1e-6 and inset - 1e-6 <= y <= H - inset + 1e-6):
                continue
            if any(math.hypot(x - vx, y - vy) < EDGE_PITCH * 0.85 for vx, vy in edge):
                continue
            if any(math.hypot(x - vx, y - vy) < 2.5 for vx, vy in taken + found):
                continue
            if free(x, y):
                found.append((x, y))
                edge.append((x, y))
    return found


def um(v):
    return int(round(v * 1000))


def write_dsn():
    pads = world_pads()
    nets = {}
    for p in pads:
        if p["net"]:
            nets.setdefault(p["net"], []).append(p)
    out = ['(pcb rotary-phone',
           '  (parser (string_quote ") (space_in_quoted_tokens on) (host_cad "gen_board") (host_version 1))',
           '  (resolution um 10) (unit um)',
           '  (structure',
           '    (layer F.Cu (type signal) (property (index 0)))',
           '    (layer B.Cu (type signal) (property (index 1)))',
           f'    (boundary (path pcb 0 0 0 {um(gb.BOARD_W)} 0 {um(gb.BOARD_W)} {-um(gb.BOARD_H)} 0 {-um(gb.BOARD_H)} 0 0))']
    ei = 0.105  # 0.105 + 0.20 DSN clearance = 0.305 mm > PCBcraft's 0.300 mm right-edge rule
    out.append(f'    (keepout "edge_right" (rect signal {um(gb.BOARD_W - ei)} {-um(gb.BOARD_H)} {um(gb.BOARD_W)} 0))')
    x0, y0, x1, y1 = gb.ANTENNA_KEEPOUT
    out.append(f'    (keepout "antenna" (rect signal {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        out.append(f'    (keepout "mh{i}" (circle signal {um(2 * HOLE_KEEPOUT_R)} {um(hx)} {-um(hy)}))')
    jx0, jy0, jx1, jy1 = gb.J1_SHELL_KEEPOUT
    # Block F.Cu under J1's metal shell while leaving the four S1 GND shell legs outside the keepout.
    out.append(f'    (keepout "j1_shell_inner" (rect F.Cu {um(jx0)} {-um(jy1 - 0.82)} {um(jx1)} {-um(jy0 + 0.82)}))')
    out.append(f'    (keepout "j1_shell_gap" (rect F.Cu {um(3.25)} {-um(jy1)} {um(5.10)} {-um(jy0)}))')
    out.append(f'    (keepout "j1_shell_front" (rect F.Cu {um(jx0)} {-um(jy1)} {um(1.05)} {-um(jy0)}))')
    for name, x0, y0, x1, y1 in BCU_KEEPOUTS:
        out.append(f'    (keepout "{name}" (rect B.Cu {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    # Fiducials: keep top copper out of the 2 mm mask opening plus clearance.
    for i, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
        r = 1.0 + CLEARANCE_UM / 1000
        out.append(f'    (keepout "fid{i}" (rect F.Cu {um(fx - r)} {-um(fy + r)} {um(fx + r)} {-um(fy - r)}))')
    out.append(f'    (via "via{VIA[0]}")')
    out.append('    (autoroute_settings (fanout off) (autoroute on) (postroute on) (vias on)'
               f' (via_costs {VIA_COST}) (plane_via_costs 5) (start_ripup_costs 100) (start_pass_no 1)')
    for layer, (direction, pref, against) in LAYER_COSTS.items():
        out.append(f'      (layer_rule {layer} (active on) (preferred_direction {direction})'
                   f' (preferred_direction_trace_costs {pref}) (against_preferred_direction_trace_costs {against}))')
    out.append('    )')
    out.append(f'    (rule (width {WIDTH_UM["signal"]}) (clearance {CLEARANCE_UM}))')
    # Vias stay out of SMD pads; the exposed-pad vias are fixed in the wiring section instead.
    out.append('    (control (via_at_smd off))')
    out.append('  )')
    # One image per pad, placed at its board position, so no rotation is left to interpretation.
    out.append('  (placement')
    for i, p in enumerate(pads):
        out.append(f'    (component "img{i}" (place "{p["ref"]}#{p["pad"]}#{i}" {um(p["x"])} {-um(p["y"])} front 0))')
    out.append('  )')
    out.append('  (library')
    for i, p in enumerate(pads):
        out.append(f'    (image "img{i}" (pin "ps{i}" "{p["pad"] or "x"}" 0 0))')
        layers = ["F.Cu"] if p["kind"] == "smd" else ["F.Cu", "B.Cu"]
        shapes = []
        for layer in layers:
            if p["kind"] == "np_thru_hole":
                shapes.append(f'(shape (circle {layer} {um(p["w"])}))')
            elif p["shape"] == "circle":
                shapes.append(f'(shape (circle {layer} {um(p["w"])}))')
            elif p["shape"] == "oval":
                r = min(p["w"], p["h"]) / 2
                if p["w"] >= p["h"]:
                    seg = f'{-um(p["w"] / 2 - r)} 0 {um(p["w"] / 2 - r)} 0'
                else:
                    seg = f'0 {-um(p["h"] / 2 - r)} 0 {um(p["h"] / 2 - r)}'
                shapes.append(f'(shape (path {layer} {um(2 * r)} {seg}))')
            else:
                shapes.append(f'(shape (rect {layer} {-um(p["w"] / 2)} {-um(p["h"] / 2)} {um(p["w"] / 2)} {um(p["h"] / 2)}))')
        out.append(f'    (padstack "ps{i}" {" ".join(shapes)} (attach off))')
    d, _ = VIA
    out.append(f'    (padstack "via{d}" (shape (circle F.Cu {d})) (shape (circle B.Cu {d})) (attach off))')
    out.append('  )')
    out.append('  (network')
    for net, members in sorted(nets.items()):
        pins = " ".join(f'"{p["ref"]}#{p["pad"]}#{pads.index(p)}"-"{p["pad"]}"' for p in members)
        out.append(f'    (net "{net}" (pins {pins}))')
    grouped = set().union(*CLASSES.values())
    for cls, names in (("power", sorted(n for n in nets if n in CLASSES["power"])),
                       ("power3v3", sorted(n for n in nets if n in CLASSES["power3v3"])),
                       ("usb", sorted(n for n in nets if n in CLASSES["usb"])),
                       ("usb_ext", sorted(n for n in nets if n in CLASSES["usb_ext"])),
                       ("supply", sorted(n for n in nets if n in CLASSES["supply"])),
                       ("boost", sorted(n for n in nets if n in CLASSES["boost"])),
                       ("signal", sorted(n for n in nets if n not in grouped))):
        if not names:
            continue
        out.append(f'    (class {cls} {" ".join(chr(34) + n + chr(34) for n in names)}'
                   f' (circuit (use_via "via{d}"){f" (use_layer {USB_LAYER})" if cls == "usb" and USB_LAYER else ""}) (rule (width {WIDTH_UM[cls]}) (clearance {CLEARANCE_UM})))')
    out.append('  )')
    out.append('  (wiring')
    for net, x, y in _all_fixed_vias():
        out.append(f'    (via "via{d}" {um(x)} {-um(y)} (net "{net}") (type fix))')
    for net, layer, width, pts in FIXED_WIRES:
        coords = " ".join(f"{um(x)} {-um(y)}" for x, y in pts)
        out.append(f'    (wire (path {layer} {um(width)} {coords}) (net "{net}") (type fix))')
    out.append('  )')
    out.append(')')
    with open(DSN, "w") as f:
        f.write("\n".join(out) + "\n")
    return DSN


def tokens(text):
    return re.findall(r'"[^"]*"|\(|\)|[^\s()]+', text)


def parse(text):
    stack = [[]]
    for t in tokens(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(t.strip('"'))
    return stack[0][0]


def find(node, head):
    for child in node:
        if isinstance(child, list) and child and child[0] == head:
            yield child


def read_ses():
    tree = parse(open(SES).read())
    routes = next(find(tree, "routes"))
    res = next(find(routes, "resolution"))
    scale = 1000.0 * float(res[2])  # units per mm
    tracks, vias = [], []
    for net in find(next(find(routes, "network_out")), "net"):
        name = net[1]
        for wire in find(net, "wire"):
            path = next(find(wire, "path"))
            layer, width = path[1], float(path[2]) / scale
            coords = [float(v) for v in path[3:] if not isinstance(v, list)]
            pts = [(coords[i] / scale, -coords[i + 1] / scale) for i in range(0, len(coords), 2)]
            tracks.append({"net": name, "layer": layer, "width": width, "points": pts})
        for via in find(net, "via"):
            vias.append({"net": name, "at": (float(via[2]) / scale, -float(via[3]) / scale)})
    return tracks, vias


def route(passes=100):
    write_dsn()
    if os.path.exists(SES):
        os.remove(SES)
    # Freerouting turns via_in_pad on by itself when the board already has vias in pads (the exposed-pad
    # vias above), so switch it off explicitly: JLC leaves vias untented and solder would wick down them.
    # Disable start_necked and continue-auto-neck fallback so power and USB traces keep full target width.
    subprocess.run([FREEROUTING, "-de", DSN, "-do", SES, f"--router.autorouter.max_passes={passes}",
                    "--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
                    "--router.autorouter.start_necked=false",
                    "--router.autorouter.fallback_strategies=direct-first,fanout-retry,short-escape,open-escape,no-fanout,continue-no-neck",
                    "--gui.enabled=false"], check=True, timeout=3600)
    write_routes()


MIN_SEGMENT = 0.1  # mm; PCBcraft's zone fill fails on shorter track segments


def _clean_forward(points, tol=1e-6):
    """Drop zero-length segments and interior points closer than MIN_SEGMENT to the last kept point
    (an interior point too close to the exact last point is dropped instead), then merge consecutive
    collinear segments. The first and last point stay exact."""
    pts = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, pts[-1]) >= MIN_SEGMENT:
            pts.append(p)
    last = points[-1]
    while len(pts) > 1 and math.dist(last, pts[-1]) < MIN_SEGMENT:
        pts.pop()
    pts.append(last)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        dot = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
        if abs(cross) / max(math.dist(a, c), 1e-9) < tol and dot > 0:
            continue
        out.append(b)
    out.append(pts[-1])
    return out


def _corner(points):
    """Replace each run of sub-MIN_SEGMENT segments between two long segments by the point where the two
    long segments' lines meet, so both keep their exact position. Skipped when the lines do not meet
    close to the run (parallel jogs are left to _slide)."""
    pts = list(points)
    i = 1
    while i < len(pts) - 2:
        if math.dist(pts[i], pts[i + 1]) >= MIN_SEGMENT:
            i += 1
            continue
        j = i
        while j + 1 < len(pts) - 1 and math.dist(pts[j], pts[j + 1]) < MIN_SEGMENT:
            j += 1
        # run is pts[i..j]; incoming segment pts[i-1] -> pts[i], outgoing pts[j] -> pts[j+1]
        a, b, c, d = pts[i - 1], pts[i], pts[j], pts[j + 1]
        r = (b[0] - a[0], b[1] - a[1])
        q = (d[0] - c[0], d[1] - c[1])
        det = r[0] * q[1] - r[1] * q[0]
        if abs(det) > 1e-9 and math.dist(a, b) >= MIN_SEGMENT and math.dist(c, d) >= MIN_SEGMENT:
            t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / det
            X = (a[0] + t * r[0], a[1] + t * r[1])
            ra = math.dist(a, b)
            ahead_in = ((X[0] - a[0]) * r[0] + (X[1] - a[1]) * r[1]) / ra
            back_out = ((d[0] - X[0]) * q[0] + (d[1] - X[1]) * q[1]) / math.dist(c, d)
            if (ahead_in >= MIN_SEGMENT and back_out >= MIN_SEGMENT and math.dist(X, b) < 0.2 and math.dist(X, c) < 0.2):
                pts[i:j + 1] = [X]
                continue
        i = j + 1
    return pts


def _slide(points):
    """Lengthen each sub-MIN_SEGMENT segment by sliding one of its interior ends along the neighbouring
    segment's line, so that neighbour keeps its exact position (dropping the point would tilt it)."""
    pts = list(points)
    goal = MIN_SEGMENT + 1e-4
    for _ in range(4 * len(pts)):
        i = next((k for k in range(len(pts) - 1) if math.dist(pts[k], pts[k + 1]) < MIN_SEGMENT), None)
        if i is None:
            return pts
        moved = False
        # (moving point index, neighbour beyond it, fixed other end)
        for mv, nb, fixed in ((i, i - 1, i + 1), (i + 1, i + 2, i)):
            if not 0 < mv < len(pts) - 1 or not 0 <= nb < len(pts):
                continue
            P, orig, Q = pts[mv], pts[nb], pts[fixed]
            d = math.dist(P, orig)
            if d < 1e-9:
                continue
            u = ((P[0] - orig[0]) / d, (P[1] - orig[1]) / d)
            w = (P[0] - Q[0], P[1] - Q[1])
            b = u[0] * w[0] + u[1] * w[1]
            disc = b * b - (w[0] ** 2 + w[1] ** 2 - goal ** 2)
            if disc < 0:
                continue
            roots = sorted((-b + sgn * math.sqrt(disc) for sgn in (-1, 1)), key=abs)
            for sroot in roots:
                X = (P[0] + sroot * u[0], P[1] + sroot * u[1])
                if (X[0] - orig[0]) * u[0] + (X[1] - orig[1]) * u[1] >= MIN_SEGMENT and math.dist(X, Q) >= MIN_SEGMENT:
                    trial = pts[:mv] + [X] + pts[mv + 1:]
                    if all((trial[k][0] - trial[k - 1][0]) * (trial[k + 1][0] - trial[k][0])
                           + (trial[k][1] - trial[k - 1][1]) * (trial[k + 1][1] - trial[k][1]) >= 0
                           for k in range(max(mv - 1, 1), min(mv + 2, len(trial) - 1))):
                        pts[mv] = X
                        moved = True
                        break
            if moved:
                break
        if not moved:
            return pts
    return pts


def _seg_seg_dist(a, b, c, d):
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
        return 0.0
    return min(_seg_dist(*a, *c, *d), _seg_dist(*b, *c, *d), _seg_dist(*c, *a, *b), _seg_dist(*d, *a, *b))


def _min_gap(track, pts, tracks, vias, pads):
    """Smallest copper-to-copper gap between a polyline of `track` and the other nets' copper."""
    half = track["width"] / 2
    best = 9.0
    for a, b in zip(pts, pts[1:]):
        x0, x1, y0, y1 = min(a[0], b[0]) - 3, max(a[0], b[0]) + 3, min(a[1], b[1]) - 3, max(a[1], b[1]) + 3
        for o in tracks:
            if o is track or o["net"] == track["net"] or o["layer"] != track["layer"]:
                continue
            for c, d in zip(o["points"], o["points"][1:]):
                if min(c[0], d[0]) > x1 or max(c[0], d[0]) < x0 or min(c[1], d[1]) > y1 or max(c[1], d[1]) < y0:
                    continue
                best = min(best, _seg_seg_dist(a, b, c, d) - half - o["width"] / 2)
        for v in vias:
            if v["net"] != track["net"] and x0 <= v["at"][0] <= x1 and y0 <= v["at"][1] <= y1:
                best = min(best, _seg_dist(*v["at"], *a, *b) - half - VIA[0] / 2000)
        for p in pads:
            if p["net"] == track["net"] or not (x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1):
                continue
            if track["layer"] == "B.Cu" and p["kind"] == "smd":
                continue
            # Distance from the segment to the pad rectangle: corners and centre line approximation.
            px0, px1, py0, py1 = p["x"] - p["w"] / 2, p["x"] + p["w"] / 2, p["y"] - p["h"] / 2, p["y"] + p["h"] / 2
            corners = [(px0, py0), (px1, py0), (px1, py1), (px0, py1)]
            d = min(_seg_seg_dist(a, b, corners[i], corners[(i + 1) % 4]) for i in range(4))
            inside = px0 <= a[0] <= px1 and py0 <= a[1] <= py1
            best = min(best, (0.0 if inside else d) - half)
    return best


def _shallow_bends(pts):
    """Corners that deflect the track by a nonzero angle under 3 degrees: they make slivers in the pours."""
    n = 0
    for p, q, r in zip(pts, pts[1:], pts[2:]):
        ang = abs(math.degrees(math.atan2((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0]),
                                          (q[0] - p[0]) * (r[0] - q[0]) + (q[1] - p[1]) * (r[1] - q[1]))))
        n += 1e-6 < ang < 3
    return n


def clean_track(track, tracks, vias, pads):
    """Clean one track in place. A dropped point moves the copper, so the polyline is cleaned three ways:
    sliding the corner along its neighbour (both neighbours stay put), dropping forward, dropping backward.
    The first of them that keeps the clearance to other nets within 3 um of the original and adds no
    shallow bend wins; if none does, the one with the largest clearance."""
    pts = track["points"]
    fwd = _clean_forward(pts)
    if len(fwd) == len(pts):
        return
    bwd = _clean_forward(pts[::-1])[::-1]
    slid = _clean_forward(_slide(_corner(pts)))
    cands = [c for c in (slid, fwd, bwd) if short_segments([{"points": c}]) == 0] or [fwd]
    gaps = [_min_gap(track, c, tracks, vias, pads) for c in cands]
    floor = min(_min_gap(track, pts, tracks, vias, pads), CLEARANCE_UM / 1000) - 0.003
    for c, g in zip(cands, gaps):
        if g >= floor and _shallow_bends(c) <= _shallow_bends(pts):
            track["points"] = c
            return
    track["points"] = cands[max(range(len(cands)), key=lambda i: round(gaps[i], 4))]


def short_segments(tracks):
    return sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:]) if math.dist(a, b) < MIN_SEGMENT)


def weld_stubs(tracks, vias, pads):
    """Remove two-point tracks shorter than MIN_SEGMENT and put the ends of the tracks that met them on one
    point (ends a few um apart make PCBcraft's zone fill fail). The meeting point is the stub's near end,
    far end or middle, whichever leaves the largest clearance to other nets."""
    for stub in [t for t in tracks if len(t["points"]) == 2 and math.dist(*t["points"]) < MIN_SEGMENT]:
        tracks.remove(stub)
        p, q = stub["points"]
        ends = [(t, k) for t in tracks if t["net"] == stub["net"] and t["layer"] == stub["layer"]
                for k in (0, -1) if min(math.dist(t["points"][k], p), math.dist(t["points"][k], q)) < 1e-3]
        best = None
        for target in (p, q, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)):
            for t, k in ends:
                t["points"][k] = target
            gap = min([_min_gap(t, t["points"], tracks, vias, pads) for t, _ in ends] or [9.0])
            if best is None or gap > best[0] + 1e-4:
                best = (gap, target)
        for t, k in ends:
            t["points"][k] = best[1]


def nudge_vias(tracks, vias, fixed):
    """Move a via, with the track ends on it, by a few micrometres when it misses the clearance to another
    net's track by under 10 um (Freerouting rounds coordinates; PCBcraft checks to the nanometre)."""
    moved = 0
    clr, r = CLEARANCE_UM / 1000, VIA[0] / 2000
    for v in vias:
        at = tuple(v["at"])
        if (round(at[0], 3), round(at[1], 3)) in fixed:
            continue
        for t in tracks:
            if t["net"] == v["net"]:
                continue
            for a, b in zip(t["points"], t["points"][1:]):
                gap = _seg_dist(*at, *a, *b) - t["width"] / 2 - r
                if not 0 < clr - gap < 0.01:
                    continue
                dx, dy = b[0] - a[0], b[1] - a[1]
                k = max(0.0, min(1.0, ((at[0] - a[0]) * dx + (at[1] - a[1]) * dy) / max(dx * dx + dy * dy, 1e-12)))
                cx, cy = a[0] + k * dx, a[1] + k * dy
                d = math.hypot(at[0] - cx, at[1] - cy)
                step = clr - gap + 0.002
                new = (at[0] + (at[0] - cx) / d * step, at[1] + (at[1] - cy) / d * step)
                for u in tracks:
                    if u["net"] == v["net"]:
                        u["points"] = [new if math.dist(q, at) < 1e-6 else q for q in u["points"]]
                v["at"] = at = new
                moved += 1
    return moved


def _dedup_segments(tracks):
    """Split tracks into non-overlapping >= MIN_SEGMENT two-point segments on each (net, layer)."""
    kept = []
    for t in tracks:
        pts = t["points"]
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) < MIN_SEGMENT:
                continue
            pieces = [(tuple(a), tuple(b))]
            for k in kept:
                if k["net"] != t["net"] or k["layer"] != t["layer"]:
                    continue
                c, d = k["points"]
                kc_len = math.dist(c, d)
                if kc_len < 1e-9:
                    continue
                ux, uy = (d[0] - c[0]) / kc_len, (d[1] - c[1]) / kc_len
                next_pieces = []
                for pa, pb in pieces:
                    plen = math.dist(pa, pb)
                    if plen < MIN_SEGMENT:
                        continue
                    vx, vy = (pb[0] - pa[0]) / plen, (pb[1] - pa[1]) / plen
                    if abs(vx * uy - vy * ux) < 0.05:
                        perp = max(
                            abs((pa[0] - c[0]) * (-uy) + (pa[1] - c[1]) * ux),
                            abs((pb[0] - c[0]) * (-uy) + (pb[1] - c[1]) * ux),
                        )
                        ta = (pa[0] - c[0]) * ux + (pa[1] - c[1]) * uy
                        tb = (pb[0] - c[0]) * ux + (pb[1] - c[1]) * uy
                        lo, hi = min(ta, tb), max(ta, tb)
                        if perp < 0.05 and hi > 0.02 and lo < kc_len - 0.02:
                            if ta <= tb:
                                if -lo >= MIN_SEGMENT:
                                    next_pieces.append((pa, c))
                                if hi - kc_len >= MIN_SEGMENT:
                                    next_pieces.append((d, pb))
                            else:
                                if hi - kc_len >= MIN_SEGMENT:
                                    next_pieces.append((pa, d))
                                if -lo >= MIN_SEGMENT:
                                    next_pieces.append((c, pb))
                            continue
                    next_pieces.append((pa, pb))
                pieces = next_pieces
                if not pieces:
                    break
            for pa, pb in pieces:
                if math.dist(pa, pb) >= MIN_SEGMENT:
                    kept.append({"net": t["net"], "layer": t["layer"], "width": t["width"], "points": [pa, pb]})
    return kept


def write_routes():
    """routes.json from the Freerouting session plus the fixed exposed-pad vias and ground stitching."""
    ses_tracks, vias = read_ses()
    fixed_tracks = [{"net": net, "layer": layer, "width": width, "points": [tuple(p) for p in pts]}
                    for net, layer, width, pts in FIXED_WIRES]
    tracks = fixed_tracks + ses_tracks
    before = short_segments(tracks)
    pads = world_pads()
    weld_stubs(tracks, vias, pads)
    for t in tracks:
        clean_track(t, tracks, vias, pads)
    tracks = _dedup_segments([t for t in tracks if len(t["points"]) > 2 or math.dist(*t["points"]) >= MIN_SEGMENT])
    all_fixed = _all_fixed_vias()
    fixed = {(round(x, 3), round(y, 3)) for _, x, y in all_fixed}
    print(f"vias nudged to clearance: {nudge_vias(tracks, vias, fixed)}")
    print(f"segments < {MIN_SEGMENT} mm: {before} before cleaning, {short_segments(tracks)} after")
    known = {(round(v["at"][0], 3), round(v["at"][1], 3)) for v in vias}
    for net, x, y in all_fixed:
        if (round(x, 3), round(y, 3)) in known:
            continue
        if net == "GND" or any(
            t["net"] == net and _seg_dist(x, y, *a, *b) < 0.05
            for t in tracks
            for a, b in zip(t["points"], t["points"][1:])
        ):
            vias.append({"net": net, "at": (x, y)})
    stitching = ground_stitching(tracks, vias)
    vias += [{"net": "GND", "at": (x, y)} for x, y in stitching]
    with open(ROUTES, "w") as f:
        json.dump({"tracks": tracks, "vias": vias}, f, indent=1)
    print(f"{len(tracks)} tracks, {len(vias)} vias ({len(stitching)} ground stitching) -> {ROUTES}")


def _target_width_mm(net):
    for cls, names in CLASSES.items():
        if net in names:
            return WIDTH_UM[cls] / 1000.0
    return WIDTH_UM["signal"] / 1000.0


def audit():
    """Print quantitative routing, clearance, and DFM audit metrics for the board and routes.json."""
    routes = json.load(open(ROUTES))
    tracks, vias = routes["tracks"], routes["vias"]
    pads = world_pads()
    vr = VIA[0] / 2000.0
    seg_count = sum(max(len(t["points"]) - 1, 0) for t in tracks)
    fcu_mm = sum(math.dist(a, b) for t in tracks if t["layer"] == "F.Cu" for a, b in zip(t["points"], t["points"][1:]))
    bcu_mm = sum(math.dist(a, b) for t in tracks if t["layer"] == "B.Cu" for a, b in zip(t["points"], t["points"][1:]))
    total_mm = fcu_mm + bcu_mm
    bcu_pct = (100.0 * bcu_mm / total_mm) if total_mm > 0 else 0.0
    print(f"Tracks: {len(tracks)} ({seg_count} segments), Vias: {len(vias)}")
    print(f"Length: F.Cu={fcu_mm:.2f} mm, B.Cu={bcu_mm:.2f} mm ({bcu_pct:.2f}%), Total={total_mm:.2f} mm")

    net_stats = {}
    for t in tracks:
        net = t["net"]
        w = t["width"]
        tlen = sum(math.dist(a, b) for a, b in zip(t["points"], t["points"][1:]))
        b_len = tlen if t["layer"] == "B.Cu" else 0.0
        target = _target_width_mm(net)
        st = net_stats.setdefault(net, {"min_w": w, "max_w": w, "target": target, "len": 0.0, "bcu": 0.0, "necked": 0.0, "sub20": 0.0})
        st["min_w"] = min(st["min_w"], w)
        st["max_w"] = max(st["max_w"], w)
        st["len"] += tlen
        st["bcu"] += b_len
        if w < target - 1e-6:
            st["necked"] += tlen
        if w < 0.20 - 1e-6:
            st["sub20"] += tlen

    key_nets = ["+3V3", "+5V", "VBUS", "+3V3A", "VBST_IN", "BST_SW", "VBELL",
                "USB_DP", "USB_DN", "USB_DP_EXT", "USB_DN_EXT", "USB_DP_ESP", "USB_DN_ESP"]
    extra_necked = sorted(n for n, st in net_stats.items() if n not in key_nets and st["necked"] > 0)
    print("Net widths (min/target mm, necked mm, <0.20 mm):")
    for net in key_nets + extra_necked:
        st = net_stats.get(net)
        if not st:
            continue
        print(f"  {net:12s} min={st['min_w']:.3f} max={st['max_w']:.3f} target={st['target']:.3f} "
              f"len={st['len']:.2f} necked={st['necked']:.2f} sub0.20={st['sub20']:.2f}")

    usb_nets = ("USB_DN_EXT", "USB_DP_EXT", "USB_DN", "USB_DP", "USB_DN_ESP", "USB_DP_ESP")
    print("USB lengths & B.Cu:")
    for net in usb_nets:
        st = net_stats.get(net, {"len": 0.0, "bcu": 0.0})
        print(f"  {net:12s} len={st['len']:.2f} mm, B.Cu={st['bcu']:.2f} mm")
    dn_mid = net_stats.get("USB_DN", {"len": 0.0})["len"]
    dp_mid = net_stats.get("USB_DP", {"len": 0.0})["len"]
    dn_tot = sum(net_stats.get(n, {"len": 0.0})["len"] for n in ("USB_DN_EXT", "USB_DN", "USB_DN_ESP"))
    dp_tot = sum(net_stats.get(n, {"len": 0.0})["len"] for n in ("USB_DP_EXT", "USB_DP", "USB_DP_ESP"))
    usb_fcu_segs = [(t["net"], a, b) for t in tracks if t["net"].startswith("USB_") and t["layer"] == "F.Cu"
                    for a, b in zip(t["points"], t["points"][1:])]
    bcu_segs = [(t["net"], a, b) for t in tracks if t["layer"] == "B.Cu" and not t["net"].startswith("USB_")
                for a, b in zip(t["points"], t["points"][1:])]
    usb_bcu_cross = [(un, bn) for un, a, b in usb_fcu_segs for bn, c, d in bcu_segs if _seg_seg_dist(a, b, c, d) == 0.0]
    print(f"  USB_DP/DN skew={abs(dp_mid - dn_mid):.2f} mm, total DP/DN(+EXT/ESP)={dp_tot:.2f}/{dn_tot:.2f} mm "
          f"(skew={abs(dp_tot - dn_tot):.2f} mm), B.Cu crossings under USB={len(usb_bcu_cross)}")

    en_st = net_stats.get("EN", {"len": 0.0, "bcu": 0.0})
    print(f"EN: total={en_st['len']:.2f} mm, B.Cu={en_st['bcu']:.2f} mm")
    vbell_st = net_stats.get("VBELL", {"len": 0.0, "bcu": 0.0})
    boxes = body_boxes()
    j8_box = boxes["J8"]
    j8_pads = [p for p in pads if p["ref"] == "J8"]
    fb_j8 = {}
    for ref in ("R42", "R43"):
        rbox = boxes[ref]
        bdist = math.hypot(max(j8_box[0] - rbox[2], rbox[0] - j8_box[2], 0.0),
                           max(j8_box[1] - rbox[3], rbox[1] - j8_box[3], 0.0))
        pdist = min(
            math.hypot(max(abs(rp["x"] - jp["x"]) - (rp["w"] + jp["w"]) / 2, 0.0),
                       max(abs(rp["y"] - jp["y"]) - (rp["h"] + jp["h"]) / 2, 0.0))
            for rp in pads if rp["ref"] == ref for jp in j8_pads
        )
        fb_j8[ref] = (bdist, pdist)
    d3_c, d4_c, c33_c, u7_5 = (gb.PLACEMENT["D3"][:2], gb.PLACEMENT["D4"][:2],
                              gb.PLACEMENT["C33"][:2], next((p["x"], p["y"]) for p in pads if (p["ref"], p["pad"]) == ("U7", "5")))
    print(f"Bell: VBELL={vbell_st['len']:.2f} mm (B.Cu={vbell_st['bcu']:.2f} mm), "
          f"D4<->D3/C33/U7.5={math.dist(d4_c, d3_c):.2f}/{math.dist(d4_c, c33_c):.2f}/{math.dist(d4_c, u7_5):.2f} mm, "
          f"R42/R43<->J8 body={fb_j8['R42'][0]:.2f}/{fb_j8['R43'][0]:.2f} mm pad={fb_j8['R42'][1]:.2f}/{fb_j8['R43'][1]:.2f} mm")

    hole_track_intrusions = 0
    hole_via_intrusions = 0
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        t_hits = sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:])
                     if _seg_dist(hx, hy, *a, *b) - t["width"] / 2 < HOLE_KEEPOUT_R - 1e-6)
        v_hits = sum(1 for v in vias if math.hypot(v["at"][0] - hx, v["at"][1] - hy) - vr < HOLE_KEEPOUT_R - 1e-6)
        hole_track_intrusions += t_hits
        hole_via_intrusions += v_hits
        print(f"  H{i} r={HOLE_KEEPOUT_R} mm intrusions: tracks={t_hits}, vias={v_hits}")
    print(f"H1-H4 total r={HOLE_KEEPOUT_R} mm intrusions: tracks={hole_track_intrusions}, vias={hole_via_intrusions}")

    jx0, jy0, jx1, jy1 = gb.J1_SHELL_KEEPOUT
    j1_inner = (jx0, jy0 + 0.82, jx1, jy1 - 0.82)
    j1_non_gnd_tracks = sum(1 for t in tracks if t["layer"] == "F.Cu" and t["net"] != "GND"
                            for a, b in zip(t["points"], t["points"][1:])
                            if _seg_box_dist(a, b, gb.J1_SHELL_KEEPOUT) - t["width"] / 2 < -1e-6)
    j1_inner_tracks = sum(1 for t in tracks if t["layer"] == "F.Cu"
                          for a, b in zip(t["points"], t["points"][1:])
                          if _seg_box_dist(a, b, j1_inner) - t["width"] / 2 < -1e-6)
    j1_vias = sum(1 for v in vias if _box_dist(*v["at"], gb.J1_SHELL_KEEPOUT) - vr < -1e-6)
    print(f"J1 metal-shell F.Cu intrusions: non_gnd_tracks={j1_non_gnd_tracks}, inner_any_tracks={j1_inner_tracks}, vias={j1_vias}")

    ant_tracks = sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:])
                     if _seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - t["width"] / 2 < -1e-6)
    ant_vias = sum(1 for v in vias if _box_dist(*v["at"], gb.ANTENNA_KEEPOUT) - vr < -1e-6)
    usb_ant_d = min(
        [_seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - t["width"] / 2
         for t in tracks if t["net"].startswith("USB_") for a, b in zip(t["points"], t["points"][1:])]
        + [_box_dist(*v["at"], gb.ANTENNA_KEEPOUT) - vr for v in vias if v["net"].startswith("USB_")],
        default=999.0,
    )
    print(f"Antenna keepout violations: tracks={ant_tracks}, vias={ant_vias}; min USB-to-antenna dist={usb_ant_d:.2f} mm")

    print("*_SW trace lengths:")
    for net in sorted(n for n in net_stats if n.endswith("_SW")):
        print(f"  {net:14s} {net_stats[net]['len']:.2f} mm")

    min_via_track_clr = 999.0
    for v in vias:
        vx, vy = v["at"]
        for t in tracks:
            if t["net"] == v["net"]:
                continue
            for a, b in zip(t["points"], t["points"][1:]):
                min_via_track_clr = min(min_via_track_clr, _seg_dist(vx, vy, *a, *b) - t["width"] / 2 - vr)
    short_cnt = short_segments(tracks)
    allowed_pad_vias = {(round(x, 3), round(y, 3)) for x, y in stitch_vias()}
    unexpected_pad_vias = []
    for v in vias:
        vx, vy = v["at"]
        if (round(vx, 3), round(vy, 3)) in allowed_pad_vias:
            continue
        for p in pads:
            if p["kind"] == "smd" and _pad_dist(vx, vy, p) < vr - 1e-6:
                unexpected_pad_vias.append((v["net"], round(vx, 3), round(vy, 3), f"{p['ref']}.{p['pad']}"))
    min_edge_clr = min(
        [min(x - t["width"] / 2, gb.BOARD_W - x - t["width"] / 2, y - t["width"] / 2, gb.BOARD_H - y - t["width"] / 2)
         for t in tracks for x, y in t["points"]]
        + [min(vx - vr, gb.BOARD_W - vx - vr, vy - vr, gb.BOARD_H - vy - vr) for vx, vy in (v["at"] for v in vias)],
        default=999.0,
    )
    print(f"Min via-to-other-net-track clearance={min_via_track_clr:.4f} mm, min edge clearance={min_edge_clr:.4f} mm, short segments (<{MIN_SEGMENT} mm)={short_cnt}, unexpected vias in SMD pads={len(unexpected_pad_vias)}")
    if unexpected_pad_vias:
        print("  unexpected pad vias:", unexpected_pad_vias[:10])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        sys.exit(1 if check() else 0)
    elif cmd == "dsn":
        print(write_dsn())
    elif cmd == "route":
        route()
    elif cmd == "routes":
        write_routes()
    elif cmd == "audit":
        audit()
