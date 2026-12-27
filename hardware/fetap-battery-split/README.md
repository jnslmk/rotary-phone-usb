# FeTAp 791-1 split battery retrofit

The prototype uses the four-layer 65 × 48 mm DOIT ESP32-S3 main board with a cabled 2.4 GHz antenna and a 38.3 × 46.5 mm power board for the protected 18650. The new two-layer power candidate and the four-layer power baseline both use front-side SMT. TP12 on the main board is a bare rear test pad. The charger, gauge and two Pololu regulators stay together on the power board.

- [Compact main PCBcraft project](fetap-s3-main.pc)
- [Two-layer power PCBcraft prototype](fetap-power-2l.pc)
- [Four-layer power PCBcraft baseline](fetap-power.pc)

Use the main board’s **Split battery harness** assembly variant. F1 and U2 are wire lands in this build. Leave F1 open and use separate strain relief for the wires. The two schematic sheets marked **Legacy reference** show the earlier sidecar. Use the power-board schematic and the following connections for the current prototype.

| Power J9 | Net | Main landing |
| --- | --- | --- |
| 1 | I2C_SCL_EXT | J3.5 |
| 2 | +3V3 | U2.5 |
| 3 | VBUS monitor tap | Leave open in harness. Tied to J9.9 on power PCB. |
| 4 | GND | J3.3; allow a parallel return to U2.2 if load testing requires it |
| 5 | EXP_IO42_EXT | J3.6 |
| 6 | USB_LOAD_EN | TP16.1 |
| 7 | +5V | F1.2 |
| 8 | I2C_SDA_EXT | J3.4 |
| 9 | Raw USB VBUS | F1.1 |

J10 carries pack positive, pack negative, the charger NTC and a separate contact NTC. Place the pack fuse close to pack positive. J11 uses mutually exclusive host and dedicated isolated 5 V service plugs. SW3 is the wired RUN switch. Service power clamps RUN off while charging. Document the mating pins and pack polarity before connecting a cell. Keep rail and ground wires short and adjacent, and route the I²C pair near ground. A 150 mm each-way 24 AWG loop contributes about 25 mΩ before contacts and board copper. The switched I²C pull-ups are on main, and the MAX17048 responds at address `0x36` when the phone is on.

## Cost comparison

For five bare pieces per design with SMT on two sets, the model uses $8 per small four-layer design (the prior 65 × 48 mm dimensions-only comparison was €7.47), $2 per two-layer design at the published entry price, and $9.71 per Economic design or $67.54 per double-sided Standard design for setup and stencil. These are comparison allowances. Finish, part matching, feeder loading, placement, inspection, fixtures, rails, connectors, wiring, holders, shipping and taxes can change the total. JLCPCB also advertises a four-layer promotion for 50 × 50 mm on JLCONE, so the real layer premium may be smaller. The earlier $141.64 delivered order estimate was for the battery-free compact board. No new checkout was used. [Assembly fee schedule](https://jlcpcb.com/help/article/pcb-assembly-price) · [Assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) · [Two-layer entry price](https://jlcpcb.com/help/article/how-do-i-place-an-order) · [Four-layer promotion](https://jlcpcb.com/features/4-layer-pcb)

| Candidate | Bare boards | Setup and stencil | Subtotal |
| --- | ---: | ---: | ---: |
| Integrated four-layer, double-sided SMT | $8.00 | $67.54 | $75.54 |
| Four-layer split with double-sided SMT on power | $16.00 | $77.25 | $93.25 |
| Four-layer split baseline, front-side SMT | $16.00 | $19.42 | $35.42 |
| **Four-layer main plus two-layer power prototype, front-side SMT** | **$10.00** | **$19.42** | **$29.42** |
| Four-layer main plus two two-layer boards, front-side SMT | $12.00 | $29.13 | $41.13 |
| Three two-layer boards, front-side SMT | $6.00 | $29.13 | $35.13 |

Double-sided factory assembly saves board area at the power board, from 38.3 × 46.5 mm to 36.8 × 25.25 mm in the earlier trial. It increases the modeled split cost by $57.83. Economic accepts front-only assembly on both two- and four-layer boards. Double-sided SMT requires Standard, whose 70 × 70 mm process floor and rail requirements also affect the small-board build. Combining different designs on a panel still carries an additional design fee. [Assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) · [Panel fees](https://jlcpcb.com/help/article/pcb-assembly-price)

## Two-layer power prototype

The native PCBcraft layout uses a nominal 1.6 mm FR-4 stack with 35 µm copper on each face. The outline, A1/A2 regulator header positions, J9/J10/J11 positions, and SW3 wire land positions match the four-layer power baseline. The charger support parts, load switch, gauge and sensing components were re-placed. PCBcraft reports zero courtyard overlaps. Check the moved components and harness bends against the holder and closed shell.

- The top carries about 84% of the routed signal and power length. A single connected rear ground island covers about 83% of the board area. Short rear crossings and ground stitching connect the circuits on the front. The 5 V and 3.3 V feeds to J9 use 0.635 mm trunks, with routed lengths of 23.1 mm and 15.8 mm. Both feeds change layer twice. PCBcraft estimates about 18–19 mV drop for the 5 V board feed at an illustrative 1 A and a 20 K copper temperature rise, excluding connectors and harness. The 3.3 V feed has about 12 mΩ of trace resistance at 20 °C before vias, pads and harness. Measure droop with Wi-Fi and ringing active together.
- The charger uses a solid connection at its exposed ground pad. A dedicated copper connection from the pad to pin 8 and two nearby tented vias couples the pad to the top ground and rear ground plane. The C60 input and C62 system capacitors have local ground stitching. The charger-to-cap traces measure about 5.6 mm for C60 and 2.5 mm for C62. The C61 battery capacitor branch is about 9 mm from the charger pad, including its short breakout. Check the charger temperature and battery-path transients in the closed shell. [BQ24074 layout guidelines](https://www.ti.com/lit/ds/symlink/bq24074.pdf#page=40)
- All four ground zones refilled after the archive was reopened. PCBcraft 0.3.0 reported zero ERC and DRC errors or warnings. The accepted components, packages, pin-to-pad mapping, net memberships and unconnected terminals match the four-layer baseline. The native placement CSV has 60 front rows. J9, J10, J11, SW3 and the two Pololu headers are through-hole assembly items. The front paste plot has 161 apertures with the same shape and size counts as the baseline, and the rear paste plot is empty.
- The saved **Prototype CAM review** recipe exports two copper layers. PCBcraft’s CAM connectivity check hit its 8,192-segment geometry limit. The independent checker reconstructed connectivity from both copper plots and 192 plated holes. All 186 accepted pads matched at both arc resolutions, with zero opens, shorts or missing pads.

The two-layer board is ready for prototype review. Release depends on closed-shell fit and current-limited battery-emulator tests covering service-mode interlock, both temperature inputs, charger thermals and concurrent rail loads.

## Four-layer layout and split trade-offs

| Existing layout | Top track segments | Bottom track segments | Inner track segments |
| --- | ---: | ---: | ---: |
| Compact main | 1,119 | 433 | 5 across 2 nets |
| Power | 484 | 17 | 211 across 33 nets |

- **Power accounts for most of the inner-layer routing.** Its four-layer baseline has 792 mm of inner copper across 33 nets, including the 0.635 mm +5 V and +3V3 runs, USB VBUS, charger input, battery, system rails and pack temperature sense. The matching two-layer geometry was placed and routed with short rear crossings to preserve a ground return.
- **Keep the compact main on four layers at 65 × 48 mm.** Moving the five inner tracks for `EXP_IO42` and `RELAY_COIL_N` handles only the routed wires. Of 15 top-side USB data track segments, the native ground check found full projected coverage under 10 on Inner 1 and only one on the existing bottom copper. The present top-to-reference dielectric is about 0.21 mm, so a standard two-layer stack also changes the USB pair geometry. A two-layer main would need a new placement, a validated USB pair and ground corridor, and enough room to route around that corridor while maintaining the I²S and audio returns. Review USB enumeration and audio under Wi-Fi and ringing load after a redesign. [Vendor stackup and return guidance](https://jlcpcb.com/blog/pcb-stackup-design-for-emc)
- **A simple dial, hook or connector adapter can use two layers** if fit or field assembly calls for a separate part. The present harness gains little from a fabricated adapter. A separate bell driver is electrically plausible if the boost, bridge and output protection stay local to the bell and the pulsed 5 V feed and return are sized together. Separating the codec or relay and jack creates extra signal and return wiring and makes it harder to preserve the unpowered passive switched-jack path. The optimistic three-board all-two-layer case saves $0.29 before connectors, holders and labor. Keep the existing split for the prototype and use the modeled $6 batch saving as the comparison point for a matched two-layer power quote.

## Native migration and release

PCBcraft 0.3.0 reopened both four-layer archives with zero ERC and DRC errors or warnings. The main migration matched the outline, 160 footprint locations, all 1,557 routed segments, all 311 vias and 417 connected physical pad locations and nets. CAM checks matched the 344 plated hole locations and tool sizes and the count of 381 front paste flashes. Both rear paste files are empty. The main retains the source’s three fiducial mask openings, the solid ground settings at J1.1 and J2.1, and all-layer copper on the 33 connector pads. Double-sided via tenting was restored on both boards. The main’s four-layer stack retains the 1.6 mm nominal build with 35 µm outer and 15.2 µm inner copper.

The main’s three GND zones refilled. PCBcraft imported the all-layer left-edge **pour** keepout at x = 0–7 mm and y = 0.8–21.3 mm. The importer dropped its track, via and pad restrictions. A separate geometry check confirmed all current tracks, vias and pads clear that rectangle. Recheck that area after routing or placement edits. The importer also omitted fabrication-only annotation and two D3 fabrication drawing primitives. It retained the D3 silkscreen polarity mark.

On power, the source BQ24074 pad has a 1.55 × 1.55 mm paste opening on its 1.68 × 1.68 mm copper land. Its opening and both 0.90 × 0.70 mm TPS22975 paste windows were checked in the native CAM. Confirm the full stencil and mask overlay, including the MAX17048 exposed-pad windows, and verify via tenting with the fabricator before release.

The saved **Prototype CAM review** recipes generate Gerbers and drills locally with `pcbcraft-cli export PROJECT 'Prototype CAM review' OUTPUT.zip`. The built-in checker in PCBcraft 0.3.0 and the tested official nightly rejects the whole-layer geometry at 8,192 segments. [The local copper checker](check_cam.py) uses Gerbonara and GEOS to reconstruct the copper and plated connections from those same files. It compares the resulting pad connections against the accepted PCBcraft netlist at two arc resolutions. It covers these projects’ two- and four-layer positive copper plots, rectangular profiles and round through drills.

```sh
uv run hardware/fetap-battery-split/check_cam.py PROJECT OUTPUT.zip
```

The exported CAM matched on both boards, with 431 main pads and 344 plated holes, and 186 power pads and 93 plated holes. Neither export showed opens, shorts or missing named pads. The remaining release work includes reviewing the USB reference gaps, overlaying paste and mask with the real DOIT and power parts, and validating the selected stack, part IDs, rotations and assembly exclusions.

Check the board, cell, harness bends and antenna in the closed shell with fixed insulating retention and room for bell, hook and dial travel. Start with a current-limited battery emulator. Verify USB orientation, current, suspend, reverse-feed and service charge with rails off. Check cold start, ringing near cutoff, both temperature paths, and recovery on the service supply before connecting a qualified protected pack. Verify USB audio, unpowered passive switched jack, dial, hook, closed-shell Wi-Fi and the gauge readout before release.
