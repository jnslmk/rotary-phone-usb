# FeTAp two-set BOM

Open [the visual overview](overview.html) for the current two-set budget. The build uses the four-layer microSD main board, two-layer TPS63070 power board and two-layer USB-C adapter. The only external button is the 8 mm push-on/push-off RUN/OFF switch. Use the main board’s **Split battery harness** variant with onboard RESET and BOOT. The [AliExpress USB-C pigtail](../../README.md#rear-usb-harness-bom-and-installation) remains an alternative to the adapter.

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

Open `.codex-tmp/fetap-bom/overview.html`. The output folder also contains `onboard-buttons.csv` and the native ungrouped BOM, grouped BOM and placement exports for each selected board. Use `--out PATH` to choose another folder. To refresh the checked-in chart after edits, copy the generated `overview.html` over the file here.

The script opens the three current PCBcraft projects read-only and checks the worksheet’s board designators and population. Use the native exports for assembly and the sourcing CSV for purchasing.

- [supplier-snapshot.csv](supplier-snapshot.csv) preserves the December 28 purchase lots, converted EUR line prices and source URLs. Update the purchase quantity and `eur_line` together when repricing a lot. Shared lots carry their price on one row.
- [assumptions.json](assumptions.json) holds modeled VAT, freight and the sourcing override for SW3. The SW3 line uses the listing price and is added after modeling the other baskets’ freight and VAT. Update its purchase quantity and unit price after checking the exact variant.
- The budget assumes two populated sets, five bare PCBs per design and four local-reflow stencils. Open purchase lines and assembly fees remain visible in the worksheet.
