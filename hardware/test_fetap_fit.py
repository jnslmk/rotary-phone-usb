"""Run from hardware with python3 -m unittest test_fetap_fit."""

import json
import unittest
from itertools import combinations, pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

import autoroute as router
import enclosure
import fetap_fit as fit
import gen_board as board


class FitTest(unittest.TestCase):
    def test_artifacts(self):
        path = Path(board.gs.OUT) / "rotary-phone-fetap-fit.kicad_pcb"
        with TemporaryDirectory() as tmp, patch.object(board.gs, "OUT", tmp):
            generated, _ = board.build(fetap=True)
            self.assertEqual(Path(generated).read_bytes(), path.read_bytes())
        self.assertEqual(
            Path(__file__).with_name("fetap-fit.svg").read_text(), fit.template()
        )
        pcb = router.parse(path.read_text())
        self.assertEqual(len(list(router.find(pcb, "gr_line"))), len(fit.OUTLINE))
        self.assertEqual(len(list(router.find(pcb, "gr_rect"))), 1)
        (gu,) = [fp for fp in router.find(pcb, "footprint") if fp[1] == "FeTAp:GU"]
        pads = list(router.find(gu, "pad"))
        self.assertEqual([p[2] for p in pads], ["thru_hole"] * 8 + ["np_thru_hole"] * 3)
        self.assertEqual(
            [tuple(map(float, next(iter(router.find(p, "at")))[1:3])) for p in pads[8:]],
            [(x, y) for x, y, _ in fit.HOLES],
        )
        self.assertEqual(fit.HOLES[0][1], fit.HOLES[1][1])
        self.assertFalse(any(list(router.find(p, "net")) for p in pads))
        self.assertFalse(list(router.find(pcb, "segment")))
        with self.assertRaises(ValueError):
            board.build(fetap=True, include_routes=True)

    def test_spare_strip(self):
        svg = ElementTree.fromstring(fit.template())
        marks = svg.findall(".//{*}g[@id='switch']/{*}circle")
        self.assertEqual(
            [
                (float(c.attrib["cx"]), float(c.attrib["cy"]), 2 * float(c.attrib["r"]))
                for c in marks
            ],
            [(x, y, fit.PIN_DRILL) for x, y in fit.PINS] + fit.HOLES,
        )
        (copy,) = svg.findall(".//{*}use")
        self.assertEqual(copy.attrib, {"href": "#switch"})

    def test_clearances(self):
        with (
            patch.object(board, "PLACEMENT", board.TRIAL_PLACEMENT),
            patch.object(board, "parts", return_value=list(board.trial_parts())),
            patch.object(board, "MOUNTING_HOLES", []),
        ):
            boxes = router.body_boxes()
            pads = router.world_pads()
        for (ref, box), (other, second) in combinations(boxes.items(), 2):
            self.assertEqual(board._rect_overlap(box, second), 0, (ref, other))
        for ref, box in boxes.items():
            for obstacle in fit.obstacles():
                self.assertEqual(board._rect_overlap(box, obstacle), 0, (ref, obstacle))
            for x, y in fit.FIDUCIALS:
                self.assertGreater(router._box_dist(x, y, box), 1, ref)
            # All components lie within the rectangular portion left of the bevel.
            self.assertGreaterEqual(box[0], -0.5 if ref == "J1" else 0, ref)
            self.assertLessEqual(box[2], 102, ref)
            self.assertGreaterEqual(box[1], 0, ref)
            self.assertLessEqual(box[3], 82, ref)
        for p in pads:
            x, y, w, h = p["x"], p["y"], p["w"] / 2, p["h"] / 2
            self.assertEqual(
                board._rect_overlap((x - w, y - h, x + w, y + h), fit.ANTENNA), 0, p
            )

    def test_routed_mechanics(self):
        path = Path(board.gs.OUT) / "rotary-phone.kicad_pcb"
        pcb = router.parse(path.read_text())
        trial = router.parse(path.with_name("rotary-phone-fetap-fit.kicad_pcb").read_text())
        for item in ("gr_line", "gr_rect"):
            self.assertEqual(list(router.find(pcb, item)), list(router.find(trial, item)))
        (gu,) = [fp for fp in router.find(pcb, "footprint") if fp[1] == "FeTAp:GU"]
        ox, oy = map(float, next(router.find(gu, "at"))[1:3])
        actual = []
        for pad in router.find(gu, "pad"):
            self.assertFalse(list(router.find(pad, "net")))
            x, y = map(float, next(router.find(pad, "at"))[1:3])
            actual.append((round(ox + x, 4), round(oy + y, 4), float(next(router.find(pad, "drill"))[1])))
        self.assertEqual(actual, [(x, y, fit.PIN_DRILL) for x, y in fit.PINS] + fit.HOLES)

    def test_hanger(self):
        boxes = router.body_boxes()
        self.assertEqual(list(enclosure.conflicts(boxes, board.parts())), [])
        for ref, area in [("U3", enclosure.GU_FIXED["left_ear"]), ("TP5", enclosure.ARM),
                          ("J1", (1, 15, 15, 20))]:
            self.assertTrue(list(enclosure.conflicts({**boxes, ref: area}, board.parts())))
        routes = json.loads(Path(router.ROUTES).read_text())
        for area in router.ROUTE_BLOCKS.values():
            for track in routes["tracks"]:
                for a, b in pairwise(track["points"]):
                    self.assertGreaterEqual(router._seg_box_dist(a, b, area), track["width"] / 2)
            for via in routes["vias"]:
                self.assertGreaterEqual(router._box_dist(via["at"][0], via["at"][1], area), router.VIA[0] / 2000)

    def test_panel_usb(self):
        pins = [p for p in router.world_pads() if p["ref"] == "J1"]
        self.assertEqual([p["net"] for p in sorted(pins, key=lambda p: p["pad"])],
                         ["GND", "USB_DP_EXT", "USB_DN_EXT", None, None, "VBUS"])
        self.assertEqual([p["x"] for p in pins], [14, 12, 10, 8, 6, 4])
        self.assertFalse({"R1", "R2"} & {r for r, *_ in board.parts()})

    def test_native_board(self):
        (path,) = Path(__file__).parent.glob("pcbcraft/boards/*/board.json")
        native = json.loads(path.read_text())
        loops = [
            [(p["x_nm"] / 1e6, p["y_nm"] / 1e6) for p in item["points"]]
            for item in native["graphics"]["items"] if item.get("closed")
        ]
        x, y, u, v = fit.SLOT
        self.assertIn(fit.OUTLINE, loops)
        self.assertIn([(x, y), (u, y), (u, v), (x, v)], loops)
        (gu,) = [fp for fp in native["footprints"] if fp.get("board_reference") == "GU1"]
        self.assertFalse(gu["mapping"])
        self.assertEqual(gu["unconnected_pads"], list("12345678"))
