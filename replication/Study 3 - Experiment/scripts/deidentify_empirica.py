"""De-identify each private Empirica export, then combine the eligible trials.

Supply consistent replacement IDs and a common time shift for all input ZIPs.
The export step leaves rows and their order intact. It replaces IDs and removes
personal text, media and device links, and fields carrying private server data.
Keep the original exports and the ID map in restricted storage.
"""
from collections import defaultdict
from datetime import datetime, timedelta
import csv
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile


JOIN_FIELDS = {'id', 'batchID', 'gameID', 'groupID', 'roundID', 'stageID', 'playerID',
               'lobbyTimerID', 'lobbyTimerGameID', 'timerID', 'forceQuitBy'}
STRUCTURED = {'heartbeat', 'quitLog', 'proposalHistory', 'treatment', 'roleScoresheet',
              'roleNarrative', 'urlParams', 'participantIdentifier'}
SAFE_FIELDS = {
    'batch': {'initialized', 'status'},
    'global': {'experimentOpen'},
    'game': {'actualPlayerCount', 'ended', 'forceQuit', 'roundIndex', 'start', 'started',
             'starting', 'status', 'treatmentName'},
    'player': {'audioEnabled', 'bonus', 'ended', 'hasSeenReadRoleModal', 'hasSeenWelcomeModal',
               'introDone', 'roleName', 'roleRP'},
    'playerGame': set(),
    'playerRound': set(),
    'playerStage': {'submit'},
    'round': {'agreementReached', 'ended', 'index', 'name', 'stageIndex', 'start'},
    'stage': {'duration', 'ended', 'index', 'initialized', 'name', 'start', 'started', 'status'},
}
COMPACT = (',', ':')
ROLE_NAMES = {'Party A', 'Party B', 'Party C'}
STAGE_NAMES = {'Read Negotiation Role', 'Ready To Negotiate', 'Time To Negotiate'}
VOTES = {'accept', 'reject', 'finalize', 'continue', 'cancel'}
STATUS = {'created', 'running', 'ended', 'terminated', 'starting', 'stopped', 'pending'}
BOOL = {'true', 'false', 'yes', 'no', '1', '0'}
NUMERIC = {'bonus', 'duration', 'actualPlayerCount', 'index', 'roundIndex', 'roleRP', 'stageIndex'}


def unpack(value, fallback):
    return json.loads(value) if value else fallback


def shift_time(value, milliseconds):
    if not value:
        return ''
    at = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return (at + timedelta(milliseconds=milliseconds)).isoformat().replace('+00:00', 'Z')


def read_export(archive_path):
    """Read standard Empirica tables with the source column order."""
    tables = {}
    csv.field_size_limit(max(csv.field_size_limit(), 20_000_000))
    with ZipFile(archive_path) as archive:
        for entry in archive.namelist():
            table = Path(entry).stem
            if table in SAFE_FIELDS and entry.endswith('.csv'):
                reader = csv.DictReader(io.StringIO(archive.read(entry).decode('utf-8-sig')))
                tables[table] = (reader.fieldnames, list(reader))
    return tables


def write_exports(exports, destination, aliases, participant_labels, shift_ms, issues, treatments):
    """Apply the same privacy changes to each export and retain its own tables."""
    unknown = {row[field] for export in exports.values() for _, rows in export.values()
               for row in rows for field in JOIN_FIELDS if row.get(field)} - aliases.keys()
    # IDs encode time, so assign the remaining aliases in random order.
    from random import SystemRandom
    rng = SystemRandom()
    extra = sorted(unknown)
    rng.shuffle(extra)
    aliases = {**aliases, **{source: f'A{i:06d}' for i, source in enumerate(extra, 1)}}

    offer_ids = defaultdict(set)
    for export in exports.values():
        for row in export.get('round', ([], []))[1]:
            offer_ids[row['id']].update(str(offer.get('id', ''))
                                       for offer in unpack(row.get('proposalHistory'), []))
    # Preserve the original ordering of offer IDs within a round for tied timestamps.
    offer_labels = {key: {value: f'O{i:04d}' for i, value in enumerate(sorted(ids))}
                    for key, ids in offer_ids.items()}

    def safe_payload(field, value, row):
        if field == 'participantIdentifier':
            return participant_labels[value.strip().lower()]
        if field == 'roleNarrative':
            return '[removed]'
        if field == 'urlParams':
            return '{"devKey":"[removed]"}' if unpack(value, {}).get('devKey') else '{}'
        parsed = unpack(value, {})
        if field == 'treatment':
            allowed = {'negotiateTime', 'prepTime', 'readyTime', 'playerCount'}
            return json.dumps({k: v for k, v in parsed.items() if k in allowed and type(v) in (int, float)}, separators=COMPACT)
        if field == 'roleScoresheet':
            scorecard = {}
            for issue, options in parsed.items():
                if issue not in issues or not isinstance(options, list):
                    continue
                scorecard[issue] = [{key: option[key] for key in ('option', 'score') if key in option}
                                    for option in options if option.get('option') in {'Include', 'Exclude'}
                                    and type(option.get('score')) in (int, float)]
            return json.dumps(scorecard or ({'removed': True} if parsed else {}), separators=COMPACT)
        if field == 'heartbeat':
            return json.dumps([at + shift_ms for at in parsed if type(at) in (float, int)], separators=COMPACT)
        if field == 'quitLog':
            return json.dumps([{'by': aliases[item['by']], 'event': item['event'],
                                'timestamp': item['timestamp'] + shift_ms} for item in parsed
                               if item.get('by') in aliases and item.get('event') in {'initiated', 'canceled'}
                               and type(item.get('timestamp')) in (int, float)], separators=COMPACT)
        offers = []
        for offer in parsed:
            choices = offer.get('options')
            item = {'id': offer_labels[row['id']][str(offer.get('id', ''))],
                    'submittedBy': aliases.get(offer.get('submittedBy'))}
            if isinstance(choices, dict) and set(choices) <= issues and all(str(v) in {'0', '1'} for v in choices.values()):
                item['options'] = choices
            for key in ('timestamp', 'agreedAt'):
                if type(offer.get(key)) in (int, float):
                    item[key] = offer[key] + shift_ms
                elif offer.get(key) is True:
                    item[key] = True
            for key in ('initialVotes', 'finalVotes'):
                if key in offer:
                    item[key] = {aliases[player]: vote for player, vote in (offer[key] or {}).items()
                                 if player in aliases and vote in VOTES}
            offers.append(item)
        return json.dumps(offers, separators=COMPACT)

    def scrub(field, value, row):
        if not value:
            return ''
        if field in JOIN_FIELDS:
            return aliases[value]
        if field.endswith('LastChangedAt'):
            return shift_time(value, shift_ms)
        if field in STRUCTURED:
            return safe_payload(field, value, row)
        if field == 'treatmentName':
            return value if value in treatments else ''
        if field == 'roleName':
            return value if value in ROLE_NAMES else ''
        if field == 'name':
            return value if value in STAGE_NAMES else ''
        if field in NUMERIC:
            return value if re.fullmatch(r'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', value) else ''
        return value if value.lower() in BOOL | STATUS else ''

    for name, export in exports.items():
        folder = Path(destination) / name
        folder.mkdir(parents=True, exist_ok=True)
        for table, (header, rows) in export.items():
            allowed = JOIN_FIELDS | SAFE_FIELDS[table]
            if table in {'game', 'player', 'round'}:
                allowed |= STRUCTURED
            fields = [field for field in header if field.removesuffix('LastChangedAt') in allowed]
            with (folder / f'{table}.csv').open('w', encoding='utf-8', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=fields, lineterminator='\n')
                writer.writeheader()
                writer.writerows({field: scrub(field, row[field], row) for field in fields} for row in rows)


def combine_for_release(folders, eligible, destination):
    """Combine the de-identified tables before publishing the study.

    This step requires the original exports after the privacy edits above.
    The public replication begins with its output. Supply folders in time
    order and the set of eligible group IDs from the eligibility review.
    """
    names = ('game', 'player', 'playerGame', 'round', 'playerRound',
             'stage', 'playerStage', 'batch')
    merged = {name: {} for name in names}
    for folder in folders:
        for name in names:
            path = Path(folder) / (name + '.csv')
            if not path.exists():
                continue
            with path.open(encoding='utf-8-sig', newline='') as stream:
                # A later download can include votes missing from an earlier one.
                # Matching by ID also preserves separate proposals with equal terms.
                for row in csv.DictReader(stream):
                    merged[name][row['id']] = row

    players = {r['playerID'] for r in merged['playerGame'].values() if r['gameID'] in eligible}
    batches = {merged['game'][key]['batchID'] for key in eligible}
    keys = {'game': eligible, 'player': players, 'batch': batches}
    included = {}
    for name in names:
        rows = []
        for key, row in sorted(merged[name].items()):
            keep = key in keys[name] if name in keys else row.get('gameID') in eligible
            if not keep:
                continue
            # Expand nested JSON into lists and dictionaries for direct inspection.
            # Retain the original field names and empty scalar fields.
            for field in ('proposalHistory', 'heartbeat', 'quitLog', 'roleScoresheet',
                          'treatment', 'urlParams'):
                if field in row:
                    row[field] = unpack(row[field], [] if field in ('proposalHistory', 'heartbeat', 'quitLog') else {})
            rows.append(row)
        included[name] = rows
    if {r['id'] for r in included['game']} != set(eligible):
        raise ValueError('Missing eligible trial in the original downloads.')
    Path(destination).write_text(json.dumps(included, ensure_ascii=False, indent=2) + '\n',
                                 encoding='utf-8', newline='\n')
