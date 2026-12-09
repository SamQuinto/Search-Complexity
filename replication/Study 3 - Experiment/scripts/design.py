"""Generate and score the negotiation structures, select the pair, and scale the payoffs."""
from copy import deepcopy
from decimal import Decimal
from itertools import product
from pathlib import Path
import json

import numpy as np
import pandas as pd

from .score_offers import improving_paths


POINT_COLUMNS = [f"feature_{i}_party_{role}" for i in range(1, 10) for role in "abc"]
BINARY_OFFERS = np.array(list(product((0, 1), repeat=9)))


def candidate_measures(scenario):
    """Count all acceptable offers and all starting offers that can reach them."""
    tables = scenario["issue_payoffs"]
    thresholds = list(map(Decimal, map(str, scenario["reservations"])))
    vote_counts = []
    for choices in product((0, 1), repeat=len(tables)):
        payoffs = [sum(Decimal(str(table[choice][role])) for table, choice in zip(tables, choices))
                   for role in range(len(thresholds))]
        vote_counts.append(sum(pay > keep for pay, keep in zip(payoffs, thresholds)))
    zone = {i for i, count in enumerate(vote_counts) if count == len(thresholds)}
    reachable = improving_paths(vote_counts, zone, len(tables))
    return len(zone), 1 - len(reachable) / len(vote_counts)


def compare_shortlist(design, model_counts):
    """Rebuild the shortlist comparison using its saved agent-based simulations."""
    recorded = model_counts.groupby("base_scenario_id")[["agreements", "n_runs"]].sum()
    rates = recorded.agreements / recorded.n_runs
    measures = {key: candidate_measures(value) for key, value in design["candidates"].items()}
    rows = []
    for pair in design["shortlist"]:
        low, high = pair["low"], pair["high"]
        low_zone, low_complexity = measures[low]
        high_zone, high_complexity = measures[high]
        rows.append({
            "Low setup": low.rsplit("_", 1)[-1], "High setup": high.rsplit("_", 1)[-1],
            "Low acceptable offers": low_zone, "High acceptable offers": high_zone,
            "Low complexity": low_complexity, "High complexity": high_complexity,
            "Model agreement gap (pp)": 100 * (rates[low] - rates[high]),
            "Used in study": pair == design["selected"],
        })
    return pd.DataFrame(rows)


def build_treatments(design, materials, output, reference_points):
    """Apply the recorded role weights and recreate the points users saw."""
    output.mkdir(parents=True, exist_ok=True)
    points = {**reference_points, "payoffs": {}}
    for arm, source in design["scaling"].items():
        role_file = f"study3_{arm}_search_complexity.json"
        # The saved file supplies the instructions and feature labels.
        template = json.loads((materials / role_file).read_text(encoding="utf-8"))
        original = design["candidates"][design["selected"][arm]]["issue_payoffs"]
        pre_scale_cents = [
            [int(round(Decimal(str(value)) * 100)) for value in original[i][1]]
            for i in source["original_feature_positions"]
        ]
        assert pre_scale_cents == source["initial_include_scores_cents"]
        pre_scale = dict(zip(source["feature_order"], pre_scale_cents))
        factors = list(map(Decimal, source["multipliers"]))
        weights = dict(zip(points["roles"], factors))
        for person in template["roles"]:
            name = person["role_name"]
            role_index = points["roles"].index(name)
            for issue in points["issues"]:
                cents = Decimal(pre_scale[issue][role_index])
                value = (cents * weights[name] / 100).quantize(Decimal("0.01"))
                person["scoresheet"][issue][0]["score"] = float(value)
        by_name = {row["role_name"]: row for row in template["roles"]}
        points["payoffs"][arm] = [
            [[str(option["score"]) for option in by_name[name]["scoresheet"][issue]] for issue in points["issues"]]
            for name in points["roles"]
        ]
        for derived, expected in zip(points["payoffs"][arm], reference_points["payoffs"][arm]):
            assert [[Decimal(x) for x in pair] for pair in derived] == [[Decimal(x) for x in pair] for pair in expected]
        (output / role_file).write_text(json.dumps(template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "payoff_inputs.json").write_text(json.dumps(points, indent=2) + "\n", encoding="utf-8")
    return output / "payoff_inputs.json"


def score_pool(pool):
    """Score payoff tables in batches and check the recorded measures."""
    points = pool[POINT_COLUMNS].to_numpy().reshape(-1, 9, 3)
    offers = BINARY_OFFERS
    neighbors = np.arange(len(offers))[:, None] ^ (1 << np.arange(9))
    zone_sizes, complexity = [], []
    for start in range(0, len(points), 256):
        # Rows represent payoff tables. Columns represent complete offers.
        # A party would accept an offer that gives them a positive payoff.
        votes = ((offers @ points[start:start+256]) > 0).sum(axis=2)
        zone = votes == 3
        reachable = zone.copy()
        adjacent_votes = votes[:, neighbors]
        # Work backward from the bargaining zone. A route moves to an
        # already reachable offer with one change and more parties willing to accept.
        for count in (2, 1, 0):
            routes = (adjacent_votes > count) & reachable[:, neighbors]
            reachable |= (votes == count) & routes.any(axis=2)
        zone_sizes.extend(zone.sum(axis=1))
        complexity.extend(1 - reachable.mean(axis=1))

    if not (np.array_equal(zone_sizes, pool.saved_zone_size)
            and np.array_equal(complexity, pool.saved_search_complexity)):
        raise ValueError("Rebuilt measures differ from the saved design pool.")
    return pd.DataFrame({"setup": pool.setup, "bargaining_zone_size": zone_sizes,
                         "search_complexity": complexity})


def rerun_saved_simulations(design, model_counts):
    """Rerun the six shortlisted setups with the saved model settings and seeds."""
    from .negotiation_as_search_model import prepare_scenario, scenario_from_dict, simulate_once

    replayed = {}
    for setup, rows in model_counts.groupby("base_scenario_id", sort=False):
        scenario = scenario_from_dict(design["candidates"][setup])
        prepared = prepare_scenario(scenario, weak_acceptance=False, max_search_distance=3)
        for row in rows.itertuples():
            seeds = range(row.run_seed_first, row.run_seed_last + 1)
            if len(seeds) != row.n_runs:
                raise ValueError(f"Incomplete seed range for {setup}.")
            agreements = sum(simulate_once(prepared, seed=seed, **simulation_options(row))["agreement"]
                             for seed in seeds)
            replayed[row.Index] = agreements

    checked = model_counts.assign(replayed_agreements=pd.Series(replayed))
    if not checked.agreements.eq(checked.replayed_agreements).all():
        raise ValueError("Replayed agreements differ from the saved design simulations.")
    return checked


def simulation_options(row):
    """Use exactly the settings attached to an saved simulation row."""
    return dict(alpha=row.alpha, first_offer_rule=row.first_offer_rule,
                reference_rule=row.reference_rule, search_distance=row.search_distance,
                agreement_stopping_rule=row.agreement_stopping_rule)


def generate_original_payoffs(materials):
    """Replay the original random draws retained during scenario generation."""
    generation = pd.read_csv(materials / "design_generation.csv.gz")
    template = pd.read_csv(materials / "design_preference_template.csv", index_col="Issue").to_numpy().T
    payoff_tables = np.empty((len(generation), 9, 3))
    for seed, scenarios in generation.groupby("seed"):
        rng = np.random.Generator(np.random.PCG64(int(seed)))
        next_number = 0
        for scenario in scenarios.sort_values("draw_index").itertuples():
            # Each draw uses 27 random numbers. Skip to the next retained draw.
            first_number = int(scenario.draw_index) * template.size
            rng.bit_generator.advance(first_number - next_number)
            payoff_tables[scenario.Index] = (rng.random(template.shape) * template).T
            next_number = first_number + template.size
    return generation, payoff_tables


def check_generation_rules(totals, beneficial, limits):
    """Check the design screens against the unscaled payoffs of each retained scenario."""
    size = beneficial.sum(axis=1)
    if not ((size >= limits.zopa_min.to_numpy()) & (size <= limits.zopa_max.to_numpy())).all():
        raise ValueError("A payoff table missed its generation batch's bargaining zone limits.")
    active_options = BINARY_OFFERS.sum(axis=1)
    joint = np.where(beneficial, totals.sum(axis=2), 0)
    best = np.isclose(joint, joint.max(axis=1, keepdims=True)) & beneficial
    if (beneficial & (active_options > 5)).any() or not (best & (active_options == 5)).any(axis=1).all():
        raise ValueError("A payoff table missed the checks on how many options the offers include.")

    role_means = np.where(beneficial[:, :, None], totals, 0).sum(axis=1) / size[:, None]
    mean_balance = role_means.min(axis=1) / role_means.max(axis=1)
    # Fill the unused rows with positive values before taking ratios or logs.
    values = np.where(beneficial[:, :, None], totals, 1)
    gini = (values.max(axis=2) - values.min(axis=2)) / values.sum(axis=2)
    atkinson = 1 - np.exp(np.log(values).mean(axis=2)) / values.mean(axis=2)
    smallest_share = values.min(axis=2) / values.sum(axis=2)
    passes_balance = (
        (mean_balance >= .70) & ((gini * beneficial).sum(axis=1) / size <= .55)
        & (gini.max(axis=1) <= .75) & ((atkinson * beneficial).sum(axis=1) / size <= .45)
        & (smallest_share.min(axis=1) >= .05)
    )
    if not passes_balance.all():
        raise ValueError("A retained payoff table missed the payoff-balance limits.")


def rebuild_payoff_pool(materials):
    """Regenerate, check, and score the original 10,000 payoff tables."""
    generation, points = generate_original_payoffs(materials)
    original = pd.read_csv(materials / "design_pool_draws.csv.gz", float_precision="round_trip")
    archive = pd.read_csv(materials / "design_pool.csv.gz", float_precision="round_trip")
    if not (generation.setup.equals(original.setup) and generation.setup.equals(archive.setup)):
        raise ValueError("The retained draw indices do not match the original payoff table IDs.")
    if not np.array_equal(points.reshape(-1, len(POINT_COLUMNS)), original[POINT_COLUMNS]):
        raise ValueError("The random replay did not reproduce the original unscaled payoffs.")

    scaled = np.empty_like(points)
    for start in range(0, len(points), 256):
        batch = points[start:start+256]
        totals = BINARY_OFFERS @ batch
        beneficial = (totals > 0).all(axis=2)
        check_generation_rules(totals, beneficial, generation.iloc[start:start+len(batch)])
        highest = np.where(beneficial[:, :, None], totals, 0).max(axis=(1, 2))
        scaled[start:start+len(batch)] = batch * (9 / highest[:, None, None])
    rebuilt = scaled.reshape(-1, len(POINT_COLUMNS))
    if not np.allclose(rebuilt, archive[POINT_COLUMNS], atol=1e-12, rtol=1e-12):
        raise ValueError("Rebuilt payoffs differ from the original point tables.")
    archive[POINT_COLUMNS] = rebuilt
    return archive, score_pool(archive)


def check_bonus_scaling(design, study_points, model_counts):
    """Check every offer and the matched simulations before and after bonus scaling."""
    from .negotiation_as_search_model import prepare_scenario, scenario_from_dict, simulate_once

    audit, simulations = [], []
    for condition, source in design["scaling"].items():
        key = design["selected"][condition]
        original = design["candidates"][key]
        baseline, updated = deepcopy(original), deepcopy(original)
        # Simulations use the original issue order. The analysis export has its own order.
        final_cents = {
            issue: [int(Decimal(role[i][0]) * 100) for role in study_points["payoffs"][condition]]
            for i, issue in enumerate(study_points["issues"])
        }
        for i, position in enumerate(source["original_feature_positions"]):
            baseline["issue_payoffs"][position][1] = source["initial_include_scores_cents"][i]
            updated["issue_payoffs"][position][1] = final_cents[source["feature_order"][i]]
        before = prepare_scenario(scenario_from_dict(baseline), weak_acceptance=False, max_search_distance=3)
        after = prepare_scenario(scenario_from_dict(updated), weak_acceptance=False, max_search_distance=3)
        if not np.array_equal(before.accepts, after.accepts):
            raise ValueError(f"Bonus scaling changed who would accept an offer in {condition}.")
        zone_before, complexity_before = candidate_measures(baseline)
        zone_after, complexity_after = candidate_measures(updated)
        if (zone_before, complexity_before) != (zone_after, complexity_after):
            raise ValueError(f"Bonus scaling changed the bargaining zone or search complexity in {condition}.")
        scenario_runs = model_counts.loc[model_counts.base_scenario_id.eq(key)]
        for row in scenario_runs.itertuples(index=False):
            options = simulation_options(row)
            saved_count = count_before = count_after = 0
            for seed in range(row.run_seed_first, row.run_seed_last + 1):
                unscaled = simulate_once(before, seed=seed, **options)
                scaled = simulate_once(after, seed=seed, **options)
                if any(unscaled[field] != scaled[field] for field in ("agreement", "history", "proposers")):
                    raise ValueError(f"Bonus scaling changed the simulation sequence in {condition}, seed {seed}.")
                saved_count += 1
                count_before += unscaled["agreement"]
                count_after += scaled["agreement"]
            if saved_count != row.n_runs or count_before != row.agreements or count_after != row.agreements:
                raise ValueError(f"Bonus scaling replay disagrees with the saved counts in {condition}.")
            simulations.append(dict(condition=condition, **options, runs=row.n_runs,
                                    agreements_before=count_before, agreements_after=count_after,
                                    identical_offer_sequences=True))
        beneficial_offers = after.payoffs[after.accepts.all(axis=1)] / 100
        audit.append(dict(condition=condition, offers_checked=len(after.payoffs),
                          bargaining_zone_before=zone_before, bargaining_zone_after=zone_after,
                          complexity_before=complexity_before, complexity_after=complexity_after,
                          agreement_rate_before=scenario_runs.agreements.sum() / scenario_runs.n_runs.sum(),
                          agreement_rate_after=sum(row["agreements_after"] for row in simulations
                                                   if row["condition"] == condition) / scenario_runs.n_runs.sum(),
                          minimum_agreement_bonus=beneficial_offers.min(),
                          maximum_agreement_bonus=beneficial_offers.max(),
                          mean_agreement_bonus=beneficial_offers.mean()))
    return pd.DataFrame(audit), pd.DataFrame(simulations)


def rank_dashboard_pairs(source, scenario_scores):
    """Replay the design dashboard's strict matching and Smart recommendation."""
    candidates = pd.read_csv(source, float_precision="round_trip")
    scores = scenario_scores.set_index("setup")
    low = candidates.low_id.map(scores.search_complexity)
    high = candidates.high_id.map(scores.search_complexity)
    candidates = candidates.assign(
        low_zone_size=candidates.low_id.map(scores.bargaining_zone_size),
        high_zone_size=candidates.high_id.map(scores.bargaining_zone_size),
        complexity_gap=high - low,
    )
    model_gaps = candidates[["agreement_gap_d1", "agreement_gap_d12", "agreement_gap_d123"]]
    # Keep a four-offer zone, strict complexity ordering, and the expected
    # agreement direction under each of the dashboard's three model summaries.
    matches = (
        candidates.low_zone_size.eq(4) & candidates.high_zone_size.eq(4)
        & candidates.complexity_gap.gt(0) & model_gaps.gt(0).all(axis=1)
        & candidates.conflict_difference.le(.15) & candidates.integrative_difference.le(.15)
    )
    # Both scenarios must independently meet the dashboard's payoff-balance limits.
    balanced = (
        candidates.fairness_floor.ge(.70) & candidates.worst_pair_mean_gini.le(.55)
        & candidates.worst_pair_offer_gini.le(.75) & candidates.worst_pair_mean_atkinson.le(.45)
        & candidates.worst_pair_min_share.ge(.05)
    )
    eligible = candidates.loc[matches & balanced].assign(smallest_agreement_gap=model_gaps.min(axis=1))
    # Direction and balance are the same for every eligible pair. These are
    # the remaining dashboard sort keys from first to last.
    return eligible.sort_values(
        ["smallest_agreement_gap", "agreement_gap_d123", "dashboard_cost_gbp", "complexity_percentile_gap"],
        ascending=[False, False, True, False],
    ).reset_index(drop=True)


def winning_pair(ranking):
    first = ranking.iloc[0]
    return {"low": first.low_id, "high": first.high_id}


def rebuild_design(materials, output):
    """Rebuild the payoff design tables and rerun simulations from the original inputs."""
    def read(name):
        return json.loads((materials / name).read_text(encoding="utf-8"))

    output.mkdir(parents=True, exist_ok=True)
    payoff_tables, pool = rebuild_payoff_pool(materials)
    design = read("design_inputs.json")
    selected = winning_pair(rank_dashboard_pairs(materials / "design_pair_candidates.csv", pool))
    if selected != design["selected"]:
        raise ValueError("The dashboard rule did not reproduce the pair used in the study.")
    design["selected"] = selected
    record = pd.read_csv(materials / "design_simulation_counts.csv")
    replay = rerun_saved_simulations(design, record)
    shortlist = compare_shortlist(design, replay)
    points_file = build_treatments(design, materials, output / "design", read("payoff_inputs.json"))
    check, simulation_check = check_bonus_scaling(design, json.loads(points_file.read_text(encoding="utf-8")), record)
    payoff_tables.to_csv(output / "rebuilt_payoff_tables.csv.gz", index=False)
    for name, table in {
        "design_pool_scores.csv": pool,
        "design_shortlist.csv": shortlist,
        "design_model_replay.csv": replay,
        "bonus_scaling_checks.csv": check,
        "bonus_scaling_simulations.csv": simulation_check,
    }.items():
        table.to_csv(output / name, index=False)
