"""Enumerate joint payoffs and measure bargaining-zone discovery in each trial."""

import argparse
import csv
import json
from decimal import Decimal
from itertools import product
from pathlib import Path

from .prepare_trials import HERE, write_rows
from .review_agreements import EVIDENCE, load_evidence, review

MATERIALS = HERE.parent / 'materials/payoff_inputs.json'
REVIEW_FIELDS = ('trial', 'condition', 'package', 'package_in_zone', 'timely_acceptances',
                 'seconds_from_deadline', 'opposing_action', 'timely_stage_submissions',
                 'recovered_agreement', 'decision')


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


def group_outcomes(frame):
    """Combine saved and verified agreements into the group-level outcome."""
    votes = (frame.vote_agreement if 'vote_agreement' in frame
             else frame.app_agreement.eq(True) | frame.outcome_review.notna())
    frame = frame.assign(agreement=votes)
    if (frame.agreement & ~frame.bargaining_zone_reached).any():
        raise ValueError('A reviewed or app agreement is missing qualifying offer evidence.')
    return frame


def score_trials(source, input_payoffs, output_trials, output_payoffs, output_geometry,
                 *, review_evidence=EVIDENCE, output_review=None, vote_decisions=None):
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
    verified = None if vote_decisions is None else {row['trial']: row for row in vote_decisions}
    evidence = load_evidence(review_evidence) if verified is None else {}
    scored, audit = [], []
    for trial in trials:
        zone = spaces[trial['condition']][2]
        proposals = trial['proposal_history'].split(',') if trial['proposal_history'] else []
        raw_reached = any(int(offer, 2) in zone for offer in proposals)
        candidate = evidence.pop(trial['trial'], None)
        correction, settlement, recovered = '', trial['agreement_offer'], ''
        if candidate:
            if trial['app_agreement'] == 'True' or trial['interrupted'] == 'True':
                raise ValueError(f"Conflicting evidence for {trial['trial']}.")
            package = candidate['package']
            in_zone = int(package, 2) in zone
            correction, reason, timely = review(candidate, in_zone=in_zone,
                                                app_outcome_missing=not trial['app_agreement'])
            audit.append(dict(trial=trial['trial'], condition=trial['condition'], package=package,
                              package_in_zone=in_zone, timely_acceptances=timely,
                              seconds_from_deadline=candidate['acceptance_seconds_from_deadline'],
                              opposing_action=candidate['opposing_action'],
                              timely_stage_submissions=candidate['timely_stage_submissions'],
                              recovered_agreement=bool(correction), decision=reason))
            if correction:
                settlement = package
                if package not in proposals:
                    recovered = package
        vote_fields = {}
        if verified is not None:
            vote = verified[trial['trial']]
            saved_agreement = trial['app_agreement'] == 'True'
            settlement = vote['vote_agreement_offer']
            vote_fields = {'vote_agreement': vote['vote_agreement']}
            if vote['vote_agreement'] != saved_agreement:
                correction = vote['vote_evidence']
                audit.append(dict(trial=trial['trial'], vote_agreement=vote['vote_agreement'],
                                  app_agreement=saved_agreement, offer=settlement,
                                  seconds_after_close=vote['seconds_after_close'], decision=correction))
            if settlement and settlement not in proposals:
                recovered = settlement
        if settlement and int(settlement, 2) not in zone:
            raise ValueError('The settled offer must be mutually beneficial.')
        scored.append({**trial, **vote_fields, 'outcome_review': correction, 'agreement_offer': settlement,
                       'recovered_offer': recovered,
                       'offer_count': len(proposals), 'distinct_offers': len(set(proposals)),
                       'bargaining_zone_reached_in_log': raw_reached,
                       'bargaining_zone_reached': raw_reached or bool(recovered)})

    if evidence:
        raise ValueError('The review evidence includes unknown trials.')
    if output_review is not None:
        vote_fields = ('trial', 'vote_agreement', 'app_agreement', 'offer', 'seconds_after_close', 'decision')
        write_rows(output_review, audit, REVIEW_FIELDS if verified is None else vote_fields)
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
                                        for name in ('trials', 'joint_payoffs', 'geometry')),
                 output_review=args.output_directory / 'agreement_review.csv')
