"""Replay the saved model on one or more of the generated negotiations."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

from supporting import negotiation_search_engine as model


ROOT = Path(__file__).resolve().parent
BASE_SEED = 20260818


def replay(scenario_count, output, parties, votes_only=False):
    suffix = "_two_party" if parties == 2 else ""
    if votes_only:
        saved = pd.read_csv(ROOT / "data" / f"simulation_conditions{suffix}.csv")
    else:
        saved = pd.read_csv(ROOT / "data" / "simulation_conditions_baseline.csv").query("N == @parties")
    inputs = ROOT / "data" / f"negotiations{suffix}.json.gz"
    with gzip.open(inputs, "rt", encoding="utf-8") as source:
        scenarios = json.load(source)
    if not 1 <= scenario_count <= len(scenarios):
        raise ValueError(f"Choose between 1 and {len(scenarios)} negotiations.")

    rows = []
    for index, group in list(saved.groupby("scenario_index"))[:scenario_count]:
        scenario = model.scenario_from_dict(scenarios[str(index)])
        prepared = model.prepare_scenario(scenario, weak_acceptance=True, max_search_distance=3)
        metrics = model.scenario_metrics(prepared)
        for row in group.to_dict(orient="records"):
            first_seed = int(row.get('seed', BASE_SEED + int(index) * 100_000 + parties * 1_000))
            seeds = range(first_seed, first_seed + row["n_runs"])
            agreements = sum(
                model.simulate_once(
                    prepared, alpha=.5, seed=seed, first_offer_rule="ambitious",
                    ambitious_top_k=3, reference_rule=1 if votes_only else 4,
                    search_distance=row["search_distance"],
                    agreement_stopping_rule="first_consensus",
                )["agreement"]
                for seed in seeds
            )
            rate = agreements / row["n_runs"]
            score = "ruggedness_possible_path" if votes_only else "ruggedness_votes_then_issues"
            np.testing.assert_allclose(
                [rate, metrics[score], metrics["zopa_share"]],
                [row["agreement_rate"], row["search_complexity"], row["zopa_share"]],
                rtol=0, atol=1e-12,
                err_msg=f"Saved and replayed values differ for {row['scenario_id']} "
                        f"with a maximum change of {row['search_distance']} issues.",
            )
            if metrics["zopa_count"] != row["zopa_count"]:
                raise ValueError(f"Bargaining-zone counts differ for {row['scenario_id']}.")
            rows.append({**row, "agreement_rate": rate})
        print(f"Matched all three search conditions for {scenario.scenario_id}.", flush=True)

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(output, index=False)
    print(f"Reproduced {len(rows)} saved agreement rates and structural checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", type=int, default=1,
                        help="Number of negotiations to replay, starting at the first saved index.")
    parser.add_argument("--output", type=Path, help="Optional path for the replayed conditions CSV.")
    parser.add_argument("--parties", type=int, choices=(2, 6), default=6,
                        help="Group size to replay. Defaults to six parties.")
    parser.add_argument("--votes-only", action="store_true", help="Replay the votes-only comparison.")
    args = parser.parse_args()
    replay(args.scenarios, args.output, args.parties, args.votes_only)
