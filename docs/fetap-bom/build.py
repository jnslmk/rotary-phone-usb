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
MAIN_VARIANT = "Split battery harness"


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
            args = {}
            if board == "Main":
                variants = mcp.execute("project.inspect_variants")["variants"]
                args["variant"] = next(v["id"] for v in variants if v["name"] == MAIN_VARIANT)
            files = mcp.execute("pcb.export_assembly", **args)["assembly"]["files"]
            for file in files:
                (output / file["name"]).write_text(file["contents"], encoding="utf-8")
            bom = next(f for f in files if f["name"].endswith("-BOM.csv"))
            assemblies[board] = {
                row["Reference"]: row for row in csv.DictReader(bom["contents"].splitlines())
            }
    return assemblies


def reconcile(rows, assemblies):
    seen = defaultdict(set)
    for row in rows:
        board = row["board"]
        if board not in PROJECTS or row["category"] == "Fabrication and assembly":
            continue
        native = assemblies[board]
        refs = set(row["refdes"].split())
        if refs - native.keys() or refs & seen[board]:
            raise ValueError(f"{board}: unknown or duplicated BOM references in {row['refdes']}")
        seen[board].update(refs)
        dnp = {ref for ref in refs if native[ref]["DNP"]}
        if dnp and (dnp != refs or row["budget_status"] != "No separate spend"):
            raise ValueError(f"{board}: sourcing row conflicts with PCBcraft population: {row['refdes']}")
    for board in PROJECTS:
        native = assemblies[board]
        missing = native.keys() - seen[board]
        if missing:
            raise ValueError(f"{board}: add sourcing rows for {', '.join(sorted(missing))}")


def build_rows(snapshot, switch):
    rows = [row.copy() for row in snapshot]
    run = next(row for row in rows if row["board"] == "Power" and row["refdes"] == "SW3")
    for field in ("design_supplier_code", "sourcing_supplier_code", "buy_qty", "moq", "multiple", "price_basis_date",
                  "source_currency", "source_unit_price", "eur_unit", "eur_line", "vat_basis",
                  "delivery_basket", "assembler_link"):
        run[field] = ""
    run.update(switch)
    run["eur_unit"] = run["source_unit_price"]
    run["eur_line"] = str(money(D(run["eur_unit"]) * int(run["buy_qty"])))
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


def render(result, assumptions, switch):
    goods, subtotal, total, groups = result
    scale = max(goods.values())
    bars = [
        f'<div class="labels"><span>{escape(basket)}</span><strong>€{amount:.2f}</strong></div>'
        f'<div class="track" aria-hidden="true"><div style="width:{amount / scale:.2%}"></div></div>'
        for basket, amount in goods.items()
    ]
    groups["Hand-fit parts and hardware"] = groups.pop("Hand fit")
    groups["Battery packs and harness"] = groups.pop("Pack harness")
    groups["Bare boards and stencils"] = groups.pop("Fabrication and assembly")
    detail = "".join(f"<tr><th scope='row'>{escape(label)}</th><td>€{amount:.2f}</td></tr>"
                     for label, amount in groups.items())
    switch_cost = D(switch["eur_line"])
    total = [amount + switch_cost for amount in total]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>FeTAp two-set BOM</title>
<style>
:root {{color-scheme:light dark}}
body {{margin:0;color:var(--foreground,CanvasText);font:14px/1.45 var(--font-sans,system-ui,sans-serif)}}
main {{max-width:760px;margin:auto}}
h1,h2,p {{margin:0}}
h1 {{font-size:23px}} h2 {{font-size:16px}}
.note {{margin-top:8px;color:var(--muted-foreground,GrayText)}}
.amount {{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}}
section {{padding:10px 0 12px;border-top:1px solid var(--border,GrayText)}}
header {{padding-bottom:14px}}
.labels {{display:flex;justify-content:space-between;gap:8px;margin-top:8px}}
.track {{height:7px;background:var(--secondary,color-mix(in srgb,CanvasText 10%,Canvas));border-radius:4px}}
.track div {{height:100%;border-radius:inherit;background:var(--chart-1,#267d78)}}
table {{width:100%;margin-top:5px;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}}
th,td {{padding:4px 3px;text-align:right;border-bottom:1px solid var(--border,GrayText)}}
th:first-child {{text-align:left}}
</style></head><body><main>
<header><h1>FeTAp two-set BOM</h1>
<p class="note">Two populated sets · five bare PCBs per design · local reflow · {escape(assumptions["destination"])}</p>
<p class="amount">€{total[0]:.2f}–{total[1]:.2f}</p>
<p>Includes modeled freight and VAT on the original baskets plus €{switch_cost:.2f} for the AliExpress switches. Switch checkout freight and tax treatment are unverified.</p></header>
<section><h2>Merchandise by supplier</h2>
<p class="note">Bars share a scale before VAT and freight.</p>
{''.join(bars)}
</section>
<section><h2>Merchandise by use</h2>
<table><thead><tr><th scope="col">EUR before VAT</th><th scope="col">Two sets</th></tr></thead>
<tbody>{detail}<tr><th scope="row">Subtotal</th><td>€{subtotal:.2f}</td></tr></tbody></table>
</section>
<section><h2>One external button per phone</h2>
<p>Use the 8 mm metal latching RUN/OFF pushbutton and keep RESET and BOOT on the board. The selected AliExpress listing showed €{D(switch["eur_unit"]):.2f} each in German-market search. Confirm the 8 mm self-locking 1NO variant and checkout total. <a href="{escape(switch["shop_url"], quote=True)}">AliExpress high-head metal pushbutton</a></p>
<p class="note">Other price gaps include wiring, mounts, shop fees and labor. The AliExpress USB-C pigtail remains an alternative to the included PCBcraft adapter.</p>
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
    assemblies = export_boards(args.out)
    rows = build_rows(snapshot, assumptions["run_switch"])
    reconcile(rows, assemblies)
    with (args.out / "onboard-buttons.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(snapshot[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    switch = next(row for row in rows if row["board"] == "Power" and row["refdes"] == "SW3")
    html = render(summary(rows, assumptions), assumptions, switch)
    (args.out / "overview.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
