"""Create aggregate figures from any saved synthetic batch."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source-dir", type=Path, default=ROOT / "experiments" / "synthetic_100")
parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "figures")
args = parser.parse_args()
DATA = args.source_dir
OUT = args.output_dir

results = json.loads((DATA / "results.json").read_text(encoding="utf-8"))
report = json.loads((DATA / "report.json").read_text(encoding="utf-8"))
cases = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
assert len(results) == report["case_count"] == len(cases)
assert report["issue_count"] == 0

groups = sorted({row["type"] for row in results})
labels = {
    "low_income": "Low income",
    "limited_room": "Limited room",
    "ordinary": "Ordinary",
    "no_gains": "No fixed gains",
    "high_income": "High income",
    "student": "Student",
    "employee": "Employee",
    "business_sole": "Sole proprietor",
    "business_ccpc": "Ontario CCPC owner",
}
colors = {
    "low_income": "#2D7585",
    "limited_room": "#B37A3E",
    "ordinary": "#4D69A1",
    "no_gains": "#7E69A2",
    "high_income": "#BD5E54",
    "student": "#2D7585",
    "employee": "#4D69A1",
    "business_sole": "#B37A3E",
    "business_ccpc": "#BD5E54",
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "axes.edgecolor": "#ADB8C4",
    "axes.labelcolor": "#243243",
    "text.color": "#182536",
    "xtick.color": "#4C5866",
    "ytick.color": "#4C5866",
})

fig = plt.figure(figsize=(14, 9.0), facecolor="white")
gs = fig.add_gridspec(2, 2, height_ratios=[1.23, 0.77],
                      left=0.13, right=0.965, bottom=0.17, top=0.79,
                      wspace=0.25, hspace=0.42)
ax_tax = fig.add_subplot(gs[0, 0])
ax_gain = fig.add_subplot(gs[0, 1])
ax_seed = fig.add_subplot(gs[1, :])

fig.text(0.13, 0.965, f"One-year optimizer results across {len(results):,} synthetic cases",
         fontsize=20, fontweight="bold", va="top", color="#142538")
fig.text(0.13, 0.916,
         f"Ontario cases  •  combined NSGA-II with investment seeds  •  population {report['search_settings']['population']}, {report['search_settings']['generations']} generations",
         fontsize=10.5, color="#526173", va="top")
fig.text(0.13, 0.872,
         f"{sum(row['seeded']['best_tax']['tax'] < row['seeded']['baseline_tax'] for row in results)} cases lowered estimated tax  •  "
         f"{sum(row['seeded']['best_value']['projected_gain'] > 0 for row in results)} cases had positive projected gain  •  "
         f"{report['total_distinct_evaluations_checked']:,} distinct evaluations checked",
         fontsize=10.2, color="#235A67", va="top")

# A: baseline tax against the lowest tax found in the seeded run.
max_tax = max(max(row["seeded"]["baseline_tax"], row["seeded"]["best_tax"]["tax"])
              for row in results) / 1000
limit = np.ceil((max_tax + 4) / 10) * 10
ax_tax.plot([0, limit], [0, limit], ls="--", lw=1.1, color="#8793A0",
            label="No tax change", zorder=1)
for group in groups:
    rows = [row for row in results if row["type"] == group]
    ax_tax.scatter([row["seeded"]["baseline_tax"] / 1000 for row in rows],
                   [row["seeded"]["best_tax"]["tax"] / 1000 for row in rows],
                   s=43, color=colors[group], alpha=0.84,
                   edgecolor="white", linewidth=0.45, label=labels.get(group, group), zorder=2)
ax_tax.set_xlim(-2, limit)
ax_tax.set_ylim(-2, limit)
ax_tax.set_xlabel("Baseline estimated tax  ($ thousands)")
ax_tax.set_ylabel("Lowest tax found  ($ thousands)")
ax_tax.set_title("A   Estimated tax before and after the search", loc="left", pad=13)
ax_tax.grid(color="#E6EBEF", lw=0.8, zorder=0)
ax_tax.legend(loc="upper left", fontsize=8.2, ncol=2, frameon=True,
              facecolor="white", edgecolor="#E0E6EB", handlelength=1.5)

# B: projected gain for the highest-gain plan in each case.
rng = np.random.default_rng(20261020)
data = [[row["seeded"]["best_value"]["projected_gain"] / 1000
         for row in results if row["type"] == group] for group in groups]
positions = np.arange(len(groups), 0, -1)
box = ax_gain.boxplot(data, positions=positions, vert=False, widths=0.48,
                      patch_artist=True, showfliers=False,
                      medianprops={"color": "#152B3F", "linewidth": 2},
                      boxprops={"edgecolor": "#B5C2CD", "linewidth": 1},
                      whiskerprops={"color": "#8C9AA8", "linewidth": 1},
                      capprops={"color": "#8C9AA8", "linewidth": 1})
for patch in box["boxes"]:
    patch.set_facecolor("#EFF3F6")
for pos, group, values in zip(positions, groups, data):
    jitter = rng.uniform(-0.15, 0.15, len(values))
    ax_gain.scatter(values, pos + jitter, s=29, color=colors[group],
                    alpha=0.8, edgecolor="white", linewidth=0.35, zorder=3)
ax_gain.set_yticks(positions, [labels.get(g, g) for g in groups])
gain_values = [row["seeded"]["best_value"]["projected_gain"] / 1000 for row in results]
ax_gain.set_xlim(min(-0.4, min(gain_values) - 1), max(1, max(gain_values) + 1))
ax_gain.set_xlabel("Projected gain of highest-gain plan  ($ thousands)")
ax_gain.set_title("B   One-year projected gain by case type", loc="left", pad=13)
ax_gain.grid(axis="x", color="#E6EBEF", lw=0.8)
ax_gain.set_axisbelow(True)

# C: descriptive seeded-versus-unseeded comparison.
objectives = ["Lowest tax", "Highest projected gain"]
counts = [
    (report["seeded_better_tax_cases"], report["seeded_worse_tax_cases"]),
    (report["seeded_better_gain_cases"], report["seeded_worse_gain_cases"]),
]
ys = np.array([1, 0])
for y, (better, worse) in zip(ys, counts):
    same = len(results) - better - worse
    ax_seed.barh(y, better, height=0.55, color="#208A7A", edgecolor="white")
    ax_seed.barh(y, same, left=better, height=0.55, color="#CFD8E0", edgecolor="white")
    ax_seed.barh(y, worse, left=better + same, height=0.55,
                 color="#C65F4C", edgecolor="white")
    ax_seed.text(len(results) * 1.02, y, f"{better} better   {same} same   {worse} worse",
                 va="center", fontsize=9.6, color="#364553")
ax_seed.set_yticks(ys, objectives)
ax_seed.set_xlim(0, len(results) * 1.35)
ticks = [round(len(results) * portion / 4) for portion in range(5)]
ax_seed.set_xticks(ticks, [str(tick) for tick in ticks])
ax_seed.set_title("C   Did investment-optimizer seeds improve the best result?",
                  loc="left", pad=14)
ax_seed.grid(axis="x", color="#E6EBEF", lw=0.8)
ax_seed.set_axisbelow(True)
from matplotlib.patches import Patch
fig.legend(handles=[Patch(facecolor="#208A7A", label="Seeded better"),
                    Patch(facecolor="#CFD8E0", label="Same"),
                    Patch(facecolor="#C65F4C", label="Seeded worse")],
           loc="lower center", bbox_to_anchor=(0.5, 0.095), ncol=3,
           frameon=False, fontsize=9)

fig.text(0.13, 0.055,
         "This summarizes the contribution stage with fixed returns; ETF-history allocations are a separate stage.",
         fontsize=8.3, color="#5A6774", va="bottom")
fig.text(0.13, 0.034,
         "Seeded runs use extra legacy evaluations. Internal checks passed; tax-law accuracy was not independently verified.",
         fontsize=8.3, color="#5A6774", va="bottom")

OUT.mkdir(parents=True, exist_ok=True)
png = OUT / f"synthetic_{len(results)}_results.png"
svg = OUT / f"synthetic_{len(results)}_results.svg"
fig.savefig(png, dpi=190, facecolor="white")
fig.savefig(svg, facecolor="white")
print(png)
print(svg)

# Separate view of account-specific risk ceilings assigned across the batch.
accounts = ("RRSP", "FHSA", "TFSA")
scores = range(1, 6)
coverage = {
    account: [sum(case["account_risk_scores"][account] == score for case in cases)
              for score in scores]
    for account in accounts
}
fig_risk, ax_risk = plt.subplots(figsize=(9.5, 5.2), facecolor="white")
x = np.arange(len(scores))
width = 0.24
palette = {"RRSP": "#4D69A1", "FHSA": "#B37A3E", "TFSA": "#2D7585"}
for index, account in enumerate(accounts):
    values = coverage[account]
    bars = ax_risk.bar(x + (index - 1) * width, values, width,
                       color=palette[account], label=account)
    ax_risk.bar_label(bars, padding=3, fontsize=9)
ax_risk.set_xticks(x, [f"Risk {score}" for score in scores])
ax_risk.set_ylim(0, max(max(values) for values in coverage.values()) + 6)
ax_risk.set_ylabel("Number of synthetic cases")
ax_risk.set_title(f"Account-specific risk ceilings across {len(results):,} cases",
                  loc="left", fontsize=15, fontweight="bold", pad=18)
ax_risk.text(0, 1.03,
             "Each account receives its own 1–5 ETF eligibility ceiling; this plot shows test coverage, not suitability.",
             transform=ax_risk.transAxes, color="#526173", fontsize=9.5)
ax_risk.grid(axis="y", color="#E6EBEF", lw=0.8)
ax_risk.set_axisbelow(True)
ax_risk.legend(frameon=False, ncol=3, loc="upper right")
fig_risk.tight_layout()
risk_png = OUT / f"synthetic_{len(results)}_account_risk_profiles.png"
risk_svg = OUT / f"synthetic_{len(results)}_account_risk_profiles.svg"
fig_risk.savefig(risk_png, dpi=190, facecolor="white")
fig_risk.savefig(risk_svg, facecolor="white")
plt.close(fig_risk)
print(risk_png)
print(risk_svg)

# Outcome of running both optimization stages for each synthetic client.
pipeline_rows = [row.get("full_pipeline", {}) for row in results]
status_counts = {}
return_samples = {}
for account in accounts:
    status_counts[account] = {"no contribution": 0, "fund search run": 0,
                              "no eligible funds": 0}
    return_samples[account] = {"median endpoint": [], "5th-percentile endpoint": []}
    for pipeline in pipeline_rows:
        contribution = pipeline.get("contributions", {}).get(account, 0)
        if contribution <= 0:
            status_counts[account]["no contribution"] += 1
            continue
        record = next((item for item in pipeline.get("account_portfolios", [])
                       if item["account_type"] == account), None)
        if record is None:
            status_counts[account]["no eligible funds"] += 1
            continue
        if record["status"] == "no_eligible_assets":
            status_counts[account]["no eligible funds"] += 1
            continue
        status_counts[account]["fund search run"] += 1
        amount = record["contribution"]
        pareto = record.get("pareto_options", [])
        if pareto:
            return_samples[account]["median endpoint"].append(
                (max(item["median_ending_balance"] for item in pareto) / amount - 1) * 100
            )
            return_samples[account]["5th-percentile endpoint"].append(
                (max(item["p5_ending_balance"] for item in pareto) / amount - 1) * 100
            )

fig_full, (ax_status, ax_returns) = plt.subplots(
    1, 2, figsize=(14, 5.7), facecolor="white",
    gridspec_kw={"width_ratios": [1, 1.5]},
)
fig_full.suptitle(f"Full two-stage workflow across {len(results):,} synthetic cases",
                  x=0.07, ha="left", fontsize=16, fontweight="bold", color="#142538")
fig_full.text(0.07, 0.91,
              "The second stage searches ETF and fixed-rate GIC allocations for accounts funded by the chosen plan.",
              fontsize=9.5, color="#526173")

status_colors = {
    "no contribution": "#DCE3E9",
    "fund search run": "#208A7A",
    "no eligible funds": "#C65F4C",
}
left = np.zeros(len(accounts))
y = np.arange(len(accounts))
for status, color in status_colors.items():
    values = [status_counts[account][status] for account in accounts]
    bars = ax_status.barh(y, values, left=left, color=color, label=status,
                          edgecolor="white", height=0.58)
    for bar, value, start in zip(bars, values, left):
        if value >= 6:
            ax_status.text(start + value / 2, bar.get_y() + bar.get_height() / 2,
                           str(value), ha="center", va="center", fontsize=9,
                           color="#182536")
    left += np.array(values)
ax_status.set_yticks(y, accounts)
ax_status.invert_yaxis()
ax_status.set_xlim(0, len(results))
ax_status.set_xlabel(f"Cases (out of {len(results):,})")
ax_status.set_title("A   Registered-account outcomes", loc="left", fontweight="bold")
ax_status.grid(axis="x", color="#E6EBEF", lw=0.8)
ax_status.set_axisbelow(True)

box_data, box_positions, box_colors = [], [], []
position = 1
for account in accounts:
    for metric, color in (("median endpoint", "#4D69A1"),
                          ("5th-percentile endpoint", "#B37A3E")):
        values = return_samples[account][metric]
        if values:
            box_data.append(values)
            box_positions.append(position)
            box_colors.append(color)
        position += 1
if box_data:
    boxes = ax_returns.boxplot(
        box_data, positions=box_positions, vert=False, widths=0.55,
        patch_artist=True, showfliers=False,
        medianprops={"color": "#152B3F", "linewidth": 1.7},
        whiskerprops={"color": "#8C9AA8"}, capprops={"color": "#8C9AA8"},
    )
    for patch, color in zip(boxes["boxes"], box_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.68)
tick_labels = []
for account in accounts:
    tick_labels.extend([f"{account} median", f"{account} P5"])
ax_returns.set_yticks(range(1, 7), tick_labels)
ax_returns.set_xlabel("One-year change from funded amount (%)")
ax_returns.set_title("B   Portfolio scenario Pareto endpoints", loc="left",
                     fontweight="bold")
ax_returns.axvline(0, color="#8793A0", linestyle="--", linewidth=1)
ax_returns.grid(axis="x", color="#E6EBEF", lw=0.8)
ax_returns.set_axisbelow(True)
fig_full.text(0.07, 0.035,
              "ETFs use saved historical bootstrap paths; GIC outcomes use the illustrative fixed rate. Neither predicts actual client results.",
              fontsize=8.4, color="#5A6774")
from matplotlib.patches import Patch
fig_full.legend(
    handles=[Patch(facecolor=color, label=status) for status, color in status_colors.items()],
    loc="lower center", bbox_to_anchor=(0.28, 0.07), ncol=3,
    frameon=False, fontsize=8.5,
)
fig_full.tight_layout(rect=(0.04, 0.15, 0.98, 0.88))
pipeline_png = OUT / f"synthetic_{len(results)}_full_pipeline.png"
pipeline_svg = OUT / f"synthetic_{len(results)}_full_pipeline.svg"
fig_full.savefig(pipeline_png, dpi=190, facecolor="white")
fig_full.savefig(pipeline_svg, facecolor="white")
plt.close(fig_full)
print(pipeline_png)
print(pipeline_svg)
