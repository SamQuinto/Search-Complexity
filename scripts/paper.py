"""Rebuild the Study 2 paper tables without writing over released files."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from replication_cache import cached_build
from .feasible_agreements import check_feasible
from .run import REPOSITORY, use_unanimous_paths
from .supporting.analysis import run_analysis
from .supporting.original_main_analysis import run_original_main
from .supporting.payoff_info import check_payoff_columns
from .supporting.prepare_data import build_data

ROOT = REPOSITORY
CACHE = ROOT / '.replication/study2'
FILES = ('regression_data.csv', 'strict_regression_data.csv', 'unanimous_issue_paths.csv',
         'hypothesis_tests.csv', 'model_fit.csv', 'coefficients.csv', 'bootstrap_intervals.csv',
         'leave_one_out.csv', 'original_main_hypotheses.csv', 'feasible_agreements.csv')


def build(working):
    build_data(ROOT, working)
    check_payoff_columns(pd.read_csv(working / 'regression_data.csv'))
    run_original_main(ROOT, working, draws=5000)
    datasets = use_unanimous_paths(ROOT, working)
    release = pd.read_csv(ROOT / 'data/regression_data.csv').sort_values('observation_id').reset_index(drop=True)
    rebuilt = pd.read_csv(working / 'regression_data.csv').sort_values('observation_id').reset_index(drop=True)
    if not rebuilt.observation_id.equals(release.observation_id):
        raise ValueError('Rebuilt samples differ from the released data.')
    numerical = release.select_dtypes('number').columns
    np.testing.assert_allclose(rebuilt[numerical], release[numerical], rtol=0, atol=1e-11, equal_nan=True)
    run_analysis(datasets, working, draws=5000)
    components = pd.read_csv(working / 'component_evidence.csv')
    inputs = {arm: pd.read_csv(working / name) for arm, name in (
        ('main', 'regression_data.csv'), ('strict', 'strict_regression_data.csv'))}
    check_feasible(inputs, components).to_csv(working / 'feasible_agreements.csv', index=False, lineterminator='\n')


def run(output=CACHE, *, force=False):
    inputs = [*filter(Path.is_file, (ROOT / 'data').rglob('*')), *(ROOT / 'scripts').rglob('*.py')]
    return cached_build(output, inputs, FILES, build, force=force,
                        packages=('pandas', 'numpy', 'scipy', 'statsmodels', 'openpyxl'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    out = run(force=args.force)
    print(pd.read_csv(out / 'hypothesis_tests.csv').loc[:, ['dataset', 'hypothesis', 'n', 'estimate',
                                                          'ci_low', 'ci_high', 'p', 'full_confirmation_met']]
          .to_string(index=False))
