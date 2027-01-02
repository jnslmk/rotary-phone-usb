# FeTAp 791-1 split battery retrofit

The prototype uses the four-layer 65 × 48 mm DOIT ESP32-S3 main board and a 38.3 × 46.5 mm power board for the protected 18650. The new two-layer power candidate and the four-layer power baseline both use front-side SMT. TP12 on the main board is a bare rear test pad. The charger, gauge and regulators stay together on the power board. The selected two-set build uses the [TPS63070 power board and microSD main board](#tps63070-and-microsd-layout-review). The three projects below are the earlier baselines, whose power boards carry two Pololu regulator modules.

- [Compact main PCBcraft project](fetap-s3-main.pc)
- [Two-layer power PCBcraft prototype](fetap-power-2l.pc)
- [Four-layer power PCBcraft baseline](fetap-power.pc)

## TPS63070 and microSD layout review

- [Two-layer TPS63070 power candidate](fetap-power-tps63070-2l-review.pc)
- [Four-layer main candidate with microSD](fetap-s3-main-microsd-review.pc)
- [Two-set BOM and cost overview](../../docs/fetap-bom/README.md) with reproducible exports for the selected build

Both native PCBcraft candidates pass local layout checks. See the [25-point layout review](../../docs/fetap-split-layout-review.md) for the evidence and remaining fabrication gates. The candidates share the existing J9 harness pinout.

The power candidate keeps the 38.3 × 46.5 mm outline and front-side SMT. U19 makes 3.3 V and U20 makes 5 V from `SYS_SWITCHED`. Each TPS63070RNMR circuit uses a shielded 1.5 µH inductor, two 10 µF bulk input capacitors, three 22 µF bulk output capacitors, one 0603 10 µF bypass at each power port, and 100 nF on VAUX. The feedback dividers use 470 kΩ/150 kΩ and 422 kΩ/80.6 kΩ. EN and PS/SYNC share a 10 kΩ feed per device. VSEL is grounded, and PG and FB2 are left open. BQ24074 charging, MAX17048 and RUN/UVLO remain upstream. The RNM0015A has solder-mask-defined power lands and split stencil apertures on pins 9–11. Both U20 switch nodes stay on the front copper without vias. The rerouted 5 V switch-node traces total about 4.03 mm and 7.00 mm respectively. Review the stencil with the assembler and validate switch-node ringing and ceramic capacitance under bias. [TI datasheet](https://www.ti.com/lit/ds/symlink/tps63070.pdf) · [TI evaluation board guide](https://www.ti.com/lit/ug/slvuao5a/slvuao5a.pdf)

The BOM replaces two Pololu modules with two TPS63070RNMR ICs (C109322), YJYCOIN YSMC0420V-1R5M inductors (C19630740), capacitors and feedback resistors. F2 is an Eaton 3216FF1.25-R 1.25 A fast-acting input fuse (C3162939). F3 is a SART S1206-SD-2.5A 2.5 A time-lag fuse (C183153) on the manufacturer’s nominal land pattern. The earlier $1.38 IC price is a comparison assumption. Assembly pricing depends on feeder setup and QFN inspection. [F2 part](https://www.lcsc.com/product-detail/C3162939.html) · [F3 part](https://www.lcsc.com/product-detail/C183153.html)

The main candidate keeps the four-layer 65 × 48 mm DOIT board and uses the ESPS3-32-N16R8 module with a built-in PCB antenna. The older baseline project keeps the cabled-antenna module. J12 is a rear-mounted Korean Hroparts TF-01A push-push microSD socket (LCSC C91145) at (47.70, 38.25) mm with five 10 kΩ pull-ups and local 3.3 V bypass capacitors. Its mouth faces the y = 48 mm edge. The front lip ends at y = 47.83 mm and a latched card extends 2.65 mm past it, to about y = 50.5 mm. Two Ø1.0 mm non-plated holes take the locating pegs. The land pattern follows the manufacturer drawing, except that pad 9 (CD, open) is 0.05 mm narrower to keep 0.20 mm from shell land 10. The [microSD holder](../fit-models/fetap-compact-microsd-holder.stl) has an access opening below the seating plane. The socket is up to 1.90 mm tall, so its shell sits about 0.3 mm below the 1.6 mm seating ledges. Confirm straight insertion, full ejection and rear component clearance in the installed holder. Rear SMT changes the assembly process and its cost. [TF-01A drawing](https://datasheet.lcsc.com/datasheet/pdf/7650eac21a54674b08ad4ba21e17fceb.pdf?productCode=C91145) · [Espressif SD pull-up requirements](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/sd_pullup_requirements.html)

| microSD SPI signal | DOIT GPIO |
| --- | ---: |
| SCK | 1 |
| MOSI / CMD | 2 |
| MISO / DAT0 | 13 |
| CS / DAT3 | 18 |

Playback and recording use the existing ES8311 codec and require firmware for SD mounting, file playback and microphone capture. Start validation with PCM WAV files, check playback through the handset and recordings from the handset mic, then repeat during Wi-Fi activity. Test brownouts during SD writes and confirm the behavior of USB audio and of the passive switched jack.

Use a current-limited battery emulator before connecting a pack. Run Wi-Fi startup, SD writes and ringing together near the loaded cutoff. Check regulator interaction, inrush, rail droop, restart hysteresis, charger temperature and closed-shell fit. The 3.3 V and 5 V design targets of 0.8 A and 0.45 A imply about 1.8 A from the common 3.2 V supply at 85% converter efficiency. The 1.8 A estimate is 72% of F3’s nominal rating. Its specified 78 mΩ maximum cold resistance alone gives about 140 mV drop at that load. Include wiring, contacts and board copper in the cutoff and thermal measurements. Check the installed fuse’s time-current and temperature behavior and the pack’s protection before fabrication release.

PCBcraft 0.3.0 reopened both candidates with zero ERC and DRC findings. The independent connectivity check matched all 226 power pads and 462 main pads against the exported Gerbers and plated drills. The power candidate’s accepted netlist preserves baseline pin connections outside A1/A2 and the [charge control](#charging-and-usb-on-the-power-board), where J11, U17, Q3, Q7, Q8, R65, R67, R85, R86 and C64 were removed. F3, C68 and J10 have revised footprints. The main adds four connections on previously unused U3 pins and four rear J13 pads, unused in every build. Physical fit, fuse time-current behavior, converter ripple, temperature and concurrent rail loads remain prototype gates.

Use the main board’s **Split battery harness** assembly variant. Fit onboard SW1 (RESET) and SW2 (BOOT), and omit J13. The only external button is SW3 RUN/OFF. F1 and U2 are wire lands in this build. Leave F1 open and use separate strain relief for the wires. The two schematic sheets marked **Legacy reference** show the earlier sidecar. Use the power-board schematic and the following connections for the current prototype.

| Power J9 | Net | Main landing |
| --- | --- | --- |
| 1 | I2C_SCL_EXT | J3.5 |
| 2 | +3V3 | U2.5 |
| 3 | VBUS monitor tap | Leave open in harness. Tied to J9.9 on power PCB. |
| 4 | GND | J3.3; allow a parallel return to U2.2 if load testing requires it |
| 5 | EXP_IO42_EXT | J3.6 |
| 6 | USB_SUSPEND | TP16.1 |
| 7 | +5V | F1.2 |
| 8 | I2C_SDA_EXT | J3.4 |
| 9 | Raw USB VBUS | F1.1 |

J10 uses the existing four through-holes as wire landings for a short JST PALR-04VF pigtail (C268097). Use SPAL-001T-P0.5 pins (C263993) in the board-side housing and mate it to the pack's JST PAP-04V-S with SPHD-001T-P0.5 sockets. Use 22 AWG stranded copper for both power leads, with 1.0–1.5 mm insulation OD at the crimps. Strap down the pigtail and both connector bodies with strain relief independent of the solder joints. Pins 1–4 carry pack positive, pack negative, charger NTC and contact NTC. Verify numbering from the mating-face drawings and continuity through the assembled harness. Use a protected pack rated for at least 3 A continuous discharge and protect the positive lead near the cell. Board fuse F3 sits downstream of J10. Verify the pack protection and fuse clearing against the actual lead and connector. [JST PA/PAL specifications](https://www.jst.fr/core/file.get?path=doc/jst/family/pdf/epal0125.pdf)

SW3 is a wired, unlit metal push-on/push-off button with an 8 mm threaded panel mount and one normally open contact. Wire its two switch terminals to the existing SW3 lands. Confirm continuity stays closed after releasing the button in RUN and stays open in OFF. Fit the nut from inside the shell and check thread engagement, actuator travel, rear clearance and low-current switching on the sample before drilling. The [BOM guide](../../docs/fetap-bom/README.md#runoff-pushbutton-sourcing) records the current purchase candidates. Document the J10 mating pins and pack polarity before connecting a cell. Keep rail and ground wires short and adjacent, and route the I²C pair near ground. A 150 mm each-way 24 AWG loop contributes about 25 mΩ before contacts and board copper. The switched I²C pull-ups are on main, and the MAX17048 responds at address `0x36` when the phone is on.

The USB VBUS detector divider now uses 102 kΩ (R70, C861068) and 10 kΩ (R71, C95204), both 0.1% in 0603. Its ratio is 10.2:1, so the nominal TPS3808G01 falling threshold stays about 4.54 V. Divider draw rises from about 4.5 µA to 44.6 µA at 5 V. Measure VBUS valid release, removal and USB suspend current on the prototype. [TI TPS3808 datasheet](https://www.ti.com/lit/ds/symlink/tps3808.pdf)

### U16 pinout correction

The imported U16 symbol had pin 2 as ANODE and pin 3 as CATHODE. The [TLV431 DBZ package](https://www.ti.com/lit/ds/symlink/tlv431.pdf) is 1 = REF, 2 = CATHODE, 3 = ANODE, so the shunt reference was reversed. All three power projects now join pads 1 and 2 to `TEMP_REF` and pad 3 to ground. ERC and DRC cannot detect a wrong symbol pinout.

The legacy reference sheet in `fetap-s3-main.pc` and `fetap-s3-main-microsd-review.pc` now draws U16 with the same corrected pinout. U16 is excluded from both main boards, so no copper changed. These sheets still show the earlier sidecar. Use the power-board schematic for the current circuit.

## Charging and USB on the power board

The power board has one build. There are no assembly variants and no wire links. This circuit has not been bench-tested, and the repository has no firmware for it yet.

| Function | Parts | Firmware |
| --- | --- | --- |
| Battery percentage | U18 MAX17048 | Read I²C address `0x36` while the phone is on |
| USB detection | U12, R70–R73 | `IO42` is high when USB power is present and low when it is not |
| USB sleep current | `USB_SUSPEND` from `IO48` through TP16 and J9.6 to the charger's `EN2` | Drive `IO48` high when the USB host suspends the phone. Drive it low or release it on resume |

**Charging works by default.** R64 holds `EN1` high and R66 holds `EN2` low, which selects the charger's USB500 mode. The phone charges while it is off, without firmware and with an empty battery. The input limit is 450–500 mA, and charging shares it with the running phone.

**`IO48` high stops USB input.** Both `EN` pins are then high and the BQ24074 goes into standby, so the phone runs from the battery. This is the opposite of the earlier `USB_LOAD_EN` signal on the same wire, where high allowed charging. The J9 symbol still shows the old pin name; its net is `USB_SUSPEND`.

- **Sleep current.** The calculated draw from USB in standby is about 1.3–1.4 mA at 5 V, against the 2.5 mA USB 2.0 suspend limit. R69 and the temperature reference take most of it. Measure it on the prototype.
- **Only firmware can suspend.** With the phone off, the board keeps charging when the host sleeps.
- **Current before enumeration.** USB 2.0 allows 100 mA until the host configures the device. This board can draw up to 500 mA from the start, so that it can charge while off. Strict USB compliance is not claimed.
- **Connector J11 and the 5 V service plug are gone.** Their higher-current charging mode went with them.

**The second temperature window stays fitted (U15, U16, R78–R83).** It stops charging outside about 6–42 °C by calculation. The charger's own limit with the B3435 sensor is 0–50 °C nominal, with tolerances up to about 55 °C. Check the cell against the [cell temperature check](../../docs/pcb-preorder-checklist.md#battery-builds-check-the-cells-charge-temperature-limit).

## USB-only variant (main board, no power board, no battery)

Not bench-tested. Export the **USB only** variant of the [main project](fetap-s3-main-microsd-review.pc). It fits F1 and U2 and omits J13. Leave all J9 wires off. The USB-C pigtail on J1 powers the phone.

| Ref | Part | LCSC |
| --- | --- | --- |
| F1 | nSMD100-16V, 1 A hold PTC, 1206 | C70082 |
| U2 | AP2112K-3.3TRG1, SOT-25 | C51118 |

- **Solder F1 and U2 by hand.** Their lands come from the wire-landing footprints and have no paste openings, so a stencil or factory line puts no paste on them. Both appear in the placement file. The BOM's LCSC column is empty for them, so use the codes above.
- `USB_SUSPEND` (TP16) stays open. Firmware must enable the pull-down on `IO42`, which has no USB-presence signal on this build.
- Use a USB supply rated for at least 1 A, and [pause microSD writes while ringing](../../README.md#bell-ringer).

### Phone B: no 3.5 mm path, no microSD

The first order builds one phone as above and one with USB audio, dial, hook and bell only. There is no PCBcraft variant for the second one. Start from **USB only** and leave off:

| Circuit | Parts |
| --- | --- |
| microSD, all on the rear | J12, R95–R99, C70, C71 |
| 3.5 mm path, relay and plug detection | K1, Q1, Q2, D2, D6, R16–R26, R47, C38, C39, FB4–FB6, D9–D11, J4 and its plug, jack and wire |

- **Add two insulated wire links at K1.** Join pad 4 to pad 3 (`AMP_P` to `EAR_A`) and pad 5 to pad 6 (`AMP_N` to `EAR_B`). The relay normally makes these connections, so the earpiece is silent without them. Check that the two links are not shorted to each other. With them, the codec stays connected to the earpiece, so firmware should mute it during startup and while on hook.
- **Enable the pull-down on `GPIO16` (`JACK_DET`) in phone B's firmware only.** The pin floats without the jack parts. A phone with the jack fitted must keep this pull-down off.

See the [two-phone order and costs](../../docs/fetap-bom/README.md#two-phone-usb-only-order).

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

This baseline is ready for prototype review. Release depends on closed-shell fit and current-limited battery-emulator tests covering service-mode interlock, both temperature inputs, charger thermals and concurrent rail loads.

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

Check the board, cell, harness bends and antenna in the closed shell with fixed insulating retention and room for bell, hook and dial travel. Start with a current-limited battery emulator. Verify USB orientation, current, suspend, reverse-feed, and charging with the phone off. Check cold start, ringing near cutoff, both temperature paths, and recovery of an empty battery from USB before connecting a qualified protected pack. Verify USB audio, unpowered passive switched jack, dial, hook, closed-shell Wi-Fi and the gauge readout before release.

## Alternate USB-C adapter

The two-set build uses the [direct USB-C pigtail to J1](../../README.md#rear-usb-harness-bom-and-installation). The [native USB-C adapter](fetap-usb-c-adapter.pc) is an alternate panel connection. The 28 × 22.79 mm two-layer board uses a GCT USB4105-GF-A-060 top-mount receptacle (LCSC C3025063) and two 5.1 kΩ 1% pull-downs (C105580), one per CC pin. The receptacle joins both orientations' USB 2.0 data pins, VBUS pins and grounds. Its four plated shell slots connect to board ground. Both SBU connections are open. The existing main board retains USB data protection and the original power management. [GCT land pattern](https://gct.co/files/drawings/usb4105.pdf)

Solder one short shielded USB 2.0 pigtail to adapter J2. Keep the data pair twisted up to the terminations. The main end uses a JST PHR-6 housing (C157952) with four SPH-002T-P0.5S contacts (C111515). Verify crimp conductor gauge and insulation diameter. Secure the cable through the two rear strain-relief holes and attach the adapter by the two Ø2.7 mm mounting holes, spaced 20 mm apart. Check the bracket height, plug overmold clearance and insertion load against the donor shell before cutting it.

| Adapter J2 pad | Signal | Main J1 cavity |
| --- | --- | --- |
| 1 | GND | 1 |
| 2 | D− | 3 |
| 3 | D+ | 2 |
| 4 | VBUS | 6 |

Leave main J1 cavities 4 and 5 empty. Meter the actual pin map, both 5.1 kΩ CC paths and VBUS-to-ground resistance before applying power. Inspect solder wetting on the short shell stakes and check plug retention, enumeration, USB audio, suspend and VBUS behavior in both plug orientations. The design is for the FeTAp USB full-speed device path.

The native `Adapter fabrication` recipe exports the outline, two copper layers, solder mask, paste, and PTH/NPTH drills. PCBcraft reports zero ERC and DRC findings and matches the exported copper and drill files to the board. The fitted bracket and local reflow process still need a prototype check.
