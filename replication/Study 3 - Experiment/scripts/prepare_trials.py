"""Save one group per CSV row with the saved offers in order."""

import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
FLAGS = ('assigned_three', 'distinct_participants', 'prior_exposure', 'finished', 'interrupted')
COUNTS = ('role_materials_opened', 'prep_checkin_only', 'negotiating_members')
COLUMNS = ('trial', 'condition', *FLAGS, *COUNTS, 'app_agreement', 'outcome_review',
           'agreement_offer', 'recovered_offer', 'proposal_history')


def write_rows(path, rows, fields=None):
    with Path(path).open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fields or list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def write_trial_rows(path, groups):
    rows = [{**group, 'proposal_history': ','.join(group['proposal_history'])} for group in groups]
    write_rows(path, rows, COLUMNS)
