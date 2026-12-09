"""Encode agreement from votes before comparing with the app's outcome."""
from pathlib import Path

from .prepare_experiment import by_group, offer_code, yes


VOTE_TIMING = Path(__file__).resolve().parents[1] / 'data/vote_timing_evidence.json'


def negotiation_window(game, stages, interruption):
    """Use the recorded start and end of the negotiation to time the offer."""
    live = next((stage for stage in stages if stage['name'] == 'Time To Negotiate'), {})
    start = live.get('startedLastChangedAt') if yes(live.get('started')) else None
    if start is None:
        return None, None
    endings = [live.get('endedLastChangedAt'), game.get('endedLastChangedAt'), interruption]
    if yes(game.get('forceQuit')):
        endings.append(game.get('forceQuitLastChangedAt'))
    return start, min((t for t in endings if t is not None and t >= start), default=None)


def latest_export_votes(round_row, roster, issues, start, end):
    """Read the votes for proposals made during the recorded negotiation."""
    saved = round_row.get('proposalHistoryLastChangedAt')
    return [dict(offer=code,
                 acceptances=sum(offer['initialVotes'].get(pid) == 'accept' for pid in roster),
                 proposed_while_open=bool(start is not None and end is not None and start <= offer['timestamp'] <= end),
                 seconds_after_close=(saved - end) / 1000 if saved is not None and end is not None else None,
                 source='Saved offer history')
            for offer in round_row.get('proposalHistory', [])
            if offer.get('timestamp') is not None and offer['submittedBy'] in roster
            and (code := offer_code(offer, issues)) is not None]


def reviewed_votes(case):
    """Reassemble the saved votes on one set of terms for cases with event evidence."""
    snapshots = case['acceptance_snapshots']
    distinct_offers = {item['offer'] for item in snapshots}
    max_same_offer = max((len(item['roles']) for item in snapshots), default=0)
    times = [item['saved_seconds_from_deadline'] for item in snapshots]
    voters = {role for item in snapshots for role in item['roles']}
    split = len(distinct_offers) > 1 and len(voters) == 3 and max_same_offer < 3 and max(times) - min(times) <= 60
    timely_quorum = any(item['timely'] and len(item['roles']) == 3 for item in snapshots)
    proposed_during_session = timely_quorum or (split and all(item['timely'] for item in snapshots))
    if split:
        source, acceptances = 'Votes on two offers with identical terms', len(voters)
    else:
        source = ('Vote history recovered an offer missing from the final list' if case['recorded_offer'] is None
                  else 'Saved vote events')
        acceptances = max_same_offer
    return dict(offer=case['package'], acceptances=acceptances, proposed_while_open=proposed_during_session,
                seconds_after_close=None, source=source)


def vote_inputs(tables, assignments, spaces, issues, timing, cases, eligibility_evidence):
    """Join the evidence to each group's payoff table and retain only facts needed for scoring."""
    rounds, stages, links = (by_group(tables[name]) for name in ('round', 'stage', 'playerGame'))
    games = {row['id']: row for row in tables['game']}
    reviews = {row['trial']: row for row in cases}
    interruptions = {row['group']: row['interruption_time'] for row in eligibility_evidence}
    for group, assignment in assignments.items():
        zone = spaces[assignment][2]
        start, end = negotiation_window(games[group], stages[group], interruptions.get(group))
        archived = timing.get(group, ())
        reviewed = reviewed_votes(reviews[group]) if group in reviews else None
        if len(rounds[group]) == 1:
            roster = {row['playerID'] for row in links[group]}
            exported = latest_export_votes(rounds[group][0], roster, issues, start, end)
        else:
            exported = []
        # The export supplies the proposal time. The event log can establish the votes.
        live_terms = {row['offer'] for row in exported if row['proposed_while_open']}
        archived_by_terms = {row['offer']: row for row in archived}
        close_offset = (end - (start + float(next(s['duration'] for s in stages[group]
                          if s['name'] == 'Time To Negotiate')) * 1000)) / 1000 if start is not None and end is not None else None
        historical = []
        for row in archived:
            offset = row['saved_seconds_from_deadline']
            # For events saved after the earlier limit, the scheduled time is the origin.
            after_close = offset - max(0, close_offset) if offset is not None and close_offset is not None else None
            historical.append(dict(offer=row['offer'], acceptances=row['acceptances'],
                                   proposed_while_open=row['offer'] in live_terms or row['within_window'],
                                   seconds_after_close=after_close,
                                   source='Timestamped vote events'))
        if reviewed:
            match = next((row for row in historical if row['offer'] == reviewed['offer']), None)
            # The earlier journal review can also establish when a missing offer existed.
            reviewed['proposed_while_open'] |= reviewed['offer'] in live_terms
            if match is not None:
                reviewed['seconds_after_close'] = match['seconds_after_close']
            historical = [row for row in historical if row['offer'] != reviewed['offer']]
        detailed_terms = set(archived_by_terms) | ({reviewed['offer']} if reviewed else set())
        evidence = ([reviewed] if reviewed else []) + historical + [row for row in exported if row['offer'] not in detailed_terms]
        yield group, [dict(row, positive_for_everyone=int(row['offer'], 2) in zone) for row in evidence]


def score_votes(inputs):
    """Count unanimous acceptance of an offer made during the task that benefits everyone."""
    decisions = []
    for group, offers in inputs:
        unanimous = [offer for offer in offers if offer['positive_for_everyone'] and offer['acceptances'] == 3]
        qualifying = [offer for offer in unanimous if offer['proposed_while_open']]
        evidence = next(iter(qualifying or unanimous or offers), {})
        if qualifying and (evidence.get('seconds_after_close') or 0) > 0:
            reason = 'Offer made during negotiation, last acceptance saved after it closed'
        elif qualifying:
            reason = evidence['source']
        else:
            reason = 'Saved votes do not establish acceptance of a qualifying offer made during negotiation'
        decisions.append(dict(trial=group, vote_agreement=bool(qualifying),
                              acceptances=evidence.get('acceptances', 0),
                              vote_agreement_offer=evidence['offer'] if qualifying else '',
                              seconds_after_close=evidence['seconds_after_close']
                              if (evidence.get('seconds_after_close') or 0) > 0 else None,
                              vote_evidence=reason))
    return decisions


def app_decisions(tables, groups):
    """Read the app outcome only after the vote decisions have been made."""
    rounds = by_group(tables['round'])
    return {group: any(yes(row.get('agreementReached')) for row in rounds[group]) for group in groups}
