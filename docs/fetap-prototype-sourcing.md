# FeTAp 791-1 prototype sourcing and antenna choice

**Current choice (January 1, 2027):** the split main board uses the DOIT ESPS3-32-N16R8 (C49164658) with a built-in antenna. See the [two-set BOM](fetap-bom/README.md#main-esp32-s3-module). Everything below is historical: it records the earlier quotes and the cabled-antenna study.

## Earlier recommendation (superseded)

The earlier plan kept the ESP32-S3-WROOM-1-N16R8 with its built-in antenna for the first two prototypes. It used JLCPCB Economic assembly for the rest of the SMT parts and fitted the original modules locally. It would reconsider the external-antenna version if closed-shell Wi-Fi tests show weak coverage in the intended rooms, the battery layout crowds the existing antenna, or factory assembly of the modules is worth the extra cost and verification.

These are results from the experimental 65 × 48 mm four-layer OSP board with the separate printed holder, based on REV A 544c09d1. Five PCBs were quoted with two populated. The full SMT list has 132 placements per board, including reset and boot switches. The prices exclude through-hole parts, phone wiring, battery hardware and labour. The phone supplies its original mechanisms. The digital checks and quotes do not establish closed-shell fit or functional performance.

## Compact board and holder

The printed holder reuses the 43.2 mm boss pitch, passes all eight donor hook-switch pins through the plate, keeps the original 20 × 5.5 mm tab slot open and supports the 1.6 mm PCB on four ledges. The exported mesh was a single watertight solid. The 50 × 50 mm placement trial reached the stock outline and could not place the full BOM under the trial rules. The 65 × 48 mm layout leaves 2 mm to the stored stock outline and 12.5 mm to the tab slot. Part of the board sits under the modeled arm sweep, with taller parts moved clear. Check both ends of hook travel, screw engagement, contact insulation, cable bends and the shallow-shell height on a real print before releasing it.

The filled KiCad routing prototype reports zero DRC errors and zero unconnected items. Its 159 remaining warnings are standalone footprint-library lookups. The embedded footprint comparison matched all 156 circuit footprints and 418 numbered pad records from REV A. PCBcraft 0.3.0 reported zero ERC and DRC findings on its import, and the seven existing mechanical model tests passed. The manufacturing reference is the filled KiCad board because the importer omits some manufacturing attributes and cached fills.

On the compact board, the USB D+/D− routes stay on the top layer with In1.Cu as the reference plane. The geometric fill check showed 92.71% ground overlap under the USB trace area versus 92.93% under the same check on REV A. The 0.80 mm bottom 3.3 V trunk, 4.72 mm boost-switch trace and exposed-pad ground paths carry over. The mask-opening check found a minimum 0.112 mm clearance to a via drill after its 0.05 mm mask expansion allowance. This supports a quote without filled vias. It does not measure impedance, thermal resistance or the quality of solder joints.

Before calling the prototype working, verify USB enumeration and handset audio in both plug orientations, hook and dial inputs, unpowered jack operation, bell startup and fault behaviour, Wi-Fi with the cover installed, and temperatures during enclosed use. The editable CAD, fit sheet, STL, routed KiCad file and audit logs are workspace artifacts under `.codex-tmp/rect-retrofit/`. They are outside the versioned REV A hardware.

## Pricing for two assembled prototypes

| Route | Matched subtotal | Delivered to 38106 | Evidence |
| --- | ---: | ---: | --- |
| JLCPCB Economic, original ESP32 left off | €80.42 | $125.00, about €116.67 | Checkout with SMT assembly on two |
| JLCPCB Economic, original ESP32 hand-fitted | — | About €133.60 | Previous checkout plus two €5.49 modules and €5.95 German shipping. About €127.65 with shared parts shipping. |
| JLCPCB Economic, DOIT ESP32 factory-fitted | €93.03 | $141.64, about €132.20 | Checkout includes $10.23 freight and $31.74 duties and taxes. Antennas extra. |
| JLCPCB Standard, original ESP32 factory-fitted | €147.17 | $233.59, about €218.03 | Lowest duty-paid checkout, via FedEx Express DDP |
| PCBWay online calculator | $88.09 | About €131 before duty, carrier fees and antennas | Estimate using JLCPCB's €28 parts cost as a proxy and modeled VAT. No matched PCBWay quote. |

The JLCPCB figures are from the December 2026 quote checks. EUR checkout amounts use the vendor's observed USD/EUR merchandise conversion. The two DOIT modules accounted for €9.57 on the BOM. The delivered DOIT PCB parcel was $16.64 more than Economic with the original ESP32 omitted. Standard assembly of the original module adds a feeder charge for all 48 part types, so its higher cost comes chiefly from assembly. Confirm both tactile switches are selected when repeating an Economic quote. [JLCPCB assembly fees](https://jlcpcb.com/help/article/pcb-assembly-price) · [Reichelt original module](https://www.reichelt.de/de/de/shop/produkt/wifi-modul_802_11_bt_2_4-2_5ghz_150mb_s-364574)

PCBWay displayed $55.93 for the five boards, $29 promotional labour for two, $33.16 DHL shipping to Germany and a $30 shipping credit. It excluded parts, VAT and duties. The form used 1 oz inner copper, while the design targets 0.5 oz. The quote requires sign-in and file review to verify the stack, parts cost and discounts. [PCBWay calculator](https://www.pcbway.com/quotesmt.aspx)

U3 on the designs quoted here has castellated perimeter pins and a 3 × 3 exposed ground-pad pattern. Local paste and hot-air reflow reaches the underside ground joints. A fine-tip iron is useful for perimeter touch-up. Inspect the edges and check the 3.3 V rail for a short before USB power.

## Bare fabrication and DIY reflow

JLCPCB parsed the exact compact Gerbers and showed **€7.47 for five bare OSP boards**, or **€8.45 with production-file review**, before freight and import charges. The comparable REV A five-board OSP subtotal with review was €30.57, a **€22.12 bare-fabrication saving**. The previously checked compact board and stencil parcel was €24.78 with estimated freight and before import charges. [JLCPCB calculator](https://cart.jlcpcb.com/de/quote)

Buying new SMT parts for two boards was modeled at **about €37 before freight and applicable import charges**. LCSC order minimums turn 262 non-ESP32 placements into about 2,550 purchased pieces. The model uses a historical LCSC price snapshot and includes three unqualified retail substitutes for a ferrite bead, boost inductor and capacitor. With the bare boards, stencil and estimated freight, the DIY model reaches **€67–77 before import charges, paste and labour**. A current complete retail checkout was not verified. The historical worksheets are under `.codex-tmp/rect-retrofit/quote-65x48/`.

The **€23 delivered goal for one working retrofit** remains unmet by the researched routes. The original €202–232 comparison was a modeled delivered basket for two assembled REV A boards and hardware for one phone. It included new parts and assumed the donor provides the hook mechanism, dial, handset and bell. The cheaper 65 × 48 mm fabrication figure describes a five-board lot only. No makerspace stock savings are credited.

## Antenna and closed-shell Wi-Fi

The JLCPCB matcher accepted **DOIT ESPS3-32E-N16R8 (C49164661)** on Economic. It retains the ESP32-S3, 16 MB flash, 8 MB PSRAM and the used pin functions. The quote used the old Gerbers and placement file with the DOIT part in the BOM for pricing. Before releasing assembly files, overlay every perimeter termination against the existing copper, mask and paste, and verify the placement origin and rotation. The nominal 18 × 19.2 × 3.0 mm body clears the modeled cradle arm by 8.8 mm in plan and has just 0.2 mm under the provisional 3.2 mm shell limit. The pin and exposed ground-pad geometry checks are encouraging, and the perimeter land sizes differ. [DOIT datasheet](https://datasheet.lcsc.com/datasheet/pdf/91526386e499bed82a740e5aa2bd91c0.pdf?productCode=C49164661) · [JLCPCB DOIT listing](https://jlcpcb.com/partdetail/C49164661)

- **TE 2108792-2** has a 40 × 10 mm adhesive radiator and a 50 mm lead. Its radiator fits the trial plan rectangle at x=2–42 mm, y=13.5–23.5 mm in phone coordinates. The mated plug height is unspecified. Two cost about €2.36 including VAT at the researched DigiKey price. That puts the DOIT build at about €134.56 if freight is shared or €159.56 with a separate €25 parcel, conditional on the plug fitting. [TE product](https://www.te.com/en/product-2108792-2.html) · [DigiKey listing](https://www.digikey.de/en/products/detail/te-connectivity-amp-connectors/2108792-2/13911750)
- **WPI WPANT10038-C4B** specifies a low-height Hirose-equivalent plug. At 2.0 mm mated plus the 0.8 mm DOIT substrate, the estimated stack is 2.8 mm before solder standoff. A 2.5 mm plug would give 3.3 mm. The WPI radiator also fits in plan at x=4–39 mm, y=14–23.4 mm, but price and stock for two are unverified. Confirm the receptacle and plug height, cable exit, bend and closed-shell clearance on a sample. [WPI datasheet](https://dtsheet.com/doc/1368085/wpant10038-c4b) · [Hirose height data](https://support.hirose.com/en/support/solutions/articles/68000029798-what-is-the-difference-between-u-fl-plug-and-u-fl-v-plug-)

A cabled antenna can stay hidden on the inside of a plastic wall. Its advantage here is the freedom to move the radiator away from the bell, switch hardware, ground planes and eventual battery. It has no demonstrated indoor range advantage in this phone. Benchmark the built-in antenna with the shell closed, at the intended phone locations, using repeatable orientation and access point settings. Record RSSI, reconnects and audio dropouts. Repeat with a battery-sized mock-up in the planned location and with the bell running. Only compare an external antenna after mounting it and securing its cable clear of the cradle and bell. [Espressif antenna placement and finished-product RF testing](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html#general-principles-of-pcb-layout-for-modules-positioning-a-module-on-a-base-board)

## Battery as a separate revision

Decide which modes need battery power before choosing a cell. Wi-Fi voice standby, active audio and ringing have different load profiles. Measure the average and peak current in the desired modes first, then size the pack for runtime and transient current. DOIT documents a startup peak above 500 mA during RF calibration. Measure that transient before using the DOIT module on the existing USB-powered circuit.

For an internal rechargeable pack, reserve a secured location away from the radiator, moving parts, screw tips and the bell and regulator heat paths. Check the actual pack and wiring in the closed shell before laying out a charger. The current board takes protected 5 V from USB VBUS and has no battery charger or power path. A battery revision needs a protected pack, a charger matched to the cell chemistry and temperature limits, and a power path that limits USB input current, allocates current between the system and charging, and blocks reverse feed into VBUS. Size the regulated rails for Wi-Fi startup and ringing if ringing must work on battery. Verify the USB audio and passive jack behaviours with USB present, absent and the battery switched off. [TI power-path charger example](https://www.ti.com/lit/ds/symlink/bq24074.pdf)

For the later battery retrofit, see the [PCBcraft main and power projects and board-split cost comparison](../hardware/fetap-battery-split/README.md).
