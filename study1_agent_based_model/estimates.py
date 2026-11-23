"""Estimate agreement and the gains from broader search for Study 1."""

import json
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parent
SCORES = ('ruggedness', 'ruggedness_votes_then_issues')


def estimates(frame, cohort):
    rates = frame.pivot(index='scenario_id', columns='search_distance', values='agreement_rate')
    assert not rates.isna().any().any()
    data = frame.loc[frame.search_distance.eq(1)].set_index('scenario_id').copy()
    data['gain_two'] = rates[2] - rates[1]
    data['gain_three'] = rates[3] - rates[1]
    rows = []
    for measure in SCORES:
        score = data[measure]
        z = (score - score.mean()) / score.std()
        design = sm.add_constant(pd.DataFrame({'complexity': z, 'bargaining_zone': data.zopa_share}))
        for outcome in ('agreement_rate', 'gain_two', 'gain_three'):
            y = data[outcome] * 100
            row = dict(cohort=cohort, score=measure, outcome=outcome, mean_pp=y.mean(),
                       structures=len(data), beta_pp=None, ci_low=None, ci_high=None, p=None, rho=None)
            if score.nunique() >= 2 and y.nunique() >= 2:
                fit = sm.OLS(y, design).fit(cov_type='HC3', use_t=True)
                low, high = fit.conf_int().loc['complexity']
                row.update(beta_pp=fit.params['complexity'], ci_low=low, ci_high=high,
                           p=fit.pvalues['complexity'], rho=spearmanr(score, y).statistic)
            rows.append(row)
    return rows


def main():
    data = pd.read_csv(ROOT / 'data/simulation_conditions_baseline.csv')
    cohorts = [(f'{n} parties', group) for n, group in data.groupby('N')]
    cohorts.append(('Same zone', data.loc[data.N.eq(6) & data.zopa_count.eq(2)]))
    baseline = [row for label, cohort in cohorts for row in estimates(cohort, label)]
    (ROOT / 'results/baseline_estimates.json').write_text(
        json.dumps(baseline, indent=2, allow_nan=False) + '\n', encoding='utf-8')

    matched = pd.read_csv(ROOT / 'data/matched_reference_rules.csv')
    checks = []
    for parties, subset in matched.groupby('N'):
        for rule, sample in subset.groupby('reference_rule'):
            checks.extend(estimates(sample, f'{parties} parties, R{rule}'))
        keys = ['scenario_id', 'search_distance', 'zopa_share', *SCORES]
        assert subset.groupby(keys).reference_rule.nunique().eq(4).all()
        pooled = subset.groupby(keys, as_index=False).agreement_rate.mean()
        checks.extend(estimates(pooled, f'{parties} parties, mean across four rules'))
    pd.DataFrame(checks).to_csv(ROOT / 'results/matched_reference_rule_estimates.csv',
                               index=False, lineterminator='\n')


if __name__ == '__main__':
    main()
