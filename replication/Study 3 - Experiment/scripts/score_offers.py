"""Enumerate every possible offer and calculate each party’s payoff."""

import json
from decimal import Decimal
from itertools import product
from pathlib import Path

def improving_paths(rank, zone, size):
    """Find starting offers that can reach the bargaining zone by improving one issue at a time."""
    reachable = set(zone)
    # An offer qualifies if one change leads to a reachable offer with more
    # parties willing to accept. Work backward from the zone to find the routes.
    for package in sorted(range(len(rank)), key=rank.__getitem__, reverse=True):
        if any((neighbor := package ^ (1 << feature)) in reachable and rank[neighbor] > rank[package]
               for feature in range(size)):
            reachable.add(package)
    return reachable


def payoff_spaces(source):
    materials = json.loads(Path(source).read_text(encoding='utf-8'))
    size = len(materials['issues'])
    # The reservation payoff is what a party gets if the negotiation ends without agreement.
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
