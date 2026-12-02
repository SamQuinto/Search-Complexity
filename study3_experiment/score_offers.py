"""Enumerate joint payoffs and measure bargaining-zone discovery in each trial."""

import argparse
import csv
import json
from decimal import Decimal
from itertools import product
from pathlib import Path

from .prepare_trials import HERE, write_rows

MATERIALS = HERE / 'data/payoff_inputs.json'


def improving_paths(rank, zone, size):
    reachable = set(zone)
    # Work backwards from the bargaining zone. Each reverse step changes
    # one feature and strictly reduces the structural rank of the package.
    for package in sorted(range(len(rank)), key=rank.__getitem__, reverse=True):
        if any((neighbor := package ^ (1 << feature)) in reachable and rank[neighbor] > rank[package]
               for feature in range(size)):
            reachable.add(package)
    return reachable


def payoff_spaces(source):
    materials = json.loads(Path(source).read_text(encoding='utf-8'))
    size = len(materials['issues'])
    reservations = list(map(Decimal, materials['reservation_points']))
    spaces = {}
    for condition, raw_scores in materials['payoffs'].items():
        scores = [[list(map(Decimal, options)) for options in sheet] for sheet in raw_scores]
        if len(scores) != len(reservations) or any(len(sheet) != size for sheet in scores):
            raise ValueError('Incomplete payoff inputs.')
        choices = list(product(range(2), repeat=size))
        packages = [tuple(sum(sheet[i][option] for i, option in enumerate(package)) for sheet in scores)
                    for package in choices]
        votes = [sum(payoff > rv for payoff, rv in zip(values, reservations)) for values in packages]
        zone = {i for i, n_votes in enumerate(votes) if n_votes == len(scores)}
        reachable = improving_paths(votes, zone, size)
        unanimous = [{option for option in (0, 1) if all(sheet[i][option] == max(sheet[i]) for sheet in scores)}
                     for i in range(size)]
        shared = [sum(option in best for option, best in zip(package, unanimous)) for package in choices]
        unified = improving_paths(list(zip(votes, shared)), zone, size)
        spaces[condition] = (packages, votes, zone, reachable, unified)
    return size, spaces


def score_trials(source, input_payoffs, output_trials, output_payoffs, output_geometry):
    size, spaces = payoff_spaces(input_payoffs)
    payoff_rows, geometry = [], []
    for condition, (packages, votes, zone, reachable, unified) in spaces.items():
        geometry.append(dict(condition=condition, possible_offers=len(packages), zone_size=len(zone),
                             zone_share=len(zone) / len(packages), reachable=len(reachable),
                             search_complexity=1 - len(reachable) / len(packages),
                             search_complexity_shared_issues=1 - len(unified) / len(packages)))
        for i, (a, b, c) in enumerate(packages):
            payoff_rows.append(dict(condition=condition, proposal=f'{i:0{size}b}', party_a=a, party_b=b,
                                    party_c=c, joint_points=a+b+c, possible_votes=votes[i],
                                    in_bargaining_zone=i in zone, has_improving_path=i in reachable,
                                    has_improving_path_shared_issues=i in unified))

    with Path(source).open(encoding='utf-8', newline='') as handle:
        trials = list(csv.DictReader(handle))
    scored = []
    for trial in trials:
        zone = spaces[trial['condition']][2]
        proposals = trial['proposal_history'].split(',') if trial['proposal_history'] else []
        raw_reached = any(int(offer, 2) in zone for offer in proposals)
        recovered = trial['recovered_offer']
        if recovered and (not trial['outcome_review'] or int(recovered, 2) not in zone or recovered in proposals):
            raise ValueError('Invalid recovered bargaining-zone offer.')
        settlement = trial['agreement_offer']
        if settlement and int(settlement, 2) not in zone:
            raise ValueError('The settled offer must be mutually beneficial.')
        scored.append({**trial, 'offer_count': len(proposals), 'distinct_offers': len(set(proposals)),
                       'bargaining_zone_reached_in_log': raw_reached,
                       'bargaining_zone_reached': raw_reached or bool(recovered)})

    write_rows(output_trials, scored)
    write_rows(output_payoffs, payoff_rows)
    write_rows(output_geometry, geometry)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output_directory', type=Path)
    args = parser.parse_args()
    args.output_directory.mkdir(parents=True, exist_ok=True)
    score_trials(args.input, MATERIALS, *(args.output_directory / f'{name}.csv'
                                        for name in ('trials', 'joint_payoffs', 'geometry')))
