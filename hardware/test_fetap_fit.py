"""Run from hardware with python3 -m unittest test_fetap_fit."""

import unittest
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

import autoroute as router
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
            patch.object(board, "PLACEMENT", fit.placement(board.PLACEMENT)),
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
