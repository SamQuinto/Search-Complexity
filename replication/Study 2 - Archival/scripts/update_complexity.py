"""Recalculate the search complexity measure for the archival samples."""
import pandas as pd
import numpy as np

from .supporting.reservation_sensitivity import _datasets
from .supporting.unanimous_paths import calculate_scores


def use_unanimous_paths(root, working):
    """Keep the same samples and outcomes while updating the complexity score."""
    components = pd.read_csv(working / 'component_evidence.csv')
    scores = calculate_scores(root)
    np.testing.assert_allclose(components.payoff_id.map(scores.strict_votes),
                               components.search_complexity, atol=1e-11, rtol=0)
    score_table = scores.rename(columns={'votes_then_shared_issues': 'search_complexity'})
    score_table = score_table.join(components.drop_duplicates('payoff_id')
                                   .set_index('payoff_id')['bargaining_zone_share'])
    datasets = _datasets(components, score_table)
    files = {'regression_data.csv': 'main', 'strict_regression_data.csv': 'strict',
             'study_inputs.csv': 'main', 'strict_study_inputs.csv': 'strict',
             'aggregate_main.csv': 'aggregate_main', 'aggregate_strict.csv': 'aggregate_strict'}
    for name, sample in files.items():
        path = working / name
        data = pd.read_csv(path, float_precision='round_trip')
        scores_for_sample = datasets[sample]
        key = 'observation_id'
        scores_by_key = scores_for_sample.set_index(key).search_complexity
        data['search_complexity_votes_only'] = data['search_complexity']
        data['search_complexity'] = data[key].map(scores_by_key)
        assert data.search_complexity.notna().all()
        data.to_csv(path, index=False, lineterminator='\n')
    scores.to_csv(working / 'unanimous_issue_paths.csv', lineterminator='\n')
    return datasets
