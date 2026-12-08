"""Measure search complexity on 1,000 matched payoff tables for every N and M."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .replication_cache import cached_build
from .supporting.negotiation_search_engine import generate_random_base_scenarios

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / 'outputs/grid'
SIZES = tuple(range(2, 12))
COUNT = 1000
BASE_SEED = 20260818
EXTENSION_SEED = 20261203
FILES = ('scenario_grid.csv', 'grid_summary.csv', 'rounding_check.csv')


def generated_payoffs(count):
    scenarios = generate_random_base_scenarios(count, n_parties=10, n_issues=10, seed=BASE_SEED, decimals=2)
    return np.array([np.array(case.issue_payoffs)[:, 1, :] for case in scenarios])


def extended_payoffs():
    """Keep the original 10 × 10 payoff blocks and draw the added role and issue."""
    extension = np.random.default_rng(EXTENSION_SEED)
    payoffs = np.empty((COUNT, 11, 11))
    payoffs[:, :10, :10] = generated_payoffs(COUNT)
    payoffs[:, :10, 10] = extension.uniform(-1, 1, size=(COUNT, 10)).round(2)
    payoffs[:, 10, :] = extension.uniform(-1, 1, size=(COUNT, 11)).round(2)
    return payoffs


def append_issue(values, exclude, include):
    """Append the two options in package enumeration order."""
    expanded = np.empty((values.shape[0], 2*values.shape[1], values.shape[2]), dtype=values.dtype)
    expanded[:, ::2, :] = values + exclude[:, None, :]
    expanded[:, 1::2, :] = values + include[:, None, :]
    return expanded


def reachable_packages(rank, consensus, issues):
    """Reverse the improving edges until no more packages can reach the zone."""
    reachable = consensus.copy()
    batch = rank.shape[0]
    pairs = []
    for bit in range(issues):
        # A flip of this bit joins the left and right sides of each pair.
        stride = 1 << bit
        values = rank.reshape(batch, -1, 2, stride)
        left, right = values[:, :, 0, :], values[:, :, 1, :]
        reach = reachable.reshape(batch, -1, 2, stride)
        pairs.append((reach[:, :, 0, :], reach[:, :, 1, :], right > left, left > right))

    count = reachable.sum()
    while True:
        for left, right, improves_right, improves_left in pairs:
            left |= right & improves_right
            right |= left & improves_left
        reached = reachable.sum()
        if reached == count:
            return reachable.sum(axis=1)
        count = reached


def measure_payoffs(payoffs, parties, issues):
    """Score prefixes of additive on/off schedules under the Study 1 rules."""
    zero = np.zeros((len(payoffs), payoffs.shape[2]))
    points = zero[:, None, :]
    shared = zero[:, None, :].astype(np.int16)
    # An option counts as shared if it is best for every included party.
    prefer_off = np.logical_and.accumulate(payoffs <= 0, axis=2)
    prefer_on = np.logical_and.accumulate(payoffs >= 0, axis=2)
    for m in range(1, max(issues)+1):
        # Preserve the simulation engine's issue order and float payoff sums.
        points = append_issue(points, zero, payoffs[:, m-1, :])
        shared = append_issue(shared, prefer_off[:, m-1, :], prefer_on[:, m-1, :])
        if m not in issues:
            continue
        votes = np.cumsum(points >= 0, axis=2, dtype=np.int16)
        for n in parties:
            local_votes = votes[:, :, n-1]
            consensus = local_votes == n
            rank = (m+1)*local_votes + shared[:, :, n-1]
            reachable = reachable_packages(rank, consensus, m)
            yield n, m, consensus.sum(axis=1), points.shape[1]-reachable


def grid(*, exact_cents=False):
    payoffs = extended_payoffs()
    if exact_cents:
        # Integer multiples of one cent are represented exactly at this scale.
        payoffs = np.rint(100*payoffs)
    parts = []
    for start in range(0, COUNT, 50):
        block = payoffs[start:start+50]
        for n, m, acceptable, blocked in measure_payoffs(block, SIZES, SIZES):
            parts.append(pd.DataFrame(dict(scenario_index=np.arange(start, start+len(block)),
                                           parties=n, issues=m, packages=1 << m,
                                           bargaining_zone=acceptable, blocked_packages=blocked)))
    frame = pd.concat(parts, ignore_index=True).sort_values(['parties', 'issues', 'scenario_index'])
    return frame.assign(search_complexity=frame.blocked_packages/frame.packages)


def summarize(frame):
    cells = frame.groupby(['parties', 'issues'], as_index=False).agg(
        configurations=('scenario_index', 'size'), mean_search_complexity=('search_complexity', 'mean'),
        zero_complexity=('blocked_packages', lambda blocked: int(blocked.eq(0).sum())),
    )
    expected = pd.MultiIndex.from_product([SIZES, SIZES], names=['parties', 'issues'])
    if (not cells.set_index(['parties', 'issues']).index.equals(expected)
            or not cells.configurations.eq(COUNT).all()
            or frame.duplicated(['parties', 'issues', 'scenario_index']).any()):
        raise ValueError('Expected 1,000 distinct inputs in each of 100 grid cells.')
    return cells.assign(zero_complexity_share=lambda a: a.zero_complexity/a.configurations)


def build(working):
    frame = grid()
    exact = grid(exact_cents=True)
    summary = summarize(frame)
    exact_summary = summarize(exact)
    sensitivity = pd.DataFrame([dict(
        configurations=len(frame),
        scores_changed=int(frame.blocked_packages.ne(exact.blocked_packages).sum()),
        engine_zeros=int(summary.zero_complexity.sum()), exact_cents_zeros=int(exact_summary.zero_complexity.sum()),
        engine_mean=frame.search_complexity.mean(), exact_cents_mean=exact.search_complexity.mean(),
        largest_cell_mean_shift=(exact_summary.mean_search_complexity-summary.mean_search_complexity).abs().max(),
    )])
    frame.to_csv(working / FILES[0], index=False, lineterminator='\n')
    summary.to_csv(working / FILES[1], index=False, lineterminator='\n')
    sensitivity.to_csv(working / FILES[2], index=False, lineterminator='\n')


def run(output=CACHE, *, force=False):
    inputs = [Path(__file__), Path(__file__).with_name('supporting') / 'negotiation_search_engine.py']
    return cached_build(output, inputs, FILES, build, force=force, packages=('numpy', 'pandas'), processed=('scenario_grid.csv',))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    output = run(force=args.force)
    result = pd.read_csv(output / FILES[1])
    print(f'{result.configurations.sum():,} configurations in {len(result)} cells.')
    print(f'{result.zero_complexity.sum():,} configurations with zero search complexity.')
