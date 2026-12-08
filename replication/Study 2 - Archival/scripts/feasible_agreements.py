"""Explore the archival results among negotiations with feasible agreements."""

from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.supporting import analysis


def check_feasible(datasets, components):
    results = []
    for label, data in datasets.items():
        active = components[f'{label}_weight'].gt(0)
        no_deal = set(components.loc[active & components.bargaining_zone_share.le(1e-10), 'study_id'])
        feasible = data.loc[data.bargaining_zone_share.gt(1e-10)]
        samples = {'At least one condition': feasible,
                   'Every coded condition': feasible.loc[~feasible.observation_id.isin(no_deal)]}
        for rule, score in [('Votes and shared issues', 'search_complexity'),
                            ('Votes only', 'search_complexity_votes_only')]:
            for restriction, selected in samples.items():
                sample = selected.assign(search_complexity=selected[score])
                coefficients, fits = zip(*(analysis.fit(sample, model) for model in ('M1', 'M2', 'M3', 'M4', 'M5')))
                intervals = analysis.bootstrap(sample, 5000, analysis.SEED + (label == 'strict'))
                omissions, _ = analysis.leave_one_out(sample)
                tests = analysis.confirmation_tests(pd.concat(coefficients), pd.DataFrame(fits),
                                                    intervals, omissions, len(sample))
                scores = pd.DataFrame(fits).set_index('model').r_squared
                results.append(tests.assign(sample=label, rule=rule, restriction=restriction,
                                            r_squared_search=scores['M2'], r_squared_bargaining_zone=scores['M5']))
    return pd.concat(results, ignore_index=True)


def main():
    components = pd.read_csv(ROOT / 'data/processed/component_evidence.csv')
    files = {'main': 'regression_data.csv', 'strict': 'strict_regression_data.csv'}
    datasets = {label: pd.read_csv(ROOT / 'data/processed' / filename) for label, filename in files.items()}
    output = ROOT / 'outputs/feasible_agreements.csv'
    check_feasible(datasets, components).to_csv(output, index=False, lineterminator='\n')
    print(f'Wrote {output.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
