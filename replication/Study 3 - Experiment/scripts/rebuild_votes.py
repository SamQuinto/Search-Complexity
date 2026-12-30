"""Rebuild Study 3's vote_events.csv from the final export and saved proposal lists.

Run with Python 3.12. This file only uses the Python standard library.
    python scripts/rebuild_votes.py
    python scripts/rebuild_votes.py --check
    python scripts/rebuild_votes.py --check --trial T242 --position 12
"""
import argparse
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
COLUMNS = ['trial', 'proposal', 'terms', 'proposer', 'proposed_s', 'saved_s', 'A', 'B', 'C']


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def trial_data(tables, trial, history, issues):
    """Expand each version of a proposal once, including rejected offers."""
    # trial is the paper's label. Check gameID before looking up the three
    # players by their original Empirica IDs. Prolific codes play no role here.
    game_id = history['gameID']
    if not any(g['id'] == game_id and g['trial'] == trial for g in tables['game']):
        raise ValueError(f'Game ID mismatch for {trial}')
    people = {p['id']: p for p in tables['player']}
    players = {r['playerID']: people[r['playerID']] for r in tables['playerGame']
               if r['gameID'] == game_id}
    roles = {label: p['roleName'][-1] for label, p in players.items()}
    if len(roles) != 3 or set(roles.values()) != set('ABC'):
        raise ValueError(f'Check roles in {trial}')
    stage, = [s for s in tables['stage']
              if s['name'] == 'Time To Negotiate' and s['gameID'] == game_id]
    start = datetime.fromisoformat(stage['startedLastChangedAt'])
    points = [p['roleScoresheet'] for p in players.values()]

    versions = {}
    for key, offer in history['versions'].items():
        # Missing choices keep the initial setting, Exclude (1).
        if not set(offer['options']) <= set(issues):
            raise ValueError(f'Unrecognised issue in {trial}')
        choices = [offer['options'].get(issue, 1) for issue in issues]
        terms = ''.join(map(str, choices))
        scores = [sum(round(100 * card[issue][choice]['score'])
                      for issue, choice in zip(issues, choices)) for card in points]
        votes = {roles[pid]: vote for pid, vote in offer['initialVotes'].items()}
        versions[key] = dict(
            id=offer['id'], terms=terms, proposer=roles[offer['submittedBy']],
            proposed_s=round(offer['timestamp'] / 1000 - start.timestamp(), 4),
            positive=min(scores) > 0, **{role: votes.get(role, '') for role in 'ABC'})
    return start, versions


def saves(history, start):
    """A save contains the entire ordered list visible to the server at that time."""
    for update in history['updates']:
        when = datetime.fromisoformat(update['createdAt'])
        yield round((when - start).total_seconds(), 4), update['proposalHistory']


def vote_rows(tables, histories, issues):
    rounds = {r['trial']: r for r in tables['round']}
    if set(rounds) != set(histories):
        raise ValueError('The two Empirica files cover different groups.')
    for trial, history in sorted(histories.items()):
        # Confirm that replaying the updates ends at the original final export.
        # A proposal may be present in one save and absent in the next.
        updates = history['updates']
        last = updates[-1]['proposalHistory'] if updates else []
        final = [history['versions'][key] for key in last]
        if (history['gameID'] != rounds[trial]['gameID']
                or history['nodeID'] != rounds[trial]['id']
                or final != rounds[trial]['proposalHistory']):
            raise ValueError(f'Final proposal list differs for {trial}')
        if not updates:
            continue
        start, versions = trial_data(tables, trial, history, issues)

        # Keep every proposal that gives all three people positive points.
        # The same proposal ID now links the CSV, the final list and the
        # server saves. Two proposals can have identical terms and distinct IDs.
        # For each proposal, keep the earliest save of each distinct vote
        # combination. A repeated list is not an additional vote. Never move a
        # vote from one version to another, even if a later copy lacks a vote.
        seen = set()
        for seconds, sequence in saves(history, start):
            for key in sequence:
                offer = versions[key]
                pattern = (offer['id'], offer['A'], offer['B'], offer['C'])
                if not offer['positive'] or pattern in seen:
                    continue
                seen.add(pattern)
                yield dict(trial=trial, proposal=offer['id'], saved_s=seconds,
                           **{name: offer[name] for name in ('terms', 'proposer', 'proposed_s', 'A', 'B', 'C')})


def position_history(trial, position, tables=None):
    """Inspect one list position across consecutive saves, before filtering by payoff."""
    if position < 1:
        raise ValueError('Positions start at 1.')
    tables = tables or read(DATA / 'raw/empirica.json')
    history = read(DATA / 'raw/tajriba.json')[trial]
    if not history['updates']:
        return []
    issues = read(ROOT / 'materials/payoff_inputs.json')['issues']
    start, versions = trial_data(tables, trial, history, issues)
    rows = []
    for index, (seconds, sequence) in enumerate(saves(history, start), 1):
        if len(sequence) < position:
            if rows:
                rows.append(dict(update=index, saved_s=seconds, version='absent'))
            continue
        key = sequence[position - 1]
        offer = versions[key]
        rows.append(dict(update=index, saved_s=seconds, version=key,
                         **{name: offer[name] for name in ('id', 'terms', 'proposer', 'A', 'B', 'C')}))
    return rows


def rebuild_votes(tables=None, *, check=False):
    """Generate the CSV without using any adjudicated outcomes or the existing votes."""
    tables = tables or read(DATA / 'raw/empirica.json')
    histories = read(DATA / 'raw/tajriba.json')
    issues = read(ROOT / 'materials/payoff_inputs.json')['issues']
    rows = list(vote_rows(tables, histories, issues))
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    generated = buffer.getvalue().encode('utf-8')
    path = DATA / 'vote_events.csv'
    if check:
        if path.read_bytes() != generated:
            raise ValueError('The published CSV differs from the server history.')
    elif not path.exists() or path.read_bytes() != generated:
        path.write_bytes(generated)
    return len(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare without writing.')
    parser.add_argument('--trial', help='Inspect a numbered position in this trial.')
    parser.add_argument('--position', type=int, help='Position in the saved list, starting at 1.')
    args = parser.parse_args()
    if (args.trial is None) != (args.position is None):
        parser.error('Use --trial and --position together.')
    count = rebuild_votes(check=args.check)
    print(f'{count} rows in data/vote_events.csv. ' +
          ('Exact match.' if args.check else 'Rebuilt from the saved proposal lists.'))
    if args.trial:
        writer = csv.DictWriter(sys.stdout, lineterminator='\n', fieldnames=[
            'update', 'saved_s', 'version', 'id', 'terms', 'proposer', 'A', 'B', 'C'])
        writer.writeheader()
        writer.writerows(position_history(args.trial, args.position))
