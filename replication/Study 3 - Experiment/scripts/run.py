"""Build the trial CSV, score packages and reproduce the Study 3 tests."""

import argparse
import json
import math
from pathlib import Path

import pandas as pd
from scipy.stats import fisher_exact, norm

from .empirica_exports import combine_exports, prepare_tables
from .replication_cache import cached_build
from .prepare_trials import HERE, write_trial_rows
from .prepare_experiment import PRIOR_EXPOSURE, prepare_groups
from .review_agreements import EVIDENCE
from .score_offers import MATERIALS, group_outcomes, payoff_spaces, score_trials
from .vote_audit import VOTE_TIMING, score_votes, vote_inputs

ROOT = HERE.parent
RAW = ROOT / 'data/raw'
EXPORTS = ROOT / 'data/empirica_exports.json'
ACTIVITY = ROOT / 'data/analysis_evidence.json'
CACHE = ROOT / 'outputs'
FILES = ('trials_unscored.csv', 'trials.csv', 'joint_payoffs.csv', 'geometry.csv',
         'agreement_review.csv', 'comparisons.csv', 'group_checks.csv')


def wilson(successes, n):
    """Calculate a 95% Wilson interval for one proportion."""
    p = successes / n
    z = norm.ppf(.975)
    center = (p + z*z / (2*n)) / (1 + z*z/n)
    radius = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return center - radius, center + radius


def along_conditions(frame, outcome):
    low, high = (frame.loc[frame.condition.eq(arm), outcome] for arm in ('low', 'high'))
    if low.isna().any() or high.isna().any():
        raise ValueError('Undefined outcomes in an analysis cohort.')
    a, n, b, m = int(low.sum()), len(low), int(high.sum()), len(high)
    p, q = a/n, b/m
    p_lo, p_hi = wilson(a, n)
    q_lo, q_hi = wilson(b, m)
    difference = p - q
    # Pool the two rates to calculate the z-test standard error under equal rates.
    pooled = (a+b)/(n+m)
    se = math.sqrt(pooled * (1-pooled) * (1/n + 1/m))
    # Newcombe combines the Wilson bounds from the two individual rates.
    return dict(low_success=a, low_n=n, high_success=b, high_n=m, low_rate=p, high_rate=q,
                gap=difference, ci_low=difference - math.hypot(p - p_lo, q_hi - q),
                ci_high=difference + math.hypot(p_hi - p, q - q_lo),
                p_value=2 * norm.sf(abs(difference/se)) if se else 1.,
                p_fisher=fisher_exact([[a, n-a], [b, m-b]]).pvalue)


def compare(frame):
    # The same evidence thresholds define each sample in both assigned conditions.
    base = frame.assigned_three & frame.distinct_participants & frame.finished & ~frame.prior_exposure
    candidate = base & frame.role_materials_opened.eq(3)
    itt = candidate & ~frame.interrupted
    active = itt & frame.negotiating_members.eq(3)
    expanded = base & (frame.role_materials_opened + frame.prep_checkin_only).eq(3) & ~frame.interrupted
    frame = group_outcomes(frame)
    samples = [('Role-opening ITT', itt), ('Negotiation active', active), ('Dashboard ITT', expanded)]
    rows = [dict(sample=sample, outcome=label, **along_conditions(frame.loc[mask], column))
            for sample, mask in samples for label, column in (
                ('Agreement', 'agreement'), ('Bargaining-zone discovery', 'bargaining_zone_reached'))]
    rows += [dict(sample='Role-opening ITT, app outcome only', outcome='Agreement',
                  **along_conditions(frame.loc[itt & frame.app_agreement.notna()], 'app_agreement')),
             dict(sample='Role-opening ITT, interruptions as impasses', outcome='Agreement',
                  **along_conditions(frame.assign(agreement=frame.agreement & ~frame.interrupted)
                                     .loc[candidate], 'agreement'))]
    return pd.DataFrame(rows)


def run(output=CACHE, *, force=False):
    def build(working):
        unscored, trials, payoffs, geometry, review, results, flags = (working / name for name in FILES)
        def read(path):
            return json.loads(path.read_text(encoding='utf-8'))

        materials = read(MATERIALS)
        _, spaces = payoff_spaces(MATERIALS)
        manifest = read(EXPORTS)
        combined, _ = combine_exports(RAW, manifest)
        tables = prepare_tables(combined, manifest)
        activity = read(ACTIVITY)
        cases = read(EVIDENCE)['cases']
        groups, checks = prepare_groups(tables, activity, cases, materials['issues'], materials['roles'], spaces)
        inputs = vote_inputs(tables, {row['trial']: row['condition'] for row in groups}, spaces,
                             materials['issues'], read(VOTE_TIMING)['groups'], cases, activity)
        decisions = score_votes(inputs)
        pd.DataFrame(checks).to_csv(flags, index=False, lineterminator='\n')
        write_trial_rows(unscored, groups)
        score_trials(unscored, MATERIALS, trials, payoffs, geometry, output_review=review, vote_decisions=decisions)
        compare(pd.read_csv(trials)).to_csv(results, index=False, lineterminator='\n')

    inputs = [*RAW.glob('*/*.csv'), EXPORTS, ACTIVITY, PRIOR_EXPOSURE, MATERIALS, EVIDENCE, VOTE_TIMING, *HERE.glob('*.py')]
    return cached_build(output, inputs, FILES, build, force=force, packages=('pandas', 'scipy'),
                        processed=('trials_unscored.csv', 'trials.csv', 'joint_payoffs.csv', 'geometry.csv'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=CACHE)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    out = run(args.output, force=args.force)
    print(pd.read_csv(out / 'comparisons.csv').to_string(index=False))
    print(f'CSV files are in {out}')
