---
name: pcb-layout-checklist
description: Assess the rotary-phone PCB (2-layer, ESP32-S3 module, ES8311 codec, USB-C, relay) against a sourced 45-item layout and DFM checklist. Use after changing placement, routing, stitching or parts, before ordering from JLCPCB, or when asked whether the board follows PCB/routing best practice.
---

# PCB layout checklist

[checklist.md](checklist.md) holds 45 items in sections A–K. It also has three settled decisions:
- **D1:** the bottom layer is a near-solid GND plane.
- **D2:** 2 layers are adequate for this design.
- **D3:** the codec uses one ground, not split.

Each item cites Espressif, TI, ADI, ST, Omron or JLCPCB, or is tagged **(judgment)**. Treat D1–D3 as decided. Reopen one only with new evidence, such as a prototype that shows noise.

## Workflow

1. **Load the current design.** Placement is in `hardware/gen_board.py` (`PLACEMENT`, `ANTENNA_KEEPOUT`, `FIDUCIALS`) and parts are in `hardware/gen_schematic.py`. Routes are in `hardware/routes.json`. Routing rules are in `hardware/autoroute.py`: `LAYER_COSTS`, `BCU_KEEPOUTS`, the stitching constants and `MIN_SEGMENT`.

2. **Measure each item; do not eyeball it.** Write small scripts that import `autoroute` and `gen_board` and use `world_pads()`, `body_boxes()`, `stitch_vias()` and `routes.json`. Measure:
   - bottom-layer track length share (target: a few percent, jumpers ≤10 mm);
   - bottom pour connectivity;
   - vias inside pads (only the intended exposed-pad vias of U3/U4 may be there);
   - clearances (≥0.2 mm);
   - track widths (≥0.15 mm);
   - copper in `ANTENNA_KEEPOUT` (none allowed);
   - decoupling-cap distance to its pin;
   - USB pair length and how much of it runs on B.Cu.

   Run `python autoroute.py check` from `hardware/`.

3. **Classify every item** as one of:
   - **OK**: meets the item, with the measured number;
   - **Fixed**: changed now, with the commit;
   - **Accepted**: deviates, with the reason and the risk;
   - **Open**: needs a decision the user must make, such as enclosure antenna clearance (D19) or the board outline.

   Report all 45 items, not only failures.

4. **Fix failures in the generators.** Change `gen_schematic.py`, `gen_board.py` or `autoroute.py`; never hand-edit generated files. Then regenerate, re-route if routing changed, re-import into `hardware/pcbcraft/`, and confirm PCBcraft's design check is 0 after a save and reload. See the README section "Placement and routing" for the commands.

## Accepted deviations on record (2026-12-01)

Re-check these only if the related design changes:
- **B8:** +3V3 is 0.3 mm wide, not 0.635 mm, because the tracks reach the codec's 0.4 mm-pitch pins.
- **C13:** about 40 mm of the USB pair runs on B.Cu. Forcing it onto F.Cu left connections unrouted. Full speed only.
- **A4:** the edge stitching row is complete only along the top edge.
- **A6:** not every signal via has a GND via beside it.
- **H38:** there are vias in the U3/U4 exposed pads. Order with tented vias.
- **G33:** the dial/hook RC filters sit 11–15 mm from the JST connectors.
- **J43:** parts sit close to the edge, so JLCPCB adds edge rails.

Open items for the user:
- **D19:** the enclosure must give the antenna ≥15 mm clearance.
- **G31:** confirm the 100 nF capacitor at the USBLC6 VBUS pin.

## Gotchas

- PCBcraft zone fill fails on track segments shorter than 0.1 mm. `MIN_SEGMENT` in `autoroute.py` removes them, so keep it.
- Freerouting is nondeterministic. A run sometimes leaves 1–2 connections unrouted, so re-run until it reports 0 incomplete connections.
- `routing-preview.png` does not draw the GND pours. Judge plane integrity from a pour computation, not from the picture.
