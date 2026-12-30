"""Run Study 3 from any directory with Python 3.12.

    python scripts/replicate.py
    python scripts/replicate.py --rebuild-design

The second command also regenerates the 10,000 negotiation structures and
repeats the simulations. Both commands rebuild the experimental data, audit
the votes, print the main results table and save the results shown in the notebook.
The notebook includes the same calculations and shows the figure and detailed tables.
Either version runs on its own with the supplied study folder.
"""
import argparse
from itertools import combinations
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

# Resolve paths from this file. No OneDrive path, internet connection,
# credentials or running experiment is needed to reproduce the results.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.design import build_treatments, rank_dashboard_pairs, rebuild_design, winning_pair
from scripts.score_offers import payoff_spaces


DATA = ROOT / 'data'
PROCESSED = DATA / 'processed'
MATERIALS = ROOT / 'materials'
OUTPUT = ROOT / 'outputs'
CONDITIONS = {'3-party-easy': 'low', '3-party-hard': 'high'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, lineterminator='\n')


# 1.1. Read the saved scores or regenerate the negotiation structures.
def design_scores(regenerate=False):
    # The full run is slower because it repeats the simulations. The default
    # run starts from the included scores. If they are missing, rebuild them.
    required = ('design_pool_scores.csv', 'bonus_scaling_checks.csv', 'design_shortlist.csv',
                'design_model_replay.csv', 'bonus_scaling_simulations.csv')
    if regenerate or any(not (OUTPUT / f).exists() for f in required):
        rebuild_design(MATERIALS, OUTPUT)
    return pd.read_csv(OUTPUT / 'design_pool_scores.csv')


# 1.2. Select the pair and reconstruct the two payoff tables.
def choose_design(pool):
    # Rank pairs by the smallest predicted difference over three comparisons.
    # Do this before loading any participant outcomes.
    ranking = rank_dashboard_pairs(MATERIALS / 'design_pair_candidates.csv', pool)
    selected = winning_pair(ranking)
    design = read(MATERIALS / 'design_inputs.json')
    if selected != design['selected']:
        raise ValueError('The selected pair differs from the one used in the experiment.')
    return ranking, {**design, 'selected': selected}


def make_payoffs(design):
    # A party's nine point values determine what they earn on each offer.
    # Score all 2^9 possibilities independently under both payoff tables.
    # Comparing integers would lose leading zeroes, so retain nine digits.
    path = build_treatments(design, MATERIALS, OUTPUT / 'design',
                            read(MATERIALS / 'payoff_inputs.json'))
    size, spaces = payoff_spaces(path)
    payoffs, geometry = [], []
    for condition, (amounts, votes, zone, reachable, _) in spaces.items():
        geometry.append(dict(condition=condition, possible_offers=len(amounts),
                             zone_size=len(zone), zone_share=len(zone)/len(amounts),
                             reachable=len(reachable), search_complexity=1-len(reachable)/len(amounts)))
        for i, (a, b, c) in enumerate(amounts):
            payoffs.append(dict(condition=condition, proposal=f'{i:0{size}b}', party_a=a,
                                party_b=b, party_c=c, joint_points=a+b+c, possible_votes=votes[i],
                                in_bargaining_zone=int(i in zone), has_improving_path=int(i in reachable)))
    save(pd.DataFrame(payoffs), PROCESSED / 'joint_payoffs.csv')
    save(pd.DataFrame(geometry), PROCESSED / 'geometry.csv')
    return read(path), {key: {f'{i:0{size}b}' for i in v[2]} for key, v in spaces.items()}


# 2.1. Decide who enters the ITT sample and check the Empirica data.
def participation_checks(eligibility, previous):
    """Reconstruct selection without using outcomes or the condition labels."""
    # First identify groups with three eligible seats and evidence of role
    # access. Consider earlier visits only for groups passing that first check.
    candidate = eligibility.three_distinct_participants.eq(1) & eligibility.closed_or_interrupted.eq(1)
    candidate &= eligibility.role_access_count.eq(3)
    if not set(previous.trial) <= set(eligibility.loc[candidate, 'trial']):
        raise ValueError('Earlier visit outside the set reviewed for repeat participation.')

    # Earlier pilot participation ruled out recruitment. We extended this to
    # earlier main waves. We decided how to interpret participation after
    # collection, using the individual behaviour specified for the target.
    # A previous role opening or browser check-in is insufficient on its own.
    # A person need not have belonged to a group with three participating
    # members. The evidence has to concern that specific returning person.
    made_offer = previous.earlier_offers_made.gt(0)
    responded = previous.earlier_responses_to_others.gt(0)
    formal = made_offer | responded
    if not formal.eq(previous.offer_or_response.eq(1)).all():
        raise ValueError('Check the counts of earlier proposals and responses.')
    qualifies = formal | previous.verified_sentence.eq(1)
    if not qualifies.eq(previous.exclude_group).all():
        raise ValueError('Earlier evidence and the documented exclusion disagree.')
    # Exclude the later group if any one of its members qualified earlier.
    # Test the saved labels against the evidence before checking the JSON.
    repeat = eligibility.trial.isin(previous.loc[qualifies, 'trial'])
    keep = candidate & ~repeat
    if not keep.eq(eligibility.decision.eq('Include')).all():
        raise ValueError('The eligibility list and the recomputed sample disagree.')
    return set(eligibility.loc[keep, 'trial'])


def load_inputs():
    tables = read(DATA / 'raw/empirica.json')
    # One row in the screening file per main-study game after deduplication.
    # A separate file lets readers inspect earlier visits without Prolific IDs.
    eligibility = pd.read_csv(DATA / 'eligibility.csv')
    previous = pd.read_csv(DATA / 'prior_exposure.csv', keep_default_na=False)
    if eligibility.trial.duplicated().any():
        raise ValueError('Duplicate group in the eligibility file.')
    keep = participation_checks(eligibility, previous)
    for name, rows in tables.items():
        if len({r['id'] for r in rows}) != len(rows):
            raise ValueError(f'Duplicate ID in {name}.')
    # T268 is a short label for a game, never a replacement for its ID.
    # Require the same one-to-one pairing in the eligibility file and JSON.
    expected = eligibility.set_index('trial').gameID.to_dict()
    games = {r['trial']: r['id'] for r in tables['game']}
    if (len(games) != len(tables['game']) or set(games) != keep or
            any(games[t] != expected[t] for t in keep)):
        raise ValueError('Check the game IDs against the eligibility file.')
    for table in ('round', 'stage', 'player', 'playerGame', 'playerStage', 'playerRound'):
        if any(games[r['trial']] != r['gameID'] for r in tables[table]):
            raise ValueError(f'Game ID and group label disagree in {table}.')
    arms = eligibility.set_index('trial').condition.to_dict()
    if any(arms[r['trial']] != CONDITIONS[r['treatmentName']] for r in tables['game']):
        raise ValueError('Check the experimental condition in the screening file.')
    return tables, eligibility, previous


# 2.2.1. Locate the negotiation in time and read the submitted offers.
def by_game(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row['gameID']].append(row)
    return groups


def clock(text):
    # Empirica saves stage times as dates and proposals as milliseconds.
    return datetime.fromisoformat(text).timestamp() * 1000 if text else None


def read_window(game, stages, submissions, interruption):
    # A field's last change can be its initial creation with value false.
    # Only use a timestamp as an end if the corresponding flag is true.
    live, = [s for s in stages if s['name'] == 'Time To Negotiate']
    if live['started'] != 'true':
        return None, None
    start = clock(live['startedLastChangedAt'])
    ends = [clock(row[key + 'LastChangedAt']) for row, key in
            ((live, 'ended'), (game, 'ended'), (game, 'forceQuit')) if row[key] == 'true']
    if pd.notna(interruption):
        ends.append(interruption)
        # When the server stopped after all three had submitted their stage,
        # the last submission supplies the earlier, observed end of their task.
        done = {s['playerID']: clock(s['submitLastChangedAt']) for s in submissions
                if s['stageID'] == live['id'] and s['submit'] == 'true'}
        if len(done) == 3:
            ends.append(max(done.values()))
    return start, min(t for t in ends if t is not None and t >= start)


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


def offer_history(history, roles, points, start, end):
    # Work in the order proposals arrived. A repeat vote on the same proposal
    # cannot count a participant twice because we use a set of player IDs.
    actors, offers = set(), []
    history = sorted(history, key=lambda o: (o['timestamp'], o['id']))
    for offer in history:
        author = offer['submittedBy']
        # Task activity requires an offer or explicit response during
        # negotiation. Passive browser updates do not meet that test.
        if start is not None and start <= offer['timestamp'] <= end:
            actors.add(author)
            for field in ('initialVotes', 'finalVotes'):
                actors.update(pid for pid, v in offer.get(field, {}).items()
                              if v in ('accept','reject','finalize','continue','cancel'))
        yes = {roles[pid] for pid, v in offer.get('initialVotes', {}).items() if v == 'accept'}
        offers.append(dict(
            proposal=offer['id'], proposer=roles[author], terms=terms(offer, points['issues']),
            yes=yes, votes={roles[p]: v for p, v in offer.get('initialVotes', {}).items()},
            proposed_s=(offer['timestamp'] - start) / 1000))
    return actors, offers


# 2.2.2. Check role access and participation for each person.
def check_member(person, key, arm, points, actors, sentences, start, end):
    pid = person['id']
    role = person['roleName'][-1]
    duration = (end - start)/1000 if start is not None else None
    # Cross-check the reconstructed payoffs against what that person
    # actually received. None of the agreement counts enter this test.
    for j, issue in enumerate(points['issues']):
        row = person['roleScoresheet'][issue]
        observed = {v['option']: float(v['score']) for v in row}
        expected = points['payoffs'][arm]['ABC'.index(role)][j]
        if [observed[n] for n in points['options']] != list(map(float, expected)):
            raise ValueError(f'Payoff mismatch in {key}, role {role}.')
    # A direct opening suffices. For the other route, require all three
    # sources of evidence. A sentence alone cannot establish role access.
    direct = person['hasSeenReadRoleModal'] == 'true'
    click = clock(person['hasSeenWelcomeModalLastChangedAt'])
    # If the preparation click is missing, require the in-task click,
    # the role materials and payoff table, and a proposal or vote.
    indirect = (pid in actors and person['hasSeenWelcomeModal'] == 'true'
                and bool(person['roleNarrative'] and person['roleScoresheet'])
                and click is not None and start <= click <= end)
    if not (direct or indirect):
        raise ValueError(f'Unconfirmed role access in {key}, role {role}.')
    if pid in sentences and (duration is None or not 0 <= sentences[pid] <= duration):
        raise ValueError(f'Sentence outside the negotiation in {key}.')
    return dict(
        trial=key, player=pid, role=role,
        participant=person['participantIdentifier'], role_opening='direct' if direct else 'inferred',
        offer_or_response=int(pid in actors), additional_speech_evidence=int(pid in sentences),
        participated=int(pid in actors or pid in sentences))


# 2.2.3. Keep one row per group and save the underlying offers.
def assemble_groups(tables, points):
    # Empirica player IDs link people to submissions. The participant
    # alias stays the same across visits, allowing a separate uniqueness test.
    people = {p['id']: p for p in tables['player']}
    if len(set(p['participantIdentifier'] for p in people.values())) != len(people):
        raise ValueError('A person appears twice among included trials.')
    links, stages, rounds, submits = [by_game(tables[k]) for k in
                                      ('playerGame', 'stage', 'round', 'playerStage')]
    gaps = pd.read_csv(DATA / 'interruptions.csv').set_index('trial').interruption_ms.to_dict()
    speech = defaultdict(dict)
    for row in pd.read_csv(DATA / 'speech_checks.csv').itertuples():
        speech[row.trial][row.player] = row.sentence_seconds_from_negotiation_start
    groups, raw_offers, participant_rows = [], defaultdict(list), []
    for game in sorted(tables['game'], key=lambda row: row['trial']):
        # Join the original tables by game ID. Use the short label to find
        # the speech checks, interruptions and group in the results table.
        gid, key = game['id'], game['trial']
        arm = CONDITIONS[game['treatmentName']]
        players = [people[r['playerID']] for r in links[gid]]
        roles = {p['id']: p['roleName'][-1] for p in players}
        if len(players) != 3 or set(roles.values()) != set('ABC') or game['start'] != 'true':
            raise ValueError(f'Check the three assigned roles in {key}.')
        if not (game['ended'] == 'true' or key in gaps):
            raise ValueError(f'No session end or interruption in {key}.')
        start, end = read_window(game, stages[gid], submits[gid], gaps.get(key))
        duration = (end - start)/1000 if start is not None else None
        round_row, = rounds[gid]
        actors, raw_offers[key] = offer_history(
            round_row['proposalHistory'], roles, points, start, end)
        if not set(speech[key]) <= set(roles) or not actors <= roles.keys():
            raise ValueError(f'Activity belongs to a different roster in {key}.')
        for person in players:
            participant_rows.append(check_member(
                person, key, arm, points, actors, speech[key], start, end))
        # All eligible groups contribute to ITT, including interrupted groups.
        # Only the secondary comparison requires three participating members.
        members = len(actors | set(speech[key]))
        groups.append(dict(trial=key, gameID=gid, roundID=round_row['id'],
                           condition=arm, itt=1, negotiation_active=int(members==3),
                           negotiating_members=members, interruption=int(key in gaps),
                           negotiation_started=int(start is not None), duration_s=duration,
                           app_flag=round_row['agreementReached'] or 'missing',
                           proposal_history=','.join(o['terms'] for o in raw_offers[key])))
    return groups, raw_offers, participant_rows


def prepare_groups(tables, points):
    groups, raw_offers, participant_rows = assemble_groups(tables, points)
    frame = pd.DataFrame(groups)
    save(frame, PROCESSED / 'trials_unscored.csv')
    save(pd.DataFrame(participant_rows).sort_values(['trial','role']), OUTPUT / 'participant_checks.csv')
    # This long CSV lets readers check unanimity without unpacking JSON.
    # Preserve the three votes separately. A blank is an absent response.
    rows = []
    for group in groups:
        for offer in raw_offers[group['trial']]:
            rows.append(dict(trial=group['trial'], proposal=offer['proposal'], terms=offer['terms'],
                             proposer=offer['proposer'], proposed_s=round(offer['proposed_s'],4),
                             **{role:offer['votes'].get(role,'') for role in 'ABC'}))
    save(pd.DataFrame(rows), PROCESSED / 'proposals.csv')
    return frame, raw_offers


# 2.3.1. Decide agreement from the terms and votes alone.
def identical_terms(saved, submitted):
    # This is our interpretation of “same offer”. We test it only when no
    # single save contains three yes votes together. Two different people
    # must have submitted the same nine choices. We never add the votes
    # from successive versions of ONE proposal. A later vote can change.
    # In T258, C accepted one copy and A and B accepted the other.
    for a, b in combinations(saved, 2):
        if a['terms'] != b['terms'] or a['proposal'] == b['proposal']:
            continue
        if a['proposer'] == b['proposer'] or a['yes'] | b['yes'] != set('ABC'):
            continue
        if any(e['proposer'] not in e['yes'] for e in (a, b)):
            continue
        # The two saves must be within one minute of each other. At least
        # one copy must match the final list by terms, proposer, timestamp
        # (allowing 2 ms for rounding) and the set of participants voting yes.
        if abs(a['saved_s'] - b['saved_s']) > 60:
            continue
        if any(o['terms'] == a['terms'] and o['proposer'] == e['proposer']
               and abs(o['proposed_s'] - e['proposed_s']) < .002
               and e['yes'] == o['yes'] for e in (a, b) for o in submitted):
            return a, b
    return None


def agreement_check(offers, journal, zone, duration):
    """Check all three roles against the same beneficial terms, before reading the app flag."""
    def in_session(seconds):
        return duration is not None and 0 <= seconds <= duration

    # A proposal must be made while the group is negotiating. Its last vote
    # can reach the server later. A save time alone cannot establish when
    # the participant clicked. We flag those saves for inspection.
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
    evidence, when, ids, accepted = '', None, '', ''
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
    else:
        pair = identical_terms(saved, submitted)
        if pair:
            a, b = pair
            accepted, ids = a['terms'], a['proposal'] + '+' + b['proposal']
            when = max(a['saved_s'], b['saved_s'])
            evidence = 'Three acceptances across two proposals with identical terms'

    # The app can show a different outcome even for groups with three votes.
    # Keep a time flag to document when the server saved the last vote.
    largest = max((len(e['yes']) for e in submitted + saved), default=0)
    return dict(agreement=int(bool(accepted)), agreement_offer=accepted,
                votes_for_same_terms=3 if accepted else largest,
                final_list_unanimous=int(bool(complete)), proposal_ids=ids,
                vote_evidence=evidence or 'No verified unanimous acceptance of eligible terms',
                last_required_save_s=when, negotiation_duration_s=duration,
                late_save=int(when is not None and when > duration),
                zone_in_final_list=int(any(o['terms'] in zone for o in offers)),
                zone_in_event_log=int(bool(saved)))


# 2.3.2. Compare with Empirica and save the two outcomes.
def score_groups(groups, offers, zones):
    # The event file preserves changes in votes, including proposals that
    # disappeared from the final list. Each new save is a version, not a vote.
    events = defaultdict(list)
    for row in pd.read_csv(DATA / 'vote_events.csv', dtype={'terms':str}).fillna('').to_dict('records'):
        row['yes'] = {role for role in 'ABC' if row[role] == 'accept'}
        events[row['trial']].append(row)
    if not set(events) <= set(groups.trial):
        raise ValueError('Vote evidence without an eligible group.')
    decisions = []
    for row in groups.itertuples():
        span = None if pd.isna(row.duration_s) else row.duration_s
        result = agreement_check(offers[row.trial], events[row.trial], zones[row.condition], span)
        # Compare with the app flag only after scoring the votes. Preserve a
        # missing value explicitly. 'App yes' means the field actually read true.
        result.update(trial=row.trial, app_flag=row.app_flag,
                      discrepancy=int((row.app_flag=='true') != bool(result['agreement'])))
        decisions.append(result)
    audit = pd.DataFrame(decisions)
    audit = audit[['trial'] + [col for col in audit if col!='trial']]
    save(audit, OUTPUT / 'agreement_vote_checks.csv')
    # Give readers both identifiers on each of the five rows. The number
    # labels the case in the notebook and has no effect on classification.
    review = audit.loc[audit.discrepancy.eq(1)].merge(
        groups[['trial', 'gameID', 'roundID']], on='trial', validate='one_to_one')
    review = review.sort_values('trial')
    review.insert(0, 'case', range(1, len(review) + 1))
    first = ['case', 'trial', 'gameID', 'roundID', 'app_flag', 'agreement_offer']
    save(review[first + [k for k in review if k not in first]], OUTPUT / 'agreement_review.csv')

    # Discovery uses the final proposals plus a proposal verified by agreement.

    df = groups.merge(audit.drop(columns=['negotiation_duration_s','app_flag']),
                      on='trial', validate='one_to_one')
    df['bargaining_zone_reached'] = df[['zone_in_final_list','agreement']].max(axis=1)
    df['offer_count'] = [len(offers[key]) for key in df.trial]
    df['distinct_offers'] = [len({r['terms'] for r in offers[key]}) for key in df.trial]
    first = ['trial','condition','itt','negotiation_active','agreement','bargaining_zone_reached']
    df = df[first + [k for k in df if k not in first]]
    save(df, PROCESSED / 'trials.csv')
    return df, audit


# 3.1.1. Calculate agreement and discovery rates, differences and intervals.
def wilson(successes, n):
    """Calculate a 95% Wilson interval for one proportion."""
    p = successes / n
    z = norm.ppf(.975)
    center = (p + z*z / (2*n)) / (1 + z*z/n)
    radius = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return center - radius, center + radius


def along_conditions(frame, outcome):
    low, high = (frame.loc[frame.condition.eq(arm), outcome] for arm in ('low', 'high'))
    if low.isna().any() or high.isna().any():
        raise ValueError('Undefined outcomes in an analysis cohort.')
    a, n, b, m = int(low.sum()), len(low), int(high.sum()), len(high)
    p, q = a/n, b/m
    p_lo, p_hi = wilson(a, n)
    q_lo, q_hi = wilson(b, m)
    difference = p - q
    # Pool the two rates to calculate the z-test standard error under equal rates.
    pooled = (a+b)/(n+m)
    se = math.sqrt(pooled * (1-pooled) * (1/n + 1/m))
    # Newcombe combines the Wilson bounds from the two individual rates.
    return dict(low_success=a, low_n=n, high_success=b, high_n=m, low_rate=p, high_rate=q,
                gap=difference, ci_low=difference - math.hypot(p - p_lo, q_hi - q),
                ci_high=difference + math.hypot(p_hi - p, q - q_lo),
                p_value=2 * norm.sf(abs(difference/se)) if se else 1.)


def compare(trials):
    # We report two binary outcomes for two group samples. The first row
    # uses all eligible groups, including those that stopped in preparation.
    return pd.DataFrame([
        dict(sample=label, outcome=name, **along_conditions(trials[trials[flag].eq(1)], column))
        for label, flag in [('ITT','itt'), ('All Negotiation Active','negotiation_active')]
        for name, column in [('Agreement','agreement'), ('Bargaining zone discovery','bargaining_zone_reached')]
    ])


# 3.1.2. Save the four comparisons and format Table 1.
def display_table(results):
    # Stars use the unrounded two-sided p value. The CSV keeps full precision.
    def stars(p):
        return '***' if p < .001 else '**' if p < .01 else '*' if p < .05 else ''
    def rates(prefix):
        return [f'{a}/{n} ({p:.1%})' for a,n,p in zip(results[prefix+'_success'],
                 results[prefix+'_n'], results[prefix+'_rate'])]
    return pd.DataFrame({
        'Groups': results['sample'], 'Outcome': results['outcome'],
        'Low complexity': rates('low'), 'High complexity': rates('high'),
        'Difference (pp)': [f'{gap*100:+.2f}' for gap in results.gap],
        '95% CI (pp)': [f'{l*100:+.2f} to {u*100:+.2f}' for l,u in zip(results.ci_low,results.ci_high)],
        'p': [f'{v:.4f}{stars(v)}' for v in results.p_value]})


def results_from_csv():
    # Reload exactly the file that an independent researcher can download.
    trials = pd.read_csv(PROCESSED / 'trials.csv', dtype={'agreement_offer':str})
    results = compare(trials)
    save(results, OUTPUT / 'comparisons.csv')
    save(display_table(results), OUTPUT / 'results_table.csv')
    return results


# 3.2.1. Reconstruct the six preregistered pilot waves.
def pilot_sample():
    # The six waves ran on 29 May, 12, 16, 19 and 30 June, and 18 November.
    # Each pilot export was deduplicated by game ID before replacing IDs.
    # Each trial ID represents a group, never a participant or an individual offer.
    flow = pd.read_csv(DATA / 'pilots/pilot_eligibility.csv')
    groups = pd.read_csv(DATA / 'pilots/pilot_groups.csv', keep_default_na=False)
    keep = (flow.three_distinct_participants.eq(1) & flow.closed.eq(1)
            & (flow.direct + flow.inferred).eq(3) & flow.prior_visit.eq(0))
    if not keep.eq(flow.eligible).all() or set(groups.trial) != set(flow.loc[keep, 'trial']):
        raise ValueError('Check the pilot eligibility and proposal files.')
    if groups.trial.duplicated().any() or flow.trial.duplicated().any():
        raise ValueError('Each pilot group must appear only once.')
    if groups.wave.nunique() != 6:
        raise ValueError('The preregistration specifies six pilot waves.')
    return groups


def classify_payoffs():
    # Match the two matrices used together. The labels in the original app
    # were reversed for some pilots. Rank the matrices by the fraction of
    # starting offers with no improving path, without consulting agreement.
    zones, order, ranks, details = {}, {}, {}, []
    for path in (MATERIALS / 'pilot_payoffs.json', OUTPUT / 'design/payoff_inputs.json'):
        size, spaces = payoff_spaces(path)
        if size != 9:
            raise ValueError('Each offer must have nine choices.')
        for name, (amounts, _, zone, reachable, _) in spaces.items():
            pair = name.rsplit(' ', 1)[0] if ' ' in name else 'Main'
            score = 1 - len(reachable) / len(amounts)
            zones[name] = {f'{i:09b}' for i in zone}
            details.append(dict(pair=pair, table=name, search_complexity=score,
                                zone_size=len(zone), possible_offers=len(amounts)))
            # The opening proposer earns one of 512 possible payoffs. Equal
            # payoffs share their average position on the 0 to 100 scale.
            for j, role in enumerate('ABC'):
                values = pd.Series([amount[j] for amount in amounts], dtype=object)
                ranks[name, role] = 100 * (values.rank(method='average') - 1) / (len(values)-1)
    summary = pd.DataFrame(details).sort_values(['pair', 'search_complexity'])
    for pair, rows in summary.groupby('pair'):
        if len(rows) != 2 or rows.search_complexity.nunique() != 2:
            raise ValueError(f'Check the two payoff tables for {pair}.')
        lower, higher = rows.table
        order[lower], order[higher] = 'low', 'high'
    if order['low'] != 'low' or order['high'] != 'high':
        raise ValueError('The two main payoff tables do not match their assigned labels.')
    summary['condition'] = summary.table.map(order)
    save(summary, OUTPUT / 'payoff_order.csv')
    return order, zones, ranks


def pool_waves(pilots, order, zones):
    # Reuse the main decision function. The earlier five pilots have the
    # final proposal lists. Pilot 6 also has earlier versions of the votes.
    proposals = pd.read_csv(DATA / 'pilots/pilot_offers.csv', dtype={'terms': str}).fillna('')
    events = pd.read_csv(DATA / 'pilots/pilot_vote_events.csv', dtype={'terms': str}).fillna('')
    def votes_by_group(frame):
        grouped = defaultdict(list)
        for row in frame.to_dict('records'):
            row['yes'] = {person for person in 'ABC' if row[person] == 'accept'}
            grouped[row['trial']].append(row)
        return grouped

    offers, saves = votes_by_group(proposals), votes_by_group(events)
    if not (set(offers) | set(saves)) <= set(pilots.trial):
        raise ValueError('Pilot offer with no eligible group.')
    decisions = []
    for row in pilots.itertuples():
        vote = agreement_check(offers[row.trial], saves[row.trial], zones[row.table], row.duration_s)
        decisions.append(dict(trial=row.trial, wave=row.wave, table=row.table,
                              condition=order[row.table], agreement=vote['agreement'],
                              app_flag=row.app_flag, vote_evidence=vote['vote_evidence']))
    decisions = pd.DataFrame(decisions)
    save(decisions, OUTPUT / 'pilot_vote_checks.csv')

    main = pd.read_csv(PROCESSED / 'trials.csv')
    main = main.loc[main.itt.eq(1)].assign(wave='Main', table=lambda x: x.condition)
    columns = ['trial', 'wave', 'table', 'condition', 'agreement']
    groups = pd.concat([decisions[columns], main[columns]], ignore_index=True)
    if groups.trial.duplicated().any():
        raise ValueError('Duplicate group in the pooled data.')
    offers_main = pd.read_csv(PROCESSED / 'proposals.csv', dtype={'terms': str})
    offers_all = pd.concat([proposals, offers_main], ignore_index=True)
    save(groups, PROCESSED / 'pooled_groups.csv')
    return groups, offers_all


# 3.2.2. Compare agreement rates within collection waves.
def wave_regression(groups):
    # Mean agreement is the proportion of groups agreeing. Give every group
    # one row and one weight. Each wave gets its own baseline agreement rate.
    counts = groups.groupby(['wave', 'condition'], sort=False).agreement.agg(['sum','size'])
    counts.columns = ['agreements', 'groups']
    counts['agreement_rate'] = counts.agreements / counts.groups
    save(counts.reset_index(), OUTPUT / 'agreement_by_wave.csv')

    # Use a low-complexity indicator so the coefficient is low minus high.
    # One column per wave replaces the intercept. Agreement is in percentage
    # points, so the coefficient is directly comparable with Table 1.
    wave = pd.get_dummies(groups.wave, dtype=float).to_numpy()
    X = np.column_stack([groups.condition.eq('low').astype(float), wave])
    y = 100 * groups.agreement.to_numpy()
    inv = np.linalg.inv(X.T @ X)
    beta = inv @ X.T @ y
    residual = y - X @ beta
    # HC3 allows the outcome variance to differ by wave and condition.
    leverage = ((X @ inv) * X).sum(axis=1)
    adjusted = X * (residual / (1 - leverage))[:, None]
    se = np.sqrt((inv @ adjusted.T @ adjusted @ inv)[0, 0])
    margin = norm.ppf(.975) * se
    result = pd.DataFrame([dict(groups=len(groups), waves=wave.shape[1], low_minus_high_pp=beta[0],
                                se_hc3=se, ci_low=beta[0]-margin, ci_high=beta[0]+margin,
                                p_value=2*norm.sf(abs(beta[0]/se)))])
    save(result, OUTPUT / 'pooled_agreement.csv')
    return counts, result


# 3.2.3. Measure the sequence of offers in each negotiation.
MEASURES = ['Opening payoff rank', 'First counteroffer distance', 'Group search distance',
            'Own search distance', 'Repeated offers', 'Exploration rate']


def offer_measures(groups, proposals, ranks):
    def distance(a, b):
        return sum(x != y for x, y in zip(a, b, strict=True))
    def mean(values):
        return np.mean(values) if values else np.nan

    # These are the submitted proposals in the final histories. A saved
    # version of a vote is never counted as a new offer. Keep leading zeroes.
    histories = {key: list(rows.sort_values('proposed_s', kind='stable').itertuples())
                 for key, rows in proposals.groupby('trial')}
    rows = []
    for group in groups.itertuples():
        seq = histories.get(group.trial, [])
        n = len(seq)
        if not n:
            # Keep these groups in the pooled agreement comparison. There
            # is no proposal sequence from which to estimate a mediator.
            rows.append([0] + [np.nan] * len(MEASURES))
            continue
        first = seq[0]
        rank = ranks[group.table, first.proposer].iloc[int(first.terms, 2)]
        counter = (distance(first.terms, seq[1].terms)
                   if n >= 2 and seq[1].proposer != first.proposer else np.nan)
        steps = [distance(a.terms, b.terms) for a, b in zip(seq, seq[1:])]
        own, previous = [], {}
        for offer in seq:
            if offer.proposer in previous:
                own.append(distance(previous[offer.proposer], offer.terms))
            previous[offer.proposer] = offer.terms
        distinct = len({item.terms for item in seq})
        # Both percentages use the whole sequence. Each reappearance of
        # an earlier offer counts once in the numerator for repeated offers.
        rows.append([n, rank, counter, mean(steps), mean(own),
                     100*(n-distinct)/n, 100*distinct/512])
    measured = groups.copy()
    measured[['offer_count'] + MEASURES] = pd.DataFrame(rows, index=groups.index)
    save(measured, PROCESSED / 'offer_measures.csv')
    return measured


# 3.2.4. Estimate the two paths and their product, one measure at a time.
def paths(data, measure, repeats, rng):
    # Model 1 predicts the offer measure from high complexity and wave.
    # Model 2 predicts agreement (0 or 100) from that measure, high complexity
    # and wave. The high-complexity indicator equals 1 for high, 0 for low.
    # Subtracting each wave's mean gives the same slopes as wave indicators.
    # Row 0 is the observed sample. Each later row is one bootstrap sample.
    xx, xm, xy, mm, my = np.zeros((5, repeats + 1))
    for _, wave in data.groupby('wave'):
        x, m, y, x_m, x_y, m_m, m_y = np.zeros((7, repeats + 1))
        for condition, cell in wave.groupby('condition'):
            # Draw whole groups within the same wave and condition. Use the
            # same row indices for the mediator and the outcome in both models.
            n = len(cell)
            index = np.vstack((np.arange(n), rng.integers(n, size=(repeats, n))))
            values = cell[measure].to_numpy(dtype=float)[index]
            agreed = 100.0 * cell.agreement.to_numpy()[index]
            m += values.sum(axis=1)
            y += agreed.sum(axis=1)
            m_m += (values * values).sum(axis=1)
            m_y += (values * agreed).sum(axis=1)
            if condition == 'high':
                x += n
                x_m += values.sum(axis=1)
                x_y += agreed.sum(axis=1)
        # Within each wave, sum products after subtracting the wave mean.
        n = len(wave)
        xx += x - x*x/n
        xm += x_m - x*m/n
        xy += x_y - x*y/n
        mm += m_m - m*m/n
        my += m_y - m*y/n
    # These are the two ordinary least squares slopes, calculated for the
    # original groups and all 5,000 resamples in parallel.
    if (xx <= 0).any() or (mm - xm*xm/xx <= 0).any():
        raise ValueError(f'No variation left to estimate {measure}.')
    a = xm / xx
    b = (my - xm*xy/xx) / (mm - xm*xm/xx)
    return a, b, a*b


def analyse_measures(measured, repeats=5000, seed=20261118):
    # Fix the random number sequence to make the intervals reproducible.
    # Select only groups with the data needed for this particular measure.
    rng = np.random.default_rng(seed)
    estimates = []
    for sample, groups in [('Main', measured[measured.wave.eq('Main')]), ('Pooled', measured)]:
        for measure in MEASURES:
            data = groups.dropna(subset=[measure])
            a, b, indirect = paths(data, measure, repeats, rng)
            entry = dict(sample=sample, measure=measure, groups=len(data),
                         low_n=data.condition.eq('low').sum(), high_n=data.condition.eq('high').sum(),
                         resamples=repeats)
            for name, values in [('a', a), ('b', b), ('indirect_pp', indirect)]:
                # The observed value is separate from the bootstrap percentiles.
                entry[name] = values[0]
                entry[name+'_lower'], entry[name+'_upper'] = np.quantile(values[1:], [.025,.975])
            estimates.append(entry)
    result = pd.DataFrame(estimates)
    save(result, OUTPUT / 'mediation.csv')
    return result


def mediation_table(estimates):
    def fmt(x):
        return f'{x:+.3f}' if abs(x) < .005 else f'{x:+.2f}'
    return pd.DataFrame({
        'Sample': estimates['sample'], 'Offer measure': estimates['measure'],
        'Groups': estimates.groups, 'a': estimates.a.map(fmt),
        'b': estimates.b.map(fmt),
        'Indirect (pp)': estimates.indirect_pp.map(fmt),
        '95% CI (pp)': [f'{lo:+.2f} to {hi:+.2f}' for lo, hi in
                        zip(estimates.indirect_pp_lower, estimates.indirect_pp_upper)]})


def main():
    parser = argparse.ArgumentParser(description='Reproduce Study 3 and print the final table.')
    parser.add_argument('--rebuild-design', action='store_true', help='Repeat generation and simulations first.')
    args = parser.parse_args()
    pool = design_scores(args.rebuild_design)
    ranking, design = choose_design(pool)
    points, zones = make_payoffs(design)
    tables, eligibility, previous = load_inputs()
    groups, offers = prepare_groups(tables, points)
    # Part 2.3. Rebuild the earlier votes before scoring. The server kept a
    # list after each update. Its last list must match the final export.
    from scripts.rebuild_votes import rebuild_votes
    rebuild_votes(tables)
    trials, audit = score_groups(groups, offers, zones)
    results = results_from_csv()
    print('Table 1. Agreement and bargaining zone discovery')
    print(f'{len(pool):,} structures, {len(ranking)} eligible pairs, {len(trials)} groups in ITT.')
    print(display_table(results).to_string(index=False))
    print('Difference in percentage points, low minus high. * p < .05, ** p < .01, *** p < .001.')
    print('Saved outputs/results_table.csv and outputs/comparisons.csv.')
    pilots = pilot_sample()
    order, all_zones, ranks = classify_payoffs()
    pooled, all_offers = pool_waves(pilots, order, all_zones)
    wave_counts, pooled_result = wave_regression(pooled)
    measured = offer_measures(pooled, all_offers, ranks)
    mediation = analyse_measures(measured)
    print('\nSupplementary analyses indicated in pre-registration')
    print(f'Pooled comparison, {len(pooled)} groups. Saved outputs/pooled_agreement.csv.')
    print(f'{len(mediation)} indirect estimates saved in outputs/mediation.csv.')
    print('See 03_experiment_replication.ipynb for the figure, evidence and supplementary tables.')


if __name__ == "__main__":
    main()
