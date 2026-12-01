"""Plot a single saved combined-plan and ETF/GIC allocation result."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path,
                        help="Result JSON from scripts/optimize_combined_portfolios.py")
    parser.add_argument("--output", type=Path,
                        help="Output image path (defaults to outputs/figures/<result-name>.png)")
    args = parser.parse_args()

    result = json.loads(args.result.read_text(encoding="utf-8"))
    output = args.output or Path("outputs/figures") / f"{args.result.stem}.png"
    output.parent.mkdir(parents=True, exist_ok=True)

    contributions = result["account_contributions"]
    labels = ["RRSP", "FHSA", "TFSA", "Non-registered"]
    keys = ["RRSP", "FHSA", "TFSA", "non_registered"]
    colors = ["#2b6cb0", "#4a90a4", "#4c9f70", "#888888"]
    if contributions.get("RESP", 0) > 0:
        labels.insert(3, "RESP")
        keys.insert(3, "RESP")
        colors.insert(3, "#a06339")
    amounts = [contributions.get(key, 0) for key in keys]
    portfolios = result.get("account_etf_allocations", [])

    fig, (ax_plan, ax_pareto) = plt.subplots(1, 2, figsize=(13, 6.5))
    bars = ax_plan.bar(labels, amounts, color=colors)
    ax_plan.set_title("Stage 1 · selected contribution plan")
    ax_plan.set_ylabel("Contribution ($)")
    ax_plan.grid(axis="y", alpha=0.22)
    ax_plan.tick_params(axis="x", rotation=15)
    ax_plan.bar_label(bars, labels=[f"${value:,.0f}" for value in amounts], padding=3)

    plotted = 0
    for account in portfolios:
        portfolio = account["search"]
        options = portfolio.get("pareto", [])
        if not options:
            continue
        plotted += len(options)
        x = [option["median_ending_balance"] for option in options]
        y = [option["p5_ending_balance"] for option in options]
        symbol_weights = [dict(option["weights"]) for option in options]
        first_symbol = portfolio["symbols"][0] if portfolio["symbols"] else ""
        color = [weights.get(first_symbol, 0) * 100 for weights in symbol_weights]
        scatter = ax_pareto.scatter(x, y, c=color, cmap="viridis", s=70,
                                    edgecolor="white", linewidth=0.6,
                                    label=f"{account['account_type']} (risk ≤ {account['risk_score']})")
        # Label the two endpoints only, keeping the scatter readable when the
        # Pareto set contains several nearby portfolios.
        endpoints = {
            max(range(len(options)), key=lambda index: options[index]["p5_ending_balance"]): (8, 7, "left"),
            max(range(len(options)), key=lambda index: options[index]["median_ending_balance"]): (-8, 7, "right"),
        }
        for index, (offset_x, offset_y, align) in endpoints.items():
            option = options[index]
            composition = ", ".join(f"{symbol} {weight:.0%}" for symbol, weight in option["weights"] if weight)
            ax_pareto.annotate(composition, (option["median_ending_balance"], option["p5_ending_balance"]),
                               xytext=(offset_x, offset_y), textcoords="offset points",
                               ha=align, fontsize=8, alpha=0.9)

    if plotted:
        if len(portfolios) == 1:
            account = portfolios[0]
            ax_pareto.set_title(
                f"Stage 2 · {account['account_type']} fund options (risk ≤ {account['risk_score']})"
            )
        else:
            ax_pareto.set_title("Stage 2 · ETF/GIC allocation Pareto options")
        ax_pareto.set_xlabel("Median simulated ending balance ($)")
        ax_pareto.set_ylabel("5th-percentile ending balance ($)")
        ax_pareto.margins(x=0.16, y=0.12)
        ax_pareto.grid(alpha=0.22)
        if len(portfolios) > 1:
            ax_pareto.legend(loc="best", frameon=False)
        fig.colorbar(scatter, ax=ax_pareto, label=f"Allocation to {first_symbol} (%)")
    else:
        ax_pareto.axis("off")
        ax_pareto.text(0.5, 0.5, "No funded registered account\nhad a fund allocation search.",
                       ha="center", va="center", fontsize=12)
        ax_pareto.set_title("Stage 2 · ETF/GIC allocation")

    fig.suptitle(
        f"{args.result.stem}: {result['selected_combined_plan']} · "
        f"modeled tax ${result['combined_plan_tax']:,.2f}", fontsize=14, fontweight="bold"
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(output, dpi=180, bbox_inches="tight")
    print(output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
