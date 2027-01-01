# FeTAp two-set BOM

Open [the visual overview](overview.html) for the current two-set budget. The build uses the four-layer microSD main board and two-layer TPS63070 power board. Use the main board’s **Split battery harness** variant with onboard RESET and BOOT. The external RUN/OFF control is the 8 mm latching pushbutton.

Use two [AliExpress LAJQTAO USB-C pigtails](https://www.aliexpress.com/item/1005007329672182.html), variant **6Pin to PH 2.0**, directly to main J1. The selected variant’s German checkout price is open. Verify the wire order, data continuity in both orientations, and independent CC pull-downs using the [rear USB harness instructions](../../README.md#rear-usb-harness-bom-and-installation). The BOM includes a retermination allowance for JST PH housings and contacts.

Source two protected 18650 cells locally. Their prices are excluded from all scenarios. The harness worksheet still tracks its protection, fuse, retention and both temperature sensors. Confirm the local cell or assembly against the [pack and harness requirements](../../hardware/fetap-battery-split/README.md).

Where LCSC retail had no stock, the worksheet buys an equivalent under another code (C15849, C1588 and C19702 sites) and uses a retail alternate for FB1–FB8. The worksheet notes record each one.

Many other lines also buy a cheaper retail alternate than the part in the design, which saves €12.99 before VAT including one stencil. Design and factory-assembly codes are unchanged, so a factory quote gains no Extended feeders. `sourcing_supplier_code` is what to buy for hand assembly, and `design_supplier_code` is what the PCB records. Before fitting the alternates, check:

- FB1–FB8: the TDK MPZ1608S601ATA00 impedance curve differs from the design bead. Check audio noise and EMI.
- D1: brightness and polarity of the XINGLIGHT LED.
- D3, D14 and L1: fit on the existing lands. The datasheet land patterns were not compared.
- L1: 28 V boost startup and load.
- 10 µF 0805 (Main C4/C7/C9, Power C62): capacitance under DC bias was not compared.

U13 (TLV3012BQDBVRQ1) had no LCSC stock and no stocked equivalent; buy it from DigiKey (€6.00 for two in the earlier check).

## Assembly pricing

- **Home assembly.** Use two stencils in the makerspace: main bottom and power top share one, and main top has its own. Reflow, hand-fit and wire both phones locally.
- **Partial factory SMT.** Quote two top-side Economic jobs. The zero-feeder quote places 108 parts per Main and 40 per Power. Local assembly includes the leadless ICs. A second quote keeps the hidden-joint ICs at the factory. See the [placement scope and quote gaps](partial-smt.md). Plan local paste reflow and inspection for the remaining top-side work and use a local stencil for the eight rear placements per main board.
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

- [supplier-snapshot.csv](supplier-snapshot.csv) records purchase lots, converted EUR line prices and source URLs. LCSC lines were repriced on January 1, 2027 at €0.93501 per US dollar. Notes mark lines with no LCSC retail stock that day. Update the purchase quantity and `eur_line` together when repricing a lot. Shared lots carry their price on one row.
- [assumptions.json](assumptions.json) holds modeled VAT and freight. The SW3 worksheet row uses the listing price and is added after modeling the other baskets’ freight and VAT. Update its purchase quantity and unit price after checking the exact variant.
- The budget assumes two populated sets, five bare PCBs per design and two local-reflow stencils. Open purchase lines and assembly fees remain visible in the worksheet.
