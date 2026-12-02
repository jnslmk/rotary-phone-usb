# PCB layout checklist: rotary-telephone USB-C board

Target: 2-layer, 90 x 65 mm, JLCPCB fab + PCBA, all SMD on top. USB-C (FS via ESP32-S3 native USB) -> USBLC6-2SC6 -> PTC -> AP2112K-3.3; ESP32-S3-WROOM-1 (PCB antenna); ES8311 (QFN-20, 0.4 mm pitch, analog rail via ferrite); handset mic in; differential line out through a G6K-2F relay (MOSFET + flyback diode); 3.5 mm jack; rotary dial and hook inputs with RC filters on JST connectors; bell driver (TPS2553 current-limited 5 V switch -> TPS61170 1.2 MHz boost to 28 V -> DRV8871 H-bridge, TVS clamps) in the bottom-right corner. One GND net, poured on both layers and stitched.

Tags: **[2L]** applies specifically to 2-layer boards. **(judgment)** marks a number that is engineering convention rather than a value printed in the cited source.

Researched 2026-12-01. Vendor pages change, so re-check JLCPCB numbers against the live capabilities page before ordering.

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

1. [ ] **[2L]** The bottom layer is a continuous GND pour. Bottom-layer traces follow the D1 limits: jumpers of 10 mm or less, none under USB, codec analog, the module or the LDO. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
2. [ ] Run a plane-crossing check. Select each critical top-layer net (USB D+/D-, MCLK, BCLK, LRCK, DOUT/DIN, MIC1P/N, OUTP/OUTN) and confirm that no bottom-layer gap lies directly beneath any part of it. https://www.ti.com/lit/pdf/SLYT512
3. [ ] Place parts by partition. Keep the USB, power and ESP32 module on the "digital" side. Keep the ES8311 analog pins, mic input, earpiece and jack routing, and the relay contacts on the "analog" side. Digital traces must not enter the analog area on either layer. https://www.ti.com/lit/pdf/SLYT512
4. [ ] Stitch GND vias across the whole board. Use a grid of about 5 mm or less near the module/antenna, USB and codec, and about 10 mm elsewhere **(judgment; λ/20 at 2.4 GHz in FR-4 is ≈3 mm)**. Also stitch along the board edges. Espressif asks for "sufficient ground copper and dense ground vias ... near the antenna." https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
5. [ ] Remove isolated top-layer copper islands, or stitch each with at least 2 vias. Every component GND pad must connect to the pour fully, not through a thin trace: "make full contact with the ground pour rather than connecting through traces." Same Espressif URL.
6. [ ] When a signal changes layer, place a GND via within about 1 mm of the signal via (USB, I2S clocks) **(judgment)**. Espressif asks for "a pair of ground return vias at each transition" on USB. Same Espressif URL.

## B. Power and decoupling

7. [ ] Module supply: a 10 µF capacitor plus a 0.1 µF capacitor at the WROOM 3V3 pin, with GND vias placed directly at each capacitor's ground pad. Espressif: "Add a 10 µF capacitor before the power trace enters the chip ... 0.1 µF or 1 µF in parallel"; "ground vias close to each decoupling capacitor's ground pad." Same Espressif URL.
8. [ ] The 3V3 trace from the LDO to the module is at least 25 mil (0.635 mm) wide. Espressif: main 3.3 V traces "no less than 25 mil". Other power traces are 10 mil or wider. If 3V3 must change layer, use at least 2 vias. Same Espressif URL.
9. [ ] The module and supply are sized for TX peaks. The WROOM-1 draws up to **355 mA** peak (802.11b at 20.5 dBm), and Espressif specifies the external supply for **≥0.5 A**. The AP2112K is rated 600 mA. Keep the LDO input and output caps within about 2 mm of its pins **(judgment)**, and ground both caps at a common via cluster. https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf
10. [ ] ES8311 decoupling: "decoupling and filtering capacitors should be located as close to the device package as possible." Place 0.1 µF plus a larger cap (10 µF suggested) on each of DVDD (pin 4), PVDD (pin 3) and AVDD (pin 11). Put the 1 µF caps on VMID, ADCVREF and DACVREF (pins 14–16) right at the pins, returned to the local GND vias. https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf
11. [ ] Analog rail: place the ferrite bead and its downstream 10 µF + 0.1 µF next to the ES8311 AVDD pin, not at the LDO. The AVDD trace must not pass under or near the module, USB or relay coil **(judgment, follows SLYT512's "filter or regulate before feeding the analog circuitry")**. https://www.ti.com/lit/pdf/SLYT512
12. [ ] CHIP_PU (EN) has an RC delay (R = 10 kΩ, C = 1 µF), with the capacitor next to the module pin. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html

## C. USB (Full Speed via ESP32-S3 GPIO19 = D-, GPIO20 = D+)

13. [ ] Route D+/D- as a parallel, equal-length pair, surrounded by GND copper, over continuous GND. Do not use vias if possible. Espressif's target is 90 Ω ±10% differential.
    - **[2L]** On 1.6 mm 2-layer FR-4, a 90 Ω edge-coupled pair over the bottom plane needs very wide traces. Use coplanar-with-ground geometry from the JLCPCB impedance calculator, or choose 0.8 mm board thickness.
    - At FS (12 Mbit/s), keep total length under about 50 mm and the impedance target becomes non-critical **(judgment)**.
    - Sources: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html and https://jlcpcb.com/pcb-impedance-calculator
14. [ ] Reserve 22–33 Ω series resistors, plus optional capacitor-to-GND pads (DNP), on D+/D- close to the ESP32 module pins. Espressif: "series resistors (initial value can be 22/33 Ω) ... place them close to the chip." Same Espressif URL.
15. [ ] Keep the USB connector and USB traces as far as possible from the antenna: "the USB port ... must be as far away from the antenna as possible." Put the connector on the board edge opposite the module's antenna end. Same Espressif URL.
16. [ ] On the USB-C receptacle, connect both D+ pins together and both D- pins together right at the connector, with the shortest possible stub. Tie the shell/mounting tabs to GND with several vias. Each CC pin gets its own 5.1 kΩ pull-down **(USB Type-C spec, sink role)**.

## D. ESP32-S3-WROOM-1 module and antenna

17. [ ] The PCB antenna sits **outside the base-board outline**, with the feed point at the board edge. This is the preferred option. If it cannot extend past the edge, cut away the board on both sides of and below the antenna, using the keepout drawing (Fig. 26, "Keepout Zone for ESP32-S3 Module's Antenna"). Never mount the module mid-board with a four-sided cutout. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html
18. [ ] Under the module's antenna area (the 18 x 6 mm "Antenna Area" region in WROOM-1 land-pattern Fig. 11-1) and the keepout zone: no copper on **any** layer, no traces, no vias, no components, no silkscreen-only exceptions for copper. This applies to both pours **[2L]**. https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf
19. [ ] Inside the final enclosure, the antenna has **≥15 mm** clearance in all directions (handset, metal parts, wiring, the bell). Same Espressif URL as item 17.
20. [ ] The module's exposed GND pad uses the land-pattern "Via for thermal pad" array, stitched to the bottom plane. Keep the bottom plane solid under the whole module body (the non-antenna part). Datasheet Fig. 11-1, URL as in item 18.
21. [ ] Keep the relay, relay coil driver, LDO, crystal-like clocks (MCLK) and the UART header away from the antenna end. UART lines get GND copper on both sides and stitching vias. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html

## E. Mixed-signal audio (ES8311)

22. [ ] Connect ES8311 AGND (10), DGND (5) and the exposed pad (21) all to the single GND pour with vias at the pins. Do not split the plane (see D3). https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf and https://www.ti.com/lit/pdf/SLYT512
23. [ ] Orient the ES8311 so its digital pins (MCLK 2, SCLK 6, LRCK 8, ASDOUT 7, DSDIN 9, CCLK/CDATA 1/19) face the ESP32. Its analog pins (MIC1P/N 18/17, OUTP/N 12/13, VMID/REF 14–16) should face the analog area, with no digital trace crossing the analog side. Pin numbers come from the datasheet. The partitioning rule is from TI. https://dl.espressif.com/dl/schematics/Audio_ES8311.pdf
24. [ ] Route MCLK (up to 12.288 MHz), the fastest and highest-energy clock, short, with GND pour on both sides. Keep it at least 3 mm from MIC1P/N and OUTP/N **(judgment)**. Add a 22–33 Ω series resistor at the ESP32 end **(judgment)**.
25. [ ] Route MIC1P/MIC1N as a tight pair (side by side, equal length) from the JST/handset connector through the 1 µF coupling caps to pins 18/17. Take mic bias from a filtered, quiet node and return it to the codec's local GND, not through a path shared with the relay coil or the USB return **(judgment)**.
26. [ ] Route OUTP/OUTN (pins 12/13) as a tight pair through the 1 µF caps to the relay contacts and on to the earpiece connector. The relay contact traces form part of the analog path: keep them away from the coil drive traces and the MOSFET.
27. [ ] Route the 3.5 mm jack path (passive) entirely within the analog area. Put the jack sleeve to GND near the codec partition, not next to USB or the module, so plug-in ESD and hum currents do not cross the digital area **(judgment)**.

## F. Relay and inductive load (G6K-2F, 5 V coil)

28. [ ] Place the flyback diode right across the relay coil pins, with less than 5 mm of loop **(judgment)**. Diode reverse voltage ≥10x the circuit voltage, with forward current rating above the coil current. Omron: "Employ a diode having a reverse breakdown voltage of more than 10 times the circuit voltage". https://media.digikey.com/pdf/Other%20Related%20Documents/Omron%20Other%20Doc/Relay%20Technical%20Pages.pdf
29. [ ] Keep the coil current loop (5 V → coil → MOSFET drain, MOSFET source → GND via) small, and return it to GND on the digital/power side of the board. Gate resistor and pulldown go at the MOSFET. The coil loop must not overlap the analog area's GND return paths **(judgment, per SLYT512 partitioning)**.

## G. ESD and connectors

30. [ ] Place the USBLC6-2SC6 as close to the USB-C receptacle as possible. Route D+/D- **through** its pads, with no stub and no via between the connector and the TVS. Give its GND pin the shortest path to the plane (vias at the pad). ST: the device should go "as close as possible to the disturbance source (generally the connector)". ST also shows 10 mm x 0.5 mm tracks (~6 nH) adding ~144 V each to the clamp voltage. https://www.st.com/resource/en/datasheet/usblc6-2.pdf and https://www.ti.com/lit/an/slva680/slva680.pdf
31. [ ] Put a 100 nF capacitor from VBUS to GND right at the USBLC6 VBUS pin. https://www.st.com/resource/en/datasheet/usblc6-2.pdf
32. [ ] Treat the area between the connector and the TVS as a keep-out for unprotected traces, and use only curved or 45° corners there (no 90° corners). TI SLVA680 summary: "Place the TVS as near to the connector as design rules allow"; "Do not use stubs between the TVS and the Protected Line". https://www.ti.com/lit/an/slva680/slva680.pdf
33. [ ] Place the dial and hook JST inputs' series R and C to GND at the connector, as the first parts the signal meets. Return each C to the GND pour with its own via, so ESD and contact bounce energy stays at the board edge. Optional TVS diodes go at the connector too. https://www.ti.com/lit/an/slva680/slva680.pdf

## H. Manufacturability: JLCPCB DFM (2-layer, 1 oz)

34. [ ] Trace and spacing are at least 0.10 / 0.10 mm absolute minimum. Use 0.15 / 0.15 mm or wider for robustness **(judgment)**. Pad-to-track clearance is at least 0.1 mm. https://jlcpcb.com/capabilities/pcb-capabilities
35. [ ] Via drill is at least 0.15 mm and via pad at least 0.25 mm, with hole-to-hole spacing of 0.2 mm or more. A default of 0.3 mm drill / 0.6 mm pad is recommended for stitching **(judgment)**. PTH annular ring is at least 0.18 mm minimum, with **0.25 mm recommended** on 2-layer. https://jlcpcb.com/capabilities/pcb-capabilities
36. [ ] Copper-to-routed-edge is **≥0.2 mm** minimum. Pull pours back 0.3–0.5 mm **(judgment)**, more if the board will be V-cut. https://jlcpcb.com/capabilities/pcb-capabilities
37. [ ] Solder mask is 1:1 with the pads. The minimum mask dam is **0.10 mm** (green) or 0.13 mm (black/white). On the ES8311 0.4 mm-pitch QFN, pads about 0.2 mm wide leave about 0.2 mm gaps, so a dam fits in green; check it in Gerbers. https://jlcpcb.com/capabilities/pcb-capabilities
38. [ ] No open vias in SMD pads (QFN exposed pad, module thermal pad). JLCPCB: solder "may wick through the via", causing voids and cold joints. Tent or offset the vias, or pay for resin-plugged via-in-pad. Use a windowpane paste aperture on the exposed pads. https://jlcpcb.com/help/article/via-in-pad-pofv-guide and https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
39. [ ] Footprints follow **IPC-7351B medium or low density**. JLCPCB does not support high density. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service

## I. Thermal

40. [ ] AP2112K (SOT-25, θJA **184 °C/W** with no heatsink). Dissipation is (5.0 − 3.3) V x I. At a 150 mA average, P ≈ 0.26 W, a rise of ≈47 °C on minimum copper. Give the GND/VOUT pins at least about 1 cm² of top pour plus vias to the bottom plane **(judgment)**. Keep the LDO away from the codec and the module antenna. https://cdn.sparkfun.com/assets/2/e/d/f/2/AP2112_datasheet.pdf
41. [ ] Balance copper between top and bottom to limit reflow warpage. JLCPCB flags pad thermal design (tombstoning on 0402 caps tied to big pours) and copper balance. Use thermal reliefs on small passive pads connected to pours. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service

## J. Assembly, silkscreen and fiducials

42. [ ] Fiducials: JLCPCB PCBA requires edge rails (**≥5 mm**) and **3–4 fiducials**: 1 mm bare-copper dots with a 2 mm mask opening, ≥3.35 mm from the edge including the clearance area. JLCPCB adds rails and fiducials if missing. Add 3 board-level fiducials in non-collinear corners. https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order
43. [ ] Keep component bodies **≥2.5 mm** from the board edge, or plan for edge rails. The USB-C receptacle and the antenna overhang need rails or a panel; tell JLCPCB whether to remove the rails. https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service
44. [ ] Silkscreen: line width ≥0.15 mm, text height ≥1.0 mm, and ≥0.15 mm clearance from pads. Mark pin 1 and polarity on the diode, QFN and connectors. Check polarity in JLCPCB's 2D placement preview. Keep the antenna keepout free of copper (silkscreen there is harmless). https://jlcpcb.com/capabilities/pcb-capabilities

## K. Testability and bring-up

45. [ ] Add test pads (≥1 mm, on top) for VBUS (after the PTC), 3V3, AVDD (after the ferrite), GND (2 or more), CHIP_PU/EN, GPIO0 (boot strap) and U0TXD/U0RXD. Strapping pins GPIO0/3/45/46 must stay accessible and must not be loaded by test circuitry. Keep UART pads away from the antenna. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html and https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html

---

## Sources not reached / caveats
- Rick Hartley's grounding guidance exists mainly as video. See Altium "How to Achieve Proper Grounding" (2019): https://resources.altium.com/altium-live?tab=videos. Its core theme (return current flows in the plane beneath the trace, so do not cut it) matches the TI and Ott material above. No checklist number is attributed to him.
- Henry Ott's original 2001 article is not freely online. The citation and paraphrase come via TI SLYT512, references section.
- ADI MT-031 and MT-101 PDFs refused automated download. The ADI position is cited from the Analog Dialogue article instead.
- IPC-2221 and IPC-7351 are paywalled. Only JLCPCB's reference to IPC-7351B density levels is used.
- The ES8311 datasheet used is Rev 7.0 (Jan 2020), Espressif-hosted. Everest's site says to obtain the latest revision from everest-semi.com.
- The JLCPCB 4-layer price for 5 pcs at 90 x 65 mm is an estimate. Confirm it in the instant quote.
