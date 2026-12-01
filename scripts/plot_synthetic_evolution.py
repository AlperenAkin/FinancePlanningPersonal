"""Plot synthetic combined NSGA-II evolution and ETF allocation outcomes.

Requires matplotlib: python -m pip install matplotlib
Run: python scripts/plot_synthetic_evolution.py
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm
from matplotlib.cm import ScalarMappable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from optimizer import CombinedCase, PersonaInputs, TaxActionCase, evolve_combined  # noqa: E402

SOURCE = ROOT / "experiments" / "synthetic_100"
DEFAULT_OUTPUT = ROOT / "outputs" / "synthetic_evolution"


def dollars(value: float) -> str:
    return f"CAD {value:,.0f}"


def point(item) -> tuple[float, float]:
    return (item.tax["combined_tax_payable"] / 1000,
            item.projected_gain_before_withdrawal_tax / 1000)


def projected_front(items) -> list[tuple[float, float]]:
    """Two-objective non-dominated points, ordered by increasing tax."""
    best_gain_by_tax = {}
    for item in items:
        tax, gain = point(item)
        best_gain_by_tax[tax] = max(gain, best_gain_by_tax.get(tax, float("-inf")))
    front = []
    highest_gain = float("-inf")
    for tax, gain in sorted(best_gain_by_tax.items()):
        if gain > highest_gain:
            front.append((tax, gain))
            highest_gain = gain
    return front


def plot_case(data: dict, result, generations: int, destination: Path) -> None:
    history = result.generation_history
    if not history or history[0].number != 0:
        raise ValueError("Generation zero was not captured")

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.edgecolor": "#BAC6D0", "text.color": "#182536",
                         "axes.labelcolor": "#33475A", "xtick.color": "#536577",
                         "ytick.color": "#536577"})
    fig = plt.figure(figsize=(14, 8.3), facecolor="white")
    grid = fig.add_gridspec(2, 2, width_ratios=[1.75, 1],
                            left=0.09, right=0.96, top=0.82, bottom=0.19,
                            wspace=0.30, hspace=0.40)
    cloud = fig.add_subplot(grid[:, 0])
    tax_ax = fig.add_subplot(grid[0, 1])
    value_ax = fig.add_subplot(grid[1, 1], sharex=tax_ax)

    fig.text(0.09, 0.965, f"{data['id']}  |  {data['type'].replace('_', ' ').title()}",
             fontsize=20, fontweight="bold", va="top")
    fig.text(0.09, 0.918,
             f"One-year Ontario case ({data['tax']['year']})  •  combined NSGA-II  •  "
             f"population {len(history[0].population)}, {generations} generations  •  "
             f"cash reserve {dollars(data['investment'].get('minimum_cash_reserve', 0))}",
             fontsize=10.7, color="#536577", va="top")
    fig.text(0.09, 0.877,
             "Each colour is one selected generation and its Pareto frontier; black marks the final frontier.",
             fontsize=10, color="#235A67", va="top")

    cmap = plt.get_cmap("turbo", generations + 1)
    for snapshot in history:
        xs, ys = zip(*(point(item) for item in snapshot.population))
        cloud.scatter(xs, ys, s=31, color=cmap(snapshot.number), alpha=0.47,
                      edgecolors="none", rasterized=True, zorder=2)
        front = projected_front(snapshot.population)
        fx, fy = zip(*front)
        cloud.plot(fx, fy, color=cmap(snapshot.number), alpha=0.7,
                   linewidth=1.2, zorder=3)

    px, py = zip(*projected_front(result.pareto))
    cloud.plot(px, py, color="#111827", linewidth=2.3,
               label="Final Pareto frontier", zorder=5)
    cloud.scatter(px, py, s=92, facecolors="none", edgecolors="#111827",
                  linewidths=1.15, zorder=6)
    for item, marker, color, label in (
        (result.best_tax, "*", "#C2185B", "Lowest tax found"),
        (result.best_value, "D", "#E6A900", "Highest gain found"),
    ):
        x, y = point(item)
        cloud.scatter([x], [y], s=185 if marker == "*" else 100, marker=marker,
                      color=color, edgecolors="white", linewidths=0.9,
                      label=label, zorder=7)
    cloud.set_xlabel("Current-year estimated tax  ($ thousands)")
    cloud.set_ylabel("Projected one-year gain  ($ thousands)")
    cloud.set_title("A   Evolving populations and Pareto frontiers", loc="left", pad=12,
                    fontweight="bold", fontsize=12)
    cloud.grid(color="#E6EBEF", linewidth=0.8)
    cloud.set_axisbelow(True)
    cloud.legend(loc="best", fontsize=8.5, framealpha=0.94)

    scale = ScalarMappable(norm=BoundaryNorm(
        [number - 0.5 for number in range(generations + 2)], generations + 1),
        cmap=cmap)
    colorbar = fig.colorbar(scale, ax=cloud, location="bottom", pad=0.17,
                            fraction=0.038, aspect=32)
    colorbar.set_label("Generation (0 = initial selected population)", fontsize=9)
    colorbar.set_ticks(range(generations + 1))

    nums = [snapshot.number for snapshot in history]
    series = (
        (tax_ax, [min(item.tax["combined_tax_payable"] for item in snap.population) / 1000
                  for snap in history], "Lowest tax in population", "#C2185B", "Lower is better"),
        (value_ax, [max(item.projected_gain_before_withdrawal_tax for item in snap.population) / 1000
                    for snap in history], "Highest projected gain", "#C47B00", "Higher is better"),
    )
    for ax, values, title, color, direction in series:
        ax.plot(nums, values, color=color, linewidth=2, marker="o", markersize=3.5)
        ax.scatter([nums[-1]], [values[-1]], s=56, facecolors="white",
                   edgecolors=color, linewidths=2, zorder=4)
        ax.set_title(title, loc="left", fontsize=10.8, fontweight="bold", pad=8)
        ax.set_ylabel("$ thousands")
        ax.text(0.99, 0.92, direction, transform=ax.transAxes, ha="right",
                va="top", fontsize=8, color="#66788B")
        ax.grid(color="#E6EBEF", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.set_xticks(range(generations + 1))
        ax.margins(x=0.04, y=0.24)
    tax_ax.tick_params(labelbottom=False)
    value_ax.tick_params(labelbottom=False)
    value_ax.set_xlabel("Generation")
    tax_ax.text(0, 1.25, "B   Best values in each selected population",
                transform=tax_ax.transAxes, fontsize=12, fontweight="bold")

    fig.text(0.09, 0.11,
             f"Final archive: {len(result.pareto)} non-dominated plans  •  "
             f"lowest tax {dollars(result.best_tax.tax['combined_tax_payable'])}  •  "
             f"highest projected gain {dollars(result.best_value.projected_gain_before_withdrawal_tax)}",
             fontsize=9.3, fontweight="bold", color="#26394B")
    fig.text(0.09, 0.074,
             "Pareto dominance uses only current-year tax (lower) and projected gain (higher). "
             "Minimum uncommitted cash is a constraint, not an objective.",
             fontsize=8.3, color="#536577")
    fig.text(0.09, 0.048,
             "Generation 0 includes optional investment-optimizer seeds. The final archive includes all evaluated plans, "
             "including plans later removed from the population.",
             fontsize=8.3, color="#536577")
    fig.text(0.09, 0.022,
             "Stage 1 searches tax, contribution and persona decisions. ETF/GIC weights are searched in stage 2; future withdrawal tax and market risk are excluded.",
             fontsize=8.3, color="#536577")
    fig.savefig(destination, dpi=155, facecolor="white")
    plt.close(fig)


def plot_pipeline_case(data: dict, saved: dict, destination: Path) -> None:
    """Plot the selected contribution plan and its second-stage fund searches."""
    pipeline = saved.get("full_pipeline")
    if pipeline is None:
        raise ValueError(f"Saved result for {data['id']} has no full_pipeline data")
    action = saved["seeded"]["best_value"]["action"]
    labels = ["RRSP", "FHSA", "TFSA", "Non-registered"]
    values = [pipeline["contributions"]["RRSP"], action["fhsa_contribution"],
              action["tfsa_contribution"], action["non_registered_contribution"]]
    colors = {"RRSP": "#2463A6", "FHSA": "#A04F9B", "TFSA": "#27856B"}
    account_records = {item["account_type"]: item
                       for item in pipeline["account_portfolios"]}

    fig, (contrib_ax, pareto_ax) = plt.subplots(
        1, 2, figsize=(13.5, 6.1), gridspec_kw={"width_ratios": [0.9, 1.6]}
    )
    fig.suptitle(f"{data['id']} · Full two-stage pipeline · {data['type'].replace('_', ' ').title()}",
                 fontsize=15, fontweight="bold", y=0.98)
    risk = data.get("account_risk_scores", {})
    display_labels = [f"RRSP\nrisk ≤ {risk.get('RRSP', '—')}",
                      f"FHSA\nrisk ≤ {risk.get('FHSA', '—')}",
                      f"TFSA\nrisk ≤ {risk.get('TFSA', '—')}",
                      "Non-registered"]
    bars = contrib_ax.bar(range(len(labels)), values,
                          color=[colors.get(label, "#777777") for label in labels])
    contrib_ax.set_xticks(range(len(labels)), display_labels)
    contrib_ax.bar_label(bars, labels=[f"${value:,.0f}" for value in values], padding=3)
    contrib_ax.set_title("Stage 1 · selected contributions", loc="left", fontweight="bold")
    contrib_ax.set_ylabel("Contribution ($)")
    contrib_ax.tick_params(axis="x", rotation=0)
    contrib_ax.grid(axis="y", alpha=0.2)
    contrib_ax.set_axisbelow(True)
    status_lines = []
    persona_labels = {
        "student": "Federal tuition transfer requested",
        "employee": "Donation receipts claimed",
        "business_sole": "CCA claimed",
        "business_ccpc": "Owner salary",
    }
    if data["type"] in persona_labels:
        status_lines.append(
            f"{persona_labels[data['type']]}: ${action.get('persona_decision', 0):,.0f}")
    if data["type"] == "student":
        status_lines.append(
            f"Student-loan interest claimed: ${action.get('student_loan_interest_claim', 0):,.0f}; "
            f"tuition recipient: {action.get('tuition_recipient_choice', 0) + 1}")
    if data["type"] == "employee":
        persona = data["investment"]["persona"]
        employer_match = min(action.get("workplace_contribution", 0)
                             * persona.get("workplace_match_rate", 0),
                             persona.get("workplace_match_limit", 0))
        status_lines.append(
            f"Workplace RRSP: ${action.get('workplace_contribution', 0):,.0f} employee + "
            f"${employer_match:,.0f} employer match")
    plotted = 0
    for account, contribution in zip(labels[:3], values[:3]):
        record = account_records.get(account)
        if contribution <= 0:
            status_lines.append(f"{account}: no contribution, no fund search")
            continue
        if record is None:
            status_lines.append(f"{account}: no fund search record")
            continue
        if record["status"] != "optimized":
            status_lines.append(f"{account} (risk ≤ {record['risk_score']}): no eligible funds")
            continue
        options = record.get("pareto_options", [])
        if not options:
            status_lines.append(f"{account}: no Pareto options")
            continue
        plotted += len(options)
        pareto_ax.scatter(
            [option["median_ending_balance"] for option in options],
            [option["p5_ending_balance"] for option in options],
            s=52, alpha=0.82, color=colors[account], edgecolor="white", linewidth=0.5,
            label=f"{account} · risk ≤ {record['risk_score']} · {len(options)} options",
        )
        endpoints = {
            max(range(len(options)), key=lambda i: options[i]["p5_ending_balance"]),
            max(range(len(options)), key=lambda i: options[i]["median_ending_balance"]),
        }
        for option_index in endpoints:
            option = options[option_index]
            allocation = ", ".join(
                f"{symbol} {weight:.0%}" for symbol, weight in option["weights"] if weight
            )
            pareto_ax.annotate(
                f"{account}: {allocation}",
                (option["median_ending_balance"], option["p5_ending_balance"]),
                xytext=(5, 5), textcoords="offset points", fontsize=7.5,
            )
    pareto_ax.set_title("Stage 2 · ETF history + GIC scenario allocation options", loc="left", fontweight="bold")
    pareto_ax.set_xlabel("Median simulated ending balance ($)")
    pareto_ax.set_ylabel("5th-percentile ending balance ($)")
    pareto_ax.grid(alpha=0.2)
    pareto_ax.set_axisbelow(True)
    pareto_ax.margins(x=0.18, y=0.18)
    if plotted:
        pareto_ax.legend(loc="best", frameon=False, fontsize=8)
    if not plotted:
        pareto_ax.axis("off")
        pareto_ax.text(0.5, 0.5, "No registered-account fund allocations were optimized.",
                       transform=pareto_ax.transAxes, ha="center", va="center", fontsize=11)
    if status_lines:
        fig.text(0.52, 0.14, "\n".join(status_lines), ha="center", va="top",
                 fontsize=7.5, color="#536577")
    fig.text(0.06, 0.035,
             "ETF stage runs for funded, eligible registered accounts. Validation uses a 60-month history and "
             "200 bootstrap paths; these are historical scenarios, not forecasts.",
             fontsize=8, color="#536577")
    fig.tight_layout(rect=(0.04, 0.22, 0.98, 0.93))
    fig.savefig(destination, dpi=155, facecolor="white")
    plt.close(fig)


def write_index(rows: list[dict], output_dir: Path) -> None:
    cards = "\n".join(
        f'<section class="card"><strong>{html.escape(row["id"])} · {html.escape(row["type"].replace("_", " "))}</strong>'
        f'<div class="thumbs"><a href="{html.escape(row["id"])}.png">'
        f'<img loading="lazy" src="{html.escape(row["id"])}.png" alt="Contribution evolution for {html.escape(row["id"])}">'
        f'<span>Contribution evolution</span></a>'
        f'<a href="{html.escape(row["id"])}_full_pipeline.png">'
        f'<img loading="lazy" src="{html.escape(row["id"])}_full_pipeline.png" alt="Full pipeline for {html.escape(row["id"])}">'
        f'<span>Full pipeline</span></a></div></section>'
        for row in rows
    )
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Synthetic NSGA-II evolution plots</title>
<style>body{{font:16px system-ui,sans-serif;color:#182536;background:#f5f8fa;margin:2rem auto;max-width:1300px;padding:0 1rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:1rem}}
.card{{background:white;border:1px solid #dce4ea;border-radius:9px;padding:.5rem;color:inherit;text-decoration:none}}
.thumbs{{display:grid;grid-template-columns:1fr 1fr;gap:.5rem}}.thumbs a{{color:#40566b;text-decoration:none;font-size:.82rem}}
.thumbs a:hover{{text-decoration:underline}}img{{width:100%;display:block}}strong{{padding:.4rem;display:block}}
.thumbs span{{display:block;padding:.25rem}}</style></head>
<body><h1>Full optimizer workflow across {len(rows)} synthetic cases</h1>
<p>Each case links to its contribution-search evolution and a second visual showing the selected contributions and ETF allocation outcomes.</p>
<div class="grid">{cards}</div></body></html>"""
    (output_dir / "index.html").write_text(page, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=SOURCE,
                        help="Directory containing cases.json, results.json and report.json")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--case-id", help="Plot just one saved case, such as case_001")
    parser.add_argument("--start-index", type=int, help="First case position to plot (1-based)")
    parser.add_argument("--end-index", type=int, help="Last case position to plot (inclusive)")
    parser.add_argument("--index-only", action="store_true",
                        help="Write the HTML index after separately plotting case ranges")
    args = parser.parse_args()

    cases = json.loads((args.source_dir / "cases.json").read_text(encoding="utf-8"))
    saved = {row["id"]: row for row in json.loads((args.source_dir / "results.json").read_text(encoding="utf-8"))}
    settings = json.loads((args.source_dir / "report.json").read_text(encoding="utf-8"))["search_settings"]
    if len(cases) != len(saved):
        raise ValueError("Case and result counts differ")
    if args.start_index is not None and args.start_index < 1:
        parser.error("--start-index must be at least 1")
    if args.end_index is not None and args.end_index < 1:
        parser.error("--end-index must be at least 1")
    selected = [row for position, row in enumerate(cases, 1)
                if (args.case_id is None or row["id"] == args.case_id)
                and (args.start_index is None or position >= args.start_index)
                and (args.end_index is None or position <= args.end_index)]
    if not selected:
        parser.error(f"No saved case has id {args.case_id!r}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.index_only:
        write_index(cases, args.output_dir)
        print(f"Wrote index for {len(cases)} cases")
        return
    for data in selected:
        index = int(data["id"].split("_")[-1]) - 1
        investment = dict(data["investment"])
        investment["persona"] = PersonaInputs(**investment.get("persona", {}))
        case = CombinedCase(TaxActionCase(**data["tax"]), **investment)
        result = evolve_combined(
            case, population_size=settings["population"],
            generations=settings["generations"], seed=settings["seed"] + index,
            use_investment_seeds=True,
            investment_seed_population=settings["investment_seed_population"],
            investment_seed_generations=settings["investment_seed_generations"],
            capture_history=True,
            optimize_sale_fraction=settings.get("optimize_sale_fraction", False),
        )
        expected = saved[data["id"]]["seeded"]
        if (abs(result.best_tax.tax["combined_tax_payable"] - expected["best_tax"]["tax"]) > 0.001
                or abs(result.best_value.projected_gain_before_withdrawal_tax
                       - expected["best_value"]["projected_gain"]) > 0.001
                or len(result.pareto) != expected["pareto_count"]):
            raise ValueError(f"Rerun differs from saved seeded results for {data['id']}")
        plot_case(data, result, settings["generations"], args.output_dir / f"{data['id']}.png")
        plot_pipeline_case(data, saved[data["id"]],
                          args.output_dir / f"{data['id']}_full_pipeline.png")
        if (index + 1) % 10 == 0 or len(selected) == 1:
            print(f"Plotted {data['id']} (contribution evolution + full pipeline)", flush=True)
    if args.case_id is None:
        if args.start_index is None and args.end_index is None:
            write_index(selected, args.output_dir)
            print(f"Wrote {len(selected)} case pairs and {args.output_dir / 'index.html'}")
        else:
            print(f"Wrote {len(selected)} case pairs from the selected range")
    else:
        print(f"Wrote {args.output_dir / (args.case_id + '.png')}")
        print(f"Wrote {args.output_dir / (args.case_id + '_full_pipeline.png')}")


if __name__ == "__main__":
    main()
