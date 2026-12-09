"""Apply the same agreement-recovery rule to evidence from either condition."""

import json
from pathlib import Path


EVIDENCE = Path(__file__).parents[1] / 'data/agreement_review_evidence.json'
ROLES = {1, 2, 3}


def load_evidence(source):
    data = json.loads(Path(source).read_text(encoding='utf-8'))
    if data['schema_version'] != 2:
        raise ValueError('Unknown agreement-review evidence schema.')
    by_trial = {item['trial']: item for item in data['cases']}
    if len(by_trial) != len(data['cases']):
        raise ValueError('Duplicate evidence for a trial.')
    return by_trial


def review(evidence, *, in_zone, app_outcome_missing):
    """Return a recovery code, the reason, and the number of timely voters.

    Use the saved Empirica events and the package's zone membership, which is
    calculated separately from the assigned role payoffs.
    """
    timely_snapshots = [item for item in evidence['acceptance_snapshots'] if item['timely']]
    snapshots = [(item['offer'], set(item['roles'])) for item in timely_snapshots]
    timely_roles = set().union(*(roles for _, roles in snapshots))
    timely_count = len(timely_roles)
    if not in_zone:
        return '', 'Package outside the bargaining zone', timely_count
    if timely_roles != ROLES:
        return '', 'Fewer than three timely acceptances', timely_count
    if evidence['opposing_action']:
        return '', 'Saved rejection or decision to continue', timely_count

    # Compare the unanimous journal state with the final offer history.
    retained = evidence['recorded_offer']
    unanimous_versions = {offer for offer, roles in snapshots if roles == ROLES}
    if unanimous_versions and retained is None:
        return 'proposal_history_overwritten', 'Unanimous offer overwritten', timely_count
    if (retained in unanimous_versions and app_outcome_missing
            and evidence['automatic_agreement_marker'] and evidence['timely_stage_submissions'] == 3):
        return 'unanimous_acceptance_and_stage_submissions', 'Agreement saved with three stage submissions', timely_count

    # The journal groups these saved states by exact package. The recorded
    # acceptance states must fall within the audit's 60-second window.
    by_offer = {offer: set().union(*(roles for key, roles in snapshots if key == offer))
                for offer, _ in snapshots}
    if len(by_offer) >= 2 and retained in by_offer and all(roles != ROLES for roles in by_offer.values()):
        times = [item['saved_seconds_from_deadline'] for item in timely_snapshots]
        if max(times) - min(times) <= 60:
            return 'overlapping_equivalent_offers', 'Votes split across identical offers', timely_count
    return '', 'Insufficient evidence in the saved votes', timely_count
