"""Rebuild the Study 2 paper tables without writing over released files."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .replication_cache import cached_build
from .feasible_agreements import check_feasible
from .update_complexity import use_unanimous_paths
from .supporting.presentation import build_tables
from .supporting.analysis import run_analysis
from .supporting.original_main_analysis import run_original_main
from .supporting.payoff_info import check_payoff_columns
from .supporting.prepare_data import build_data

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'outputs'
FILES = ('regression_data.csv', 'strict_regression_data.csv', 'unanimous_issue_paths.csv',
         'hypothesis_tests.csv', 'model_fit.csv', 'coefficients.csv', 'bootstrap_intervals.csv',
         'leave_one_out.csv', 'original_main_hypotheses.csv', 'feasible_agreements.csv')


DATA_FILES = ('regression_data.csv', 'strict_regression_data.csv',
              'component_evidence.csv', 'observation_eligibility.csv',
              'unanimous_issue_paths.csv', 'payoff_metric_checks.csv',
              'aggregate_main.csv', 'aggregate_strict.csv')
TABLE_FILES = ('tables.json', 'tables.md', 'table_1.csv', 'table_2.csv', 'table_3.csv',
               'table_c1.csv', 'table_c2.csv', 'table_c3.csv', 'table_c4.csv',
               'figures/agreement_relationships.png', 'data_flow.csv', 'source_frequencies.csv')
FILES = tuple(dict.fromkeys((*FILES, *DATA_FILES, *TABLE_FILES)))


def build(working):
    build_data(ROOT, working)
    check_payoff_columns(pd.read_csv(working / 'regression_data.csv'))
    run_original_main(ROOT, working, draws=5000)
    datasets = use_unanimous_paths(ROOT, working)
    reference = ROOT / 'data/processed/regression_data.csv'
    if reference.is_file():
        release = pd.read_csv(reference).sort_values('observation_id').reset_index(drop=True)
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


    build_tables(ROOT, working)


def run(output=CACHE, *, force=False):
    inputs = [*filter(Path.is_file, (ROOT / 'data/raw').rglob('*')), *filter(Path.is_file, (ROOT / 'materials').rglob('*')), *(ROOT / 'scripts').rglob('*.py')]
    return cached_build(output, inputs, FILES, build, force=force,
                        packages=('pandas', 'numpy', 'scipy', 'statsmodels', 'matplotlib'),
                        processed=DATA_FILES)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    out = run(force=args.force)
    print(pd.read_csv(out / 'hypothesis_tests.csv').loc[:, ['dataset', 'hypothesis', 'n', 'estimate',
                                                          'ci_low', 'ci_high', 'p', 'full_confirmation_met']]
          .to_string(index=False))
