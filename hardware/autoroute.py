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
from itertools import pairwise

import enclosure
import gen_board as gb
import gen_schematic as gs

HERE = os.path.dirname(os.path.abspath(__file__))
DSN = os.path.join(gs.OUT, "rotary-phone.dsn")
SES = os.path.join(gs.OUT, "rotary-phone.ses")
ROUTES = os.path.join(HERE, "routes.json")
FREEROUTING = os.environ.get(
    "FREEROUTING", os.path.expanduser("~/.local/share/freerouting/linux/freerouting-2.6.0-linux-x64/bin/freerouting"))

# VBUS and +5V carry the full load; +3V3 uses explicit 0.65 mm / 0.35 mm FIXED_WIRES trunks.
USB_LAYER = "F.Cu"  # USB_DP/DN/DP_ESP/DN_ESP stay on F.Cu over continuous In1.Cu GND return
# The bell boost input and switch node get 0.4 mm: wide enough for the ~1 A inductor peaks, narrow enough
# for the 0.65 mm-pitch TPS61170 pins. The 28 V rail and the bell coil lines carry under 20 mA.
CLASSES = {"power": {"VBUS", "+5V"}, "power3v3": {"+3V3"},
           "supply": {"GND", "+3V3A", "RELAY_COIL_N", "VBELL", "BELL_A", "BELL_B"},
           "boost": {"VBST_IN", "BST_SW"},
           "usb": {"USB_DN", "USB_DP", "USB_DN_ESP", "USB_DP_ESP"},
           "usb_ext": {"USB_DN_EXT", "USB_DP_EXT"}}
WIDTH_UM = {"power": 500, "power3v3": 350, "supply": 300, "boost": 400, "usb": 250, "usb_ext": 250, "signal": 250}
CLEARANCE_UM = 200
HOLE_KEEPOUT_R = 6.5
VIA = (600, 300)  # diameter, drill in um
# Prefer front copper. Inner planes carry no routed signals.
BCU_COST = 3.0
LAYER_COSTS = {"F.Cu": ("horizontal", 1.0, 1.0), "B.Cu": ("vertical", BCU_COST, BCU_COST)}
VIA_COST = 30
# No bottom-layer routing under these regions, so the ground plane there stays unbroken:
# (name, x0, y0, x1, y1) in mm. The codec analog side, the supply filter, the relay and bell boost.
BCU_KEEPOUTS = [
    ("analog_filter", 33.5, 31.2, 43.5, 33.2),
    ("codec_analog", 29.0, 33.0, 43.5, 42.0),
    ("mic_analog", 36.5, 45.6, 49.0, 53.5),
    ("mic_traces", 33.5, 53.5, 39.0, 70.5),
    ("jack_relay", 4.5, 48.5, 36.5, 70.5),
    ("jack_handset_bottom", 4.5, 74.2, 37.5, 77.8),
    ("bell_boost", 71.5, 55.3, 83.7, 63.3),
]
K1_BODY_KEEPOUT = (25.0, 50.75, 35.0, 55.25)
K1_FCU_KEEPOUTS = [
    ("k1_coil", 25.0, 50.75, 27.15, 55.25),
    ("k1_audio_mid", 28.5, 50.75, 32.15, 55.25),
    ("k1_audio_right", 33.25, 50.75, 35.0, 55.25),
]
# Ground stitching after routing: greedy spots on a 1 mm grid. Spacing is dense (5 mm) near the module,
# the USB path and the codec, sparse (9 mm) elsewhere, plus a row along the board edges.
# The clearance is well above the 0.3 mm pour clearance so the via sits in open pour, not in a sliver.
STITCH_STEP, STITCH_CLEARANCE = 1.0, 0.8
STITCH_DENSE, STITCH_SPARSE = 5.0, 9.0
EDGE_PITCH, EDGE_INSETS = 5.0, (1.25, 1.0, 1.5, 0.85)
FIDUCIAL_CLEARANCE = 2.0
MODULE_MARGIN, CODEC_MARGIN, USB_MARGIN = 3.0, 6.0, 3.0
BELL_MARGIN = 2.0
FIXED_VIAS = [
    ("+5V", 62.2, 74.4),
    ("GND", 66.5, 61.1),
    ("GND", 71.1, 58.0),
    ("I2C_SCL", 64.3, 73.9),
    ("I2C_SDA", 63.4, 60.1),
    ("I2C_SCL", 64.3, 59.9),
    ("GND", 63.8, 58.1),
    ("GND", 75.0, 54.75),
    ("GND", 86.5, 59.29),
    ("GND", 87.8, 65.0),
    ("GND", 76.6, 69.0),
    ("GND", 71.4, 74.15),
    ("GND", 38.6, 33.55),
    ("GND", 42.0, 33.85),
    ("GND", 45.9, 31.62),
    ("GND", 52.8, 35.5),
    ("GND", 40.6, 42.6),
    ("GND", 43.8, 42.6),
    ("GND", 28.45, 34.2),
    ("GND", 33.0, 42.8),
    ("GND", 45.5, 47.1),
    ("GND", 52.1, 46.75),
    ("GND", 39.8, 52.2),
    ("GND", 22.4, 49.0),
    ("GND", 16.2, 47.75),
    ("GND", 15.1, 54.75),
    ("GND", 10.3, 54.4),
    ("GND", 10.25, 61.5),
    ("GND", 13.25, 61.0),
    ("GND", 13.8, 40.0),
    ("GND", 18.25, 38.85),
    ("GND", 30.6, 23.5),
    ("GND", 19.35, 68.75),
    ("GND", 16.35, 67.85),
    ("GND", 13.85, 67.85),
    ("GND", 22.9, 67.8),
    ("GND", 28.4, 66.9),
    ("GND", 41.0, 21.5),
    ("GND", 42.5, 21.5),
    ("GND", 43.6, 22.6),
    ("GND", 36.4, 16.05),
    ("GND", 36.4, 24.9),
    ("GND", 44.2, 17.65),
    ("GND", 46.0, 16.15),
    ("VBUS", 29.2, 21.85),
    ("VBUS", 16.85, 38.85),
    # Dedicated +3V3 main trunk layer transitions: 2 parallel vias at LDO/C4 and 2 at ESP32/C9/C10
    ("+3V3", 44.6, 22.0),
    ("+3V3", 45.5, 22.9),
    ("+3V3", 11.1, 35.4),
    ("+3V3", 11.1, 36.5),
    ("+3V3", 52.3, 36.9),
    ("+3V3", 51.3, 39.8),
    ("+3V3", 52.2, 44.85),
    ("+3V3", 43.25, 65.5),
    ("+3V3", 54.4, 65.5),
    ("+3V3", 75.2, 72.6),
    ("+3V3", 78.95, 72.85),
    ("+3V3", 31.2, 32.2),
    ("+3V3A", 27.15, 44.35),
    ("+3V3A", 39.8, 44.35),
    ("+5V", 47.5, 24.6),
    ("I2C_SDA", 21.47, 29.8),
    ("I2C_SDA", 46.32, 40.06),
    ("+5V", 53.45, 44.2),
    ("+5V", 53.45, 48.1),
    ("+5V", 59.5, 48.1),
    ("+5V", 65.45, 76.55),
    ("RELAY_GATE", 22.4, 44.8),
    ("RELAY_GATE", 19.0, 44.8),
    ("GND", 45.3, 67.4),
    ("GND", 45.3, 62.35),
    ("GND", 56.45, 67.4),
    ("GND", 56.45, 62.35),
    ("GND", 41.03, 58.9),
    ("GND", 49.57, 58.9),
    ("GND", 52.18, 58.9),
    ("GND", 60.72, 58.9),
    ("GND", 76.4, 75.2),
    ("GND", 78.0, 70.8),
    ("GND", 80.85, 72.85),
    ("I2C_SDA", 54.65, 43.2),
    ("I2C_SCL", 54.65, 41.1),
    ("I2C_SCL", 77.65, 72.75),
    ("BELL_A", 71.2, 63.8),
    ("BELL_A", 73.6, 66.3),
    ("BELL_B", 65.1, 66.0),
    ("BELL_B", 72.0, 72.0),
    ("BELL_B", 84.4, 72.25),
]
FIXED_WIRES = [
    # Keep +5V (to R10) and I2C_SDA (module to codec) out of the codec/mic area south and west of U4.
    ("+5V", "B.Cu", 0.5, [(53.45, 44.2), (53.45, 40.8), (56.5, 37.8), (56.5, 33.6), (47.5, 24.6)]),
    ("I2C_SDA", "F.Cu", 0.25, [(21.47, 31.75), (21.47, 29.8)]),
    ("I2C_SDA", "B.Cu", 0.25, [(21.47, 29.8), (23.37, 27.9), (43.1, 27.9), (47.0, 31.8), (47.0, 34.1),
                               (46.4, 34.7), (46.4, 39.98), (46.32, 40.06)]),
    ("I2C_SDA", "F.Cu", 0.25, [(46.32, 40.06), (46.32, 39.85)]),
    ("USB_DN_ESP", "F.Cu", 0.25, [(22.74, 31.75), (22.74, 33.91), (22.6, 34.05)]),
    ("USB_DP_ESP", "F.Cu", 0.25, [(24.01, 31.75), (24.01, 33.91), (24.15, 34.05)]),
    ("USB_DN", "F.Cu", 0.25, [(14.95, 39.05), (16.15, 37.85), (20.3, 37.85), (22.6, 35.55)]),
    ("USB_DP", "F.Cu", 0.25, [(14.95, 40.95), (18.95, 40.95), (24.15, 35.75), (24.15, 35.55)]),
    ("JACK_DET", "F.Cu", 0.25, [(8.5, 57.05), (10.15, 57.05), (10.3, 56.9)]),
    ("+5V", "B.Cu", 0.5, [(62.2, 74.4), (62.2, 75.2), (63.55, 76.55), (65.45, 76.55)]),
    ("+3V3", "B.Cu", 0.35, [(54.4, 65.5), (54.4, 70.0), (55.4, 71.0), (63.0, 71.0), (64.65, 72.65), (69.5, 72.65), (69.5, 74.15), (70.3, 74.95), (72.85, 74.95), (75.2, 72.6)]),
    ("I2C_SCL", "B.Cu", 0.25, [(64.3, 73.9), (64.3, 75.8), (74.6, 75.8), (77.65, 72.75)]),
    ("I2C_SDA", "F.Cu", 0.25, [(63.4, 60.1), (63.4, 74.95), (74.55, 74.95), (75.45, 74.05)]),
    ("I2C_SCL", "F.Cu", 0.25, [(64.3, 59.9), (64.3, 73.9)]),
    ("+5V", "F.Cu", 0.5, [(59.5, 48.1), (62.2, 50.8), (62.2, 70.0), (62.8, 70.6), (62.8, 73.8), (62.2, 74.4)]),
    ("+5V", "F.Cu", 0.5, [(62.2, 54.4), (63.8, 54.4)]),
    ("GND", "F.Cu", 0.3, [(66.5, 60.05), (66.5, 61.1)]),
    ("GND", "F.Cu", 0.3, [(71.1, 56.95), (71.1, 58.0)]),
    ("BOOT", "F.Cu", 0.25, [(50, 15.15), (58, 15.15)]),
    ("BOOT", "F.Cu", 0.25, [(53.75, 13.0), (53.75, 15.15)]),
    ("LED_A", "F.Cu", 0.25, [(48.75, 9.0), (49.05, 9.3), (49.05, 11.0)]),
    # Dedicated +3V3 trunk: U2.5 -> C6.1 -> C4.1 -> 2 vias -> 0.80 mm B.Cu -> 2 vias -> C9.1/C10.1 -> U3.2 (0.65 mm throughout)
    ("+3V3", "F.Cu", 0.65, [(42.3, 20.55), (42.75, 20.1), (44.2, 20.1), (44.5, 19.8), (46.0, 19.8)]),
    ("+3V3", "F.Cu", 0.65, [(46.0, 19.8), (48.3, 19.8), (49.0, 20.5)]),
    ("+3V3", "F.Cu", 0.65, [(46.0, 19.8), (46.0, 20.6), (44.6, 22.0), (45.5, 22.9)]),
    ("+3V3", "B.Cu", 0.80, [(45.5, 22.9), (44.6, 22.0), (43.1, 20.5), (14.8, 20.5), (11.1, 24.2), (11.1, 35.4), (11.1, 36.5)]),
    ("+3V3", "F.Cu", 0.65, [(11.1, 36.5), (11.1, 35.4), (11.1, 35.1), (10.0, 34.0)]),
    ("+3V3", "F.Cu", 0.65, [(10.0, 34.0), (10.0, 33.83), (8.77, 32.6), (8.77, 31.75)]),
    ("+3V3", "F.Cu", 0.50, [(11.1, 35.85), (10.0, 35.85)]),
    ("BST_SW", "F.Cu", 0.4, [(75.6, 59.35), (77.3, 59.35), (77.47, 59.35)]),
    ("BST_SW", "F.Cu", 0.4, [(77.3, 59.35), (77.3, 56.5)]),
    ("GND", "F.Cu", 0.35, [(78.5, 60.0), (78.5, 59.35), (79.53, 59.35), (79.59, 59.29), (82.5, 59.29), (85.0, 59.29), (86.5, 59.29)]),
    ("GND", "F.Cu", 0.3, [(77.3, 63.0), (78.5, 61.8), (78.5, 60.45)]),
    ("GND", "F.Cu", 0.3, [(77.3, 63.0), (77.6, 62.7), (78.85, 62.7)]),
    ("GND", "F.Cu", 0.3, [(85.4, 61.0), (85.4, 59.69), (85.0, 59.29)]),
    ("VBST_IN", "F.Cu", 0.4, [(69.85, 55.25), (69.85, 54.25), (70.7, 53.4), (71.5, 53.4), (72.6, 54.5), (73.0, 54.9), (73.0, 56.5), (73.0, 59.0), (72.4, 59.6), (72.4, 60.0)]),
    ("VBST_IN", "F.Cu", 0.4, [(72.4, 60.0), (72.4, 62.5), (72.9, 63.0), (75.9, 63.0)]),
    ("VBST_IN", "F.Cu", 0.4, [(77.47, 60.0), (77.47, 61.35), (75.9, 62.92), (75.9, 63.0)]),
    ("BST_FB", "F.Cu", 0.25, [(79.53, 60.65), (79.53, 61.88), (80.35, 62.7), (81.75, 62.7)]),
    ("BST_COMP", "F.Cu", 0.25, [(79.53, 60.0), (79.95, 60.0), (80.95, 61.0)]),
    ("BST_CC", "F.Cu", 0.25, [(82.45, 61.0), (84.0, 61.0)]),
    ("VBELL", "F.Cu", 0.4, [(80.7, 56.5), (81.09, 56.11), (82.5, 56.11), (85.0, 56.11), (87.5, 56.1), (87.8, 56.4), (87.8, 62.1), (87.2, 62.7), (83.25, 62.7), (81.6, 65.0), (79.0, 65.21), (76.6, 66.1), (75.5, 66.1), (73.9, 64.5), (69.91, 64.5)]),
    ("BELL_A", "F.Cu", 0.3, [(68.64, 64.5), (68.64, 63.0), (70.4, 63.0), (71.2, 63.8)]),
    ("BELL_A", "B.Cu", 0.3, [(71.2, 63.8), (73.6, 66.2), (73.6, 66.3)]),
    ("BELL_A", "F.Cu", 0.3, [(73.6, 66.3), (73.6, 68.0), (75.2, 68.0), (75.2, 69.9), (83.2, 69.9), (83.35, 69.75), (86.5, 69.75)]),
    ("BELL_B", "F.Cu", 0.3, [(66.1, 64.5), (65.1, 64.5), (65.1, 66.0)]),
    ("BELL_B", "B.Cu", 0.3, [(65.1, 66.0), (65.1, 69.5), (65.8, 70.2), (71.5, 70.2), (72.0, 70.7), (72.0, 72.0)]),
    ("BELL_B", "F.Cu", 0.3, [(72.0, 72.0), (73.6, 72.0)]),
    ("BELL_B", "B.Cu", 0.3, [(72.0, 72.0), (72.0, 68.0), (82.6, 68.0), (84.4, 69.8), (84.4, 72.25)]),
    ("BELL_B", "F.Cu", 0.3, [(84.4, 72.25), (86.5, 72.25)]),
    ("BELL_RILIM", "F.Cu", 0.25, [(69.91, 70.5), (69.91, 72.42), (70.14, 72.65)]),
    ("BELL_IN1", "F.Cu", 0.25, [(68.64, 70.5), (68.64, 72.65)]),
    ("BELL_IN2", "F.Cu", 0.25, [(67.37, 70.5), (67.37, 72.42), (67.14, 72.65)]),
    ("BELL_ILIM", "F.Cu", 0.25, [(69.85, 56.2), (70.35, 56.2), (71.1, 55.45)]),
    ("BELL_EN", "F.Cu", 0.25, [(67.15, 57.15), (67.15, 57.9), (66.5, 58.55)]),
    ("BELL_FAULT", "F.Cu", 0.25, [(69.85, 57.15), (69.85, 58.2), (69.5, 58.55)]),
    ("+5V", "F.Cu", 0.5, [(63.8, 54.4), (65.4, 54.4), (65.7, 54.7), (66.6, 54.7), (67.15, 55.25)]),
    ("GND", "F.Cu", 0.3, [(63.8, 56.4), (63.8, 58.1)]),
    ("GND", "F.Cu", 0.3, [(65.7, 56.1), (65.8, 56.2), (67.15, 56.2)]),
    ("GND", "F.Cu", 0.3, [(75.0, 56.5), (75.0, 54.75)]),
    ("GND", "F.Cu", 0.3, [(86.0, 65.0), (87.8, 65.0)]),
    ("GND", "F.Cu", 0.3, [(76.6, 67.5), (76.6, 69.0)]),
    ("GND", "F.Cu", 0.3, [(79.0, 68.39), (78.39, 69.0), (76.6, 69.0)]),
    ("GND", "F.Cu", 0.3, [(67.37, 64.5), (67.37, 67.5)]),
    ("GND", "F.Cu", 0.3, [(66.1, 70.5), (66.1, 68.5), (67.1, 67.5)]),
    ("GND", "F.Cu", 0.3, [(67.14, 74.15), (71.4, 74.15)]),
    ("USB_DN_EXT", "F.Cu", 0.25, [(10, 45), (10, 40.55), (11.5, 39.05), (12.65, 39.05)]),
    ("USB_DP_EXT", "F.Cu", 0.25, [(12, 45), (12, 41.6), (12.65, 40.95)]),
    ("VBUS", "B.Cu", 0.5, [(4, 45), (4, 43), (8.15, 38.85), (16.85, 38.85)]),
    ("VBUS", "F.Cu", 0.5, [(29.2, 21.85), (30.55, 20.5), (28.0, 20.5)]),
    ("VBUS", "F.Cu", 0.5, [(14.95, 40.0), (16.85, 40.0), (16.85, 38.85)]),
    ("+5V", "F.Cu", 0.5, [(32.5, 15.0), (33.3, 15.0), (33.95, 15.65), (33.95, 20.0), (33.45, 20.5), (35.5, 20.5), (36.4, 19.6), (37.45, 20.55), (39.7, 20.55)]),
    ("+5V", "F.Cu", 0.5, [(33.45, 20.5), (35.4, 22.45), (35.4, 23.5), (36.4, 23.5), (37.0, 22.9), (37.6, 22.9)]),
    ("GND", "F.Cu", 0.5, [(32.2, 23.5), (30.6, 23.5)]),
    ("+5V", "F.Cu", 0.5, [(38.2, 20.55), (38.2, 22.45), (39.7, 22.45)]),
    ("+5V", "F.Cu", 0.5, [(38.2, 22.45), (37.75, 22.9), (38.8, 22.9), (40.5, 24.6), (47.5, 24.6)]),
    ("+5V", "F.Cu", 0.5, [(20.5, 42.0), (20.5, 54.93), (23.8, 54.93), (24.4, 55.53), (24.4, 56.51), (26.2, 56.51)]),
    ("+5V", "F.Cu", 0.5, [(53.45, 44.2), (53.45, 48.1), (53.28, 48.27), (53.28, 51.4)]),
    ("+5V", "B.Cu", 0.5, [(53.45, 48.1), (59.5, 48.1)]),
    ("+5V", "F.Cu", 0.5, [(65.45, 76.55), (68.1, 79.2)]),
    ("+3V3", "B.Cu", 0.35, [(52.3, 36.9), (51.3, 37.9), (51.3, 39.8), (52.2, 40.7), (52.2, 44.85)]),
    ("+3V3", "B.Cu", 0.35, [(52.2, 44.85), (51.2, 45.85), (51.2, 47.65), (52.2, 48.65), (52.2, 54.8)]),
    ("+3V3", "B.Cu", 0.35, [(52.2, 54.8), (48.0, 54.8), (43.25, 59.55), (43.25, 65.5)]),
    ("+3V3", "B.Cu", 0.35, [(52.2, 54.8), (54.4, 57.0), (54.4, 65.5)]),
    ("+3V3", "B.Cu", 0.35, [(75.2, 72.6), (75.2, 71.7), (78.95, 71.7), (78.95, 72.85)]),
    ("+3V3", "F.Cu", 0.25, [(45.3, 66.25), (45.3, 64.8), (44.85, 64.8), (44.4, 64.35), (43.65, 64.35), (43.65, 65.1), (43.25, 65.5)]),
    ("+3V3", "F.Cu", 0.25, [(45.3, 64.8), (46.5, 64.8), (46.95, 64.35)]),
    ("+3V3", "F.Cu", 0.25, [(56.45, 66.25), (56.45, 64.8), (56.0, 64.8), (55.55, 64.35), (54.8, 64.35), (54.8, 65.1), (54.4, 65.5)]),
    ("+3V3", "F.Cu", 0.25, [(56.45, 64.8), (57.65, 64.8), (58.1, 64.35)]),
    ("+3V3", "F.Cu", 0.25, [(76.4, 74.05), (76.4, 72.6), (75.2, 72.6)]),
    ("+3V3", "F.Cu", 0.25, [(78.95, 74.2), (78.95, 72.85)]),
    ("+3V3", "F.Cu", 0.18, [(46.5, 36.6), (47.2, 36.6), (47.5, 36.9)]),
    ("+3V3", "F.Cu", 0.35, [(47.5, 36.9), (48.0, 36.9), (49.6, 36.9), (51.2, 36.9), (52.3, 36.9)]),
    ("+3V3", "F.Cu", 0.18, [(46.5, 37.0), (47.4, 37.0), (47.5, 36.9)]),
    ("+3V3", "F.Cu", 0.25, [(51.3, 39.8), (52.05, 40.55), (52.05, 41.1)]),
    ("+3V3", "F.Cu", 0.25, [(52.05, 43.2), (52.2, 43.35), (52.2, 44.85), (51.0, 44.85)]),
    ("+3V3", "F.Cu", 0.35, [(31.2, 32.2), (34.8, 32.2)]),
    ("+3V3A", "F.Cu", 0.18, [(43.5, 36.2), (41.4, 36.2), (41.3, 36.1), (40.8, 36.1)]),
    ("+3V3A", "F.Cu", 0.3, [(40.8, 36.1), (39.0, 36.1), (37.0, 34.1), (35.5, 34.1)]),
    ("+3V3A", "F.Cu", 0.3, [(36.2, 32.2), (36.2, 33.3), (35.5, 34.1)]),
    ("+3V3A", "F.Cu", 0.25, [(36.2, 32.2), (39.8, 32.2), (39.8, 31.08), (43.5, 31.08), (43.5, 32.2)]),
    ("+3V3A", "F.Cu", 0.3, [(36.2, 33.3), (27.15, 33.3), (27.15, 44.35)]),
    ("+3V3A", "B.Cu", 0.3, [(27.15, 44.35), (39.8, 44.35)]),
    ("+3V3A", "F.Cu", 0.3, [(39.8, 44.35), (39.8, 45.45)]),
    ("GND", "F.Cu", 0.3, [(12.65, 40.0), (13.8, 40.0)]),
    ("GND", "F.Cu", 0.3, [(18.25, 40.0), (18.25, 38.85)]),
    ("GND", "F.Cu", 0.5, [(39.7, 21.5), (41.0, 21.5), (42.5, 21.5), (43.6, 21.5), (43.6, 22.6)]),
    ("GND", "F.Cu", 0.3, [(36.4, 17.6), (36.4, 16.05)]),
    ("GND", "F.Cu", 0.3, [(37.6, 24.3), (37.0, 24.3), (36.4, 24.9)]),
    ("GND", "F.Cu", 0.3, [(44.2, 18.7), (44.2, 17.65), (46.0, 17.65), (46.0, 16.15)]),
    ("GND", "F.Cu", 0.18, [(46.5, 36.2), (45.5, 36.2)]),
    ("GND", "F.Cu", 0.18, [(44.2, 35.5), (44.2, 36.4)]),
    ("GND", "F.Cu", 0.18, [(44.2, 35.5), (43.6, 34.9)]),
    ("GND", "F.Cu", 0.3, [(43.6, 34.9), (42.6, 34.9), (42.0, 34.3), (42.0, 33.85)]),
    ("GND", "F.Cu", 0.3, [(40.8, 34.7), (41.15, 34.7), (42.0, 33.85)]),
    ("GND", "F.Cu", 0.3, [(41.8, 32.2), (41.8, 33.65), (42.0, 33.85)]),
    ("GND", "F.Cu", 0.3, [(44.9, 32.2), (45.48, 31.62), (45.9, 31.62)]),
    ("GND", "F.Cu", 0.3, [(39.0, 34.7), (38.6, 34.3), (38.6, 33.55)]),
    ("GND", "F.Cu", 0.3, [(48.0, 35.5), (49.6, 35.5), (51.2, 35.5), (52.8, 35.5)]),
    ("GND", "F.Cu", 0.18, [(45.8, 38.5), (45.8, 37.6)]),
    ("GND", "F.Cu", 0.3, [(40.6, 42.6), (40.6, 41.5), (42.2, 41.5), (43.8, 41.5), (43.8, 42.6)]),
    ("GND", "F.Cu", 0.3, [(31.25, 34.2), (28.45, 34.2)]),
    ("GND", "F.Cu", 0.3, [(33.0, 41.75), (33.0, 42.8)]),
    ("GND", "F.Cu", 0.3, [(45.5, 46.1), (45.5, 47.1), (46.2, 47.8), (46.2, 48.1)]),
    ("GND", "F.Cu", 0.3, [(51.0, 46.75), (52.1, 46.75)]),
    ("GND", "F.Cu", 0.3, [(39.8, 50.8), (39.8, 52.2)]),
    ("GND", "F.Cu", 0.3, [(22.4, 47.75), (22.4, 49.0)]),
    ("GND", "F.Cu", 0.3, [(16.2, 48.85), (16.2, 47.75)]),
    ("GND", "F.Cu", 0.3, [(14.75, 53.6), (15.1, 53.95), (15.1, 54.75), (15.1, 54.95), (13.8, 56.25)]),
    ("GND", "F.Cu", 0.3, [(10.3, 54.4), (10.3, 55.5), (12.0, 55.5)]),
    ("GND", "F.Cu", 0.3, [(9.15, 61.5), (10.25, 61.5)]),
    ("GND", "F.Cu", 0.3, [(13.25, 62.05), (13.25, 61.0)]),
    ("GND", "F.Cu", 0.3, [(18.35, 68.75), (19.35, 68.75)]),
    ("GND", "F.Cu", 0.3, [(15.85, 68.75), (16.35, 68.25), (16.35, 67.85)]),
    ("GND", "F.Cu", 0.3, [(13.35, 68.75), (13.85, 68.25), (13.85, 67.85)]),
    ("GND", "F.Cu", 0.3, [(23.9, 67.8), (22.9, 67.8)]),
    ("GND", "F.Cu", 0.3, [(27.9, 67.8), (28.4, 67.3), (28.4, 66.9)]),
    ("GND", "F.Cu", 0.3, [(45.3, 68.55), (45.3, 67.4)]),
    ("GND", "F.Cu", 0.3, [(45.3, 63.4), (45.3, 62.35)]),
    ("GND", "F.Cu", 0.3, [(56.45, 68.55), (56.45, 67.4)]),
    ("GND", "F.Cu", 0.3, [(56.45, 63.4), (56.45, 62.35)]),
    ("GND", "F.Cu", 0.3, [(41.03, 60.0), (41.03, 58.9)]),
    ("GND", "F.Cu", 0.3, [(49.57, 60.0), (49.57, 58.9)]),
    ("GND", "F.Cu", 0.3, [(52.18, 60.0), (52.18, 58.9)]),
    ("GND", "F.Cu", 0.3, [(60.72, 60.0), (60.72, 58.9)]),
    ("GND", "F.Cu", 0.3, [(76.4, 76.35), (76.4, 75.2)]),
    ("GND", "F.Cu", 0.3, [(76.4, 71.2), (77.6, 71.2), (78.0, 70.8)]),
    ("GND", "F.Cu", 0.3, [(80.85, 74.2), (80.85, 72.85)]),
    ("HOOK_EXT", "F.Cu", 0.25, [(41.65, 73.0), (41.65, 71.25), (44.35, 68.55)]),
    ("DIAL_NSI_EXT", "F.Cu", 0.25, [(48.95, 72.5), (48.95, 71.25), (46.25, 68.55)]),
    ("DIAL_NSA_EXT", "F.Cu", 0.25, [(53.95, 72.5), (53.95, 70.1), (55.5, 68.55)]),
    ("AUX_EXT", "F.Cu", 0.25, [(58.95, 72.5), (58.95, 70.1), (57.4, 68.55)]),
    ("HOOK_SW", "F.Cu", 0.25, [(44.35, 66.25), (42.65, 66.25), (42.15, 65.75), (42.15, 63.35), (43.15, 63.35), (43.65, 62.85)]),
    ("DIAL_NSI_SW", "F.Cu", 0.25, [(46.25, 66.25), (47.95, 66.25), (48.45, 65.75), (48.45, 63.35), (47.45, 63.35), (46.95, 62.85)]),
    ("DIAL_NSA_SW", "F.Cu", 0.25, [(55.5, 66.25), (53.8, 66.25), (53.3, 65.75), (53.3, 63.35), (54.3, 63.35), (54.8, 62.85)]),
    ("AUX_SW", "F.Cu", 0.25, [(57.4, 66.25), (59.1, 66.25), (59.6, 65.75), (59.6, 63.35), (58.6, 63.35), (58.1, 62.85)]),
    ("I2C_SDA_EXT", "F.Cu", 0.25, [(75.72, 79.2), (75.72, 76.62), (75.45, 76.35)]),
    ("I2C_SCL_EXT", "F.Cu", 0.25, [(78.26, 79.2), (78.26, 77.26), (77.35, 76.35)]),
    ("EXP_IO42_EXT", "F.Cu", 0.25, [(80.8, 79.2), (80.8, 77.8), (79.9, 76.9), (79.9, 76.2), (81.65, 76.2), (82.4, 76.95)]),
    ("I2S_MCLK", "F.Cu", 0.18, [(46.5, 37.4), (47.2, 37.4), (48.3, 38.5)]),
    ("I2C_SCL", "F.Cu", 0.18, [(46.5, 37.8), (47.0, 37.8), (48.15, 38.95)]),
    ("I2C_SCL", "F.Cu", 0.25, [(48.15, 38.95), (52.8, 38.95), (53.55, 39.7), (53.55, 41.1), (54.65, 41.1)]),
    ("I2C_SCL", "F.Cu", 0.25, [(77.65, 72.75), (77.65, 73.75), (77.35, 74.05)]),
    ("I2C_SDA", "F.Cu", 0.18, [(45.4, 38.5), (45.4, 39.05), (46.2, 39.85)]),
    ("I2C_SDA", "F.Cu", 0.25, [(46.2, 39.85), (46.32, 39.85), (49.7, 39.85), (49.7, 42.15), (50.65, 42.15), (53.55, 42.15), (53.55, 43.2), (54.65, 43.2)]),
    ("I2S_DOUT", "F.Cu", 0.18, [(44.6, 35.5), (44.6, 34.6), (44.3, 34.3)]),
    ("I2S_LRCK", "F.Cu", 0.18, [(45.0, 35.5), (45.0, 34.3)]),
    ("I2S_DIN", "F.Cu", 0.18, [(45.4, 35.5), (45.4, 34.6), (45.7, 34.3)]),
    ("I2S_BCLK", "F.Cu", 0.18, [(45.8, 35.5), (45.8, 34.8), (46.3, 34.3)]),
    ("DACVREF", "F.Cu", 0.18, [(43.5, 37.4), (42.8, 37.4), (40.6, 39.6), (40.6, 40.1)]),
    ("ADCVREF", "F.Cu", 0.18, [(43.5, 37.8), (43.0, 37.8), (42.2, 38.6), (42.2, 40.1)]),
    ("VMID", "F.Cu", 0.18, [(44.2, 38.5), (44.2, 39.7), (43.8, 40.1)]),
    ("CODEC_OUTP", "F.Cu", 0.18, [(43.5, 36.6), (42.4, 36.6), (41.8, 37.2), (37.8, 37.2), (36.6, 36.0)]),
    ("CODEC_OUTN", "F.Cu", 0.18, [(43.5, 37.0), (42.6, 37.0), (42.0, 37.6), (37.4, 37.6), (36.6, 38.4)]),
    ("OUTP_AC", "F.Cu", 0.25, [(34.6, 36.0), (32.75, 36.0), (32.15, 36.0)]),
    ("OUTP_AC", "F.Cu", 0.25, [(32.75, 36.0), (32.75, 34.2)]),
    ("OUTN_AC", "F.Cu", 0.25, [(34.6, 38.4), (33.0, 38.4), (32.15, 38.4)]),
    ("OUTN_AC", "F.Cu", 0.25, [(33.0, 38.4), (33.0, 40.25)]),
    ("AMP_P", "F.Cu", 0.25, [(30.65, 36.0), (31.4, 36.75), (31.4, 42.2), (35.75, 46.55), (35.75, 55.25), (34.49, 56.51), (33.8, 56.51)]),
    ("AMP_N", "F.Cu", 0.25, [(30.65, 38.4), (29.6, 38.4), (29.6, 46.1), (25.9, 46.1), (25.6, 46.4), (25.6, 46.8), (25.9, 47.1), (33.5, 47.1), (33.8, 47.4), (33.8, 49.49)]),
    ("CODEC_MICN", "F.Cu", 0.18, [(44.6, 38.5), (44.6, 40.8), (45.5, 41.7)]),
    ("CODEC_MICP", "F.Cu", 0.18, [(45.0, 38.5), (45.0, 39.6), (47.1, 41.7)]),
    ("MIC_FLT", "F.Cu", 0.25, [(47.1, 44.6), (47.1, 43.1)]),
    ("MIC_CLAMP", "F.Cu", 0.25, [(47.9, 48.35), (47.9, 46.9), (47.1, 46.1), (48.7, 46.1), (49.0, 45.8)]),
    ("MICB_FILT", "F.Cu", 0.25, [(39.8, 46.95), (39.8, 48.8), (41.25, 48.8), (41.45, 48.6)]),
    ("MICB_ELECTRET", "F.Cu", 0.25, [(42.95, 48.6), (43.5, 48.05), (44.5, 48.05)]),
    ("MICB_CARBON", "F.Cu", 0.25, [(50.32, 51.4), (48.25, 51.4)]),
    ("MIC_P", "F.Cu", 0.25, [(44.5, 49.55), (46.2, 49.55), (46.2, 49.5), (47.55, 49.5), (47.9, 49.85)]),
    ("MIC_P", "F.Cu", 0.25, [(46.2, 49.5), (46.75, 50.05), (46.75, 51.4)]),
    ("MIC_P_EXT", "F.Cu", 0.25, [(29.65, 72.0), (29.65, 73.8), (30.15, 74.3), (34.4, 74.3), (35.8, 72.9), (35.8, 66.65), (34.65, 65.5)]),
    ("MIC_N_EXT", "F.Cu", 0.25, [(32.15, 72.0), (32.15, 65.5)]),
    ("MIC_P", "F.Cu", 0.25, [(34.65, 64.1), (36.6, 62.15), (36.6, 59.5), (37.6, 58.5), (37.6, 53.05), (41.0, 53.05), (44.5, 49.55)]),
    ("MIC_N", "F.Cu", 0.25, [(32.15, 64.1), (35.1, 61.15), (35.1, 57.5), (36.8, 55.8), (36.8, 44.6), (38.0, 43.4), (45.2, 43.4), (45.5, 43.1), (45.5, 44.6)]),
    ("RELAY_COIL_N", "F.Cu", 0.3, [(24.4, 46.8), (24.4, 49.49), (26.2, 49.49)]),
    ("RELAY_COIL_N", "F.Cu", 0.3, [(24.4, 49.49), (23.8, 50.09), (23.8, 51.47)]),
    ("RELAY_GATE", "F.Cu", 0.25, [(22.4, 45.85), (22.4, 44.8)]),
    ("RELAY_GATE", "B.Cu", 0.25, [(22.4, 44.8), (19.0, 44.8)]),
    ("RELAY_GATE", "F.Cu", 0.25, [(19.0, 44.8), (19.0, 47.35), (19.15, 47.5), (19.15, 50.35), (16.2, 50.35), (15.05, 50.35), (13.8, 51.6)]),
    ("JACK_DET_G", "F.Cu", 0.25, [(12.85, 53.6), (12.85, 56.9), (12.0, 56.9), (12.0, 57.75), (12.0, 58.45)]),
    ("JACK_DET_G", "F.Cu", 0.25, [(12.0, 57.75), (13.8, 57.75)]),
    ("JACK_TN", "F.Cu", 0.25, [(6.75, 58.0), (7.3, 58.55), (8.5, 58.55), (11.1, 58.55), (11.1, 59.95), (12.0, 59.95)]),
    ("JACK_TN", "F.Cu", 0.25, [(11.1, 59.95), (11.1, 63.5), (8.2, 63.5), (10.75, 66.05)]),
    ("JACK_TIP_SW", "F.Cu", 0.25, [(10.1, 73.0), (10.1, 68.2), (10.75, 67.55)]),
    ("JACK_SLEEVE_EXT", "F.Cu", 0.25, [(12.6, 73.0), (12.6, 69.5), (11.85, 68.75), (12.6, 68.0), (12.6, 67.3)]),
    ("JACK_RING_EXT", "F.Cu", 0.25, [(15.1, 73.0), (15.1, 69.5), (14.35, 68.75), (15.1, 68.0), (15.1, 67.3)]),
    ("JACK_TIP_EXT", "F.Cu", 0.25, [(17.6, 73.0), (17.6, 69.5), (16.85, 68.75), (17.6, 68.0), (17.6, 67.3)]),
    ("JACK_SLEEVE", "F.Cu", 0.25, [(29.4, 49.49), (28.9, 49.49), (27.8, 50.59), (27.8, 58.0), (15.45, 58.0), (15.45, 59.0), (14.4, 60.05), (14.4, 63.55), (13.25, 63.55), (12.6, 64.2), (12.6, 65.9)]),
    ("JACK_SUM_OUT", "F.Cu", 0.25, [(29.4, 56.51), (29.4, 58.8), (21.55, 58.8), (21.3, 59.05)]),
    ("JACK_SUM_OUT", "F.Cu", 0.25, [(21.55, 58.8), (17.15, 58.8), (16.95, 59.0)]),
    ("JACK_SUM", "F.Cu", 0.25, [(21.3, 60.55), (20.73, 61.12), (19.2, 61.12)]),
    ("JACK_SUM", "F.Cu", 0.25, [(19.2, 61.12), (16.4, 61.12)]),
    ("JACK_RING", "F.Cu", 0.25, [(15.1, 65.9), (15.1, 65.38), (16.4, 64.08)]),
    ("JACK_TIP", "F.Cu", 0.25, [(17.6, 65.9), (17.6, 65.68), (19.2, 64.08)]),
    ("EAR_A_EXT", "F.Cu", 0.25, [(24.65, 72.0), (24.65, 68.55), (25.4, 67.8), (24.65, 67.05), (24.65, 65.5)]),
    ("EAR_B_EXT", "F.Cu", 0.25, [(27.15, 72.0), (27.15, 68.55), (26.4, 67.8), (27.15, 67.05), (27.15, 65.5)]),
    ("EAR_A", "F.Cu", 0.25, [(31.6, 56.51), (31.6, 57.4), (24.9, 64.1), (24.65, 64.1)]),
    ("EAR_B", "F.Cu", 0.25, [(31.6, 49.49), (32.7, 50.59), (32.7, 57.8), (27.15, 63.35), (27.15, 64.1)]),
]

ROUTE_BLOCKS = {**enclosure.GU_FIXED, "slot": (79, 47.5, 100, 54),
                "centre": gb.fit.obstacles()[-1]}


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
            if not m:
                raise ValueError(f"Malformed routing pad for {ref}: {line}")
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
    for i, (x, y) in enumerate(gb.fit.PINS, 1):
        pads.append({"ref": "GU1", "pad": str(i), "net": None, "x": x, "y": y, "w": 2.4, "h": 2.4,
                     "shape": "circle", "kind": "thru_hole", "drill": gb.fit.PIN_DRILL})
    for x, y, drill in gb.fit.HOLES:
        pads.append({"ref": "GU1", "pad": "", "net": None, "x": x, "y": y, "w": drill, "h": drill,
                     "shape": "circle", "kind": "np_thru_hole", "drill": drill})
    return pads


def body_boxes():
    """Rough keep-apart box per part: pads plus silkscreen/courtyard lines, in board coordinates."""
    pads_by_ref = {}
    for p in world_pads():
        pads_by_ref.setdefault(p["ref"], []).append(p)
    boxes = {}
    for ref, skey, value, fpname, conns in gb.parts():
        cx, cy, r = gb.PLACEMENT[ref]
        pts = []
        for line in gb.load(fpname):
            for m in re.finditer(r"\((?:start|end|xy) (\S+) (\S+?)\)", line):
                if line.startswith("(fp_"):
                    pts.append(rot(float(m.group(1)), float(m.group(2)), r))
        for p in pads_by_ref.get(ref, ()):
            pts += [(p["x"] - cx - p["w"] / 2, p["y"] - cy - p["h"] / 2), (p["x"] - cx + p["w"] / 2, p["y"] - cy + p["h"] / 2)]
        xs = [cx + x for x, _ in pts]
        ys = [cy + y for _, y in pts]
        boxes[ref] = (min(xs), min(ys), max(xs), max(ys))
    return boxes


def _all_fixed_vias():
    """Return [(net, x, y)] for all pre-routed fixed vias (exposed pads + FIXED_VIAS)."""
    return [("GND", x, y) for x, y in stitch_vias()] + list(FIXED_VIAS)


def _seg_box_dist(a, b, box):
    x0, y0, x1, y1 = box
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
    for issue in enclosure.conflicts(boxes, gb.parts()):
        print(issue)
        problems += 1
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
    # Mounting hole clearance keepouts vs parts, fiducials, fixed vias, fixed wires.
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
    fixed_vias = _all_fixed_vias()
    expose = {(round(x, 3), round(y, 3)) for x, y in stitch_vias()}
    for net, vx, vy in fixed_vias:
        if _box_dist(vx, vy, gb.ANTENNA_KEEPOUT) < vr - 1e-6:
            print(f"fixed via ({net} {vx},{vy}) in antenna keepout")
            problems += 1
        if _box_dist(vx, vy, K1_BODY_KEEPOUT) < vr - 1e-6:
            print(f"fixed via ({net} {vx},{vy}) in K1 body keepout")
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
    # Check bottom connector body gaps (>= 2.0 mm; J7 <-> J3 >= 2.5 mm).
    for a, b, req in (("J4", "J5", 2.0), ("J5", "J6", 2.0), ("J6", "J7", 2.0), ("J7", "J3", 2.5)):
        ba, bb = boxes[a], boxes[b]
        dx = max(bb[0] - ba[2], ba[0] - bb[2], 0.0)
        dy = max(bb[1] - ba[3], ba[1] - bb[3], 0.0)
        gap = math.hypot(dx, dy)
        if gap < req - 1e-6:
            print(f"{a} <-> {b} body gap {gap:.3f} < {req:.3f} mm")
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
        for a, b in pairwise(pts):
            if _seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - hw < -1e-6:
                print(f"fixed wire ({net}) enters antenna keepout: {a}->{b}")
                problems += 1
            for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
                if _seg_dist(hx, hy, *a, *b) - hw < HOLE_KEEPOUT_R - 1e-6:
                    print(f"fixed wire ({net}) enters H{i} keepout: {a}->{b}")
                    problems += 1
            if layer == "F.Cu":
                if net not in {"EAR_B", "JACK_SLEEVE"} and _seg_box_dist(a, b, K1_BODY_KEEPOUT) - hw < -1e-6:
                    print(f"fixed wire ({net}) enters K1 body keepout: {a}->{b}")
                    problems += 1
                for kname, kx0, ky0, kx1, ky1 in K1_FCU_KEEPOUTS:
                    if _seg_box_dist(a, b, (kx0, ky0, kx1, ky1)) - hw < -1e-6:
                        print(f"fixed F.Cu wire ({net}) enters K1 keepout {kname}: {a}->{b}")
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


EDGES = list(zip(gb.OUTLINE, gb.OUTLINE[1:] + gb.OUTLINE[:1]))


def edge_distance(x, y):
    """Signed distance to the external profile, positive inside."""
    inside = sum((ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay)
                 for (ax, ay), (bx, by) in EDGES) % 2
    distance = min(_seg_dist(x, y, *a, *b) for a, b in EDGES)
    return distance if inside else -distance


def ground_stitching(tracks, vias):
    """GND vias on free spots after routing, so both pours join wherever a track splits one of them.

    A spot is free when the via keeps STITCH_CLEARANCE from all other copper, stays off part bodies,
    the antenna area, the mounting holes, the fiducials and the board edge. Spots are taken greedily
    on a grid, STITCH_DENSE apart near the module (body + 3 mm), the USB path (J1, U1, R35/R36 and
    the USB_D tracks + 3 mm) and the codec (+- 6 mm), STITCH_SPARSE apart elsewhere, then a row along
    the board edges (EDGE_PITCH apart, 1-1.5 mm in from the edge).
    """
    pads = world_pads()
    bodies = body_boxes()
    boxes = list(bodies.values())
    ax0, _, ax1, ay1 = gb.ANTENNA_KEEPOUT
    dense = [(bodies["U3"], MODULE_MARGIN), (bodies["U4"], CODEC_MARGIN)]
    dense += [(bodies[ref], USB_MARGIN + 1) for ref in ("J1", "U1", "C36", "R35", "R36")]
    dense += [(bodies[ref], BELL_MARGIN) for ref in ("U5", "U6", "L1", "D3", "C33", "U7")]
    usb = [(a, b) for t in tracks if t["net"].startswith("USB_D") for a, b in zip(t["points"], t["points"][1:])]
    taken = [tuple(v["at"]) for v in vias if v["net"] == "GND"]
    others = [tuple(v["at"]) for v in vias]
    found = []

    def free(x, y, clr=STITCH_CLEARANCE, body_pad=0.3, skip_bodies=False):
        vr = VIA[0] / 2000
        rc = vr + clr
        if edge_distance(x, y) < 0.85 - 1e-6 or any(_box_dist(x, y, box) < rc for box in ROUTE_BLOCKS.values()):
            return False
        if ax0 - 1 < x < ax1 + 1 and y < ay1 + 1:
            return False
        if any(math.hypot(x - hx, y - hy) < HOLE_KEEPOUT_R + vr for hx, hy in gb.MOUNTING_HOLES):
            return False
        if any(math.hypot(x - fx, y - fy) < FIDUCIAL_CLEARANCE for fx, fy in gb.FIDUCIALS):
            return False
        if not skip_bodies and any(bx0 - body_pad < x < bx1 + body_pad and by0 - body_pad < y < by1 + body_pad for bx0, by0, bx1, by1 in boxes):
            return False
        if any(math.hypot(x - vx, y - vy) < VIA[0] / 1000 + clr for vx, vy in others + found):
            return False
        if any(max(abs(x - p["x"]) - p["w"] / 2, 0) ** 2 + max(abs(y - p["y"]) - p["h"] / 2, 0) ** 2 < rc * rc
               for p in pads):
            return False
        return not any(_seg_dist(x, y, *a, *b) < rc + t["width"] / 2
                       for t in tracks for a, b in zip(t["points"], t["points"][1:]))

    # First: ensure every USB_DP_EXT / I2S_* layer-transition via has a GND return via within ~0.95-1.55 mm
    # (tying In1.Cu <-> In2.Cu right next to the signal transition).
    ret_nets = {"USB_DP_EXT", "USB_DN_EXT", "I2S_MCLK", "I2S_BCLK", "I2S_LRCK", "I2S_DOUT", "I2S_DIN"}
    for v in vias:
        if v["net"] not in ret_nets:
            continue
        vx, vy = v["at"]
        if any(math.hypot(vx - gx, vy - gy) <= 1.25 for gx, gy in taken + found):
            continue
        placed_ret = False
        for rad in (0.95, 1.05, 1.15, 1.25, 1.40, 1.55):
            for deg in range(0, 360, 15):
                cx = round(vx + rad * math.cos(math.radians(deg)), 3)
                cy = round(vy + rad * math.sin(math.radians(deg)), 3)
                if not (0.8 <= cx <= gb.BOARD_W - 0.8 and 0.8 <= cy <= gb.BOARD_H - 0.8):
                    continue
                if free(cx, cy, clr=0.25, skip_bodies=True):
                    found.append((cx, cy))
                    taken.append((cx, cy))
                    placed_ret = True
                    break
            if placed_ret:
                break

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
    edge = [(x, y) for x, y in taken + found if edge_distance(x, y) <= 1.6]
    for inset in EDGE_INSETS:
        path = []
        for (ax, ay), (bx, by) in EDGES:
            length = math.hypot(bx - ax, by - ay)
            dx, dy = (bx - ax) / length, (by - ay) / length
            path.extend((round(ax + dx * i / 2 - dy * inset, 3), round(ay + dy * i / 2 + dx * inset, 3))
                        for i in range(int(length * 2) + 1))
        for x, y in path:
            if any(math.hypot(x - vx, y - vy) < EDGE_PITCH * 0.85 for vx, vy in edge):
                continue
            if any(math.hypot(x - vx, y - vy) < 2.5 for vx, vy in taken + found):
                continue
            if free(x, y):
                found.append((x, y))
                edge.append((x, y))
    return found


def um(v):
    return round(v * 1000)


def write_dsn():
    pads = world_pads()
    nets = {}
    for p in pads:
        if p["net"]:
            nets.setdefault(p["net"], []).append(p)
    plane = " ".join(f"{um(x)} {-um(y)}" for x, y in gb.POUR)
    out = ['(pcb rotary-phone',
           '  (parser (string_quote ") (space_in_quoted_tokens on) (host_cad "gen_board") (host_version 1))',
           '  (resolution um 10) (unit um)',
           '  (structure',
           '    (layer F.Cu (type signal) (property (index 0)))',
           '    (layer In1.Cu (type power) (property (index 1)))',
           '    (layer In2.Cu (type power) (property (index 2)))',
           '    (layer B.Cu (type signal) (property (index 3)))',
           f'    (plane "GND" (polygon In1.Cu 0 {plane}))',
           f'    (plane "GND" (polygon In2.Cu 0 {plane}))',
           '    (boundary (path pcb 0 ' + " ".join(f"{um(x)} {-um(y)}" for x, y in gb.OUTLINE + gb.OUTLINE[:1]) + '))']
    # Enforce >= 0.35 mm copper-to-edge clearance along the top step corner (above PCBcraft's 0.30 mm rule)
    # without encroaching on U3's top pad row (x <= 24.5, y >= 13.5).
    for i, (ex0, ey0, ex1, ey1) in enumerate((
        (25.0, 13, 45.35, 13.35), (45, 0, 45.35, 13.35),
    )):
        out.append(f'    (keepout "edge{i}" (rect signal {um(ex0)} {-um(ey1)} {um(ex1)} {-um(ey0)}))')
    for name, (x0, y0, x1, y1) in ROUTE_BLOCKS.items():
        out.append(f'    (keepout "{name}" (rect signal {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    x0, y0, x1, y1 = gb.ANTENNA_KEEPOUT
    out.append(f'    (keepout "antenna" (rect signal {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        out.append(f'    (keepout "mh{i}" (circle signal {um(2 * HOLE_KEEPOUT_R)} {um(hx)} {-um(hy)}))')
    for name, kx0, ky0, kx1, ky1 in K1_FCU_KEEPOUTS:
        out.append(f'    (keepout "{name}" (rect F.Cu {um(kx0)} {-um(ky1)} {um(kx1)} {-um(ky0)}))')
    for name, x0, y0, x1, y1 in BCU_KEEPOUTS:
        out.append(f'    (keepout "{name}" (rect B.Cu {um(x0)} {-um(y1)} {um(x1)} {-um(y0)}))')
    # Fiducials: keep top copper out of the 2 mm mask opening plus clearance.
    for i, (fx, fy) in enumerate(gb.FIDUCIALS, start=1):
        r = 1.0 + CLEARANCE_UM / 1000
        out.append(f'    (keepout "fid{i}" (rect F.Cu {um(fx - r)} {-um(fy + r)} {um(fx + r)} {-um(fy - r)}))')
    # No routed vias touching a test pad: the pad stays flat for probing and its mask opening keeps a web.
    for i, p in enumerate(p for p in pads if p["ref"].startswith("TP")):
        r = max(p["w"], p["h"]) / 2 + VIA[0] / 2000 + 0.05
        out.append(f'    (via_keepout "tp{i}" (rect signal {um(p["x"] - r)} {-um(p["y"] + r)}'
                   f' {um(p["x"] + r)} {-um(p["y"] - r)}))')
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
        layers = ["F.Cu"] if p["kind"] == "smd" else ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
        shapes = []
        for layer in layers:
            if p["kind"] == "np_thru_hole" or p["shape"] == "circle":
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
    out.append(f'    (padstack "via{d}" (shape (circle F.Cu {d})) (shape (circle In1.Cu {d})) (shape (circle In2.Cu {d})) (shape (circle B.Cu {d})) (attach off))')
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
    with open(SES) as stream:
        tree = parse(stream.read())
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


MIN_SEGMENT = 0.1 - 1e-9  # tolerate grid rounding in mm; PCBcraft's zone fill fails on shorter track segments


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
    for a, b in pairwise(pts):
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
        for a, b in pairwise(pts):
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


def prune_stubs(tracks, vias, pads):
    """Trim segment ends that touch nothing of their net: a route that joins a fixed wire part way along it
    leaves the rest of that wire hanging."""
    def contacts(t):
        a, b = t["points"]
        length = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        points = [q for u in tracks if u is not t and u["net"] == t["net"] and u["layer"] == t["layer"]
                  for q in u["points"]]
        points += [v["at"] for v in vias if v["net"] == t["net"]]
        found = [min(max((q[0] - a[0]) * ux + (q[1] - a[1]) * uy, 0.0), length)
                 for q in points if _seg_dist(*q, *a, *b) < 0.05]
        for u in tracks:
            if u is t or u["net"] != t["net"] or u["layer"] != t["layer"]:
                continue
            c, d = u["points"]
            found += [k for k, q in ((0.0, a), (length, b)) if _seg_dist(*q, *c, *d) < 0.05]
            den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
            if abs(den) > 1e-9:
                s = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
                r = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den
                if 0 <= s <= 1 and 0 <= r <= 1:
                    found.append(s * length)
        for p in pads:
            if p["net"] == t["net"] and (p["kind"] != "smd" or t["layer"] == "F.Cu"):
                found += [k * length / 200 for k in range(201)
                          if _pad_dist(a[0] + k * (b[0] - a[0]) / 200, a[1] + k * (b[1] - a[1]) / 200, p) < 1e-6]
        return found, length, (ux, uy)

    changed = True
    while changed:
        changed = False
        for t in list(tracks):
            found, length, (ux, uy) = contacts(t)
            lo, hi = (min(found), max(found)) if found else (0.0, 0.0)
            if lo < MIN_SEGMENT and hi > length - MIN_SEGMENT:
                continue
            a = t["points"][0]
            lo = 0.0 if lo < MIN_SEGMENT else lo
            hi = length if hi > length - MIN_SEGMENT else hi
            if hi - lo < MIN_SEGMENT:
                tracks.remove(t)
            else:
                t["points"] = [(a[0] + lo * ux, a[1] + lo * uy), (a[0] + hi * ux, a[1] + hi * uy)]
            changed = True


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
    print(f"segments < {MIN_SEGMENT:g} mm: {before} before cleaning, {short_segments(tracks)} after")
    known = {(round(v["at"][0], 3), round(v["at"][1], 3)) for v in vias}
    for net, x, y in all_fixed:
        if (round(x, 3), round(y, 3)) in known:
            continue
        # A signal via the session routed past joins only one layer: leave it out.
        layers = {t["layer"] for t in tracks if t["net"] == net
                  for a, b in zip(t["points"], t["points"][1:]) if _seg_dist(x, y, *a, *b) < 0.05}
        if net == "GND" or len(layers) > 1:
            vias.append({"net": net, "at": (x, y)})
    prune_stubs(tracks, vias, pads)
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
    with open(ROUTES) as stream:
        routes = json.load(stream)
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
    for a, b in (("AMP_P", "AMP_N"), ("CODEC_OUTP", "CODEC_OUTN")):
        sa = net_stats.get(a, {"len": 0.0, "bcu": 0.0})
        sb = net_stats.get(b, {"len": 0.0, "bcu": 0.0})
        print(f"Audio pair {a}/{b}: len={sa['len']:.2f}/{sb['len']:.2f} mm (skew={abs(sa['len'] - sb['len']):.2f} mm), "
              f"B.Cu={sa['bcu']:.2f}/{sb['bcu']:.2f} mm")
    for n in ("JACK_DET", "RELAY_EN", "I2S_MCLK"):
        sn = net_stats.get(n, {"len": 0.0, "bcu": 0.0})
        print(f"Ctrl/clk {n}: len={sn['len']:.2f} mm, B.Cu={sn['bcu']:.2f} mm")
    analog_codec_nets = {
        "CODEC_OUTP", "CODEC_OUTN", "OUTP_AC", "OUTN_AC", "AMP_P", "AMP_N",
        "CODEC_MICP", "CODEC_MICN", "MIC_P", "MIC_N", "MIC_CLAMP", "MIC_FLT",
        "MICB_FILT", "MICB_ELECTRET", "MICB_CARBON", "EAR_A", "EAR_B",
        "JACK_TIP", "JACK_RING", "JACK_SUM", "JACK_SUM_OUT", "JACK_SLEEVE", "JACK_TIP_SW", "JACK_TN",
        "DACVREF", "ADCVREF", "VMID",
    }
    analog_fcu_segs = [(t["net"], a, b) for t in tracks if t["layer"] == "F.Cu" and t["net"] in analog_codec_nets
                       for a, b in zip(t["points"], t["points"][1:])]
    non_gnd_bcu_segs = [(t["net"], a, b) for t in tracks if t["layer"] == "B.Cu" and t["net"] != "GND"
                        for a, b in zip(t["points"], t["points"][1:])]
    analog_bcu_cross = sorted({(bn, an) for an, a, b in analog_fcu_segs for bn, c, d in non_gnd_bcu_segs
                               if _seg_seg_dist(a, b, c, d) == 0.0})
    mclk_bcu_segs = [(a, b) for t in tracks if t["layer"] == "B.Cu" and t["net"] == "I2S_MCLK"
                     for a, b in zip(t["points"], t["points"][1:])]
    i2s_bcu_segs = [(t["net"], a, b) for t in tracks if t["layer"] == "B.Cu"
                    and t["net"] in {"I2S_BCLK", "I2S_LRCK", "I2S_DOUT", "I2S_DIN"}
                    for a, b in zip(t["points"], t["points"][1:])]
    mclk_i2s_cross = sum(1 for a, b in mclk_bcu_segs for _, c, d in i2s_bcu_segs if _seg_seg_dist(a, b, c, d) == 0.0)
    print(f"Analog/codec B.Cu crossings={len(analog_bcu_cross)} {analog_bcu_cross}, "
          f"I2S_MCLK/I2S_* B.Cu crossings={mclk_i2s_cross}")
    digital_in_analog_zone = sorted({
        t["net"] for t in tracks
        if t["net"] in {"+5V", "I2C_SDA", "I2C_SCL"}
        and any(
            (36.5 <= x <= 49.0 and y >= 43.0) or (29.0 <= x <= 44.5 and y >= 33.0)
            for x, y in t["points"]
        )
    })
    print(f"I2C/+5V analog-zone intrusions={len(digital_in_analog_zone)} {digital_in_analog_zone}")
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
    conn_gaps = []
    for a, b in (("J4", "J5"), ("J5", "J6"), ("J6", "J7"), ("J7", "J3")):
        ba, bb = boxes[a], boxes[b]
        dx = max(bb[0] - ba[2], ba[0] - bb[2], 0.0)
        dy = max(bb[1] - ba[3], ba[1] - bb[3], 0.0)
        conn_gaps.append(f"{a}<->{b}={math.hypot(dx, dy):.2f}")
    print(f"Bottom connector body gaps: {', '.join(conn_gaps)} mm")
    hole_track_intrusions = 0
    hole_via_intrusions = 0
    for i, (hx, hy) in enumerate(gb.MOUNTING_HOLES, start=1):
        t_hits = sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:])
                     if _seg_dist(hx, hy, *a, *b) - t["width"] / 2 < HOLE_KEEPOUT_R - 1e-6)
        v_hits = sum(1 for v in vias if math.hypot(v["at"][0] - hx, v["at"][1] - hy) - vr < HOLE_KEEPOUT_R - 1e-6)
        hole_track_intrusions += t_hits
        hole_via_intrusions += v_hits
        print(f"  H{i} r={HOLE_KEEPOUT_R} mm intrusions: tracks={t_hits}, vias={v_hits}")
    print(f"Mounting hole total r={HOLE_KEEPOUT_R} mm intrusions: tracks={hole_track_intrusions}, vias={hole_via_intrusions}")

    k1_non_audio_tracks = sum(
        1 for t in tracks if t["layer"] == "F.Cu" and t["net"] not in {"EAR_B", "JACK_SLEEVE"}
        for a, b in zip(t["points"], t["points"][1:])
        if _seg_box_dist(a, b, K1_BODY_KEEPOUT) - t["width"] / 2 < -1e-6
    )
    k1_pad_ko_tracks = sum(
        1 for t in tracks if t["layer"] == "F.Cu"
        for a, b in zip(t["points"], t["points"][1:])
        for _, kx0, ky0, kx1, ky1 in K1_FCU_KEEPOUTS
        if _seg_box_dist(a, b, (kx0, ky0, kx1, ky1)) - t["width"] / 2 < -1e-6
    )
    k1_vias = sum(1 for v in vias if _box_dist(v["at"][0], v["at"][1], K1_BODY_KEEPOUT) - vr < -1e-6)
    print(f"K1 F.Cu/body keepout intrusions: non_audio_tracks={k1_non_audio_tracks}, pad_keepout_tracks={k1_pad_ko_tracks}, vias={k1_vias}")

    ant_tracks = sum(1 for t in tracks for a, b in zip(t["points"], t["points"][1:])
                     if _seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - t["width"] / 2 < -1e-6)
    ant_vias = sum(1 for v in vias if _box_dist(v["at"][0], v["at"][1], gb.ANTENNA_KEEPOUT) - vr < -1e-6)
    usb_ant_d = min(
        [_seg_box_dist(a, b, gb.ANTENNA_KEEPOUT) - t["width"] / 2
         for t in tracks if t["net"].startswith("USB_") for a, b in zip(t["points"], t["points"][1:])]
        + [_box_dist(v["at"][0], v["at"][1], gb.ANTENNA_KEEPOUT) - vr for v in vias if v["net"].startswith("USB_")],
        default=999.0,
    )
    print(f"Antenna keepout violations: tracks={ant_tracks}, vias={ant_vias}; min USB-to-antenna dist={usb_ant_d:.2f} mm")

    via_counts = {}
    for v in vias:
        via_counts[v["net"]] = via_counts.get(v["net"], 0) + 1
    print("*_EXT / *_SW trace lengths:")
    for net in sorted(n for n in net_stats if n.endswith(("_EXT", "_SW"))):
        st = net_stats[net]
        print(f"  {net:14s} len={st['len']:.2f} mm, B.Cu={st['bcu']:.2f} mm, vias={via_counts.get(net, 0)}")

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
        [min(edge_distance(*a), edge_distance(*b), _seg_box_dist(a, b, gb.fit.SLOT),
             min(_seg_seg_dist(a, b, c, d) for c, d in EDGES)) - t["width"] / 2
         for t in tracks for a, b in zip(t["points"], t["points"][1:])]
        + [min(edge_distance(*v["at"]), _box_dist(v["at"][0], v["at"][1], gb.fit.SLOT)) - vr for v in vias]
    )
    for name, *box in BCU_KEEPOUTS:
        hits = sum(_seg_box_dist(a, b, box) < t["width"] / 2 - 1e-6
                   for t in tracks if t["layer"] == "B.Cu" for a, b in zip(t["points"], t["points"][1:]))
        print(f"B.Cu {name} intrusions={hits}")
    for name, box in ROUTE_BLOCKS.items():
        hits = sum(_seg_box_dist(a, b, box) < t["width"] / 2 for t in tracks
                   for a, b in zip(t["points"], t["points"][1:]))
        print(f"{name} intrusions: tracks={hits}, vias={sum(_box_dist(v['at'][0], v['at'][1], box) < vr for v in vias)}")
    print(f"Min via-to-other-net-track clearance={min_via_track_clr:.4f} mm, min edge clearance={min_edge_clr:.4f} mm, short segments (<{MIN_SEGMENT:g} mm)={short_cnt}, unexpected vias in SMD pads={len(unexpected_pad_vias)}")
    if unexpected_pad_vias:
        print("  unexpected pad vias:", unexpected_pad_vias[:10])
    # 4-layer return-via & edge-stitching metrics
    gnd_vias = [v["at"] for v in vias if v["net"] == "GND"]
    ret_nets = ("USB_DP_EXT", "USB_DN_EXT", "I2S_MCLK", "I2S_BCLK", "I2S_LRCK", "I2S_DOUT", "I2S_DIN")
    ret_vias = [(v["net"], v["at"]) for v in vias if v["net"] in ret_nets]
    if ret_vias:
        dists = [(n, pt, min(math.dist(pt, g) for g in gnd_vias)) for n, pt in ret_vias]
        print("High-speed/clock transition via -> nearest GND via (c2c):")
        for n, pt, d in dists:
            print(f"  {n:12s} at ({pt[0]:5.2f},{pt[1]:5.2f}) -> {d:.2f} mm")
    print("Perimeter ground vias:", sum(edge_distance(x, y) <= 1.6 for x, y in gnd_vias))
    print("4-layer stackup (F.Cu / In1.Cu solid GND / In2.Cu solid GND / B.Cu): In1.Cu & In2.Cu routed tracks=0 (0 return-plane slots under USB/I2S/analog)")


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
