# PCB layout checklist: rotary-telephone USB-C board

Target: 4-layer (`JLC04161H-7628`, 1.6 mm: `F.Cu` Sig / `In1.Cu` Solid GND / `In2.Cu` Solid GND / `B.Cu` Sig+GND), 90 x 65 mm, JLCPCB fab + PCBA, all SMD on top (`158` parts / `142` assembled JLC parts across `61` BOM rows: `111` Basic, `31` Extended, `98` nets). USB-C (FS via ESP32-S3 native USB) -> USBLC6-2SC6 (`U1` + `C36` 100 nF on VBUS) -> 1 A PTC (`F1`) -> `SMF5.0A` 5 V power TVS (`D14`) -> AP2112K-3.3 (`U2`); ESP32-S3-WROOM-1 (PCB antenna, `H4_NYLON` standoff); ES8311 (`U4`, QFN-20, 0.4 mm pitch, analog rail via ferrite `FB1`); handset mic & earpiece (`D12–D13` bidirectional 5 V ESD + `FB2–FB3`/`FB7–FB8` 600R@100MHz RF ferrites, 2-stage RC bias + `BAV99` clamp `D7`); differential line out (47 kΩ bleeders + `G6K-2F` relay `K1` + `AO3400A` MOSFET `Q1`/`Q2`); 4-pin switched 3.5 mm TRS jack (`J4`, `D9–D11` bidirectional 5 V ESD + `FB4–FB6` 600R@100MHz RF ferrites, `R22` 1 kΩ sleeve ground-lift + `R26` 2.2 kΩ DC path + `R47`/`D6` tip-switch clamp); rotary dial, hook, and expansion inputs with `USBLC6-2SC6`/`BAV99` ESD clamps and inline RC filters; bell driver (TPS2553 current-limited 5 V switch -> TPS61170 1.2 MHz boost to 28.3 V with 3× `C29823` parallel caps -> DRV8871 H-bridge, TVS clamps) in the bottom-right corner; 15 top-side test pads (`TP1–TP15`). One GND net, unbroken on `In1.Cu` and `In2.Cu` and poured/stitched on `F.Cu` and `B.Cu`.

Tags: **[2L]** applies specifically to 2-layer boards (superseded by 4-layer `JLC04161H-7628`). **(judgment)** marks a number that is engineering convention rather than a value printed in the cited source.

Researched 2026-12-01; board upgraded to 4-layer and re-audited 2026-12-07 at `HEAD` (`1157` tracks, `247` vias, `zones: 4`). Vendor pages change, so re-check JLCPCB numbers against the live capabilities page before ordering.

---

## Decisions the sources settle

### D1. 2-layer layout: keep the bottom layer a near-solid GND plane and route on top **[2L]**
- **Yes, do this.** Espressif's 2-layer guidance: top = "Signal traces and components"; bottom = "Do not place any components on this layer and keep traces to a minimum. Please make sure there is a complete GND plane for the chip, RF, and crystal." Route the 3.3 V supply on top as much as possible and use vias to the bottom "only when absolutely necessary." Source: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
- **Acceptable slicing.** No source gives a percentage. Here is a rule that follows from the sources' return-path arguments (TI SLYT512: a trace crossing a split forces its return current around the gap, producing "radiation and high ground inductance"):
  - Bottom-layer traces are short "jumpers" only, used to cross under a top trace. Target 10 mm or less each, with at least one GND stitching via on each side of the jumper **(judgment)**.
  - Keep jumpers out from under: the USB D+/D- pair; the ES8311 and its analog nets (MIC, OUT, VMID/ADCVREF caps); the module footprint and the copper next to the antenna; the AP2112K and its input and output caps.
  - Never run a jumper perpendicular beneath a top-layer signal. A jumper may cut only a plane region that no top-layer return current needs. A long, thin slot (for example 30 mm by 0.5 mm) is worse than a wide, short one.
  - Sources: https://www.ti.com/lit/pdf/SLYT512 and https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
- **Top-layer GND pour.** Fill unused top area with GND and stitch it to the bottom plane. This gives the top-layer traces coplanar return paths and fills the gaps that bottom jumpers leave. Espressif asks for ground copper and stitching vias around USB, UART, crystal and RF.

### D2. Is 4-layer advisable? What does it cost at JLCPCB?
- Espressif recommends 4-layer: "A four-layer PCB design is recommended". The stack is L2 = solid GND with no signals, L3 = power with GND under the RF and crystal. It also says 2-layer "can also be used." The S3-WROOM-1 module carries its own RF, crystal and flash on its internal multilayer PCB. The base board only has to give a solid GND under and around the module. Source: same Espressif page as D1.
- For this design (USB 2.0 FS at 12 Mbit/s, an 8–48 kHz audio codec, slow GPIO, 90 x 65 mm, only about four "busy" nets), **a 2-layer board with D1 discipline is adequate**. Choose 4-layer if routing cannot close without more than a handful of bottom jumpers near the codec or USB, or if a first spin shows audio hum or Wi-Fi-TX buzz in the earpiece path **(judgment)**.
- **Cost.** JLCPCB's $2 / 5 pcs promotional price covers 1–2-layer boards up to 100 x 100 mm, but 4–8-layer boards only up to 50 x 50 mm. A 90 x 65 mm board therefore qualifies for the promo as 2-layer but not as 4-layer.
  - JLCPCB's published standard 4-layer board charge is **$70.6/m²** (100 x 100 mm x 100 pcs = $70.60 board, $106.30 total).
  - For 5 prototype pieces at 90 x 65 mm, expect roughly **$2–5 for 2-layer vs. roughly $7–20 for 4-layer** before PCBA and shipping. This range is an estimate; get the exact figure from the instant quote. PCBA setup fees and per-part costs barely change between the two, so the difference stays small in absolute terms.
  - Sources: https://jlcpcb.com/blog/free-assembly-for-1-6-layer-pcbs-and-discounts-on-8-20-layer-pcba and https://jlcpcb.com/blog/special-discount-on-quality-4-layers-pcbs
- JLCPCB 4-layer default inner copper is 0.5 oz, and the minimum trace/space is 0.09/0.09 mm vs. 0.10/0.10 mm on 2-layer. Source: https://jlcpcb.com/capabilities/pcb-capabilities

### D3. Split AGND/DGND for the ES8311, or one ground?
- **Use one ground plane. Do not split it.** Partition by placement instead.
  - **Everest ES8311 datasheet (Rev 7.0, typical application circuit):** "In the layout, chip is treated as a analog device." The AGND symbol connects to "GND(SYS)" through "0R", which is a single tie, not a separate floating ground. Pins: DVDD/DGND = 4/5, AVDD/AGND = 11/10, exposed pad 21. https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf (Espressif-hosted copy of the Everest datasheet)
  - **TI (SLYT512):** "It is always preferable to use only one ground plane, partitioning the PCB into digital and analog sections". Put "AGND and DGND pins ... connected to each other and to the analog ground plane." https://www.ti.com/lit/pdf/SLYT512
  - **ADI (Analog Dialogue, "Grounding (Again)"):** "The AGND and DGND pins should be joined together externally to the same low impedance ground plane with minimum lead lengths." If both pins go to the digital ground, "your analog input signal is going to have digital noise summed with it." https://www.analog.com/en/resources/analog-dialogue/articles/grounding-again.html
  - **Ott (Partitioning and layout of a mixed-signal PCB, 2001; cited by TI):** one plane, partitioned, with routing discipline. A split plane creates more problems than it solves.
- **Practical result for this board.** Tie ES8311 pins 5, 10 and the exposed pad 21 directly to the single GND pour with vias at the pins. Use a 0R or net-tie only if your EDA tool needs it to merge net names; it is not a physical split.

---

## A. Grounding and return paths

1. [x] **[2L]** The bottom layer is a continuous GND pour. Bottom-layer traces follow the D1 limits: jumpers of 10 mm or less, none under USB, codec analog, the module or the LDO. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
   - *Accepted:* `B.Cu = 444.66 mm` of `3024.65 mm` (`14.70 %`); `12` connected `B.Cu` runs `> 10 mm` (`max 98.16 mm` `+3V3` star trunk), `0` entries in all `9` `BCU_KEEPOUTS`; `EN = 9.72 mm` (`0.00 mm` `B.Cu`).
2. [x] Run a plane-crossing check. Select each critical top-layer net (USB D+/D-, MCLK, BCLK, LRCK, DOUT/DIN, MIC1P/N, OUTP/OUTN) and confirm that no bottom-layer gap lies directly beneath any part of it. https://www.ti.com/lit/pdf/SLYT512
   - *OK / Accepted:* `0` `I2S_MCLK/I2S_*` `B.Cu` crossings, `0` `I2C/+5V` analog-zone intrusions, `3` analog/codec `B.Cu` crossings (`+3V3A` under `AMP_N`, `AMP_P`, `MIC_N`), `32` `B.Cu` crossings beneath `F.Cu` USB traces (FS only).
3. [x] Place parts by partition. Keep the USB, power and ESP32 module on the "digital" side. Keep the ES8311 analog pins, mic input, earpiece and jack routing, and the relay contacts on the "analog" side. Digital traces must not enter the analog area on either layer. https://www.ti.com/lit/pdf/SLYT512
   - *OK:* Digital (`J1/U1/U2/U3`), analog (`U4/K1/J4/J5`), and bell (`U5–U7/J8`) are separated (`U6` `38.0 mm` from `U4`, `0` digital intrusions).
4. [x] Stitch GND vias across the whole board. Use a grid of about 5 mm or less near the module/antenna, USB and codec, and about 10 mm elsewhere **(judgment; λ/20 at 2.4 GHz in FR-4 is ≈3 mm)**. Also stitch along the board edges. Espressif asks for "sufficient ground copper and dense ground vias ... near the antenna." https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
   - *Accepted:* `105` grid/edge stitching vias (`5.0 mm` dense / `9.0 mm` sparse / `5.0 mm` edge pitch); top (`13` vias) and bottom (`16` vias) edges dense, left (`9` vias) skips `J1`, right (`3` vias) has a `48 mm` gap at `J2`/`J8`.
5. [x] Remove isolated top-layer copper islands, or stitch each with at least 2 vias. Every component GND pad must connect to the pour fully, not through a thin trace: "make full contact with the ground pour rather than connecting through traces." Same Espressif URL.
   - *OK:* `apply_routes.py` enables `remove_unconnected_islands: true` (`zones: 2`, `PCBcraft DRC total: 0`); bottom `GND` pour is one `~5023 mm²` connected plane.
6. [x] When a signal changes layer, place a GND via within about 1 mm of the signal via (USB, I2S clocks) **(judgment)**. Espressif asks for "a pair of ground return vias at each transition" on USB. Same Espressif URL.
   - *Accepted:* `96` non-GND vias total; `0` have a GND via `≤ 1.0 mm` center-to-center (`4` within `1.6 mm` c2c); the two `USB_DP_EXT` bridge vias sit `2.42 mm` and `3.61 mm` c2c from nearest GND vias.

## B. Power and decoupling

7. [x] Module supply: a 10 µF capacitor plus a 0.1 µF capacitor at the WROOM 3V3 pin, with GND vias placed directly at each capacitor's ground pad. Espressif: "Add a 10 µF capacitor before the power trace enters the chip ... 0.1 µF or 1 µF in parallel"; "ground vias close to each decoupling capacitor's ground pad." Same Espressif URL.
   - *OK:* `C9` (`10 µF`) `2.76 mm` and `C10` (`100 nF`) `1.35 mm` from `U3.2`, with local GND vias `(62.50, 4.90)` and `(61.10, 7.50)`.
8. [x] The 3V3 trace from the LDO to the module is at least 25 mil (0.635 mm) wide. Espressif: main 3.3 V traces "no less than 25 mil". Other power traces are 10 mil or wider. If 3V3 must change layer, use at least 2 vias. Same Espressif URL.
   - *OK (trunk) / Accepted (branches), FeTAp board 2026-12-24:* `+3V3` main trunk (`U2.5 → U3.2`) is `59.7 mm`, **`0.65 mm`** on `F.Cu` and **`0.80 mm`** on `B.Cu`, `2` vias per layer change, about `38 mΩ`. Branches are `0.35 mm` and narrower (`23.57 mm` necked, `2.17 mm` at `0.18 mm` at `U4` pads `3/4`).
9. [x] The module and supply are sized for TX peaks. The WROOM-1 draws up to **355 mA** peak (802.11b at 20.5 dBm), and Espressif specifies the external supply for **≥0.5 A**. The AP2112K is rated 600 mA. Keep the LDO input and output caps within about 2 mm of its pins **(judgment)**, and ground both caps at a common via cluster. https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf
   - *OK:* `C2` (`4.7 µF 25 V`, `3.43 mm`) & `C3` (`100 nF`, `3.37 mm`) on `VIN`; `C6` (`100 nF`, `2.04 mm`) & `C4` (`10 µF`, `3.78 mm`) on `VOUT`; `U2` rotated `270°` with open GND copper and thermal via cluster.
10. [x] ES8311 decoupling: "decoupling and filtering capacitors should be located as close to the device package as possible." Place 0.1 µF plus a larger cap (10 µF suggested) on each of DVDD (pin 4), PVDD (pin 3) and AVDD (pin 11). Put the 1 µF caps on VMID, ADCVREF and DACVREF (pins 14–16) right at the pins, returned to the local GND vias. https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf
    - *OK:* *Accepted, FeTAp board 2026-12-24:* with `0603` parts `C12–C19` sit `1.50–4.70 mm` from pins `3/4/11/14–16` (`C15` `2.70`, `C17` `1.65`, `C18` `2.64`, `C19` `3.96 mm`; each farther than with `0402`), tied to `CODEC_GND_VIAS`. Watch codec noise on the prototype.
11. [x] Analog rail: place the ferrite bead and its downstream 10 µF + 0.1 µF next to the ES8311 AVDD pin, not at the LDO. The AVDD trace must not pass under or near the module, USB or relay coil **(judgment, follows SLYT512's "filter or regulate before feeding the analog circuitry")**. https://www.ti.com/lit/pdf/SLYT512
    - *OK:* `FB1`, `C7` (`10 µF`), `C8` (`100 nF`), `C15`, and `C16` sit directly beside `U4.11` (`analog_filter` `BCU_KEEPOUT`).
12. [x] CHIP_PU (EN) has an RC delay (R = 10 kΩ, C = 1 µF), with the capacitor next to the module pin. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html
    - *OK:* `R4` (`10 kΩ`) and `C11` (`1 µF`, `4.79 mm` from `U3.3`) with `R55` (`100 Ω`) to `SW1`; `EN = 9.72 mm` (`0.00 mm` `B.Cu`).

## C. USB (Full Speed via ESP32-S3 GPIO19 = D-, GPIO20 = D+)

13. [x] Route D+/D- as a parallel, equal-length pair, surrounded by GND copper, over continuous GND. Do not use vias if possible. Espressif's target is 90 Ω ±10% differential.
    - **[2L]** On 1.6 mm 2-layer FR-4, a 90 Ω edge-coupled pair over the bottom plane needs very wide traces. Use coplanar-with-ground geometry from the JLCPCB impedance calculator, or choose 0.8 mm board thickness.
    - At FS (12 Mbit/s), keep total length under about 50 mm and the impedance target becomes non-critical **(judgment)**.
    - Sources: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html and https://jlcpcb.com/pcb-impedance-calculator
    - *Accepted:* `USB_DP`/`USB_DN` (`55.89/54.67 mm`, skew `1.22 mm`) + `*_ESP` (`2.42/2.42 mm`) are `100 % F.Cu`; `USB_DP_EXT`/`USB_DN_EXT` (`10.89/12.11 mm`) use a `1.88 mm` `B.Cu` pin-swap bridge (`2` vias). Matched total = `69.20/69.20 mm` (`0.00 mm` skew); FS only.
14. [x] Reserve 22–33 Ω series resistors, plus optional capacitor-to-GND pads (DNP), on D+/D- close to the ESP32 module pins. Espressif: "series resistors (initial value can be 22/33 Ω) ... place them close to the chip." Same Espressif URL.
    - *OK:* `R35`/`R36` (`22 Ω`) sit `2.42 mm` from `U3.13/14`.
15. [x] Keep the USB connector and USB traces as far as possible from the antenna: "the USB port ... must be as far away from the antenna as possible." Put the connector on the board edge opposite the module's antenna end. Same Espressif URL.
    - *OK:* `J1` sits on the left edge; min USB-to-antenna keepout distance = **`10.36 mm`**.
16. [x] On the USB-C receptacle, connect both D+ pins together and both D- pins together right at the connector, with the shortest possible stub. Tie the shell/mounting tabs to GND with several vias. Each CC pin gets its own 5.1 kΩ pull-down **(USB Type-C spec, sink role)**.
    - *OK:* `A6/B6` and `A7/B7` tie at `J1`; `S1` shell legs tie directly to `GND` (`J1_SHELL_KEEPOUT`: `0` violations); `R1`/`R2` (`5.1 kΩ`) on `CC1`/`CC2`.

## D. ESP32-S3-WROOM-1 module and antenna

17. [ ] The PCB antenna sits **outside the base-board outline**, with the feed point at the board edge. This is the preferred option. If it cannot extend past the edge, cut away the board on both sides of and below the antenna, using the keepout drawing (Fig. 26, "Keepout Zone for ESP32-S3 Module's Antenna"). Never mount the module mid-board with a four-sided cutout. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
    - *Open (user mechanical decision):* `U3` sits flush with the top edge inside `ANTENNA_KEEPOUT` (`x 63.5–84.5, y 0–7.0 mm`). Keep the `90 × 65 mm` placeholder outline / `H1–H4` holes open until matched to the target enclosure.
18. [x] Under the module's antenna area (the 18 x 6 mm "Antenna Area" region in WROOM-1 land-pattern Fig. 11-1) and the keepout zone: no copper on **any** layer, no traces, no vias, no components, no silkscreen-only exceptions for copper. This applies to both pours **[2L]**. https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf
    - *OK:* `ANTENNA_KEEPOUT` has `0` tracks, `0` vias, and notched pours on both layers.
19. [ ] Inside the final enclosure, the antenna has **≥15 mm** clearance in all directions (handset, metal parts, wiring, the bell). Same Espressif URL as item 17.
    - *Open (user enclosure check):* Verify ≥15 mm clearance in the phone enclosure, including from the bell's metal gongs.
20. [x] The module's exposed GND pad uses the land-pattern "Via for thermal pad" array, stitched to the bottom plane. Keep the bottom plane solid under the whole module body (the non-antenna part). Datasheet Fig. 11-1, URL as in item 18.
    - *OK:* `U3.41` has `9` thermal vias inside the `module` `BCU_KEEPOUT` (`0` `B.Cu` signal intrusions).
21. [x] Keep the relay, relay coil driver, LDO, crystal-like clocks (MCLK) and the UART header away from the antenna end. UART lines get GND copper on both sides and stitching vias. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
    - *OK:* `K1`, `U2`, `U4`, and `J2` (`R54 = 100 Ω`) sit well clear of `ANTENNA_KEEPOUT`.

## E. Mixed-signal audio (ES8311)

22. [x] Connect ES8311 AGND (10), DGND (5) and the exposed pad (21) all to the single GND pour with vias at the pins. Do not split the plane (see D3). https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf and https://www.ti.com/lit/pdf/SLYT512
    - *OK:* Single `GND` pour; `U4.5`, `U4.10`, `U4.20`, and `U4.21` (`4` EP vias) tie directly to `GND`.
23. [x] Orient the ES8311 so its digital pins (MCLK 2, SCLK 6, LRCK 8, ASDOUT 7, DSDIN 9, CCLK/CDATA 1/19) face the ESP32. Its analog pins (MIC1P/N 18/17, OUTP/N 12/13, VMID/REF 14–16) should face the analog area, with no digital trace crossing the analog side. Pin numbers come from the datasheet. The partitioning rule is from TI. https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf
    - *OK:* `U4` rotated `90°` (`0` `I2C/+5V` analog-zone intrusions).
24. [x] Route MCLK (up to 12.288 MHz), the fastest and highest-energy clock, short, with GND pour on both sides. Keep it at least 3 mm from MIC1P/N and OUTP/N **(judgment)**. Add a 22–33 Ω series resistor at the ESP32 end **(judgment)**.
    - *Accepted:* `I2S_MCLK` (`27.90 mm`, `6.60 mm` `B.Cu`, `R37 = 22 Ω` at `U3.4`) has `0` `B.Cu` crossings with `I2S_*`, passing `1.86 mm` from `CODEC_MICP`.
25. [x] Route MIC1P/MIC1N as a tight pair (side by side, equal length) from the JST/handset connector through the 1 µF coupling caps to pins 18/17. Take mic bias from a filtered, quiet node and return it to the codec's local GND, not through a path shared with the relay coil or the USB return **(judgment)**.
    - *OK:* `CODEC_MICP`/`CODEC_MICN` (`4.23/3.81 mm`) and `MIC_P`/`MIC_N` route `100 % F.Cu` inside `mic_analog`/`mic_traces` `BCU_KEEPOUTS`; 2-stage RC bias (`R9 1 kΩ` + `C40 22 µF` + `R48 1.5 kΩ`) + `D7` (`BAV99`) clamp return to `CODEC_GND_VIAS`.
26. [x] Route OUTP/OUTN (pins 12/13) as a tight pair through the 1 µF caps to the relay contacts and on to the earpiece connector. The relay contact traces form part of the analog path: keep them away from the coil drive traces and the MOSFET.
    - *OK:* `CODEC_OUTP`/`CODEC_OUTN` (`7.60/7.48 mm`, skew `0.12 mm`) and `AMP_P`/`AMP_N` (`23.83/23.81 mm`, skew `0.02 mm`) route `100 % F.Cu` through `C23`/`C24` (`22 µF`), `R51`/`R52` (`47 kΩ` bleeders), and `R14`/`R15` (`33 Ω`) to `K1` (`K1_FCU_KEEPOUTS`: `0` non-audio tracks).
27. [x] Route the 3.5 mm jack path (passive) entirely within the analog/jack partition (`jack_relay` / `jack_handset_bottom` `BCU_KEEPOUTS`, no digital crossings on either layer). Keep `JACK_TIP` isolated from direct board `GND`: ground-lift `JACK_SLEEVE` to `GND` through `R22` (`1 kΩ`) at local `CODEC_GND_VIAS` (`13.25, 52.00`) inside the analog partition (not next to USB or the module) so plug-in ESD and mixer ground-loop hum currents stay out of the digital area **(judgment)**, keep `R26` (`2.2 kΩ`) fitted across `JACK_SUM_OUT`/`JACK_SLEEVE` for DC continuity, clamp `JACK_TIP_SW`/`JACK_TN` with `R47` (`1 kΩ`) + `D6` (`BAV99`), and use a 4-pin switched TRS jack (or optional 5-pin isolated-switch TRS) on `J4`.
    - *OK (reconciled with `README.md`):* All jack passive nets route `100 % F.Cu` in the analog/jack partition with `R22` (`1 kΩ`), `R26` (`2.2 kΩ`), `R47` (`1 kΩ`), `D6` (`BAV99`), `R23`/`R24` (`220 Ω` 1206), and `Q2` (`AO3400A`) interlock.

## F. Relay and inductive load (G6K-2F, 5 V coil)

28. [x] Place the flyback diode right across the relay coil pins, with less than 5 mm of loop **(judgment)**. Diode reverse voltage ≥10x the circuit voltage, with forward current rating above the coil current. Omron: "Employ a diode having a reverse breakdown voltage of more than 10 times the circuit voltage". https://media.digikey.com/pdf/Other%20Related%20Documents/Omron%20Other%20Doc/Relay%20Technical%20Pages.pdf
    - *OK:* `D2` (`1N4148W`, 100 V reverse) sits `2.87/3.11 mm` across `K1.1`/`K1.8` (`100 % F.Cu`).
29. [x] Keep the coil current loop (5 V → coil → MOSFET drain, MOSFET source → GND via) small, and return it to GND on the digital/power side of the board. Gate resistor and pulldown go at the MOSFET. The coil loop must not overlap the analog area's GND return paths **(judgment, per SLYT512 partitioning)**.
    - *OK:* `Q1.2` / `R17.2` return to dedicated `CODEC_GND_VIAS`, with `R16` (`10 kΩ`), `R17` (`100 kΩ`), and `Q2` (`AO3400A`) interlock at `Q1` gate.

## G. ESD and connectors

30. [x] Place the USBLC6-2SC6 as close to the USB-C receptacle as possible. Route D+/D- **through** its pads, with no stub and no via between the connector and the TVS. Give its GND pin the shortest path to the plane (vias at the pad). ST: the device should go "as close as possible to the disturbance source (generally the connector)". ST also shows 10 mm x 0.5 mm tracks (~6 nH) adding ~144 V each to the clamp voltage. https://www.st.com/resource/en/datasheet/usblc6-2.pdf and https://www.ti.com/lit/an/slva680/slva680.pdf
    - *OK:* `U1` sits `9.2 mm` center-to-center from `J1`, routed flow-through (`USB_DN_EXT`/`USB_DP_EXT` → `USB_DN`/`USB_DP`) with local GND via `(13.80, 20.00)` at `U1.2`.
31. [x] Put a 100 nF capacitor from VBUS to GND right at the USBLC6 VBUS pin. https://www.st.com/resource/en/datasheet/usblc6-2.pdf
    - *Closed (Fixed):* `C36` (`100 nF` 0603, `C14663`) is placed directly on `VBUS` at `U1.5` (`1.90 mm` from the pin) with local GND via `(19.05, 20.00)`.
32. [x] Treat the area between the connector and the TVS as a keep-out for unprotected traces, and use only curved or 45° corners there (no 90° corners). TI SLVA680 summary: "Place the TVS as near to the connector as design rules allow"; "Do not use stubs between the TVS and the Protected Line". https://www.ti.com/lit/an/slva680/slva680.pdf
    - *OK:* `J1_SHELL_KEEPOUT` clear (`0` intrusions); 45° flow-through segments only between `J1` and `U1`.
33. [x] Place the dial and hook JST inputs' series R and C to GND at the connector, as the first parts the signal meets. Return each C to the GND pour with its own via, so ESD and contact bounce energy stays at the board edge. Optional TVS diodes go at the connector too. https://www.ti.com/lit/an/slva680/slva680.pdf
    - *Accepted:* `U8`/`U9` (`USBLC6-2SC6` + `C41`/`C42` `100 nF`) sit directly north of `J6`/`J7` (`5.25–7.44 mm`; `*_EXT` `4.59–5.57 mm`, `100 % F.Cu`, `0` vias), followed inline by `R27–R34` (`8.91–12.14 mm`, `*_SW` `6.60 mm`) and `C25–C28` (`12.71–14.01 mm`) each with a dedicated GND via; `U10` (`C43`) and `R53`/`D8` protect `J3` (`2.96–5.80 mm`, `100 % F.Cu`, `0` vias).

## H. Manufacturability: JLCPCB DFM (2-layer, 1 oz)

34. [x] Trace and spacing are at least 0.10 / 0.10 mm absolute minimum. Use 0.15 / 0.15 mm or wider for robustness **(judgment)**. Pad-to-track clearance is at least 0.1 mm. https://jlcpcb.com/capabilities/pcb-capabilities
    - *OK:* Min track width `0.18 mm` (`U4` escapes), min track-to-track & pad-to-track clearance `0.2017 mm`, min via-to-track `0.2000 mm`.
35. [x] Via drill is at least 0.15 mm and via pad at least 0.25 mm, with hole-to-hole spacing of 0.2 mm or more. A default of 0.3 mm drill / 0.6 mm pad is recommended for stitching **(judgment)**. PTH annular ring is at least 0.18 mm minimum, with **0.25 mm recommended** on 2-layer. https://jlcpcb.com/capabilities/pcb-capabilities
    - *OK:* All `229` vias are `0.60/0.30 mm` (`min` hole-to-hole `0.509 mm`); `J2` pads enlarged to `1.70 mm` (`1.10 mm` drill, `0.30 mm` ring), `J4–J8` `1.70/1.80 mm` pads (`1.00 mm` drill, `0.35/0.40 mm` ring).
36. [x] Copper-to-routed-edge is **≥0.2 mm** minimum. Pull pours back 0.3–0.5 mm **(judgment)**, more if the board will be V-cut. https://jlcpcb.com/capabilities/pcb-capabilities
    - *OK:* Zone inset `0.30 mm`; min routed copper edge clearance `0.6010 mm`.
37. [x] Solder mask is 1:1 with the pads. The minimum mask dam is **0.10 mm** (green) or 0.13 mm (black/white). On the ES8311 0.4 mm-pitch QFN, pads about 0.2 mm wide leave about 0.2 mm gaps, so a dam fits in green; check it in Gerbers. https://jlcpcb.com/capabilities/pcb-capabilities
    - *OK:* `U4` (`WQFN-20`) `0.200 mm` pads on `0.40 mm` pitch leave `0.200 mm` solder-mask dams; verify in Gerbers.
38. [x] No open vias in SMD pads (QFN exposed pad, module thermal pad). JLCPCB: solder "may wick through the via", causing voids and cold joints. Tent or offset the vias, or pay for resin-plugged via-in-pad. Use a windowpane paste aperture on the exposed pads. https://jlcpcb.com/help/article/via-in-pad-pofv-guide and https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
    - *Accepted:* `21` fixed GND/thermal vias sit in exposed pads (`U3.41`: `9`, `U4.21`: `4`, `U6.7`: `2`, `U7.9`: `6`); `0` unexpected vias in SMD pads. Order with tented vias and verify/segment a windowpane solder-paste aperture on `U4` EP (and `U6`/`U7` EPs).
39. [x] Footprints follow **IPC-7351B medium or low density**. JLCPCB does not support high density. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
    - *OK:* EasyEDA/JLCPCB footprints used throughout (`137` parts, `128` assembled).

## I. Thermal

40. [x] AP2112K (SOT-25, θJA **184 °C/W** with no heatsink). Dissipation is (5.0 − 3.3) V x I. At a 150 mA average, P ≈ 0.26 W, a rise of ≈47 °C on minimum copper. Give the GND/VOUT pins at least about 1 cm² of top pour plus vias to the bottom plane **(judgment)**. Keep the LDO away from the codec and the module antenna. https://cdn.sparkfun.com/assets/2/e/d/f/2/AP2112_datasheet.pdf
    - *OK:* `U2` rotated `270°` with open GND copper to the right and a thermal via cluster (`(21.00, 10.50)`, `(23.60, 10.50)`, `(23.60, 11.60)`), separated from `U4` (`27.5 mm`) and `ANTENNA_KEEPOUT`.
41. [x] Balance copper between top and bottom to limit reflow warpage. JLCPCB flags pad thermal design (tombstoning on 0402 caps tied to big pours) and copper balance. Use thermal reliefs on small passive pads connected to pours. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
    - *OK:* Both layers poured with `GND` using thermal reliefs (`spoke_width_nm: 400000`, `thermal_gap_nm: 300000`).

## J. Assembly, silkscreen and fiducials

42. [x] Fiducials: JLCPCB PCBA requires edge rails (**≥5 mm**) and **3–4 fiducials**: 1 mm bare-copper dots with a 2 mm mask opening, ≥3.35 mm from the edge including the clearance area. JLCPCB adds rails and fiducials if missing. Add 3 board-level fiducials in non-collinear corners. https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order
    - *OK:* `FID1–FID3` (`1.0 mm` copper, `2.0 mm` mask) in three non-collinear spots with `F.Cu` keepouts (`FIDUCIAL_CLEARANCE = 2.0 mm`).
43. [x] Keep component bodies **≥2.5 mm** from the board edge, or plan for edge rails. The USB-C receptacle and the antenna overhang need rails or a panel; tell JLCPCB whether to remove the rails. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
    - *Accepted:* `8` parts sit `< 2.5 mm` from the edge (`J1` `-0.49`, `U3` `0.00`, `J8` `0.45`, `J2` `1.45`, `J3` `1.75`, `J4` `1.75`, `J6` `1.95`, `J7` `2.00 mm`); order with edge rails.
44. [ ] Silkscreen: line width ≥0.15 mm, text height ≥1.0 mm, and ≥0.15 mm clearance from pads. Mark pin 1 and polarity on the diode, QFN and connectors. Check polarity in JLCPCB's 2D placement preview. Keep the antenna keepout free of copper (silkscreen there is harmless). https://jlcpcb.com/capabilities/pcb-capabilities
    - *Open (pre-order 2D preview check):* Silkscreen (`1.0 mm` height / `0.15 mm` stroke, `_place_references`, `U4`/`K1` silk pullback, square Pad 1 + Pin-1 silk triangles on `J2–J8`) is clean; verify CPL rotations for `SW1`/`SW2` (90° shorts to `GND`), `D1` (180°), `U4`, `K1` (polarized coil), and `J7` vs `J4/J5/J6/J8` in JLCPCB's 2D preview before ordering.

## K. Testability and bring-up

45. [x] Add test pads (≥1 mm, on top) for VBUS (after the PTC), 3V3, AVDD (after the ferrite), GND (2 or more), CHIP_PU/EN, GPIO0 (boot strap) and U0TXD/U0RXD. Strapping pins GPIO0/3/45/46 must stay accessible and must not be loaded by test circuitry. Keep UART pads away from the antenna. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html and https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
    - *OK:* `15` top-side `1.0 mm` test pads (`TP1–TP15`: `+5V`, `+3V3`, `+3V3A`, `GND`×2, `EN`, `BOOT`, `VBELL`, `VBUS`, `VBST_IN`, `I2S_MCLK`, `I2S_BCLK`, `I2S_LRCK`, `I2S_DOUT`, `I2S_DIN`) + `J2` (`UART`, `R54 = 100 Ω`) clear of `ANTENNA_KEEPOUT`.

---

## FeTAp 791-1 routed board

These figures supersede the historical rectangular-board measurements.

- **Parts:** `156` schematic parts, `96` nets, `139` JLC placements in `56` BOM rows. All chip passives are `0603` or larger.
- **Copper:** `1095` segments, `254` tented vias and `0` inner-layer tracks. U3, U4, U6 and U7 use 4, 3, 2 and 2 adjacent ground vias. No plated via drill intersects a mask or paste opening. The 11 new vias have at least 0.3519 mm land-to-mask clearance. Confirm ordinary mask coverage for closer legacy vias if JLCPCB defaults to plugging.
- **Checks:** `0` placement problems and `0` keepout intrusions; min via-to-track `0.2000 mm`, min edge `0.6328 mm`, `0` vias in SMD pads; `0` analog-zone intrusions; KiCad 9 refill/DRC `0` unconnected, only footprint-library warnings; PCBcraft reports zero ERC and DRC findings after moving crowded footprint outlines off the production legend.
- **Signals:** USB `18.23/19.18 mm` on `F.Cu`; `I2S_MCLK` `77.49 mm` (`36.67 mm` `B.Cu`), `1.86 mm` from `CODEC_MICP` on `F.Cu` and crossing under it on `B.Cu` with both ground planes between; `10` analog `B.Cu` crossing pairs.
- **Module decoupling (accepted):** from `U3.2`, `C9` (`10 µF`) is `2.56 mm` and `C10` (`100 nF`) `4.28 mm` (`3.43 mm` with `0402`), on a short stub from the trunk. Swapping them does not fit beside `TP5`.
- **Silkscreen:** name, `REV A`, date and logo near `(55–78, 45–50)`. PCBcraft passes the 0.25 mm legend-to-mask rule. Pin-1 dots, cathode bars and test-point rings were checked in the top legend Gerber. `R36` and `TP12–TP15` references are on `F.Fab` because the `0603` parts leave no legible space.

- **Prototype validation:** Check U3 temperature during sustained Wi-Fi TX, U6 and U7 temperatures during repeated bell ringing, and codec noise in the closed enclosure.

## Rectangular board audit summary (superseded)

- **Stackup & planes:** 4-layer JLCPCB `JLC04161H-7628` (`1.6 mm`: `F.Cu` 35 µm / prepreg 210.4 µm / `In1.Cu` 15.2 µm solid GND / core 1065 µm / `In2.Cu` 15.2 µm solid GND / prepreg 210.4 µm / `B.Cu` 35 µm). `0` routed tracks on `In1.Cu`/`In2.Cu` → `0` return-plane slots under USB, I2S, codec analog, LDO, module, or boost.
- **BOM & nets:** `158` parts (`142` assembled JLC parts across `61` rows: `111` Basic, `31` Extended; `16` unassembled: `R12` DNP + `TP1–TP15`), `98` nets.
- **Tracks & vias:** `1157` tracks (`1157` segments), `247` vias (`153` GND, `94` signal; `21` EP fixed + `113` `FIXED_VIAS` + grid/edge/return stitching). Length: `F.Cu = 2523.63 mm`, `B.Cu = 478.85 mm (15.95 %)`, `Total = 3002.48 mm`. Right-edge stitching: `12` GND vias (`8.00 mm` max vertical gap).
- **Keepouts (`autoroute.py check && autoroute.py audit`):** `0` placement problems; `H1–H4 r=3.5 mm` (`0` tracks, `0` vias; `H4_NYLON` mandates nylon standoff); `J1` metal-shell `F.Cu` (`0` non-GND tracks, `0` inner tracks, `0` vias); `K1` `F.Cu`/body (`0` non-audio tracks, `0` pad-keepout tracks, `0` vias); `ANTENNA_KEEPOUT` (`0` tracks, `0` vias, min USB dist `10.36 mm`); `9` `BCU_KEEPOUTS` (`0` `B.Cu` entries); bottom connector gaps `J4<->J5 = 2.11 mm`, `J5<->J6 = 2.08 mm`, `J6<->J7 = 2.22 mm`, `J7<->J3 = 2.75 mm`.
- **Clearances & PCBcraft reload DRC:** Min via-to-track `0.2000 mm`, min edge clearance `0.5500 mm`, `< 0.1 mm` segments `0`, unexpected SMD pad vias `0`; PCBcraft reload refill + DRC: `zones: 4` (`state: ready`, `problems: []`), `0` electrical/clearance/unconnected violations.
- **User-owned open items:** `D19` antenna enclosure/bell-gong clearance (`≥ 15 mm`, with nylon standoff at `H4_NYLON`), `D17` enclosure outline & `H1–H4` mounting hole placement, FeTAp 791-1 `GU` hook switch wiring/mounting decision (`J6`), and item `44`/`38` JLCPCB 2D preview CPL (`SW1`/`SW2`, `D1`, `D14`, `U4`, `K1`, `J7` vs `J4/J5/J6/J8`) & `U4`/`U6`/`U7` EP paste checks before ordering.

---

## Sources not reached / caveats
- Rick Hartley's grounding guidance exists mainly as video. See Altium "How to Achieve Proper Grounding" (2019): https://resources.altium.com/altium-live?tab=videos. Its core theme (return current flows in the plane beneath the trace, so do not cut it) matches the TI and Ott material above. No checklist number is attributed to him.
- Henry Ott's original 2001 article is not freely online. The citation and paraphrase come via TI SLYT512, references section.
- ADI MT-031 and MT-101 PDFs refused automated download. The ADI position is cited from the Analog Dialogue article instead.
- IPC-2221 and IPC-7351 are paywalled. Only JLCPCB's reference to IPC-7351B density levels is used.
- The ES8311 datasheet used is Rev 7.0 (Jan 2020), Espressif-hosted. Everest's site says to obtain the latest revision from everest-semi.com.
- The JLCPCB 4-layer price for 5 pcs at 90 x 65 mm is an estimate. Confirm it in the instant quote.
