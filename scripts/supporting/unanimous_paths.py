"""Verify Study 2 complexity from the coded payoff tables and source functions."""

from math import prod

import numpy as np
import pandas as pd

from . import source_functions as source
from .payoff_info import input_records, unpack_catalog
from .payoff_metrics import acceptance_grid, metrics_from_source_proof, numeric_accepts

MEASURES = ('strict_votes', 'votes_then_shared_issues')
PLAYER = 'kray2004_player_two_power_orders_pooled'
ATOL = 1e-10


def counts_of_shared_options(issues, shape):
    support = np.zeros(shape, dtype=np.uint8)
    for axis, values in enumerate(issues):
        # Evaluate best options within each role, then require every role.
        shared = (values == values.max(axis=0)).all(axis=1)
        if shared.any():
            broadcast = [1] * len(shape)
            broadcast[axis] = shape[axis]
            support += shared.reshape(broadcast)
    return support


def reached(scores, zone):
    """One grid axis can change per step, including jumps between its values."""
    found = zone.copy()
    if not found.any() or found.all():
        return found
    levels = np.unique(scores)
    for score in levels[-2::-1]:
        higher = found & (scores > score)
        if higher.any():
            neighbors = np.zeros_like(found)
            for axis in range(scores.ndim):
                neighbors |= higher.any(axis=axis, keepdims=True)
            found |= (scores == score) & neighbors
    return found


def rank(votes, support):
    # The integer multiplier gives one extra vote priority over every tie-break.
    return votes.astype(np.int16) * (1 + int(support.max())) + support


def payoff_arrays(schedule):
    return [np.asarray([option['payoffs'] for option in issue['options']], dtype=float)
            for issue in schedule['issues']]


def approval_counts(issues, reservations):
    shape = tuple(len(issue) for issue in issues)
    counts = np.zeros(shape, dtype=np.uint8)
    for party, minimum in enumerate(reservations):
        points = np.zeros(shape, dtype=np.int32)
        for axis, issue in enumerate(issues):
            broadcast_shape = [1] * len(shape)
            broadcast_shape[axis] = len(issue)
            points += issue[:, party].reshape(broadcast_shape)
        counts += points > minimum
    return counts


def paired_scores(votes, support, accepted, starts):
    strict = reached(votes, accepted)
    if support.min() == support.max():
        alternative = strict
    else:
        alternative = reached(rank(votes, support), accepted)
        assert not (strict & ~alternative).any()
    if starts is None:
        return np.array([1 - strict.mean(), 1 - alternative.mean()])
    return np.array([1 - strict.ravel()[starts].mean(),
                     1 - alternative.ravel()[starts].mean()])


def metric(totals, accepts, shape, required=2, mandatory=(), *, options=None,
           monotone=True, start_indices=None):
    votes, zone = acceptance_grid(accepts, shape, required, mandatory)
    if options is None:
        # For interacting payoff functions, compare each issue's options
        # holding the other options fixed at this offer.
        payoffs = totals.reshape(shape + (totals.shape[-1],))
        support = np.zeros(shape, dtype=np.uint8)
        for axis in range(len(shape)):
            best = np.isclose(payoffs, payoffs.max(axis=axis, keepdims=True),
                              atol=1e-10, rtol=0)
            support += best.all(axis=-1)
    else:
        support = counts_of_shared_options(options, shape)
    return paired_scores(votes, support, zone, start_indices)


def additive_metrics(issues, reservations, required=2, mandatory=(),
                     *, totals=None, start_indices=None, calculator=metric,
                     measure_count=len(MEASURES), strict=True):
    reservations = np.asarray([-np.inf if value == 'unbounded' else value
                               for value in reservations], dtype=float)
    minimum_votes = numeric_accepts(sum(issue.min(axis=0) for issue in issues), reservations, strict)
    if minimum_votes.sum() >= required and minimum_votes[list(mandatory)].all():
        return np.zeros(measure_count)
    shape = tuple(len(issue) for issue in issues)
    if totals is None:
        totals = np.zeros((prod(shape), len(reservations)), dtype=float)
        for axis, issue in enumerate(issues):
            totals.reshape(shape + (len(reservations),))[:] += issue.reshape(
                (1,) * axis + (len(issue),) + (1,) * (len(issues) - axis - 1) + (len(reservations),)
            )
    return calculator(totals, numeric_accepts(totals, reservations, strict), shape,
                  required, mandatory, options=issues, start_indices=start_indices)


def cartoon_grid(model):
    variables, p = model['variables'], model['parameters']
    price_range = variables['price']
    prices = np.arange(price_range['minimum'], price_range['maximum'] + .1, price_range['grid_step'])
    runs = np.asarray(variables['runs'])
    profiles = source.payment_profiles(variables['payment_shares']['periods'], 4)
    optional = np.array([np.nan, 10, 12, 14, 16, 18, 20])
    shape = (len(prices), len(runs), len(profiles), len(optional))
    i, j, k, l = np.indices(shape).reshape(4, -1)
    price, run_values, financing, side = prices[i], runs[j], profiles[k], optional[l]
    gross = price / p['price_to_gross_divisor']
    buyer_discount = financing @ p['buyer_financing_rates']
    seller_cost = financing @ p['seller_financing_rates']
    side_buyer = np.where(np.isnan(side), 0., (20 - side) / 10)
    side_seller = np.where(np.isnan(side), 0., (side - 10) / 10)
    buyer = p['buyer_program_value'] + p['buyer_runs_step'] * (run_values - p['reference_runs']) - (
        gross * (1 - buyer_discount)) - p['buyer_reservation_value'] + side_buyer
    seller = gross * (1 - seller_cost) + p['seller_runs_step'] * (run_values - p['reference_runs']) - (
        p['seller_reservation_value']) + side_seller
    return np.column_stack([buyer, seller]), shape


def programmed_metrics(entry, record, calculator=metric, strict=True):
    model = entry['payoff_function_input']
    if entry['payoff_id'].startswith('sale_cafe_'):
        rule = record['programmed_rule']
        shape = tuple(rule['shape'])
        choices = np.indices(shape).reshape(len(shape), -1)
        buyer_coefficients = np.asarray(rule['buyer_score_coefficients'])
        seller = rule['seller_total_function']
        buyer = buyer_coefficients @ choices
        seller_coefficients = np.asarray(seller['coefficients'])
        seller_values = seller['intercept'] + seller_coefficients @ choices
        accepts = np.column_stack([numeric_accepts(buyer, rule['buyer_minimum'], strict),
                                   buyer <= rule['programmed_buyer_score_cap']])
        issues = [np.arange(k)[:, None] * pair for k, pair in
                  zip(shape, np.column_stack([buyer_coefficients, seller_coefficients]))]
    else:
        management = np.asarray(model['management_item_values'])
        psychology = np.asarray(model['psychology_item_values'])
        shape = (2,) * len(management)
        choices = np.indices(shape).reshape(len(shape), -1)
        buyer = management @ choices
        seller_values = psychology @ (1 - choices)
        interest_advantage = (management - psychology) @ choices
        accepts = np.column_stack([(buyer > seller_values) | ((buyer == seller_values) &
                                  (interest_advantage > 0)), np.ones(len(buyer), dtype=bool)])
        issues = [np.array([[0, p], [m, 0]]) for m, p in zip(management, psychology)]
    return calculator(np.column_stack([buyer, seller_values]), accepts, shape,
                  options=issues, monotone=False)


def functional_metrics(entry, record, calculator=metric, measure_count=len(MEASURES), strict=True):
    payoff_id = entry['payoff_id']
    model = entry.get('payoff_function_input')
    settings = record.get('calculation_settings')
    if payoff_id.startswith('sale_cafe_') or payoff_id.startswith('jaeger_'):
        return programmed_metrics(entry, record, calculator, strict)
    if payoff_id.startswith('leonardelli_soccer_'):
        salary = np.linspace(500000, 1000000, 501)
        signing = np.linspace(0, 200000, 201)
        goals = np.linspace(0, 20000, 21)
        issues = [source.paired(1000000 - salary, salary - 500000),
                  source.paired(200000 - signing, 2 * signing),
                  source.paired(20 * (20000 - goals), 10 * goals)]
        totals, shape = source.payoff_grid(issues)
        points = source.halton(settings['starting_offer_draws'], len(shape), settings['halton_shift_seed'])
        coordinates = np.minimum((points * np.asarray(shape)).astype(int), np.asarray(shape) - 1)
        starts = np.ravel_multi_index(coordinates.T, shape)
        return additive_metrics(issues, model['reservation_values'], totals=totals, start_indices=starts,
                                calculator=calculator, measure_count=measure_count, strict=strict)
    if payoff_id.startswith('wolfe_'):
        issues = payoff_arrays(model['discrete_issue_tables'])
        salary = np.linspace(0, 1, model['continuous_salary']['search_grid_points'])
        issues.append(source.paired(8000 * (1 - salary), 8000 * salary))
        totals, _ = source.payoff_grid(issues)
        rows = [additive_metrics(issues, reservation, totals=totals, calculator=calculator,
                                 measure_count=measure_count, strict=strict)
                for reservation in settings['reservation_pairs']]
        return np.average(rows, axis=0, weights=settings['reservation_pair_weights'])
    if payoff_id.startswith('kong_'):
        issues = payoff_arrays(entry['components'][0]['schedule'])
        totals, _ = source.payoff_grid(issues)
        grid = entry['reservation_value_grid']
        rows = [additive_metrics(issues, (management, worker), totals=totals,
                                 calculator=calculator, measure_count=measure_count, strict=strict)
                for management in grid['management_values'] for worker in grid['worker_values']]
        return np.mean(rows, axis=0)
    if payoff_id == 'cartoon_standard_us_us':
        totals, shape = cartoon_grid(model)
        return calculator(totals, numeric_accepts(totals, 0, strict), shape)
    if payoff_id == 'moms_standard_four_issue_gunia_2013':
        totals, shape = source.moms_grid()
        return calculator(totals, numeric_accepts(totals, 0, strict), shape)
    if payoff_id == 'leonardelli_moms_exp6_reconstructed_contingency':
        pairs = np.asarray(model['contingency_pairs_millions'])
        rows = []
        for scale in settings['contingency_scales']:
            totals, shape = source.moms_grid(pairs * scale)
            rows.append(calculator(totals, numeric_accepts(totals, 0, strict), shape))
        return np.average(rows, axis=0, weights=settings['scale_weights'])
    raise ValueError(f'Unsupported payoff function {payoff_id}')


def calculate_record(record, calculator=metric, measure_count=len(MEASURES), *, strict=True):
    entry = unpack_catalog(record['catalog'])
    if record['coverage'] == 'proof_only':
        original = metrics_from_source_proof(record['proof'], strict=strict)['search_complexity']
        if original != 0:
            raise ValueError(f"{entry['payoff_id']}: proof does not establish strict reachability")
        return np.zeros(measure_count), 'Source proof fixes strict reachability at every offer'
    if entry.get('payoff_function_input') or entry['payoff_id'].startswith('kong_'):
        return (functional_metrics(entry, record, calculator, measure_count, strict),
                'Released payoff function and released search grid/sampling')
    components = entry['components']
    values = np.asarray([additive_metrics(payoff_arrays(part['schedule']), part['reservation_values'],
                                          part['required_approvals'], part.get('mandatory_parties', ()),
                                          calculator=calculator, measure_count=measure_count, strict=strict)
                         for part in components])
    weights = [part['aggregation_weight'] for part in components]
    if any(weight is None for weight in weights):
        same = np.ptp(values, axis=0) <= ATOL
        values = np.where(same, values[0], np.nan)
        return values, 'No allocation reported; retain a measure only if identical across conditions'
    return np.average(values, axis=0, weights=weights), 'Complete additive offer grid'


def player(record, strict=True):
    entry = unpack_catalog(record['catalog'])
    rows = []
    for component in entry['components']:
        issues = [a.astype(np.int32) for a in payoff_arrays(component['schedule'])]
        reservations = component['reservation_values']
        if not strict:
            np.testing.assert_array_equal(reservations, np.asarray(reservations, dtype=np.int32))
            reservations = np.asarray(reservations, dtype=np.int32) - 1
        votes = approval_counts(issues, reservations)
        sizes = np.asarray(votes.shape)
        halton = source.halton(65_536, votes.ndim, 20_260_827)
        sampled = np.minimum((halton * sizes).astype(int), sizes - 1)
        starts = np.ravel_multi_index(sampled.T, votes.shape)
        support = counts_of_shared_options(issues, votes.shape)
        scores = paired_scores(votes, support, votes == len(reservations), starts)
        rows.append((*scores, component['aggregation_weight']))
    return np.average([r[:2] for r in rows], weights=[r[2] for r in rows], axis=0)



def calculate_scores(root, *, strict=True):
    """Recreate each complexity score with its documented start grid and weights."""
    rows = []
    for payoff_id, record in input_records(root, strict=strict).items():
        values = record_scores(payoff_id, record, strict)
        rows.append({'payoff_id': payoff_id, **dict(zip(MEASURES, values))})
    return pd.DataFrame(rows).set_index('payoff_id')


def record_scores(payoff_id, record, strict=True):
    if payoff_id == PLAYER:
        return player(record, strict)
    return calculate_record(record, strict=strict)[0]
