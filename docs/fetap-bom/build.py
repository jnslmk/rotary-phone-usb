"""Rebuild the two-set FeTAp BOM, budgets and standalone visual overview."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "hardware"))
from pcbcraft_mcp import MCP

PROJECTS = {
    "Main": "fetap-s3-main-microsd-review.pc",
    "Power": "fetap-power-tps63070-2l-review.pc",
    "USB-C Adapter": "fetap-usb-c-adapter.pc",
}
VARIANTS = ("Split battery harness", "Split panel harness")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def export_boards(output):
    assemblies = {}
    for board, filename in PROJECTS.items():
        project = ROOT / "hardware/fetap-battery-split" / filename
        with MCP(["pcbcraft-cli", "mcp", "--read-only", "--project", str(project)]) as mcp:
            variants = mcp.execute("project.inspect_variants")["variants"]
            selections = (
                {v["name"]: {"variant": v["id"]} for v in variants}
                if board == "Main" else {"default": {}}
            )
            for name, args in selections.items():
                files = mcp.execute("pcb.export_assembly", **args)["assembly"]["files"]
                for file in files:
                    (output / file["name"]).write_text(file["contents"], encoding="utf-8")
                bom = next(f for f in files if f["name"].endswith("-BOM.csv"))
                assemblies[board, name] = {
                    row["Reference"]: row for row in csv.DictReader(bom["contents"].splitlines())
                }
    return assemblies


def reconcile(rows, assemblies, variant):
    seen = defaultdict(set)
    for row in rows:
        board = row["board"]
        if board not in PROJECTS or row["category"] == "Fabrication and assembly":
            continue
        native = assemblies[board, variant if board == "Main" else "default"]
        refs = set(row["refdes"].split())
        if refs - native.keys() or refs & seen[board]:
            raise ValueError(f"{board}: unknown or duplicated BOM references in {row['refdes']}")
        seen[board].update(refs)
        dnp = {ref for ref in refs if native[ref]["DNP"]}
        if dnp and (dnp != refs or row["budget_status"] in {"Included price", "Open price"}):
            raise ValueError(f"{board}: sourcing row conflicts with PCBcraft population: {row['refdes']}")
    for board in PROJECTS:
        native = assemblies[board, variant if board == "Main" else "default"]
        missing = native.keys() - seen[board]
        if missing:
            raise ValueError(f"{board}: add sourcing rows for {', '.join(sorted(missing))}")


def build_rows(snapshot, panel_parts, assumptions, variant):
    rows = [row.copy() for row in snapshot]
    if variant == "Split panel harness":
        switches = next(row for row in rows if row["board"] == "Main" and row["refdes"] == "SW1 SW2")
        switches.update(category="DNP", qty_per_set="0", qty_for_two="0", buy_qty="0",
                        eur_line="", budget_status="No separate spend")
        for part in panel_parts:
            part = part.copy()
            price = part["source_unit_price"]
            part["budget_status"] = "Open price"
            if price:
                euro = D(price)
                if part["source_currency"] == "USD":
                    euro /= D(assumptions["usd_per_eur"])
                part.update(eur_unit=str(euro.quantize(D("0.00001"))),
                            eur_line=str(money(euro * int(part["buy_qty"]))),
                            vat_basis="ex VAT", budget_status="Included price")
            rows.append(part)
    else:
        rows.append(dict(board="Main", category="DNP", refdes="J13", description="Rear RESET/BOOT header",
                         qty_per_set="0", qty_for_two="0", buy_qty="0", budget_status="No separate spend"))
    rows.append(dict(board="USB-C Adapter", category="Copper lands", refdes="J2",
                     description="Four wire lands to main J1", qty_per_set="1", qty_for_two="2",
                     budget_status="No separate spend", notes="Uses the adapter pigtail."))
    return rows


def summary(rows, assumptions):
    goods = defaultdict(D)
    groups = defaultdict(D)
    for row in rows:
        if row["budget_status"] == "Included price":
            amount = D(row["eur_line"])
            goods[row["delivery_basket"]] += amount
            category = row["category"]
            if category == "PCB SMT":
                category = row["board"] + " board parts" if row["board"] != "USB-C Adapter" else "USB-C adapter parts"
            groups[category] += amount
    freight = assumptions["freight_eur_before_vat"]
    known = [freight[basket] for basket in goods if freight[basket] is not None]
    subtotal = sum(goods.values(), D(0))
    tax = 1 + D(assumptions["vat_rate"])
    total = [money((subtotal + sum(bounds)) * tax) for bounds in zip(*known)]
    return goods, subtotal, total, groups


def render(results, assumptions):
    old, panel = results
    scale = max(amount for goods, *_ in results for amount in goods.values())
    chart = []
    for basket in assumptions["freight_eur_before_vat"]:
        chart.append(f"<h3>{escape(basket)}</h3>")
        for style, (goods, *_) in zip(("battery", "panel"), results):
            amount = goods.get(basket, D(0))
            chart.append(f'<div class="bar-row {style}"><span>{style.title()}</span>'
                         f'<div class="track" aria-hidden="true"><div style="width:{amount / scale:.2%}"></div></div>'
                         f'<strong>€{amount:.2f}</strong></div>')
    groups = {
        "Main board parts": "Main board parts", "Power board parts": "Power board parts",
        "USB-C adapter parts": "USB-C adapter parts", "Hand fit": "Hand-fit parts and hardware",
        "Pack harness": "Battery packs and harness", "Fabrication and assembly": "Bare boards and stencils",
    }
    detail = "".join(f"<tr><th scope='row'>{label}</th><td>€{old[3][key]:.2f}</td>"
                     f"<td>€{panel[3][key]:.2f}</td></tr>" for key, label in groups.items())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>FeTAp two-set BOM</title>
<style>
:root {{color-scheme:light dark}}
body {{margin:0;color:var(--foreground,CanvasText);font:14px/1.45 var(--font-sans,system-ui,sans-serif)}}
main {{max-width:760px;margin:auto}}
h1,h2,h3,p {{margin:0}}
h1 {{font-size:23px}} h2 {{font-size:16px}} h3 {{font-size:14px;margin:12px 0 4px}}
small,.note {{color:var(--muted-foreground,GrayText)}} .note {{margin-top:8px}}
.cards {{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin:14px 0}}
.card {{background:var(--card,color-mix(in srgb,CanvasText 6%,Canvas));border-radius:8px;padding:12px}}
.amount {{display:block;font-size:22px;font-weight:700;font-variant-numeric:tabular-nums}}
section {{padding:10px 0 12px;border-top:1px solid var(--border,GrayText)}}
.bar-row {{display:grid;grid-template-columns:54px minmax(0,1fr) 64px;gap:8px;align-items:center;font-size:13px}}
.bar-row strong {{text-align:right;font-variant-numeric:tabular-nums}}
.track {{height:7px;background:var(--secondary,color-mix(in srgb,CanvasText 10%,Canvas));border-radius:4px}}
.track div {{height:100%;border-radius:inherit;background:var(--chart-1,#267d78)}}
.panel .track div {{background:var(--chart-2,#376bac)}}
table {{width:100%;margin-top:5px;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}}
th,td {{padding:4px 3px;text-align:right;border-bottom:1px solid var(--border,GrayText)}}
th:first-child {{text-align:left}}
</style></head><body><main>
<h1>FeTAp two-set BOM</h1>
<p class="note">Two populated sets · five bare PCBs per design · local reflow · {escape(assumptions["destination"])}</p>
<div class="cards">
<div class="card"><h2>Onboard buttons</h2><span class="amount">€{old[2][0]:.2f}–{old[2][1]:.2f}</span>
<small>Split battery harness · known freight and VAT</small></div>
<div class="card"><h2>External buttons and microSD</h2><span class="amount">€{panel[2][0]:.2f}–{panel[2][1]:.2f}</span>
<small>Split panel harness · known freight and VAT</small></div>
</div>
<section><h2>Merchandise by supplier</h2><p class="note">Both builds include the PCBcraft USB-C adapter. Bars use a common scale before VAT and freight.</p>
{''.join(chart)}
</section>
<section><h2>Merchandise by use</h2>
<table><thead><tr><th scope="col">EUR before VAT</th><th scope="col">Onboard</th><th scope="col">Panel</th></tr></thead>
<tbody>{detail}<tr><th scope="row">Subtotal</th><td>€{old[1]:.2f}</td><td>€{panel[1]:.2f}</td></tr></tbody></table>
</section>
<section><h2>Budget gaps</h2>
<p class="note">The panel adds €{panel[1] - old[1]:.2f} in priced merchandise. Its DigiKey parcel, JST mating housing and leads, and panel fixings still need quotes.</p>
<p class="note">Both builds retain the December 28 supplier snapshot. The December 29 panel listings are individual part prices. Remaining wiring, mounts, shop fees and labor are open. The AliExpress USB-C pigtail is a separate option with its delivered price still open.</p>
</section>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / ".codex-tmp/fetap-bom")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    assumptions = json.loads((HERE / "assumptions.json").read_text(encoding="utf-8"))
    snapshot = read_csv(HERE / "supplier-snapshot.csv")
    panel_parts = read_csv(HERE / "panel-parts.csv")
    assemblies = export_boards(args.out)
    results = []
    for variant, name in zip(VARIANTS, ("onboard-buttons.csv", "external-panel.csv")):
        rows = build_rows(snapshot, panel_parts, assumptions, variant)
        reconcile(rows, assemblies, variant)
        with (args.out / name).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(snapshot[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        results.append(summary(rows, assumptions))
    (args.out / "overview.html").write_text(render(results, assumptions), encoding="utf-8")


if __name__ == "__main__":
    main()
