"""Reproduce the paper's one-issue search analysis and optionally replay its runs."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from replication_cache import cached_build
from .supporting import negotiation_search_engine as engine

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
CACHE = HERE.parent / '.replication/study1'
SOURCES = ('paper_generated_counts.csv', 'paper_canonical_counts.csv',
           'negotiations.json.gz', 'paper_canonical_payoffs.json')
FILES = ('generated.csv', 'canonical.csv', 'estimates.csv', 'fixed_zone.csv', 'example.csv')
MODEL = dict(alpha=.5, first_offer_rule='ambitious', ambitious_top_k=3, reference_rule=4,
             search_distance=1, agreement_stopping_rule='first_consensus')


def structures():
    with gzip.open(DATA / SOURCES[2], 'rt', encoding='utf-8') as handle:
        generated = json.load(handle)
    manual = json.loads((DATA / SOURCES[3]).read_text(encoding='utf-8'))
    return generated, manual


def prepared(row, generated, manual):
    raw = generated[str(row.scenario_index)] if row.scenario_index < 1000 else manual[row.source_scenario_id]
    scenario = engine.scenario_from_dict(raw)
    if row.scenario_index < 1000:
        scenario = scenario.subset_parties(row.N).subset_issues(row.M)
        direct = raw['scenario_id']            # The published compact registry may already be subset.
        if direct not in {row.source_scenario_id, row.scenario_id}:
            raise ValueError(f'The numerical input for {row.scenario_id} has a different ID.')
    scenario.scenario_id = row.scenario_id
    result = engine.prepare_scenario(scenario, weak_acceptance=True, max_search_distance=1)
    return result


def measure(frame, generated, manual):
    values = []
    for row in frame.itertuples(index=False):
        scenario = prepared(row, generated, manual)
        n_packages = scenario.n_offers
        zone_count = int(scenario.consensus.sum())
        score = engine.ruggedness_possible_path(scenario, shared_issues=True)
        np.testing.assert_allclose([zone_count, zone_count/n_packages, score],
                                   [row.zopa_count, row.zopa_share, row.ruggedness], rtol=0, atol=1e-12,
                                   err_msg=row.scenario_id)
        values.append(dict(search_complexity=score, possible_offers=n_packages,
                           local_paths_reachable=round(n_packages * (1-score))))
    metrics = pd.DataFrame(values, index=frame.index)
    return frame.drop(columns='ruggedness').join(metrics).assign(agreement=lambda d: d.n_agreements/d.n_runs)


def estimate(frame, *, fixed_zone):
    complexity = frame.search_complexity
    x = pd.DataFrame({'complexity': (complexity - complexity.mean())/complexity.std()})
    if not fixed_zone:
        x['bargaining_zone_share'] = frame.zopa_share
    y = frame.agreement * 100
    model = sm.OLS(y, sm.add_constant(x)).fit(cov_type='HC3', use_t=True)
    low, high = model.conf_int().loc['complexity']
    delta = None if fixed_zone else model.rsquared - sm.OLS(y, sm.add_constant(x[['bargaining_zone_share']])).fit().rsquared
    return dict(sample='Exactly two acceptable packages' if fixed_zone else 'All generated scenarios',
                scenarios=len(frame), estimate_pp=model.params.complexity,
                ci_low=low, ci_high=high, p_value=model.pvalues.complexity, r_squared=model.rsquared,
                delta_r_squared=delta)


def build(working):
    generated, manual = structures()
    all_scenarios, canonical = (measure(pd.read_csv(DATA / name), generated, manual) for name in SOURCES[:2])
    fixed_zone = all_scenarios.loc[all_scenarios.zopa_count.eq(2)]
    estimates = pd.DataFrame([estimate(all_scenarios, fixed_zone=False), estimate(fixed_zone, fixed_zone=True)])
    summaries = all_scenarios.groupby('zopa_count', as_index=False).agreement.agg(['size', 'min', 'median', 'max'])

    # Select a transparent reversal. Sort the best agreements by increasing
    # zone size and the worst by decreasing zone size, then choose the extremes.
    small = all_scenarios.sort_values(['agreement', 'zopa_count', 'scenario_index'], ascending=[False, True, True]).iloc[0]
    big = (all_scenarios.loc[all_scenarios.zopa_count.gt(small.zopa_count)]
           .sort_values(['agreement', 'zopa_count', 'scenario_index'], ascending=[True, False, True]).iloc[0])
    if small.agreement <= big.agreement:
        raise ValueError('The selected scenarios do not show the expected agreement ordering.')
    example = pd.DataFrame([small, big]).assign(example=['Smaller zone', 'Larger zone'])
    for name, frame in zip(FILES, (all_scenarios, canonical, estimates, summaries, example)):
        frame.to_csv(working / name, index=False, lineterminator='\n')


def run(output=CACHE, *, force=False):
    inputs = [*(DATA / name for name in SOURCES), Path(__file__), Path(engine.__file__)]
    return cached_build(output, inputs, FILES, build, force=force, packages=('numpy', 'pandas', 'statsmodels', 'scipy'))


def replay(scenarios):
    generated, manual = structures()
    frame = pd.concat([pd.read_csv(DATA / name) for name in SOURCES[:2]], ignore_index=True)
    selected = frame if scenarios == ['all'] else frame.loc[frame.scenario_id.isin(scenarios)]
    if selected.empty or scenarios != ['all'] and set(selected.scenario_id) != set(scenarios):
        raise ValueError('Provide scenario IDs from the two count tables, or all.')
    for row in selected.itertuples(index=False):
        scenario = prepared(row, generated, manual)
        first_seed = 20260818 + row.scenario_index * 100_000 + row.N * 1_000
        agreements = sum(engine.simulate_once(scenario, seed=seed, **MODEL)['agreement']
                         for seed in range(first_seed, first_seed + row.n_runs))
        if agreements != row.n_agreements:
            raise ValueError(f'{row.scenario_id} replay produced {agreements}, saved {row.n_agreements}.')
        print(f'{row.scenario_id} matched {agreements}/{row.n_runs}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--replay', metavar='SCENARIO', nargs='+')
    args = parser.parse_args()
    if args.replay:
        replay(args.replay)
    else:
        path = run(force=args.force)
        print(pd.read_csv(path / 'estimates.csv').to_string(index=False))
