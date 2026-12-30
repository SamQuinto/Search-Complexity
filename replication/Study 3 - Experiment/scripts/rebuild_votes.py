"""Rebuild Study 3's vote_events.csv from the final export and saved proposal lists.

Run with Python 3.12. This file only uses the Python standard library.
    python scripts/rebuild_votes.py
    python scripts/rebuild_votes.py --check
    python scripts/rebuild_votes.py --check --trial T258
    python scripts/rebuild_votes.py --check --trial T242 --position 12
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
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


def closing_timeline(trial, tables=None, histories=None):
    """Align the closing captions with changes in the app. No outcome is used."""
    tables = tables or read(DATA / 'raw/empirica.json')
    history = (histories or read(DATA / 'raw/tajriba.json'))[trial]
    issues = read(ROOT / 'materials/payoff_inputs.json')['issues']
    _, versions = trial_data(tables, trial, history, issues)
    round_data, = [r for r in tables['round'] if r['trial'] == trial]
    if (history['nodeID'], history['gameID']) != (round_data['id'], round_data['gameID']):
        raise ValueError(f'Check the round and game for {trial}')
    people = {p['participantIdentifier']: p['roleName'][-1]
              for p in tables['player'] if p['gameID'] == history['gameID']}
    stage, = [s for s in tables['stage'] if s['gameID'] == history['gameID']
              and s['name'] == 'Time To Negotiate']
    events = []

    def add(when, source, text, ref='', proposal=''):
        events.append(dict(utc=when.isoformat(timespec='milliseconds'), source=source,
                           text=text, reference=ref, proposal=proposal))

    # Caption times are estimates. Keep every line in the excerpt, in order.
    # The caption clock and the app clock can differ. Never move a line to
    # make a reply coincide with a vote.
    with (DATA / 'closing_exchanges.csv').open(encoding='utf-8', newline='') as f:
        lines = [r for r in csv.DictReader(f) if r['trial'] == trial]
    if not lines:
        raise ValueError(f'No closing exchange for {trial}')
    base = datetime.fromisoformat(lines[0]['transcript_start_utc'])
    for number, line in enumerate(lines, start=int(lines[0]['caption'])):
        if (number != int(line['caption']) or people[line['participant']] != line['role']
                or datetime.fromisoformat(line['transcript_start_utc']) != base):
            raise ValueError(f'Check the caption sequence or speaker for {trial}')
        h, m, sec = line['start'].split(':')
        when = base + timedelta(hours=int(h), minutes=int(m), seconds=float(sec))
        add(when, line['role'], line['text'], f'caption {number}')
    first_line = events[0]['utc']

    # Use original proposal IDs. An offer can be left off one list and
    # appear again later. Always show the set of votes as it stood then.
    def device_time(value):
        return datetime.fromtimestamp(value / 1000, timezone.utc)

    previous, seen, stamps = {}, set(), set()
    for i, update in enumerate(history['updates']):
        when = datetime.fromisoformat(update['createdAt'])
        current = {}
        for key in update['proposalHistory']:
            offer = history['versions'][key]
            row = versions[key]
            pid, author = row['id'], row['proposer']
            ref = f'updates[{i}] / {key}'
            current[pid] = key
            if pid not in seen:
                seen.add(pid)
                add(device_time(offer['timestamp']), 'Offer',
                    f"{author} proposed {row['terms']}.", ref, pid)
            stamp = offer.get('agreedAt')
            if stamp and (pid, stamp) not in stamps:
                stamps.add((pid, stamp))
                add(device_time(stamp), 'App',
                    f"The app logged an agreement time for {author}’s offer.", ref, pid)
            if pid in previous and previous[pid] == key:
                continue
            # Name only those who voted. Include every vote shown together
            # on this proposal, even when a previous row already showed one.
            parts = []
            for value, answer in [('accept', 'yes'), ('reject', 'no')]:
                voters = [r for r in 'ABC' if row[r] == value]
                if voters:
                    who = 'A, B and C' if len(voters) == 3 else ' and '.join(voters)
                    parts.append(f'{who} voted {answer}')
            if parts:
                add(when, 'Votes', ' · '.join(parts), ref, pid)
        previous = current

    # Each row shows all votes on that offer at that point. A name can
    # recur without that participant voting again. Only distinguish offers
    # by time when the same person made more than one in this exchange.
    offered = {}
    for event in events:
        if event['source'] == 'Offer':
            offered[event['proposal']] = event['utc'][11:19]
    authors = {o['id']: o['proposer'] for o in versions.values()}
    shown = {e['proposal'] for e in events if e['source'] == 'Votes' and e['utc'] >= first_line}
    for event in events:
        if event['source'] != 'Votes' or event['utc'] < first_line:
            continue
        pid = event['proposal']
        author = authors[pid]
        label = f"{author}’s offer"
        if sum(authors[p] == author for p in shown) > 1:
            label += f" at {offered[pid]}"
        event['text'] = label + ' · ' + event['text']

    # An interruption may leave the end field empty. In that case show
    # the last stage submission, never the default time on a false flag.
    if stage['ended'] == 'true':
        add(datetime.fromisoformat(stage['endedLastChangedAt']), 'Task', 'Negotiation ended.')
    else:
        sent = {r['playerID']: datetime.fromisoformat(r['submitLastChangedAt'])
                for r in tables['playerStage'] if r['stageID'] == stage['id'] and r['submit'] == 'true'}
        if len(sent) == 3:
            add(max(sent.values()), 'Task', 'All three had submitted the negotiation stage.')

    return sorted((e for e in events if e['utc'] >= first_line), key=lambda e: e['utc'])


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
    if args.position is not None and not args.trial:
        parser.error('Specify --trial with --position.')
    count = rebuild_votes(check=args.check)
    print(f'{count} rows in data/vote_events.csv. ' +
          ('Exact match.' if args.check else 'Rebuilt from the saved proposal lists.'),
          file=sys.stderr if args.trial else sys.stdout)
    if args.trial and args.position is None:
        # The CSV includes a direct pointer into the data for every vote.
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        events = closing_timeline(args.trial)
        writer = csv.DictWriter(sys.stdout, fieldnames=events[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(events)
    elif args.trial:
        writer = csv.DictWriter(sys.stdout, lineterminator='\n', fieldnames=[
            'update', 'saved_s', 'version', 'id', 'terms', 'proposer', 'A', 'B', 'C'])
        writer.writeheader()
        writer.writerows(position_history(args.trial, args.position))
