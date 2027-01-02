# FeTAp two-set BOM

Open [the visual overview](overview.html) for the current two-set budget. The build uses the four-layer microSD main board and two-layer TPS63070 power board. Use the main board’s **Split battery harness** variant with onboard RESET and BOOT. The external RUN/OFF control is the 8 mm latching pushbutton.

For the first two phones without the power board, see the [two-phone USB-only order](#two-phone-usb-only-order). Everything else here covers the battery build.

Use two [AliExpress LAJQTAO USB-C pigtails](https://www.aliexpress.com/item/1005007329672182.html), variant **6Pin to PH 2.0**, directly to main J1. The selected variant’s German checkout price is open. Verify the wire order, data continuity in both orientations, and independent CC pull-downs using the [rear USB harness instructions](../../README.md#rear-usb-harness-bom-and-installation). The BOM includes a retermination allowance for JST PH housings and contacts.

Source two protected 18650 cells locally. Their prices are excluded from all scenarios. The harness worksheet still tracks its protection, fuse, retention and both temperature sensors. Confirm the local cell or assembly against the [pack and harness requirements](../../hardware/fetap-battery-split/README.md).

Where LCSC retail had no stock, the worksheet buys an equivalent under another code (C15849, C1588 and C19702 sites) and uses a retail alternate for FB1–FB8. The worksheet notes record each one.

Many other lines also buy a cheaper retail alternate than the part in the design, which saved €12.81 before VAT, including one stencil, when priced on January 1, 2027. That figure includes contacts for the J11 plugs, which the power board no longer has. Design and factory-assembly codes are unchanged, so a factory quote gains no Extended feeders. `sourcing_supplier_code` is what to buy for hand assembly, and `design_supplier_code` is what the PCB records.

### Alternates checked against datasheets

Checked on January 2, 2027. Lands are the pads in the selected PCBcraft projects.

| Sites | Bought part | Result |
| --- | --- | --- |
| FB1–FB8 | TDK MPZ1608S601ATA00 (C107335) | **Keep.** The published impedance is at or above the design bead from 1 MHz to 1 GHz: about 200 Ω against 50 Ω at 10 MHz, with peaks near 740 Ω and 695 Ω around 170 MHz. Resistance is 0.15 Ω against 0.45 Ω, and rated current 1 A against 200 mA. [TDK](https://datasheet.lcsc.com/datasheet/pdf/5525eadde63874e80c8e8f485485d5a6.pdf?productCode=C107335) · [Sunlord](https://jlcpcb.com/partdetail/C1002) |
| D1 | XINGLIGHT XL-2012UGC-A (C7371911) | **Keep.** The terminals fit the lands. The green mark is the cathode on both LEDs and goes to pad 2 (GND). The datasheets number the pins the opposite way round, so place by the mark. Rated brightness is 700–1600 mcd at 20 mA, against 175–430 mcd at 5 mA for the design LED, so expect similar light at the same current. [XINGLIGHT](https://datasheet.lcsc.com/datasheet/pdf/e9027ffb8de07e7f0e6f7b3315d965b3.pdf?productCode=C7371911) · [KENTO](https://datasheet.lcsc.com/datasheet/pdf/e627bf50df035b606eb9a77ffbd24ba1.pdf?productCode=C2297) |
| D3 | JingYang B5819WX (C5156721) | **Keep.** The SOD-123 outline (3.55–3.85 mm over the leads) and the 40 V, 1 A ratings match the design diode. [JingYang](https://datasheet.lcsc.com/datasheet/pdf/9ea58e4ed742a44dc72957e751b7e034.pdf?productCode=C5156721) · [JSCJ](https://datasheet.lcsc.com/datasheet/pdf/4ac2c059be7c462694ab0715ce987a85.pdf?productCode=C8598) |
| D14 | ElecSuper SMF5.0A (C5249614) | **Keep.** SOD-123F, 3.35–4.05 mm over the terminals. The terminal ends land on the pads, which reach 4.13 mm. The 9.2 V clamp at 21.7 A matches the design part. [ElecSuper](https://datasheet.lcsc.com/datasheet/pdf/ad9895fcb68cb6bb9ec89ae8c42407b8.pdf?productCode=C5249614) |
| L1 | ZNR4030ST100M (C42429195) | **Keep.** The 1.6 × 3.5 mm pads cover the 3.3 mm wide terminals. Saturation is 2.4 A, above the TPS61170's 1.44 A maximum switch limit and the design part's 1.95 A. Maximum resistance is the same 0.13 Ω. [ZNR4030](https://datasheet.lcsc.com/datasheet/pdf/b1426a7f0703affcfae4cd2f022c6b14.pdf?productCode=C42429195) · [TPS61170](https://www.ti.com/lit/ds/symlink/tps61170.pdf) |
| Main C4/C7/C9, Power C62 | Samsung CL21A106KAYNNNE (C15850) | **Reverted to the design part, +€0.18.** The CCTC datasheet for C5448891 has no DC bias curve for this value. Samsung's typical curve leaves about 7.0 µF at 3.3 V and 5.6 µF at 4.4 V. TI recommends a 4.7–47 µF capacitor at C62. Applying the lower limit to the capacitance left under bias, the design part meets it and the alternate is unknown. [Samsung](https://product.samsungsem.com/mlcc/CL21A106KAYNNN.do) · [CCTC](https://datasheet.lcsc.com/datasheet/pdf/7c7c1f8fb8282eab2492065cbbfa1665.pdf?productCode=C5448891) · [BQ24074](https://www.ti.com/lit/ds/symlink/bq24074.pdf) |

### Still open on the bench

- FB1–FB8: audio noise and EMI in the assembled phone.
- D1: whether the brightness looks right.
- D3 and D14: find the cathode with a meter before soldering. Neither datasheet labels the marked end.
- L1: 28 V boost startup, load and temperature.
- C62: charger output stability and droop. At 4.4 V, a −10% design part leaves about 5.0 µF before temperature and aging losses, close to the 4.7 µF lower limit.

U13 (TLV3012BQDBVRQ1) had no LCSC stock and no stocked equivalent; buy it from DigiKey (€6.00 for two in the earlier check).

## Two-phone USB-only order

The first two phones are USB-powered and use no power board, battery, harness or RUN/OFF switch. The worksheet, `build.py` and [visual overview](overview.html) still describe the battery build, so use this section for the USB-only order.

- **Phone A** is the full main board in the [USB only variant](../../hardware/fetap-battery-split/README.md#usb-only-variant-main-board-no-power-board-no-battery), which adds F1 and U2.
- **Phone B** also leaves off the microSD circuit and the 3.5 mm listening path. It keeps the bell. Follow the [phone B omissions and the two K1 links](../../hardware/fetap-battery-split/README.md#phone-b-no-35-mm-path-no-microsd). Without the links the earpiece is silent.

Three choices keep the order small:

1. **Ship LCSC and JLCPCB together.** This saves one modeled freight leg, €11.90–23.80 with VAT. Have LCSC support confirm it before paying for either order, as the [pre-order checklist](../pcb-preorder-checklist.md#3-approve-fabrication-and-assembly) describes.
2. **Order only the main top stencil.** This saves €3.34 with VAT. Solder phone A's eight rear parts (J12, R95–R99, C70, C71) with an iron after the top reflow. Phone B has no rear parts.
3. **Use a spare C15850 for C71.** This saves a €1.15 lot of C237493, or €1.37 with VAT. Two phones need seven of the 20 pieces. The SD 3.3 V bypass is then X5R instead of X7R. The design code stays C237493. This applies to the USB-only order only: the battery build's power board lot has spare C237493 for C71, so the worksheet is unchanged.

| Two phones, home assembly | EUR |
| --- | ---: |
| Parts, including F1 and U2 | 37.63 |
| Five bare main PCBs | 7.48 |
| One stencil | 2.81 |
| **Goods before VAT** | **47.92** |
| One combined shipment, modeled | 10–20 |
| **Delivered with 19% VAT** | **68.92–80.82** |

The single freight leg is an assumption, since a combined parcel can cost more than either parcel alone. With two separate shipments the total is €80.82–104.62.

Parts use the worksheet's unit prices with lots resized for the two phones, plus LCSC prices from January 2, 2027 for F1 (ten C70082, US$0.494) and U2 (five C51118, US$0.776). When ordering from the worksheet, skip the Power and Pack harness rows, and buy 40 of C282519 (not 60), one C47190 (not two), five C20917 (not 15) and one C2884931 (not two). Not included: the two USB-C pigtails, USB supplies and cables, mating wires for the jack, UART and expansion headers, solder consumables, printed holders and fasteners, donor phones, the microSD card and labor.

## Assembly pricing

- **Home assembly.** Use two stencils in the makerspace: main bottom and power top share one, and main top has its own. Reflow, hand-fit and wire both phones locally.
- **Partial factory SMT.** Quote two top-side Economic jobs. The zero-feeder quote places 108 parts per Main and 32 per Power. Local assembly includes the leadless ICs. A second quote keeps the hidden-joint ICs at the factory. See the [placement scope and quote gaps](partial-smt.md). Plan local paste reflow and inspection for the remaining top-side work and use a local stencil for the eight rear placements per main board.
- **Full factory PCBA.** Budget Standard setup for both sides of the main board and Economic setup for the power-board top. Quote board through-hole fittings as part of this option. Install the pigtails, cells, switches and mechanical parts locally.

The factory ranges use common retail component and freight allowances with the published setup allowances from the worksheet. Replace those allowances with the corresponding quote lines for factory-supplied parts, PCB lots and freight to avoid paying for or counting those items twice. Placement, X-ray, attrition, through-hole labor and any conditional fixtures are quote items, along with full-factory feeder setup. The ranges also leave out local labor, open hardware and consumables, the USB pigtail checkout total and any extra RUN switch checkout charges. [JLCPCB fee guide](https://jlcpcb.com/help/article/pcb-assembly-price)

For partial factory SMT, each charged Extended feeder adds US$3.07, or €2.87 before VAT and €3.42 with modeled VAT. The partial budget uses the zero-feeder scope. The option that keeps hidden-joint ICs at the factory adds three Main and four Power charges, or €23.91 with modeled VAT. Local reflow tooling and inspection are open costs. Check the classifications and billed quantities in the actual quote. [JLCPCB fee guide](https://jlcpcb.com/help/article/pcb-assembly-price) · [JLCPCB assembly FAQ](https://jlcpcb.com/help/article/pcb-assembly-faqs)

## Main ESP32-S3 module

Use the **DOIT ESPS3-32-N16R8 (C49164658)** at U3. It has a built-in PCB antenna, 16 MB flash and 8 MB PSRAM, and needs no separate antenna. LCSC showed 701 in stock at US$4.7624 in the one-piece tier on January 1, 2027, so two cost €8.91 before VAT. It was the cheapest ESP32-S3 module with that memory and a built-in antenna found on LCSC and JLCPCB. The Espressif ESP32-S3-WROOM-1-N16R8 listed at US$5.50 on LCSC and was out of stock there. JLCPCB lists the DOIT part as Extended. [LCSC](https://www.lcsc.com/product-detail/C49164658.html) · [JLCPCB](https://jlcpcb.com/partdetail/C49164658) · [Datasheet](https://datasheet.lcsc.com/datasheet/pdf/fd0ee2b207a4beadff9eec67c06f50bd.pdf?productCode=C49164658)

The module is 18 × 25.5 × 3.0 mm. Its pads match the previous DOIT module, so the routing is unchanged, and the antenna end sits over the existing copper keepout. The PCBcraft placement is (17.08, 10.8) mm, which follows JLCPCB’s footprint origin for this part, 3.63 mm from the body center toward the bottom pads. Check it in the JLCPCB placement preview. The datasheet photo of the module shield shows FCC ID 2BB77-ESPS3-32 and CE marks; the grant and CE paperwork are not verified. Check Wi-Fi range with the shell closed.

## Main C70

The design and factory code for C70 is the Yageo **CC0805KRX7R9BB104 (C49678)**, a 100 nF, 50 V, X7R, ±10% capacitor on the existing 0805 lands. For hand assembly the worksheet buys the cheaper C282732 (`TCC0805X7R104K500DT`) with the same rating, in a 10-piece LCSC lot costing €0.10 before VAT. C70 is on the rear and goes through local reflow in partial factory SMT. JLCPCB lists the Yageo as Basic for factory placement. [Bought part](https://www.lcsc.com/product-detail/C282732.html) · [Design part](https://jlcpcb.com/partdetail/YAGEO-YAGEOCC0805KRX7R9BB104/C49678)

## Main microSD socket

Use the **Korean Hroparts TF-01A (C91145)** push-push socket at J12. LCSC sells it in lots of five at US$0.1942 each, so the two-set lot costs €0.91 before VAT and leaves three spares. That saves **€4.96** against the prior €5.87 Hirose DM3AT-SF-PEJM5 allowance, or €5.90 with modeled VAT. JLCPCB lists the part as Extended. J12 is on the rear and goes through local reflow in partial factory SMT. [LCSC](https://www.lcsc.com/product-detail/C91145.html) · [JLCPCB](https://jlcpcb.com/partdetail/C91145) · [Drawing](https://datasheet.lcsc.com/datasheet/pdf/7650eac21a54674b08ad4ba21e17fceb.pdf?productCode=C91145)

## Power inductors

Use **YJYCOIN YSMC0420V-1R5M (C19630740)** at L1 and L2 on the rerouted power board. Four parts cost €1.96 before VAT at the LCSC one-piece tier of US$0.5248 on January 1, 2027. That saves **€7.26** against the prior €9.22 Coilcraft allowance. JLCPCB lists the exact part as Extended at US$0.5203 each in the 1–9 tier. Its catalog flags a five-piece assembly minimum, so confirm the billed quantity for four placements. The factory scenarios carry the retail allowance until quoted. [LCSC](https://www.lcsc.com/product-detail/C19630740.html) · [JLCPCB](https://jlcpcb.com/partdetail/YJYCOIN-YSMC0420V1R5M/C19630740)

Both sites use the manufacturer's 1.50 × 4.30 mm lands with a 1.50 mm gap. The vendor gives 10 A at 30% inductance drop and 6 A at a 40 °C rise, both referenced to 20 °C. The estimated steady-state peaks at the two rail targets are about 1.1 A near cutoff. The published data leave hot inductance under bias and MHz losses open. Check solder joints, startup, rail droop, switch-node ringing and closed-shell temperatures under simultaneous Wi-Fi, SD writes and bell load. [YJYCOIN datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20230626/67CA0BA56A0C76230760F8CE20C59E5D.pdf) · [Layout review](../fetap-split-layout-review.md)

## RUN/OFF pushbutton sourcing

Use the high-head metal switch from the €2.36 AliExpress listing, one per phone. The BOM budgets €4.72 in listed item prices for two. The budget adds the listed price as-is because switch shipping and tax treatment are unverified. Select **8 mm, self-locking/latching, 1NO and no LED**. AliExpress Germany showed these listing-level prices on December 30, 2026. The listing detail service could not verify the selected SKU’s current stock, price or delivery to 38106.

| AliExpress listing | Search price | Variant to check |
| --- | ---: | --- |
| [Short silver 8 mm, no LED](https://www.aliexpress.com/item/1005007846743211.html) | €0.72 | Latching/lock |
| [High-head metal switch](https://www.aliexpress.com/item/1005008666368069.html) | €2.36 | 8 mm self-locking 1NO |
| [Two-pin metal switch](https://www.aliexpress.com/item/1005004927188842.html) | €1.59 | 8 mm self-locking |

A [December 2 variant snapshot](https://melovo.shop/smart-home/1no-high-head-waterproof-metal-push-button-switch-led-light-3256806986309323/) showed one exact unlit 8 mm self-locking PTEN switch in stock. Recheck the [AliExpress listing](https://www.aliexpress.com/item/1005007172624075.html) for current stock. No in-stock LCSC part meeting all three metal, 8 mm and latching requirements was verified.

Confirm the sample operates reliably on the low-current RUN input and fits the shell before drilling. See the [power wiring](../../hardware/fetap-battery-split/README.md#tps63070-and-microsd-layout-review).

## Reproduce

From the repository root with Python 3 and PCBcraft CLI 0.3.0 on PATH:

```sh
python3 docs/fetap-bom/build.py
```

Open `.codex-tmp/fetap-bom/overview.html`. The output folder also contains `onboard-buttons.csv`, the native ungrouped BOM, grouped BOM and placement exports, and matched `partial-zero-*` and `partial-hidden-joints-*` BOM and CPL pairs for both Economic jobs. Use `--out PATH` to choose another folder. To refresh the checked-in chart after edits, copy the generated `overview.html` over the file here.

The script opens the two selected PCBcraft projects read-only and checks the worksheet’s board designators and population. Use the filtered BOM and CPL pairs for the partial Economic quotes. The native exports describe the full board population, and the supplier snapshot records the retail sourcing assumptions.

- [supplier-snapshot.csv](supplier-snapshot.csv) records purchase lots, converted EUR line prices and source URLs. LCSC lines were repriced on January 1, 2027 at €0.93501 per US dollar, and the 10 µF 0805 lot on January 2 at the same rate. Notes mark lines with no LCSC retail stock that day. Update the purchase quantity and `eur_line` together when repricing a lot. Shared lots carry their price on one row.
- [assumptions.json](assumptions.json) holds modeled VAT and freight. The SW3 worksheet row uses the listing price and is added after modeling the other baskets’ freight and VAT. Update its purchase quantity and unit price after checking the exact variant.
- The budget assumes two populated sets, five bare PCBs per design and two local-reflow stencils. Open purchase lines and assembly fees remain visible in the worksheet.
