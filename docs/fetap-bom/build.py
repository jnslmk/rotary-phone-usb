"""Rebuild the two-set FeTAp BOM, budgets and standalone visual overview."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from decimal import ROUND_HALF_UP
from decimal import Decimal as D
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "hardware"))
from pcbcraft_mcp import MCP

PROJECTS = {
    "Main": "fetap-s3-main-microsd-review.pc",
    "Power": "fetap-power-tps63070-2l-review.pc",
}
MAIN_VARIANT = "Split battery harness"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def export_boards(output):
    assemblies = {}
    placements = {}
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
            placement = next(f for f in files if f["name"].endswith("-Placement.csv"))
            placements[board] = list(csv.DictReader(placement["contents"].splitlines()))
    return assemblies, placements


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


# Native placements also list these locally fitted through-hole parts and wire lands.
PARTIAL_NON_SMT = {
    "Main": {"J2", "J3", "J4", "J5", "J6", "J7", "J8"},
    "Power": {"J9", "J10", "J11", "SW3"},
}


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def export_partial_quote(output, placements, scope):
    if any(row["board"] not in placements or row["scope"] not in {"factory", "local", "hold", "comparison"}
           for row in scope):
        raise ValueError("Partial scope has an unknown board or disposition")
    counts = defaultdict(lambda: {"feeders": 0, "placements": 0})
    for board, native_placements in placements.items():
        native_top = {p["Reference"]: p for p in native_placements if p["Side"] == "top"}
        lines = [row for row in scope if row["board"] == board and row["scope"] != "comparison"]
        refs = [ref for row in lines for ref in row["refs"].split()]
        if len(set(refs)) != len(refs) or set(refs) != native_top.keys() - PARTIAL_NON_SMT[board]:
            raise ValueError(f"{board}: partial scope must account for each native top SMT placement once")
        factory = [row for row in lines if row["scope"] == "factory"]
        if any(row["library"] not in {"Basic", "Preferred Extended", "Extended"} for row in factory):
            raise ValueError(f"{board}: unknown JLCPCB fee category")
        if len({row["code"] for row in factory}) != len(factory):
            raise ValueError(f"{board}: group factory placements by unique part code")
        if any(2 * len(row["refs"].split()) != int(row["placements_for_two"]) for row in factory):
            raise ValueError(f"{board}: quantity calculator snapshot has the wrong placement count")
        fee_free = [row for row in factory if row["library"] != "Extended"]
        hidden_joints = [row for row in factory if row["hidden_joint_exception"] == "yes"]
        if any(row["library"] != "Extended" for row in hidden_joints):
            raise ValueError(f"{board}: only chargeable factory parts can be feeder exceptions")
        for option, selected in (
            ("zero", fee_free),
            ("hidden-joints", fee_free + hidden_joints),
            ("previous", factory),
        ):
            factory_refs = {ref for row in selected for ref in row["refs"].split()}
            counts[option]["feeders"] += sum(row["library"] == "Extended" for row in selected)
            counts[option]["placements"] += 2 * len(factory_refs)
            if option == "previous":
                continue
            prefix = f"partial-{option}-{board.lower()}"
            write_csv(output / f"{prefix}-BOM.csv",
                      ("Comment", "Designator", "Footprint", "LCSC Part #"),
                      ((row["mpn"], ",".join(row["refs"].split()),
                        native_top[row["refs"].split()[0]]["Footprint"], row["code"]) for row in selected))
            write_csv(output / f"{prefix}-CPL.csv",
                      ("Designator", "Mid X", "Mid Y", "Layer", "Rotation"),
                      ((p["Reference"], p["X (mm)"] + "mm", p["Y (mm)"] + "mm", "Top", p["Rotation (deg)"])
                       for p in native_placements if p["Reference"] in factory_refs))

    return counts


def build_rows(snapshot):
    rows = [row.copy() for row in snapshot]
    rows.append({"board": "Main", "category": "DNP", "refdes": "J13", "description": "Rear RESET/BOOT header",
                     "qty_per_set": "0", "qty_for_two": "0", "buy_qty": "0", "budget_status": "No separate spend"})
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
                category = row["board"] + " board parts"
            groups[category] += amount
    freight = assumptions["freight_eur_before_vat"]
    known = [freight[basket] for basket in goods]
    subtotal = sum(goods.values(), D(0))
    tax = 1 + D(assumptions["vat_rate"])
    total = [(subtotal + sum(bounds)) * tax for bounds in zip(*known)]
    return goods, subtotal, total, groups


def assembly_options(rows):
    prices = {row["refdes"]: D(row["eur_line"]) for row in rows
              if row["category"] == "Fabrication and assembly" and row["eur_line"]}
    stencils = prices["Local reflow stencils"]
    rear_stencil = money(stencils / 2)
    power_setup = prices["Power Economic"]
    return [
        ("Home assembly", "Stencil and reflow both boards in the makerspace. Hand-fit and wire both phones.",
         stencils, D(0)),
        ("Partial factory SMT", ("Factory fits fee-free parts on both board tops. Local work includes "
         "top-side paste reflow for leadless ICs and one stencil for the Main rear."),
         rear_stencil, prices["Main Economic alternative"] + power_setup),
        ("Full factory PCBA", ("Factory populates both main-board sides and the power-board top, with through-hole "
         "labor to quote. Phone wiring, mounts and final integration stay local."),
         D(0), prices["Main Standard"] + power_setup),
    ], prices["Main Standard fixtures"]


def render(result, assumptions, switch, pigtail, options, fixtures, partial_counts, unpriced):
    goods, subtotal, total, groups = result
    switch_cost = D(switch["eur_line"])
    shown = {**goods, "AliExpress (listed price)": switch_cost}
    scale = max(shown.values())
    bars = [
        f'<div class="labels"><span>{escape(basket)}</span><strong>€{amount:.2f}</strong></div>'
        f'<div class="track" aria-hidden="true"><div style="width:{amount / scale:.2%}"></div></div>'
        for basket, amount in shown.items()
    ]
    groups["Hand-fit parts and hardware"] = groups.pop("Hand fit")
    groups["Battery harness"] = groups.pop("Pack harness")
    groups["Bare boards and stencils"] = groups.pop("Fabrication and assembly")
    groups["RUN/OFF switches (listed price)"] = switch_cost
    open_rows = "".join(f"<tr><th scope='row'>{escape(row['board'])} · {escape(row['refdes'])}</th>"
                        f"<td class='scope'>{escape(row['description'])}</td></tr>" for row in unpriced)
    detail = "".join(f"<tr><th scope='row'>{escape(label)}</th><td>€{amount:.2f}</td></tr>"
                     for label, amount in groups.items())
    tax = 1 + D(assumptions["vat_rate"])
    feeder_cost = D(assumptions["economic_extended_feeder_eur_before_vat"])
    home_stencils = options[0][2]
    def modeled_range(stencils, setup, feeders=0):
        added = (stencils - home_stencils + setup + feeders * feeder_cost) * tax + switch_cost
        low, high = (money(amount + added) for amount in total)
        return f"€{low:.2f}–€{high:.2f}"

    priced_options = []
    for label, scope, stencils, setup in options:
        priced_options.append(
            f'<tr class="option"><th scope="row">{escape(label)}</th>'
            f'<td>€{stencils:.2f}</td><td>€{setup:.2f}</td><td>{modeled_range(stencils, setup)}</td></tr>'
            f'<tr><td class="scope" colspan="4">{escape(scope)}</td></tr>'
        )
    previous = partial_counts["previous"]
    _, _, partial_stencils, partial_setup = options[1]
    prior_fee = previous["feeders"] * feeder_cost * tax
    comparison_rows = []
    for option, label in (
        ("previous", "Previous scope"),
        ("hidden-joints", "Factory fits hidden-joint ICs"),
        ("zero", "Zero feeders"),
    ):
        counts = partial_counts[option]
        fees = counts["feeders"] * feeder_cost * tax
        bar_width = fees / prior_fee if prior_fee else D(0)
        extra_local = previous["placements"] - counts["placements"]
        local_note = f'<small>{extra_local} more local placements</small>' if extra_local else ""
        comparison_rows.append(
            f'<tr><th scope="row">{label}{local_note}</th>'
            f'<td>€{money(fees):.2f}<small>{counts["feeders"]} feeders</small>'
            f'<div class="track" aria-hidden="true"><div style="width:{bar_width:.2%}"></div></div></td>'
            f'<td>{modeled_range(partial_stencils, partial_setup, counts["feeders"])}</td></tr>'
        )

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
td {{white-space:nowrap}}
.option > * {{border-bottom:0}}
td.scope {{white-space:normal;text-align:left;padding-top:0;font-size:12px}}
.comparison th, .comparison td {{vertical-align:top}}
.comparison small {{display:block;font-weight:400;line-height:1.2}}
.comparison .track {{margin-top:4px}}
.comparison tbody tr:last-child {{font-weight:700}}
</style></head><body><main>
<header><h1>FeTAp two-set BOM</h1>
<p class="note">Two populated sets · main and power boards · {escape(assumptions["destination"])}</p>
<p>Two 18650 cells are sourced locally and excluded from every total. Two <a href="{escape(pigtail["shop_url"], quote=True)}">LAJQTAO USB-C pigtails</a> (6Pin to PH 2.0) connect directly to main J1. Their checkout price is pending.</p></header>
<section><h2>Assembly costs for two sets</h2>
<table><thead><tr><th scope="col">Assembly</th><th scope="col">Local stencils</th>
<th scope="col">Factory setup</th><th scope="col">Modeled range</th></tr></thead>
<tbody>{''.join(priced_options)}</tbody></table>
<p class="note">Stencil and setup columns are before VAT. Ranges include modeled VAT and freight and €{switch_cost:.2f} for the two RUN/OFF switches. Add AliExpress checkout charges and unpriced hardware and consumables.</p>
<p class="note">Factory scenarios use the retail parts allowance. Replace it with quoted factory and local parts costs. Fabrication, freight, placement, X-ray, attrition and local sourcing still need confirmation. Full PCBA also needs feeder and through-hole labor quotes and may need €{fixtures:.2f} in fixtures before VAT.</p>
</section>
<section><h2>Partial SMT feeder savings for two sets</h2>
<p>Zero feeders remove <strong>€{money(prior_fee):.2f} in factory fees</strong> from the previous partial SMT scope.</p>
<table class="comparison"><thead><tr><th scope="col">Partial SMT scope</th><th scope="col">Feeder fees incl. VAT</th>
<th scope="col">Modeled range</th></tr></thead>
<tbody>{''.join(comparison_rows)}</tbody></table>
<p class="note">The ranges use the same parts, setup and freight allowances. Local top-side labor, reflow tooling and inspection still need pricing. At zero feeders, local assembly also includes all eight hidden-joint IC placements per set. Main C70 stays in local rear reflow. <a href="https://jlcpcb.com/help/article/pcb-assembly-price">JLCPCB fee guide</a></p>
</section>
<section><h2>Home assembly merchandise by supplier</h2>
<p class="note">Bars share a scale before VAT and freight. AliExpress tax treatment is unverified.</p>
{''.join(bars)}
</section>
<section><h2>Home assembly merchandise by use</h2>
<table><thead><tr><th scope="col">EUR before VAT</th><th scope="col">Two sets</th></tr></thead>
<tbody>{detail}<tr><th scope="row">Subtotal</th><td>€{subtotal + switch_cost:.2f}</td></tr></tbody></table>
</section>
<section><h2>Not priced, so not in any total</h2>
<table><tbody>{open_rows}</tbody></table>
</section>
<section><h2>One external button per phone</h2>
<p>Use the 8 mm metal latching RUN/OFF pushbutton and keep RESET and BOOT on the board. The selected AliExpress listing showed €{D(switch["eur_unit"]):.2f} each in German-market search. Confirm the 8 mm self-locking 1NO variant and checkout total. <a href="{escape(switch["shop_url"], quote=True)}">AliExpress high-head metal pushbutton</a></p>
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
    assemblies, placements = export_boards(args.out)
    partial_counts = export_partial_quote(args.out, placements, read_csv(HERE / "partial-smt.csv"))
    rows = build_rows(snapshot)
    reconcile(rows, assemblies)
    with (args.out / "onboard-buttons.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(snapshot[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    switch = next(row for row in rows if row["board"] == "Power" and row["refdes"] == "SW3")
    pigtail = next(row for row in rows if row["refdes"] == "Rear USB-C pigtail")
    options, fixtures = assembly_options(rows)
    unpriced = [row for row in rows if row["budget_status"] in {"Open price", "Locally sourced"}
                or row["refdes"] in {"Main and power fees", "Delivered Germany", "Local labor"}]
    html = render(summary(rows, assumptions), assumptions, switch, pigtail, options, fixtures, partial_counts, unpriced)
    (args.out / "overview.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
