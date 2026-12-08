"""Reproduce the paper's one-issue search analysis and optionally replay its runs."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from .replication_cache import cached_build
from . import grid
from .supporting import negotiation_search_engine as engine

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data/raw'
CACHE = HERE.parent / 'outputs/agreement'
SOURCES = ('paper_generated_counts.csv', 'paper_canonical_counts.csv', 'paper_canonical_payoffs.json')
FILES = ('generated.csv', 'canonical.csv', 'estimates.csv', 'fixed_zone.csv', 'example.csv',
         'estimates_by_cell.csv', 'pooled_estimate.csv')
MODEL = dict(alpha=.5, first_offer_rule='ambitious', ambitious_top_k=3, reference_rule=4,
             search_distance=1, agreement_stopping_rule='first_consensus')


def structures():
    last_index = pd.read_csv(DATA / SOURCES[0], usecols=['scenario_index']).scenario_index.max()
    generated = engine.generate_random_base_scenarios(int(last_index)+1, n_parties=10, n_issues=10,
                                                      seed=grid.BASE_SEED, decimals=2)
    manual = json.loads((DATA / SOURCES[2]).read_text(encoding='utf-8'))
    return generated, manual


def prepared(row, generated, manual):
    if row.source_scenario_id in manual:
        scenario = engine.scenario_from_dict(manual[row.source_scenario_id])
    else:
        base = generated[row.scenario_index]
        if base.scenario_id != row.source_scenario_id:
            raise ValueError(f'The numerical input for {row.scenario_id} has a different ID.')
        scenario = base.subset_parties(row.N).subset_issues(row.M)
    scenario.scenario_id = row.scenario_id
    result = engine.prepare_scenario(scenario, weak_acceptance=True, max_search_distance=1)
    return result


def measure_canonical(frame, generated, manual):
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


def measure_generated(frame, generated):
    payoffs = np.array([np.array(case.issue_payoffs)[:, 1, :] for case in generated])
    parts = []
    for (n, m), cell in frame.groupby(['N', 'M']):
        for start in range(0, len(cell), 50):
            batch = cell.iloc[start:start+50]
            _, _, zone, blocked = next(grid.measure_payoffs(payoffs[batch.scenario_index], (n,), (m,)))
            size = 1 << m
            np.testing.assert_array_equal(zone, batch.zopa_count)
            np.testing.assert_allclose(blocked/size, batch.ruggedness, rtol=0, atol=1e-12)
            parts.append(batch.drop(columns='ruggedness').assign(search_complexity=blocked/size,
                          possible_offers=size, local_paths_reachable=size-blocked))
    return pd.concat(parts, ignore_index=True).assign(agreement=lambda d: d.n_agreements/d.n_runs)


def estimate(frame, *, fixed_zone):
    complexity = frame.search_complexity
    x = pd.DataFrame({'complexity': (complexity - complexity.mean())/complexity.std()})
    if not fixed_zone:
        x['bargaining_zone_share'] = frame.zopa_share
    y = frame.agreement * 100
    model = sm.OLS(y, sm.add_constant(x)).fit(cov_type='HC3', use_t=True)
    low, high = model.conf_int().loc['complexity']
    delta = None if fixed_zone else model.rsquared - sm.OLS(y, sm.add_constant(x[['bargaining_zone_share']])).fit().rsquared
    return dict(sample='Exactly two acceptable packages' if fixed_zone else 'All scenarios in cell',
                scenarios=len(frame), estimate_pp=model.params.complexity,
                ci_low=low, ci_high=high, p_value=model.pvalues.complexity, r_squared=model.rsquared,
                delta_r_squared=delta)


def estimate_pooled(frame):
    centers = frame.groupby(['N', 'M']).search_complexity.transform('mean')
    scale = frame.groupby(['N', 'M']).search_complexity.transform('std')
    data = frame.assign(agreement_pp=100*frame.agreement, complexity=(frame.search_complexity-centers)/scale,
                        cell=frame.N.astype(str) + ' × ' + frame.M.astype(str))
    base = 'C(cell) * zopa_share'
    model = smf.ols(f'agreement_pp ~ {base} + complexity', data=data).fit(
        cov_type='cluster', cov_kwds={'groups': data.scenario_index}, use_t=True)
    restricted = smf.ols(f'agreement_pp ~ {base}', data=data).fit()
    low, high = model.conf_int().loc['complexity']
    return pd.DataFrame([dict(configurations=len(data), cells=data.cell.nunique(),
                              base_tables=data.scenario_index.nunique(), estimate_pp=model.params.complexity,
                              ci_low=low, ci_high=high, p_value=model.pvalues.complexity,
                              delta_r_squared=model.rsquared-restricted.rsquared)])


def build(working):
    generated, manual = structures()
    all_scenarios = measure_generated(pd.read_csv(DATA / SOURCES[0]), generated)
    canonical = measure_canonical(pd.read_csv(DATA / SOURCES[1]), generated, manual)
    focal = all_scenarios.query('N == 6 and M == 10')
    fixed_zone = focal.loc[focal.zopa_count.eq(2)]
    estimates = pd.DataFrame([estimate(focal, fixed_zone=False), estimate(fixed_zone, fixed_zone=True)])
    by_cell = pd.DataFrame([dict(N=n, M=m, **estimate(cell, fixed_zone=False))
                            for (n, m), cell in all_scenarios.groupby(['N', 'M'])])
    pooled = estimate_pooled(all_scenarios)
    summaries = focal.groupby('zopa_count', as_index=False).agreement.agg(['size', 'min', 'median', 'max'])

    # Select a transparent reversal. Sort the best agreements by increasing
    # zone size and the worst by decreasing zone size, then choose the extremes.
    small = focal.sort_values(['agreement', 'zopa_count', 'scenario_index'], ascending=[False, True, True]).iloc[0]
    big = (focal.loc[focal.zopa_count.gt(small.zopa_count)]
           .sort_values(['agreement', 'zopa_count', 'scenario_index'], ascending=[True, False, True]).iloc[0])
    if small.agreement <= big.agreement:
        raise ValueError('The selected scenarios do not show the expected agreement ordering.')
    example = pd.DataFrame([small, big]).assign(example=['Smaller zone', 'Larger zone'])
    for name, frame in zip(FILES, (all_scenarios, canonical, estimates, summaries, example, by_cell, pooled)):
        frame.to_csv(working / name, index=False, lineterminator='\n')


def run(output=CACHE, *, force=False):
    inputs = [*(DATA / name for name in SOURCES), Path(__file__), Path(engine.__file__), Path(grid.__file__)]
    return cached_build(output, inputs, FILES, build, force=force, packages=('numpy', 'pandas', 'statsmodels', 'scipy'),
                        processed=('generated.csv', 'canonical.csv'))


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
        print(pd.read_csv(path / 'pooled_estimate.csv').to_string(index=False))
