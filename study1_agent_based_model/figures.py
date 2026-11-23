"""Draw the Study 1 agreement-rate figures from the released condition table."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
BIN_EDGES = [0, .2, .4, .6, .8, 1]
BIN_LABELS = ["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"]
FIGURES = {6: "figure_2_simulated_agreement", 2: "appendix_figure_two_party"}


def summarize(outcomes, parties):
    sample = outcomes.loc[outcomes.N.eq(parties)]
    rates = sample.pivot(index="scenario_index", columns="search_distance", values="agreement_rate")
    assert len(rates) == 1000 and list(rates.columns) == [1, 2, 3] and not rates.isna().any().any()
    scores = sample[["scenario_index", "search_complexity"]].drop_duplicates().set_index("scenario_index")
    assert scores.index.is_unique
    bins = pd.cut(scores.search_complexity, BIN_EDGES, labels=BIN_LABELS, include_lowest=True)
    grouped = rates.groupby(bins, observed=False)
    means = grouped.mean().rename(columns={1: "one", 2: "two", 3: "three"})
    return means.assign(count=grouped.size())


def plot(rates, output):
    fig, ax = plt.subplots(figsize=(7.05, 3.5), layout="constrained")
    x = np.arange(len(rates))
    series = [("one", "One issue", ".24"), ("two", "Up to two issues", ".57"),
              ("three", "Up to three issues", ".81")]
    for i, (column, label, shade) in enumerate(series):
        ax.bar(x + (i - 1) * .25, rates[column], .23, label=label, color=shade,
               edgecolor=".30", linewidth=.5)
    ax.set_xticks(x, [f"{key}\n({count:,})" for key, count in rates["count"].items()])
    ax.set_xlabel("Search complexity (number of structures in parentheses)")
    ax.set_ylabel("Agreement rate")
    ax.set_ylim(0, 1.04)
    ax.set_yticks(np.arange(0., 1.01, .25))
    ax.yaxis.set_major_formatter(PercentFormatter(1., decimals=0))
    ax.legend(frameon=False, ncols=3, loc="lower center", bbox_to_anchor=(.5, 1.02))
    for suffix in (".png", ".pdf"):
        fig.savefig(output.with_suffix(suffix), dpi=300)
    plt.close(fig)


def main():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    outcomes = pd.read_csv(ROOT / "data/simulation_conditions_baseline.csv")
    rows = []
    for parties, filename in FIGURES.items():
        rates = summarize(outcomes, parties)
        plot(rates, ROOT / "results" / filename)
        rows.append(rates.rename_axis("search_complexity_bin").reset_index().assign(parties=parties))
    pd.concat(rows).to_csv(ROOT / "results/figure_2_estimates.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
