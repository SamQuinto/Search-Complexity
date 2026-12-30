"""Prepare the two Study 3 JSON files from the private Empirica downloads.

The notebook starts with the resulting files. This step documents how we made
them. It requires the original exports, server logs and private Prolific lookup.
Only the Prolific identifier gets a replacement code. All Empirica identifiers
and event times in the study data retain their original values.
"""
import csv
import io
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

# Keep the fields used for replication, with their original change times.
# Never export names, meeting links, credentials, device IDs or private notes.
# A role description is only needed as evidence that the materials were present.
FIELDS = {
    'game': 'actualPlayerCount batchID ended forceQuit forceQuitBy groupID lobbyTimerID quitLog '
            'roundIndex stageID start starting status treatment treatmentName',
    'player': 'audioEnabled batchID bonus ended gameID hasSeenReadRoleModal hasSeenWelcomeModal '
              'heartbeat introDone lobbyTimerGameID lobbyTimerID participantIdentifier roleName '
              'roleNarrative roleRP roleScoresheet treatment urlParams',
    'playerGame': 'batchID gameID playerID',
    'round': 'agreementReached batchID ended gameID index name proposalHistory stageIndex start',
    'playerRound': 'batchID gameID playerID roundID',
    'stage': 'batchID duration ended gameID index initialized name roundID start started status timerID',
    'playerStage': 'batchID gameID playerID roundID stageID submit',
    'batch': 'initialized status',
}


def proposal(offer):
    # The export also contains a display name. submittedBy already identifies
    # the proposer by Empirica player ID. Keep missing choices as they were.
    fields = ('id', 'submittedBy', 'timestamp', 'options', 'agreedAt', 'initialVotes', 'finalVotes')
    return {key: offer[key] for key in fields if key in offer}


def prepare_row(table, row, labels):
    columns = FIELDS[table].split()
    out = {'id': row['id']}
    for field in columns:
        value = row.get(field, '')
        if field == 'participantIdentifier':
            # Reuse the same S code for every visit by this Prolific account.
            value = labels[value.strip().lower()]
            if not re.fullmatch(r'S[0-9]+', value):
                raise ValueError('Expected an anonymous participant code.')
        elif field == 'roleNarrative':
            value = '[removed]' if value else ''
        elif field == 'urlParams':
            value = {}  # The entry link can contain another copy of the Prolific ID.
        elif field == 'treatment':
            config = json.loads(value or '{}')
            keys = ('negotiateTime', 'prepTime', 'readyTime', 'playerCount')
            value = {k: config[k] for k in keys if k in config}
        elif field == 'roleScoresheet':
            value = {issue: [dict(option=x['option'], score=x['score']) for x in choices]
                     for issue, choices in json.loads(value or '{}').items()}
        elif field == 'heartbeat':
            # Empirica interleaves time stamps and actions, including proposal IDs.
            value = json.loads(value or '[]')
        elif field == 'quitLog':
            value = [{k: e[k] for k in ('by', 'event', 'timestamp')}
                     for e in json.loads(value or '[]')]
        elif field == 'proposalHistory':
            value = [proposal(o) for o in json.loads(value or '[]')]
        out[field] = value
        when = field + 'LastChangedAt'
        if when in row:
            out[when] = row[when]
    return out


def prepare(exports, journals, eligibility, labels, destination):
    """Supply the included ZIPs in download order, log paths and private label map.

    eligibility is the path to eligibility.csv. Its trial column preserves the
    group labels used throughout the paper. These labels carry no outcome data.
    """
    csv.field_size_limit(max(csv.field_size_limit(), 30_000_000))
    with Path(eligibility).open(encoding='utf-8-sig', newline='') as f:
        trials = {r['gameID']: r['trial'] for r in csv.DictReader(f) if r['decision'] == 'Include'}
    if len(set(trials.values())) != len(trials):
        raise ValueError('A group label refers to more than one Empirica game.')

    # Each export can repeat games in earlier downloads. Keep the last copy
    # of each row. Two different proposal IDs can describe the same choices.
    tables = {name: {} for name in FIELDS}
    for path in exports:
        with ZipFile(path) as archive:
            for name in tables:
                # Some waves did not write the playerRound table.
                if name + '.csv' not in archive.namelist():
                    continue
                with archive.open(name + '.csv') as stream:
                    for row in csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig')):
                        tables[name][row['id']] = row

    players = {r['playerID'] for r in tables['playerGame'].values() if r['gameID'] in trials}
    batches = {tables['game'][gid]['batchID'] for gid in trials}
    keep = {'game': trials, 'player': players, 'batch': batches}
    result = {name: [] for name in FIELDS}
    for name, rows in tables.items():
        for key, row in rows.items():
            gid = key if name == 'game' else row.get('gameID')
            if not (key in keep[name] if name in keep else gid in trials):
                continue
            item = prepare_row(name, row, labels)
            if name != 'batch':
                item['trial'] = trials[gid]
            result[name].append(item)
        result[name].sort(key=lambda row: (row.get('trial', ''), row['id']))

    # A proposalHistory update contains the whole list. Keep every distinct
    # save so a later write cannot erase evidence of an earlier vote.
    rounds = {r['id']: r for r in result['round']}
    if sorted(r['gameID'] for r in rounds.values()) != sorted(trials):
        raise ValueError('Expected one round per eligible game.')
    saves = defaultdict(dict)
    for path in journals:
        with Path(path).open('rb') as f:
            for line in f:
                if b'"proposalHistory"' not in line:
                    continue
                event = json.loads(line).get('obj', {})
                rid = event.get('nodeID')
                if rid not in rounds or event.get('key') != 'proposalHistory':
                    continue
                stamp = event['createdAt']
                offers = [proposal(x) for x in json.loads(event['val'] or '[]')]
                if saves[rid].setdefault(stamp, offers) != offers:
                    raise ValueError(f'Two different saves at {stamp} in {rid}.')

    histories = {}
    for rid, row in rounds.items():
        # V1, V2, ... identify versions within one round. The id inside each
        # version is the original proposal ID, even if a vote later changes.
        seen, versions, updates = {}, {}, []
        for stamp, offers in sorted(saves[rid].items(), key=lambda p: datetime.fromisoformat(p[0])):
            sequence = []
            for offer in offers:
                signature = json.dumps(offer, sort_keys=True)
                ref = seen.setdefault(signature, f'V{len(seen) + 1}')
                versions[ref] = offer
                sequence.append(ref)
            updates.append(dict(createdAt=stamp, proposalHistory=sequence))
        last = updates[-1]['proposalHistory'] if updates else []
        if [versions[v] for v in last] != row['proposalHistory']:
            raise ValueError(f'Last server save differs from the export for {rid}.')
        histories[row['trial']] = dict(gameID=row['gameID'], nodeID=rid,
                                      versions=versions, updates=updates)

    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in [('empirica', result), ('tajriba', histories)]:
        text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
        if re.search(r'(?<![A-Za-z0-9])[0-9a-fA-F]{24}(?![A-Za-z0-9])|https?://', text):
            raise ValueError('Check for a participant identifier or URL before release.')
        (destination / (name + '.json')).write_text(text + '\n', encoding='utf-8', newline='\n')
