---
name: pcb-layout-checklist
description: Assess the rotary-phone PCB (4-layer JLC04161H-7628, ESP32-S3 module, ES8311 codec, USB-C, relay) against a sourced 45-item layout and DFM checklist. Use after changing placement, routing, stitching or parts, before ordering from JLCPCB, or when asked whether the board follows PCB/routing best practice.
---

# PCB layout checklist

[checklist.md](checklist.md) holds 45 items in sections A–K. It also has three settled decisions:
- **D1 / D2:** 4-layer JLCPCB `JLC04161H-7628` (`1.6 mm`: `F.Cu` Sig / `In1.Cu` 100 % solid GND / `In2.Cu` 100 % solid GND / `B.Cu` Sig+GND), eliminating all return-plane slots under USB, I2S, codec analog, LDO, module, and boost.
- **D3:** the codec uses one ground, not split.

Each item cites Espressif, TI, ADI, ST, Omron or JLCPCB, or is tagged **(judgment)**. Treat D1–D3 as decided. Reopen one only with new evidence, such as a prototype that shows noise.

## Workflow

1. **Load the current design.** Placement is in `hardware/gen_board.py` (`PLACEMENT`, `ANTENNA_KEEPOUT`, `FIDUCIALS`, `J1_SHELL_KEEPOUT`) and parts are in `hardware/gen_schematic.py`. Routes are in `hardware/routes.json`. Routing rules are in `hardware/autoroute.py`: `LAYER_COSTS`, `BCU_KEEPOUTS`, `K1_FCU_KEEPOUTS`, `FIXED_WIRES`, `FIXED_VIAS`, the stitching constants and `MIN_SEGMENT`.

2. **Measure each item; do not eyeball it.** Run `python3 autoroute.py check && python3 autoroute.py audit` from `hardware/`, and write small scripts that import `autoroute` and `gen_board` (using `world_pads()`, `body_boxes()`, `vias_over_smd_pads()`, `routes.json`, `bom.csv`, and `jlcpcb-bom.csv`) to verify any additional geometric metrics:
   - bottom-layer track length share and connected `B.Cu` runs (`> 10 mm`), plus `BCU_KEEPOUTS` violations (`0`);
   - bottom pour connectivity;
   - vias inside pads (zero, including the exposed GND pads of `U3.41`/`U4.21`/`U6.7`/`U7.9`);
   - clearances (`≥ 0.2 mm`);
   - track widths (`≥ 0.15 mm`);
   - copper in `ANTENNA_KEEPOUT`, `H1–H4 r=3.5 mm`, `J1` shell `F.Cu`, and `K1` keepouts (none allowed);
   - decoupling-cap distance to its pin;
   - USB pair length, skew, and `B.Cu` share/crossings.

3. **Classify every item** as one of:
   - **OK**: meets the item, with the measured number;
   - **Fixed**: changed now, with the commit;
   - **Accepted**: deviates, with the reason and the risk;
   - **Open**: needs a decision the user must make, such as enclosure antenna clearance (`D19`) or the mechanical outline (`D17`).

   Report all 45 items, not only failures.

4. **Fix failures in the generators.** Change `gen_schematic.py`, `gen_board.py` or `autoroute.py`; never hand-edit generated files. Then regenerate, re-route if routing changed, re-import into `hardware/pcbcraft/`, and confirm that all three ground zones refill and PCBcraft reports no electrical or copper clearance findings after save and reload. Review silkscreen clearances against the manufacturer’s rule. See the README section "Placement and routing" for the commands.

For the routed FeTAp board, see the current layout summary in [checklist.md](checklist.md#fetap-791-1-routed-board).

## Historical rectangular-board baseline

- **Schematic & BOM:** `158` parts (`142` assembled JLC parts across `61` BOM rows: `111` Basic, `31` Extended; `16` unassembled: `R12` DNP + `TP1–TP15`), `98` nets.
- **Stackup & Routing:** 4-layer `JLC04161H-7628` (`1.6 mm`, `In1.Cu` & `In2.Cu` 100 % solid GND planes, `0` inner-layer traces); `1157` tracks (`1157` segments), `247` vias (`153` GND, `94` signal; `21` EP fixed + `113` `FIXED_VIAS` + grid/edge/return stitching). Length: `F.Cu = 2523.63 mm`, `B.Cu = 478.85 mm (15.95 %)`, `In1.Cu = 0.00 mm`, `In2.Cu = 0.00 mm`, `Total = 3002.48 mm`.
- **Keepouts & crossings:** `0` placement problems; `ANTENNA_KEEPOUT` (`0` tracks, `0` vias); `H1–H4 r=3.5 mm` (`0` tracks, `0` vias; `H4_NYLON` requires non-conductive nylon standoff); `J1` metal-shell `F.Cu` (`0` non-GND tracks, `0` inner tracks, `0` vias); `K1` `F.Cu`/body (`0` non-audio tracks, `0` pad-keepout tracks, `0` vias); `9` `BCU_KEEPOUTS` (`0` `B.Cu` track entries); `0` return-plane slots under USB, I2S, or analog (`In1.Cu`/`In2.Cu` unbroken); `I2C/+5V` analog-zone intrusions = `0`; right-edge GND stitching = `12` vias (`8.00 mm` max vertical gap).
- **Clearances & DFM:** min via-to-other-net-track `0.2000 mm`, min edge clearance `0.5500 mm`, short segments (`< 0.1 mm`) `0`, unexpected vias in SMD pads `0`. Bottom connector body gaps: `J4<->J5 = 2.11 mm`, `J5<->J6 = 2.08 mm`, `J6<->J7 = 2.22 mm`, `J7<->J3 = 2.75 mm` (`H2<->J4 = 3.63 mm`, `H3<->J3 = 3.90 mm`).
- **PCBcraft reload DRC:** `zones: 4` (`state: ready`, `problems: []`), `0` electrical/clearance/unconnected violations (`1157` tracks, `247` vias).

## Closed items on record (2026-12-07)

- **A1 / A2 / A4 / A6 / C13 (4-layer + return vias + right-edge stitching):** Upgraded to 4-layer `JLC04161H-7628` (`F.Cu` / `In1.Cu` solid GND / `In2.Cu` solid GND / `B.Cu`), eliminating all ground-plane slots under USB, I2S, and analog (`0` inner-layer traces); added adjacent GND return vias beside `USB_DP_EXT` and `I2S_*` layer transitions; closed right-edge stitching gap from `48 mm` (`3` vias) to `8.00 mm` (`12` vias).
- **Audio ESD & RF filtering (`J4`/`J5`):** Added 5× bidirectional 5 V ESD diodes (`D9–D13`, `LESD5D5.0CT1G`, `C383211`, SOD-523) with local GND vias on `JACK_TIP_EXT`/`RING_EXT`/`SLEEVE_EXT` and `EAR_A_EXT`/`EAR_B_EXT`, plus 7× `600 Ω @ 100 MHz` 0603 RF ferrite beads (`FB2–FB8`, `C1002` Basic) on all external handset and jack audio lines.
- **VBUS / +5V overvoltage & surge protection:** Added `D14` (`SMF5.0A`, `C2836403`, 5 V 200 W unidirectional TVS) immediately after PTC `F1` on `+5V` with a dedicated `0.50 mm` GND via return to clamp hot-plug spikes and trip `F1` on sustained bad-charger overvoltage.
- **K45 (Test points):** Added `TP9` (`VBUS`), `TP10` (`VBST_IN`), and `TP11–TP15` (`I2S_MCLK`/`BCLK`/`LRCK`/`DOUT`/`DIN`, inline with zero stubs) for bring-up of QFN `U4` and WSON `U6` (`15` test pads total).
- **Bell boost DC-bias margin & `H4` standoff:** Added third parallel `4.7 µF 50 V` X7R 1206 cap (`C44`, `C29823` Basic) on `VBELL` (~5.7–8.4 µF effective at 28.3 V under 40–60 % DC-bias derating); silkscreened `H4_NYLON` to mandate a non-conductive nylon M3 standoff/screw near the antenna.
- **G31 / E27:** Previously closed (`C36` at `U1.5`, jack ground-lift/interlock reconciled).

## Accepted deviations on record (2026-12-03)

Re-check these only if the related design changes:
- **A1:** `B.Cu` holds `444.66 mm` of `3024.65 mm` (`14.70 %`), with `12` connected `B.Cu` runs over `10 mm` (longest: `+3V3` star branch `98.16 mm`, `BELL_B` `30.49 mm`, `I2C_SCL` `24.25 mm` & `16.51 mm`, `VBUS` `20.48 mm`, `I2C_SDA` `20.01 mm`), all outside the `9` `BCU_KEEPOUTS` (`0` entries). `EN` is now `9.72 mm` total with `0.00 mm` on `B.Cu`.
- **A4:** The `5.0 mm` edge stitching row is dense along the top (`13` vias) and bottom (`16` vias) edges outside `ANTENNA_KEEPOUT`/`H1–H4`, while the left edge (`9` vias) skips `J1` and the right edge (`3` vias) has a `48 mm` gap across `J2`/`J8`/UART tracks.
- **A6:** `96` non-GND vias total; `0` have a GND via within `1.0 mm` center-to-center (`4` within `1.6 mm` c2c); the two `USB_DP_EXT` bridge vias at `J1 → U1` have nearest GND vias `2.42 mm` and `3.61 mm` c2c.
- **B8:** `+3V3` main trunk (`U2.5 → C4/C6 → TP2 → C9/C10 → U3.2`) meets the `≥ 0.635 mm` rule at **`0.65 mm`**. Dedicated `+3V3` star branches run at **`0.35 mm`**, with `21.62 mm` total below the `0.350 mm` class target (`19.45 mm` at `0.25 mm` local spur branches to `U8`/`C41`, `U9`/`C42`, `U10`/`C43`/`D8`, `R7`/`R8`, and `D7`, plus `2.17 mm` at `0.18 mm` `< 0.20 mm` only at `U4`'s `0.4 mm`-pitch pins `3/4`).
- **C13:** `USB_DP`/`USB_DN` (`U1 → R35/R36`) measure `55.89/54.67 mm` (`0.00 mm` `B.Cu`, skew `1.22 mm`), `USB_DP_ESP`/`USB_DN_ESP` `2.42/2.42 mm` (`0.00 mm` `B.Cu`), and `USB_DP_EXT`/`USB_DN_EXT` `10.89/12.11 mm` (`1.88 mm` `B.Cu` pin-swap bridge on `USB_DP_EXT` across `2` vias at `J1 → U1`). Total `USB_DP`/`USB_DN` (`+EXT/+ESP`) = **`69.20/69.20 mm` (`0.00 mm` skew)**, `10.36 mm` min from `ANTENNA_KEEPOUT`, with `32` `B.Cu` crossings beneath `F.Cu` USB traces; acceptable at USB 2.0 FS (12 Mbit/s).
- **E24:** `I2S_MCLK` (`27.90 mm`, `6.60 mm` `B.Cu`, `R37 = 22 Ω` at `U3.4`) passes `1.86 mm` from `CODEC_MICP` (`< 3 mm` convention), with `0` `B.Cu` crossings against `I2S_*`.
- **G33:** Dial/hook ESD clamps `U8`/`U9` (`C41`/`C42`) sit directly north of `J6`/`J7` (`5.25–7.44 mm` center-to-center; `*_EXT` `4.59–5.57 mm`, `100 % F.Cu`, `0` vias), followed inline by `R27–R34` (`8.91–12.14 mm`, `*_SW` `6.60 mm`) and `C25–C28` (`12.71–14.01 mm`), each with its own local GND via. Expansion clamps `U10` (`C43`) and `R53`/`D8` sit north of `J3` (`I2C_*_EXT` `2.96/3.23 mm`, `EXP_IO42_EXT` `5.80 mm`, `100 % F.Cu`, `0` vias).
- **H38:** `21` fixed thermal/GND vias sit in exposed pads (`U3.41`: `9`, `U4.21`: `4`, `U6.7`: `2`, `U7.9`: `6`); `0` unexpected vias in SMD pads. Order with tented vias and verify a windowpane solder-paste aperture on `U4` EP (and `U6`/`U7` EPs).
- **J43:** `8` parts sit `< 2.5 mm` from the board edge (`J1` `-0.49`, `U3` `0.00`, `J8` `0.45`, `J2` `1.45`, `J3` `1.75`, `J4` `1.75`, `J6` `1.95`, `J7` `2.00 mm`), so JLCPCB adds edge rails (`≥ 5 mm`). Routed copper keeps `0.6010 mm` min edge clearance.

Open items for the user:
- **D19:** the enclosure must give the antenna `≥ 15 mm` clearance in all directions, including from the bell's metal gongs, handset, and wiring.
- **D17 / Mechanical outline & mounting holes:** the `90 × 65 mm` rectangular outline and `H1–H4` (`M3`) mounting hole positions are placeholders until matched to the target telephone enclosure.
- **FeTAp 791-1 `GU` hook switch & PCBA preview checks:** finalize manual `GU` hook switch isolation/microswitch wiring to `J6`, and verify JLCPCB CPL rotations (`SW1`/`SW2`, `D1`, `U4`, `K1`, `J7` vs `J4/J5/J6/J8`) and `U4`/`U6`/`U7` EP windowpane paste apertures before ordering.

## Bell driver (updated 2026-12-03)

The boost (`U5` TPS2553 with `R38 = 68 kΩ` / `C37 = 4.7 µF 25 V`, `U6` TPS61170, `L1`, `D3`, `C30 = 22 µF`, `C33`) and the H-bridge (`U7` DRV8871 with `R44 = 100 kΩ`, `R45`/`R46 = 4.7 kΩ` pull-downs) sit in the bottom-right corner (`U6` is `38.0 mm` from `U4` and `35.0 mm` from `ANTENNA_KEEPOUT`; `U5` is `27.5 mm` from `U4` and `31.2 mm` from `ANTENNA_KEEPOUT`; `U7` is `34.3 mm` from `U4` and `42.5 mm` from `ANTENNA_KEEPOUT`). Treat them like item F (inductive load): the boost and `VBELL` paths are fixed in `FIXED_WIRES` (`BST_SW = 4.72 mm`, `0.40 mm`, `0` vias; `VBST_IN = 17.37 mm`, `0.40 mm`; `VBELL = 29.18 mm`, `0.40 mm`, `0.00 mm` `B.Cu` along `D3/C33 → TP8 → R42 → D4 → C35/C34 → U7.5`), `R42`/`R43` keep `4.00/4.63 mm` body (`6.44/7.77 mm` pad) clearance from `J8`, the plane under the boost is protected by the `bell_boost` `B.Cu` keepout (`0` entries), and `U6.7` (`2` vias), `U7.9` (`6` vias), plus `BELL_GND_VIAS` tie grounds to the plane. Re-check `BST_SW` and `VBELL` stay `100 % F.Cu` with `0` vias on `BST_SW` after any re-route.

## Gotchas

- PCBcraft zone fill fails on track segments shorter than `0.1 mm`. `MIN_SEGMENT` in `autoroute.py` removes them, so keep it.
- Freerouting is nondeterministic. A run sometimes leaves 1–2 connections unrouted, so re-run until it reports 0 incomplete connections.
- Freerouting's rounded coordinates can leave a via a few µm inside the `0.2 mm` clearance; `nudge_vias` in `autoroute.py` moves it out, because PCBcraft checks to the nanometre.
- `routing-preview.png` does not draw the GND pours. Verify plane integrity with a PCBcraft zone refill.
