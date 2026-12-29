"""Run Study 3 from any directory with Python 3.12.

    python scripts/replicate.py
    python scripts/replicate.py --rebuild-design

The second command also regenerates the 10,000 negotiation structures and
repeats the simulations. Both commands rebuild the experimental data, audit
the votes, print the main results table and save exactly what the notebook uses.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import sys

import pandas as pd
from scipy.stats import fisher_exact, norm

# Resolve paths from this file. No OneDrive path, internet connection,
# credentials or running experiment is needed to reproduce the results.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.design import build_treatments, rank_dashboard_pairs, rebuild_design, winning_pair
from scripts.score_offers import payoff_spaces
from scripts.data_corrections import agreement_check, participation_checks, terms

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


# PART 1. Select the comparison and reconstruct the two payoff tables.
def design_scores(regenerate=False):
    # The full run is slower because it repeats the simulations. The default
    # run starts from the included scores. If they are missing, rebuild them.
    required = ('design_pool_scores.csv', 'bonus_scaling_checks.csv', 'design_shortlist.csv',
                'design_model_replay.csv', 'bonus_scaling_simulations.csv')
    if regenerate or any(not (OUTPUT / f).exists() for f in required):
        rebuild_design(MATERIALS, OUTPUT)
    return pd.read_csv(OUTPUT / 'design_pool_scores.csv')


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


# PART 2. Establish the sample, link each person to the correct group and score offers.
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
    if {r['id'] for r in tables['game']} != keep:
        raise ValueError('Groups in the JSON differ from the eligibility calculation.')
    arms = eligibility.set_index('trial').condition.to_dict()
    if any(arms[r['id']] != CONDITIONS[r['treatmentName']] for r in tables['game']):
        raise ValueError('Check the experimental condition in the screening file.')
    return tables, eligibility, previous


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


def prepare_groups(tables, points):
    # The visit ID links the player to their submissions. The participant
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
    for game in sorted(tables['game'], key=lambda row: row['id']):
        key = game['id']
        arm = CONDITIONS[game['treatmentName']]
        players = [people[r['playerID']] for r in links[key]]
        roles = {p['id']: p['roleName'][-1] for p in players}
        if len(players) != 3 or set(roles.values()) != set('ABC') or game['start'] != 'true':
            raise ValueError(f'Check the three assigned roles in {key}.')
        if not (game['ended'] == 'true' or key in gaps):
            raise ValueError(f'No session end or interruption in {key}.')
        start, end = read_window(game, stages[key], submits[key], gaps.get(key))
        duration = (end - start)/1000 if start is not None else None
        round_row, = rounds[key]
        actors = set()
        history = sorted(round_row['proposalHistory'], key=lambda o: (o['timestamp'], o['id']))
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
            raw_offers[key].append(dict(proposal=offer['id'], proposer=roles[author],
                                        terms=terms(offer, points['issues']), yes=yes,
                                        votes={roles[p]:v for p,v in offer.get('initialVotes',{}).items()},
                                        proposed_s=(offer['timestamp']-start)/1000))
        if not set(speech[key]) <= set(roles) or not actors <= roles.keys():
            raise ValueError(f'Activity belongs to a different roster in {key}.')
        for person in players:
            pid = person['id']
            role = roles[pid]
            # Cross-check the reconstructed payoffs against what that person
            # actually received. None of the agreement counts enter this test.
            for j, issue in enumerate(points['issues']):
                row = person['roleScoresheet'][issue]
                observed = {v['option']: float(v['score']) for v in row}
                expected = points['payoffs'][arm]['ABC'.index(role)][j]
                if [observed[n] for n in points['options']] != list(map(float, expected)):
                    raise ValueError(f'Payoff mismatch in {key}, role {role}.')
            direct = person['hasSeenReadRoleModal'] == 'true'
            click = clock(person['hasSeenWelcomeModalLastChangedAt'])
            # If the preparation click is missing, require the in-task click,
            # the role materials and payoff table, and a proposal or vote.
            indirect = (pid in actors and person['hasSeenWelcomeModal'] == 'true'
                        and bool(person['roleNarrative'] and person['roleScoresheet'])
                        and click is not None and start <= click <= end)
            if not (direct or indirect):
                raise ValueError(f'Unconfirmed role access in {key}, role {role}.')
            if pid in speech[key] and (duration is None or not 0 <= speech[key][pid] <= duration):
                raise ValueError(f'Sentence outside the negotiation in {key}.')
            participant_rows.append(dict(trial=key, player=pid, role=role,
                participant=person['participantIdentifier'], role_opening='direct' if direct else 'inferred',
                offer_or_response=int(pid in actors), additional_speech_evidence=int(pid in speech[key]),
                participated=int(pid in actors or pid in speech[key])))
        # All eligible groups contribute to ITT, including interrupted groups.
        # Only the secondary comparison requires three participating members.
        members = len(actors | set(speech[key]))
        groups.append(dict(trial=key, condition=arm, itt=1, negotiation_active=int(members==3),
                           negotiating_members=members, interruption=int(key in gaps),
                           negotiation_started=int(start is not None), duration_s=duration,
                           app_flag=round_row['agreementReached'] or 'missing',
                           proposal_history=','.join(o['terms'] for o in raw_offers[key])))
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
    save(audit.loc[audit.discrepancy.eq(1)], OUTPUT / 'agreement_review.csv')

    # Discovery uses the final proposals plus a proposal verified by agreement.
    # Also save a broader measure for anyone who wants to include partial votes
    # on offers that appear only in the event file.
    df = groups.merge(audit.drop(columns=['negotiation_duration_s','app_flag']),
                      on='trial', validate='one_to_one')
    df['bargaining_zone_reached'] = df[['zone_in_final_list','agreement']].max(axis=1)
    df['discovery_any_save'] = df[['bargaining_zone_reached','zone_in_event_log']].max(axis=1)
    df['offer_count'] = [len(offers[key]) for key in df.trial]
    df['distinct_offers'] = [len({r['terms'] for r in offers[key]}) for key in df.trial]
    first = ['trial','condition','itt','negotiation_active','agreement','bargaining_zone_reached']
    df = df[first + [k for k in df if k not in first]]
    save(df, PROCESSED / 'trials.csv')
    return df, audit


# PART 3. Treat each negotiation as one observation. Replicate the four rows
# from the trial CSV alone, without any individual-level files.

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
                p_value=2 * norm.sf(abs(difference/se)) if se else 1.,
                p_fisher=fisher_exact([[a, n-a], [b, m-b]]).pvalue)


def compare(trials):
    # We report two binary outcomes for two group samples. The first row
    # uses all eligible groups, including those that stopped in preparation.
    return pd.DataFrame([
        dict(sample=label, outcome=name, **along_conditions(trials[trials[flag].eq(1)], column))
        for label, flag in [('ITT','itt'), ('All three participated','negotiation_active')]
        for name, column in [('Agreement','agreement'), ('Bargaining zone discovery','bargaining_zone_reached')]
    ])


def robustness(trials, previous):
    # Vary one decision at a time. This file is separate from the main table.
    # The analysis already excluded anyone with verified prior participation.
    # The stricter alternative additionally removes everyone with prior role access.
    seen = previous.loc[previous.opened_role.eq(1), 'trial']
    old = previous.loc[previous.opened_role.eq(1) & previous.live_check_in.eq(1), 'trial']
    t = trials.assign(app_yes=trials.app_flag.eq('true').astype(int),
                      timely=trials.agreement * (1-trials.late_save),
                      one_id=trials.agreement * (~trials.proposal_ids.fillna('').str.contains(r'\+')).astype(int))
    people = pd.read_csv(OUTPUT / 'participant_checks.csv')
    inferred = people.loc[people.role_opening.eq('inferred'), 'trial']
    scenarios = [
        ('ITT as analysed', t, 'agreement'),
        ('Require three direct role openings', t[~t.trial.isin(inferred)], 'agreement'),
        ('Exclude earlier role access plus a live check-in', t[~t.trial.isin(old)], 'agreement'),
        ('Exclude any earlier role access', t[~t.trial.isin(seen)], 'agreement'),
        ('Exclude interruptions before negotiation', t[~(t.interruption.eq(1) & t.negotiation_started.eq(0))], 'agreement'),
        ('Require three votes on one proposal in the final list', t, 'final_list_unanimous'),
        ('Allow earlier saves but require one proposal ID', t, 'one_id'),
        ('Require acceptances saved before the negotiation ended', t, 'timely'),
        ('Count only explicit Empirica agreement flags', t, 'app_yes'),
        ('Discovery including all qualifying offers in saved events', t, 'discovery_any_save')]
    return pd.DataFrame([dict(rule=label, outcome='Discovery' if field=='discovery_any_save' else 'Agreement',
                              **along_conditions(frame,field)) for label,frame,field in scenarios])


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


def results_from_csv(previous):
    # Reload exactly the file that an independent researcher can download.
    trials = pd.read_csv(PROCESSED / 'trials.csv', dtype={'agreement_offer':str})
    results = compare(trials)
    save(results, OUTPUT / 'comparisons.csv')
    save(display_table(results), OUTPUT / 'results_table.csv')
    save(robustness(trials, previous), OUTPUT / 'sensitivity.csv')
    return results


def draw_figure(results):
    """Put the rates for both samples on one common percentage scale."""
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.ticker import PercentFormatter

    with mpl.rc_context({'font.family':'serif', 'font.serif':['Times New Roman','DejaVu Serif'],
                         'font.size':11, 'axes.spines.top':False, 'axes.spines.right':False,
                         'axes.edgecolor':'#6d747d', 'axes.linewidth':.7}):
        fig = Figure(figsize=(8, 3.65), facecolor='white')
        axes = fig.subplots(1, 2, sharey=True)
        for j, ax in enumerate(axes):
            data = results.iloc[j*2:j*2+2]
            ax.set_title(['(A) All eligible groups (ITT)', '(B) All three participated'][j],
                         fontsize=12, pad=12, weight='normal')
            for i, row in enumerate(data.itertuples()):
                for sign, arm, color, shape in ((-1,'low','#183857','o'), (1,'high','#ac506c','s')):
                    a, n = getattr(row, arm+'_success'), getattr(row, arm+'_n')
                    lo, hi = wilson(a,n)
                    x = i + sign*.17
                    label = ('Low complexity' if arm=='low' else 'High complexity') if i==0 else None
                    ax.errorbar(x, a/n, yerr=[[a/n-lo],[hi-a/n]], fmt=shape, capsize=3.5,
                                ms=6, lw=1.35, color=color, label=label)
                    ax.text(x, hi+.018, f'{a/n:.1%}', ha='center', color=color, fontsize=10)
                    ax.text(x, .033, f'{a}/{n}', ha='center', fontsize=9, color='#353d4c')
            ax.set_xticks([0,1], ['Agreement', 'Bargaining zone\ndiscovery'])
            ax.set_xlim(-.48,1.48)
            ax.set_ylim(0,.66)
            ax.set_yticks([0,.2,.4,.6])
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.tick_params(axis='x', length=0, pad=8)
            ax.tick_params(axis='y', labelleft=True, labelsize=10, length=3)
        fig.legend(*axes[0].get_legend_handles_labels(), loc='lower center',
                   bbox_to_anchor=(.5,-.002), ncol=2, frameon=False, handletextpad=.1)
        fig.subplots_adjust(left=.07, right=.985, bottom=.29, top=.865, wspace=.23)
        path = OUTPUT / 'agreement_and_discovery.png'
        fig.savefig(path, dpi=200)
        return path


def main():
    parser = argparse.ArgumentParser(description='Reproduce Study 3 and print the final table.')
    parser.add_argument('--rebuild-design', action='store_true', help='Repeat generation and simulations first.')
    args = parser.parse_args()
    pool = design_scores(args.rebuild_design)
    ranking, design = choose_design(pool)
    points, zones = make_payoffs(design)
    tables, eligibility, previous = load_inputs()
    groups, offers = prepare_groups(tables, points)
    trials, audit = score_groups(groups, offers, zones)
    results = results_from_csv(previous)
    draw_figure(results)
    print(f'{len(pool):,} structures, {len(ranking)} eligible pairs, {len(trials)} groups in ITT.')
    print(display_table(results).to_string(index=False))
    print('Difference in percentage points, low minus high. * p < .05, ** p < .01, *** p < .001.')
    print('Saved outputs/results_table.csv, outputs/comparisons.csv and outputs/sensitivity.csv.')


if __name__ == '__main__':
    main()
