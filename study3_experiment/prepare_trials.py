"""Convert the released Empirica projection to one CSV row per trial."""

import argparse
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / 'data/empirica_deidentified.json'
REVIEW_CODES = {
    'proposal_history_overwritten', 'overlapping_equivalent_offers',
    'unanimous_acceptance_and_stage_submissions',
}
FLAGS = ('assigned_three', 'distinct_participants', 'prior_exposure', 'finished', 'interrupted')
COUNTS = ('role_materials_opened', 'prep_checkin_only', 'negotiating_members')
COLUMNS = ('trial', 'condition', *FLAGS, *COUNTS, 'app_agreement', 'outcome_review',
           'agreement_offer', 'recovered_offer', 'proposal_history')


def write_rows(path, rows):
    with Path(path).open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def prepare_trials(source, destination, n_issues):
    data = json.loads(Path(source).read_text(encoding='utf-8'))
    if set(data) != {'schema_version', 'trials'} or data['schema_version'] != 1:
        raise ValueError('Unknown Empirica projection schema.')
    trials = []
    seen = set()
    pattern = re.compile(f'[01]{{{n_issues}}}')
    for row in data['trials']:
        if (set(row) != set(COLUMNS) or not re.fullmatch(r'T[0-9]{3}', row['trial'])
                or row['trial'] in seen or row['condition'] not in {'low', 'high'}):
            raise ValueError('Unexpected trial fields, repeated ID or unknown condition.')
        seen.add(row['trial'])
        if any(type(row[key]) is not bool for key in FLAGS):
            raise ValueError('Expected boolean eligibility evidence.')
        if any(type(row[key]) is not int or not 0 <= row[key] <= 3 for key in COUNTS):
            raise ValueError('Expected participant evidence counts from zero through three.')
        if row['role_materials_opened'] + row['prep_checkin_only'] > 3:
            raise ValueError('The preparation evidence counts overlap.')
        if row['app_agreement'] is not None and type(row['app_agreement']) is not bool:
            raise ValueError('Expected a boolean or missing app outcome.')
        if row['outcome_review'] is not None and row['outcome_review'] not in REVIEW_CODES:
            raise ValueError('Unknown outcome review code.')
        if row['outcome_review'] and (row['app_agreement'] or row['interrupted']):
            raise ValueError('Conflicting app and review evidence.')
        if not isinstance(row['proposal_history'], list):
            raise ValueError('Expected a list of packages in submission order.')
        packages = row['proposal_history'] + [row[key] for key in ('agreement_offer', 'recovered_offer') if row[key] is not None]
        if any(not isinstance(offer, str) or not pattern.fullmatch(offer) for offer in packages):
            raise ValueError('Every package must be a fixed-width bitstring.')
        if row['recovered_offer'] and row['recovered_offer'] != row['agreement_offer']:
            raise ValueError('Reviewed package differs from the corrected settlement.')
        trials.append({**{key: row[key] for key in COLUMNS}, 'proposal_history': ','.join(row['proposal_history'])})
    write_rows(destination, trials)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    from .score_offers import MATERIALS
    issues = json.loads(MATERIALS.read_text(encoding='utf-8'))['issues']
    prepare_trials(RAW, args.output, len(issues))
