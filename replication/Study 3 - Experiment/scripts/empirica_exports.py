"""Combine the saved Empirica exports and assemble the inputs for the group data."""
import csv
from datetime import datetime
import json
from pathlib import Path


TABLES = ('game', 'player', 'playerGame', 'round', 'stage', 'playerStage')


def read_folder(folder):
    """Read each Empirica table in a dated folder."""
    tables = {}
    for name in TABLES:
        path = folder / f'{name}.csv'
        if path.is_file():
            with path.open(encoding='utf-8', newline='') as file:
                tables[name] = list(csv.DictReader(file))
        else:
            tables[name] = []
    return tables


def combine_exports(raw, manifest):
    """Keep the last saved version of each row across overlapping exports."""
    merged = {table: {} for table in TABLES}
    omitted = set()
    counts = []
    for export in manifest['exports']:
        folder, use = export['folder'], export['use']
        tables = read_folder(Path(raw) / folder)
        counts.append({'Export (UTC)': folder, 'Group rows in export': len(tables['game']),
                       'Use': {'include': 'Collection', 'closeout': 'Final download',
                               'exclude': 'Excluded during collection'}[use]})
        if use == 'exclude':
            omitted.update(row['id'] for row in tables['game'])
            continue
        if use == 'closeout':
            # If an included backup already contained a group, retain the group.
            omitted.difference_update(merged['game'])
        for table, rows in tables.items():
            merged[table].update((row['id'], row) for row in rows)
    for group in omitted:
        merged['game'].pop(group, None)
    return {table: list(rows.values()) for table, rows in merged.items()}, counts


def milliseconds(value):
    return datetime.fromisoformat(value).timestamp() * 1000 if value else None


def read_json_field(row, field, fallback):
    return json.loads(row[field]) if row.get(field) else fallback


def prepare_tables(tables, manifest):
    """Select Study 3 sessions and unpack CSV fields used by the analysis."""
    cutoff = datetime.fromisoformat(manifest['experiment_start'])
    treatments = manifest['treatments']
    games = [row for row in tables['game'] if row.get('treatmentName') in treatments
             and row.get('startLastChangedAt') and datetime.fromisoformat(row['startLastChangedAt']) >= cutoff]
    game_ids = {row['id'] for row in games}
    links = [row for row in tables['playerGame'] if row['gameID'] in game_ids]
    player_ids = {row['playerID'] for row in links}
    players = [row for row in tables['player'] if row['id'] in player_ids]
    rounds = [row for row in tables['round'] if row['gameID'] in game_ids]
    stages = [row for row in tables['stage'] if row['gameID'] in game_ids]
    stage_ids = {row['id'] for row in stages}
    submissions = [row for row in tables['playerStage'] if row['stageID'] in stage_ids
                   and row['playerID'] in player_ids]

    for game in games:
        game['condition'] = treatments[game['treatmentName']]
        game['quitLog'] = [event for event in read_json_field(game, 'quitLog', [])
                           if event['event'] == 'initiated']
    for player in players:
        subject = player.get('participantIdentifier')
        player['participantIdentifier'] = subject or None
        player['studyIDFormat'] = bool(subject and subject.startswith('S'))
        player['developerLink'] = bool(read_json_field(player, 'urlParams', {}).get('devKey'))
        player['roleMaterialsPresent'] = bool(read_json_field(player, 'roleScoresheet', {}) and player.get('roleNarrative'))
        player['heartbeat'] = read_json_field(player, 'heartbeat', [])
    for round_row in rounds:
        offers = read_json_field(round_row, 'proposalHistory', [])
        for offer in offers:
            for field, fallback in (('initialVotes', {}), ('finalVotes', {}), ('options', None), ('timestamp', None)):
                offer.setdefault(field, fallback)
        round_row['proposalHistory'] = offers

    prepared = dict(game=games, player=players, playerGame=links, round=rounds,
                    stage=stages, playerStage=submissions)
    for rows in prepared.values():
        for row in rows:
            for name in row:
                if name.endswith('LastChangedAt'):
                    row[name] = milliseconds(row[name])
    return prepared
