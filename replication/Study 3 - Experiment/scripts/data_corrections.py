"""Study 3, Part 2. Compare the submitted terms and the saved votes.

Each call uses just one group's proposals, the roles that voted, and which
terms give everyone positive points. The caller passes neither the experimental
condition nor Empirica's agreement flag to the decision function. There are no
trial-specific overrides. Participant messages do not determine the outcome.
"""
from itertools import combinations


def terms(offer, issues):
    """Use the same issue order for all offers, even if a field was omitted."""
    # The app starts with every feature excluded. Empirica uses 0 for Include
    # and 1 for Exclude. Missing choices keep the app's initial value.
    choices = offer['options']
    if not set(choices).issubset(issues):
        raise ValueError('Unrecognised issue in an offer.')
    bits = ''.join(str(choices.get(name, 1)) for name in issues)
    if len(bits) != len(issues) or set(bits) - {'0', '1'}:
        raise ValueError('Each issue requires one binary choice.')
    return bits


def agreement_check(offers, journal, zone, duration):
    """Return one decision and its supporting evidence, without seeing the app result.

    offers: one row per proposal left in Empirica's final list for this group.
    journal: saved versions of votes on beneficial terms during the session.
    zone: nine-digit offers with a positive payoff for every role.
    duration: seconds from the start to the end of the negotiation, if it began.
    """
    def in_session(seconds):
        return duration is not None and 0 <= seconds <= duration

    # A proposal must be made while the group is negotiating. Its last vote
    # can reach the server later. A save time alone cannot establish when
    # the participant clicked. We report a separate check on late saves.
    submitted = [o for o in offers if o['terms'] in zone and in_session(o['proposed_s'])]
    saved = [e for e in journal if e['terms'] in zone and in_session(e['proposed_s'])]
    all_roles = set('ABC')
    if any(e['terms'] not in zone for e in journal):
        raise ValueError('Check the nine choices against the assigned payoff table.')

    # First try to reproduce agreement directly from the final proposal list.
    # An acceptance in initialVotes counts once per person, including the
    # proposer. A second confirmation screen is not part of this definition.
    complete = [o for o in submitted if o['yes'] == all_roles]
    full_saves = [e for e in saved if e['yes'] == all_roles]
    evidence = ''
    when = None
    ids = ''
    accepted = ''
    if complete:
        offer = complete[0]
        accepted, ids = offer['terms'], offer['proposal']
        evidence = 'Three acceptances in final proposal history'
        matching = [e['saved_s'] for e in full_saves if e['terms'] == accepted
                    and e['proposer'] == offer['proposer']
                    and abs(e['proposed_s'] - offer['proposed_s']) < .002]
        when = min(matching, default=None)

    # A later save may omit a proposal that had already received all three
    # votes. One earlier save showing all three together establishes this.
    # For example, the missing submission in T242 has the terms 111001100.
    elif full_saves:
        first = min(full_saves, key=lambda e: e['saved_s'])
        accepted, ids, when = first['terms'], first['proposal'], first['saved_s']
        evidence = 'Three acceptances together in an earlier save'

    # Two people may submit identical terms almost simultaneously. In that
    # case the app can divide the votes between two proposal IDs. Use the
    # earlier review's one-minute window for these overlapping proposals.
    # Both proposers must accept their own submission. One submission must
    # also be present in the final list. Each proposal is a distinct event.
    #
    # For T258, C accepted one copy and A and B accepted the other. The nine
    # decisions match exactly. Two successive revisions by the same proposer
    # do not establish this pattern. Never add votes across differing terms.
    else:
        for a, b in combinations(saved, 2):
            if a['terms'] != b['terms'] or a['proposal'] == b['proposal']:
                continue
            if a['proposer'] == b['proposer'] or a['yes'] | b['yes'] != all_roles:
                continue
            if any(row['proposer'] not in row['yes'] for row in (a, b)):
                continue
            if abs(a['saved_s'] - b['saved_s']) > 60:
                continue
            if not any(o['terms'] == a['terms'] and o['proposer'] == e['proposer']
                       and abs(o['proposed_s'] - e['proposed_s']) < .002
                       and e['yes'] == o['yes'] for e in (a, b) for o in submitted):
                continue
            accepted, ids = a['terms'], a['proposal'] + '+' + b['proposal']
            when = max(a['saved_s'], b['saved_s'])
            evidence = 'Three acceptances across two simultaneous copies of identical terms'
            break

    # The app can show a different outcome even for groups with three votes.
    # Keep a time flag for the sensitivity analysis, but keep the votes intact.
    largest = max((len(e['yes']) for e in submitted + saved), default=0)
    return dict(agreement=int(bool(accepted)), agreement_offer=accepted,
                votes_for_same_terms=3 if accepted else largest,
                final_list_unanimous=int(bool(complete)), proposal_ids=ids,
                vote_evidence=evidence or 'No verified unanimous acceptance of eligible terms',
                last_required_save_s=when, negotiation_duration_s=duration,
                late_save=int(when is not None and when > duration),
                zone_in_final_list=int(any(o['terms'] in zone for o in offers)),
                zone_in_event_log=int(bool(saved)))


def participation_checks(eligibility, previous):
    """Reconstruct selection without using outcomes or the condition labels."""
    # First identify groups with three eligible seats and evidence of role
    # access. Consider earlier visits only for groups passing that first check.
    candidate = eligibility.three_distinct_participants.eq(1) & eligibility.closed_or_interrupted.eq(1)
    candidate &= eligibility.role_access_count.eq(3)
    if not set(previous.trial) <= set(eligibility.loc[candidate, 'trial']):
        raise ValueError('Earlier visit outside the set reviewed for repeat participation.')

    # Apply the same individual test to pilots and previous main waves.
    # A person need not have belonged to a group with three participating
    # members. The evidence has to concern that specific returning person.
    formal = previous.earlier_offers_made.gt(0) | previous.earlier_responses_to_others.gt(0)
    if not formal.eq(previous.offer_or_response.eq(1)).all():
        raise ValueError('Check the counts of earlier proposals and responses.')
    qualifies = formal | previous.verified_sentence.eq(1)
    if not qualifies.eq(previous.exclude_group).all():
        raise ValueError('Earlier evidence and the documented exclusion disagree.')
    repeat = eligibility.trial.isin(previous.loc[qualifies, 'trial'])
    keep = candidate & ~repeat
    if not keep.eq(eligibility.decision.eq('Include')).all():
        raise ValueError('The eligibility list and the recomputed sample disagree.')
    return set(eligibility.loc[keep, 'trial'])
