# FeTAp two-set BOM

Open [the visual overview](overview.html) for the onboard-button and external-panel budgets. Both use the four-layer microSD main board, two-layer TPS63070 power board and two-layer USB-C adapter. The external-panel build uses the [J13 wiring and card extender](../../hardware/fetap-battery-split/panel-harness.md). The [AliExpress pigtail](../../README.md#rear-usb-harness-bom-and-installation) remains an alternative with an open delivered price. Its fit and wiring need checking on the split prototype.

## Reproduce

From the repository root with Python 3 and PCBcraft CLI 0.3.0 on PATH:

```sh
python3 docs/fetap-bom/build.py
```

Open `.codex-tmp/fetap-bom/overview.html`. The output folder also contains the two full sourcing CSVs, `onboard-buttons.csv` and `external-panel.csv`, and the native ungrouped BOM, grouped BOM and placement exports for each board and variant. Use `--out PATH` to choose another folder. To refresh the checked-in chart after edits, copy the generated `overview.html` over the file here.

The script opens the three current PCBcraft projects read-only, checks the worksheet's board designators and population against each export, and calculates the chart from the priced purchase lots. Use the native exports for assembly and the sourcing CSVs for purchasing. Review the supplier part numbers and candidate substitutions against the design before ordering.

## Tune the estimate

- [supplier-snapshot.csv](supplier-snapshot.csv) preserves the December 28, 2026 two-set purchase lots, converted EUR line prices, and source URLs. Update the purchase quantity and `eur_line` together when repricing a lot. Shared lots carry their price on one row.
- [panel-parts.csv](panel-parts.csv) carries the December 29 parts delta. The panel variant removes the onboard switch purchase and adds J13, its mating hardware, an external card extender and two buttons per phone. The script calculates priced panel lines from their currency, unit price and purchase quantity.
- [assumptions.json](assumptions.json) holds the historical USD/EUR conversion used for new USD lines, the model's 19% VAT and estimated freight. A `null` freight range marks an unpriced parcel. The chart adds only the entered freight ranges.
- The budget assumes two populated sets, five bare PCBs per design and four local-reflow stencils. Open purchase lines, local supplies and factory assembly fees are visible in the worksheet. Price and availability need a checkout before ordering.
