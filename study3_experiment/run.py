"""Build the trial CSV, score packages and reproduce the Study 3 tests."""

import argparse
import json
import math
from pathlib import Path

import pandas as pd
from scipy.stats import fisher_exact, norm

from replication_cache import cached_build
from .prepare_trials import HERE, RAW, prepare_trials
from .score_offers import MATERIALS, score_trials

CACHE = HERE.parent / '.replication/study3'
FILES = ('trials_unscored.csv', 'trials.csv', 'joint_payoffs.csv', 'geometry.csv', 'comparisons.csv')


def wilson(successes, n):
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
    pooled = (a+b)/(n+m)
    se = math.sqrt(pooled * (1-pooled) * (1/n + 1/m))
    return dict(low_success=a, low_n=n, high_success=b, high_n=m, low_rate=p, high_rate=q,
                gap=difference, ci_low=difference - math.hypot(p - p_lo, q_hi - q),
                ci_high=difference + math.hypot(p_hi - p, q - q_lo),
                p_value=2 * norm.sf(abs(difference/se)) if se else 1.,
                p_fisher=fisher_exact([[a, n-a], [b, m-b]]).pvalue)


def compare(frame):
    base = frame.assigned_three & frame.distinct_participants & frame.finished & ~frame.prior_exposure
    candidate = base & frame.role_materials_opened.eq(3)
    itt = candidate & ~frame.interrupted
    active = itt & frame.negotiating_members.eq(3)
    expanded = base & (frame.role_materials_opened + frame.prep_checkin_only).eq(3) & ~frame.interrupted
    frame = frame.assign(agreement=frame.app_agreement.eq(True) | frame.outcome_review.notna())
    if (frame.agreement & ~frame.bargaining_zone_reached).any():
        raise ValueError('A reviewed or app agreement is missing qualifying offer evidence.')
    samples = [('Role-opening ITT', itt), ('Negotiation active', active), ('Dashboard ITT', expanded)]
    rows = [dict(sample=sample, outcome=label, **along_conditions(frame.loc[mask], column))
            for sample, mask in samples for label, column in (
                ('Agreement', 'agreement'), ('Bargaining-zone discovery', 'bargaining_zone_reached'))]
    rows += [dict(sample='Role-opening ITT, app outcome only', outcome='Agreement',
                  **along_conditions(frame.loc[itt & frame.app_agreement.notna()], 'app_agreement')),
             dict(sample='Role-opening ITT, interruptions as impasses', outcome='Agreement',
                  **along_conditions(frame.loc[candidate], 'agreement'))]
    return pd.DataFrame(rows)


def run(output=CACHE, *, force=False):
    def build(working):
        unscored, trials, payoffs, geometry, results = (working / name for name in FILES)
        issues = json.loads(MATERIALS.read_text(encoding='utf-8'))['issues']
        prepare_trials(RAW, unscored, len(issues))
        score_trials(unscored, MATERIALS, trials, payoffs, geometry)
        compare(pd.read_csv(trials)).to_csv(results, index=False, lineterminator='\n')

    inputs = [RAW, MATERIALS, *HERE.glob('*.py')]
    return cached_build(output, inputs, FILES, build, force=force, packages=('pandas', 'scipy'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=CACHE)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    out = run(args.output, force=args.force)
    print(pd.read_csv(out / 'comparisons.csv').to_string(index=False))
    print(f'CSV files are in {out}')
