# FeTAp partial SMT quote

Quote two separate **Economic, top-side-only** jobs for delivery to 38106, Germany. Use five bare PCBs per design and ask for assembly on two of each. The four-layer Main uses **Split battery harness** with onboard RESET and BOOT. The two-layer Power uses the dual TPS63070 design. The [exact-code worksheet](partial-smt.csv) gives every placement and the quantity checks for two boards.

| Partial SMT scope | Main placements / codes per job | Power placements / codes per job | Charged Main + Power | Fee USD | Fee EUR ex VAT | Fee EUR incl. modeled VAT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zero feeder | 108 / 32 | 40 / 17 | 0 + 0 | $0.00 | €0.00 | €0.00 |
| Factory hidden-joint ICs | 111 / 35 | 45 / 21 | 3 + 4 | $21.49 | €20.09 | €23.91 |
| Previous broader scope | 120 / 37 | 72 / 38 | 5 + 21 | $79.82 | €74.62 | €88.80 |

Placement counts are per PCB. The first pair of BOM/CPL files contains only Basic parts. No Preferred Extended code passed the checks for these placements. The second pair includes seven Extended codes for the underside-pad ICs. It saves **€64.89** in feeder charges against the previous broader scope.

JLCPCB charges $3.07 per unique Extended code in each Economic job. Both Basic and Preferred Extended have a zero loading fee for this service. The workbook models €2.87 per charge before 19% VAT and rounds the subtotal. U19 and U20 share one C109322 feeder in the hidden-joint option. The two jobs each carry their own quantities for shared codes such as C14663 and C25804. [JLCPCB fee guide](https://jlcpcb.com/help/article/pcb-assembly-price) · [Assembly FAQ](https://jlcpcb.com/help/article/pcb-assembly-faqs)

## Files and quantity checks

Run `python3 docs/fetap-bom/build.py` from the repository root. Use the generated `partial-zero-main` and `partial-zero-power` BOM/CPL pairs for the zero-feeder quote. The `partial-hidden-joints-*` pairs keep the underside-pad ICs at JLCPCB. Pair each with the matching board's **Prototype CAM review** Gerber export. The CPL keeps PCBcraft's signed coordinates and rotations. Match every BOM reference to its CPL row in JLCPCB's placement viewer, check pin 1 and polarity against the Gerbers and confirm that the factory stencil skips every omitted top site. The native review Gerbers include the complete paste layers. [JLCPCB placement file guide](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly)

The CSV records the December 31, 2026 JLCPCB exact-code search, including the Preferred flag, reported stock, catalog availability, minimum placement, reel size and attrition. For zero feeders, take `factory` rows with a Basic or Preferred Extended category. For the hidden-joint option, add rows marked `hidden_joint_exception=yes`. Other `factory` rows are the remaining parts of the previous scope and move to local assembly in both new quotes. Existing `local` rows also stay local, `hold` marks unresolved sourcing or engineering checks, and `comparison` records alternative codes for the indicated sites.

Each proposed factory code had enough catalog-available stock for its calculated quantity. JLCPCB’s public calculators matched the quantity and attrition for all 56 lines in the hidden-joint quote, including the 49 lines shared with the zero-feeder quote. The calculations cover two populated boards in each job. At the snapshot tiers, factory components total $8.16 across both zero-feeder jobs or $30.72 with hidden-joint ICs. Replace the corresponding retail allowance in the budget when the factory quote and local purchase lots are confirmed. Power U19/U20 require four C109322s at zero attrition and a calculated quantity of four. Keep the public catalog purchase minimum separate from the calculator result and confirm any order-specific override during BOM matching. [JLCPCB Basic and Preferred catalog](https://jlcpcb.com/parts/basic_parts) · [JLCPCB BOM tool](https://jlcpcb.com/parts/bom-tool/) · [Assembly matching issues](https://jlcpcb.com/help/article/common-bom-and-cpl-matching-issues-and-explanations)

## Feeder reductions

The following changes remove **eight** chargeable codes compared with placing the recorded original parts at the same sites. They keep all 38 affected placements across two sets at the factory. The scope change below is a separate saving.

| Sites | Charged code | Fee-free quote code | Match |
| --- | --- | --- | --- |
| Main FB1–FB8 | C139183, the former retail alternate | C1002 | Native GZ1608D601TF, 0603, 600 Ω at 100 MHz |
| Power C17/C23 | C77055 | C14663 | 0603, 100 nF, 50 V, X7R, ±10% at the VAUX bypass sites |
| Power R29 | C114622 | C23178 | 0603, 470 kΩ, 1%, 100 mW, 75 V, 100 ppm/°C |
| Power R30/R80 | C114660 | C22807 | 0603, 150 kΩ, 1%, 100 mW, 75 V, 100 ppm/°C |
| Power R33/R34 | C98220 | C25804 | 0603, 10 kΩ, 1%, 100 mW, 75 V, 100 ppm/°C. Shares the four other 10 kΩ sites. |
| Power R60/R85 | C114616 | C23018 | 0603, 3.9 kΩ, 1%, 100 mW, 75 V, 100 ppm/°C |
| Power R69 | C114632 | C23212 | 0603, 6.8 kΩ, 1%, 100 mW, 75 V, 100 ppm/°C |
| Power R81 | C114615 | C22976 | 0603, 2 MΩ, 1%, 100 mW, 75 V, 100 ppm/°C |

The eight substitutions save **$24.56 / €27.32 incl. modeled VAT** in feeder charges. For Main R10 and R23/R24, the available Basic 0603 parts have lower power ratings and smaller bodies. Use the existing 1206 parts locally. Fitting those three resistors, D4/D5/D14 and U5 locally saves **six more Main fees** (**$18.42 / €20.49 incl. modeled VAT**) across 14 placements for two boards. These have accessible terminals. Use magnification for U5 and verify diode polarity. Local placement of the Main relay, 10 µH inductor and ESP32 module avoids another three fees compared with sending those to Economic, subject to Economic eligibility and assembly review for the module. Use localized paste and controlled reflow for parts with underside terminals.

## What moves to the makerspace

Relative to the previous broader scope, zero feeders transfers **24 Main and 64 Power placements** across two sets. The factory hidden-joint option transfers **18 Main and 54 Power placements**. The previously local larger parts, through-hole hardware and Main rear placements still need local work.

| Job | Additional local groups in both new options | Additional local only at zero feeders |
| --- | --- | --- |
| Main | D9–D13, U1/U8/U9/U10 | U4 ES8311 (C962342), U6 TPS61170 (C15163), U7 DRV8871 (C75864) |
| Power | C14–C16/C20–C22, C24–C27/C68, L1/L2, R31/R32/R61/R62/R63/R70/R71/R74/R76/R82, U12/U15/U16/U17 | U11 BQ24074 (C54313), U14 TPS22975 (C524777), U18 MAX17048 (C2682616), U19/U20 TPS63070 (C109322) |

The seven-code exception keeps the hidden-joint ICs at JLCPCB. Local reflow of these eight IC placements per set is the main tradeoff in the zero-feeder plan. Main U4 has 0.40 mm pitch. Both Power TPS63070s have solder-mask-defined power lands and split paste apertures. Local zero-feeder assembly needs controlled paste volume, reflow and a way to verify underside joints. Price tooling separately for the already populated top sides, including localized stencils or dispensing fixtures. Visual checks alone cover only accessible joints. If local assembly also lacks a reliable process for the small SOD-523 diodes or the Power inductor terminals, restoring D9–D13 or L1/L2 costs one additional feeder per group. [Power board review](../fetap-split-layout-review.md) · [JLCPCB assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)

### Catalog alternatives checked

- **Main D9–D13.** Preferred C20615818 matches the bidirectional 5 V SOD-523 format, but its listed capacitance is 20 pF versus 15 pF, and pulse current is 8 A versus 9.4 A at 8/20 µs. C20615820 is also Preferred, with 0.3 pF and a 25 V listed clamp versus 18.6 V on the native part. The design now uses C5274290, a stocked listing of the same LRC LESD5D5.0CT1G, because C383211 sold out. [Design part](https://jlcpcb.com/partdetail/C5274290) · [C20615818](https://jlcpcb.com/partdetail/hongjiacheng-H5VND5B/C20615818) · [C20615820](https://jlcpcb.com/partdetail/hongjiacheng-H5VUD5BB/C20615820)
- **Main U1/U8/U9/U10.** Preferred SRV05-4 C7420376 has four independent I/O nodes. USBLC6-2SC6 uses two internally paired feed-through nodes, so substituting the SRV05-4 on these lands can break continuity. Keep C7519 and confirm continuity after local placement. [ST USBLC6-2 datasheet](https://www.st.com/resource/en/datasheet/usblc6-2.pdf) · [C7420376](https://jlcpcb.com/partdetail/hongjiacheng-SRV054/C7420376)
- **Power converter banks.** Basic C96446 matches the nominal 10 µF 25 V X5R 0603 specification of the Taiyo Yuden bypass part. Basic C45783 matches the 22 µF 0805 size and nominal value of the Murata output bank, with X5R temperature behavior in place of X6S. The reference circuit uses the exact Taiyo Yuden and Murata parts. Compare effective capacitance under bias and operating temperatures before allowing either alternate. The current quote puts the unchanged parts in local reflow. Preserve the existing inductor and converter pad pattern. [C96446](https://jlcpcb.com/partdetail/C96446) · [C45783](https://jlcpcb.com/partdetail/C45783) · [TI TPS63070 datasheet](https://www.ti.com/lit/ds/symlink/tps63070.pdf)
- **Power precision and control parts.** The Basic/Preferred search found no verified drop-in preserving the remaining uncommon resistor values and tolerances or the control ICs' functions and pinouts. Retain the 0.1% C861068/C95204 divider and the exact 422 kΩ/80.6 kΩ feedback pair. Locally reflow the existing AOI-visible resistor and SOT-23 packages. U12 can use the same six-pin DBV supervisor in either reel size. JLCPCB's checked stock favored C702161 over the native C19653. U13 remains a local exact-part placement. [TI DBVT reel](https://www.ti.com/packaging/docs/carriermaterial/downloadCarrierReport?OPN=TPS3808G01DBVT) · [TI DBVR reel](https://www.ti.com/packaging/docs/carriermaterial/carrierlookup?OPN=TPS3808G01DBVR&state=details) · [U13 at DigiKey Germany](https://www.digikey.de/de/products/detail/texas-instruments/TLV3012BQDBVRQ1/19236288)

## Open quote lines

- **Power C12/C13/C18/C19 and Main C71.** The designs now use the Murata GRM21BZ71E106KE15L (C237493), 10 µF 25 V X7R, because the earlier GRM21BC71E106ME11L was out of stock. Eight power sites and C71 go to local reflow. Check converter ripple, effective capacitance under bias and startup on the prototype. [C237493](https://jlcpcb.com/partdetail/C237493) · [TI TPS63070 datasheet](https://www.ti.com/lit/ds/symlink/tps63070.pdf)
- **Power D15 and F2.** D15 in all three power projects carries C2857264, the 6 V unidirectional SMF6.0A in SOD-123FL. F2 in the selected power project is the Eaton 3216FF1.25-R (C3162939), 1.25 A fast-acting, 63 V, replacing the out-of-stock Littelfuse 04371.25WR. Its typical melting I²t is 0.17 A²s against 0.112 A²s. Verify D15 polarity, standoff and clamp, and F2 inrush and fault behaviour. [C2857264](https://jlcpcb.com/partdetail/C2857264) · [C3162939](https://jlcpcb.com/partdetail/C3162939)
- **Fabrication and service tier.** The 65 × 48 mm Main and 38.3 × 46.5 mm Power fit the published Economic size range. Quote both as 1.6 mm green boards with an eligible finish and confirm the Main stackup. The Main bare-board allowance uses OSP for comparison, and JLCPCB lists HASL and ENIG for these Economic specs. Main U4 is at Economic’s 0.40 mm pitch limit. The full-factory alternative also needs a Standard panel or rails decision because the bare Main outline is below the published 70 × 70 mm Standard minimum. [JLCPCB assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)
- **Factory quote.** Obtain stock allocation, factory parts and billed quantities, confirmed feeder fees, PCB finish/stackup, setup and stencil, placement, X-ray where applicable, any rails or fixtures, freight and tax. Quote the local tools and extra assembly time for both options. Confirm two populated boards out of each five-board lot and review the omitted paste apertures. The modeled merchandise allowance includes retail parts. Replace affected portions with actual factory and residual local purchase lots. Keep the eight rear Main placements, including C70 and J12, in local reflow for partial assembly. Connect the selected USB-C pigtail directly to J1 and source the two protected 18650 cells locally. Their prices remain open.
